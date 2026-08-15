from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from hermes_ha_provider.config import Settings
from hermes_ha_provider.runtime import CapabilityUnavailable, HermesRuntime, RuntimeFailure

TOKEN = "correct-horse-battery-staple-token-123456"


class ChoiceResponse:
    def __init__(self, content: Any) -> None:
        self.choices = [SimpleNamespace(message=SimpleNamespace(content=content))]


def importer_for(functions: dict[str, Any]):
    def importer(name: str) -> Any:
        if name not in functions:
            raise ImportError(name)
        return functions[name]

    return importer


@pytest.mark.asyncio
async def test_inference_is_lazy_blocking_and_extracts_openai_content() -> None:
    imports: list[str] = []
    call: dict[str, Any] = {}

    def fake_call_llm(**kwargs: Any) -> ChoiceResponse:
        call.update(kwargs)
        return ChoiceResponse([{"type": "text", "text": "hello"}, {"text": " world"}])

    def importer(name: str) -> Any:
        imports.append(name)
        if name == "agent.auxiliary_client":
            return SimpleNamespace(call_llm=fake_call_llm)
        raise ImportError(name)

    runtime = HermesRuntime(Settings(token=TOKEN), importer=importer)
    assert imports == []
    result = await runtime.infer([{"role": "user", "content": "hi"}])

    assert result == "hello world"
    assert call["task"] is None
    assert call["messages"][0]["content"] == "hi"


@pytest.mark.asyncio
async def test_inference_prefers_native_hermes_api_with_session_headers() -> None:
    seen: dict[str, Any] = {}

    async def chat(request: web.Request) -> web.Response:
        seen["authorization"] = request.headers.get("Authorization")
        seen["session_id"] = request.headers.get("X-Hermes-Session-Id")
        seen["session_key"] = request.headers.get("X-Hermes-Session-Key")
        seen["language"] = request.headers.get("Accept-Language")
        seen["payload"] = await request.json()
        return web.json_response(
            {"choices": [{"message": {"content": "native agent answer"}}]}
        )

    app = web.Application()
    app.router.add_post("/v1/chat/completions", chat)
    server = TestServer(app)
    await server.start_server()
    api_token = "native-hermes-api-token"
    runtime = HermesRuntime(
        Settings(
            token=TOKEN,
            hermes_api_url=str(server.make_url("")).rstrip("/"),
            hermes_api_token=api_token,
            hermes_api_session_key="home-assistant-test",
        ),
        importer=importer_for({}),
    )
    try:
        assert runtime.capabilities()["inference"] is True
        result = await runtime.infer(
            [{"role": "user", "content": "hi"}],
            conversation_id="assist-session",
            language="en-US",
        )
    finally:
        await runtime.close()
        await server.close()

    assert result == "native agent answer"
    assert seen == {
        "authorization": f"Bearer {api_token}",
        "session_id": "assist-session",
        "session_key": "home-assistant-test",
        "language": "en-US",
        "payload": {
            "model": "hermes-agent",
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
        },
    }


@pytest.mark.asyncio
async def test_tts_reads_only_request_private_output_and_cleans_it(tmp_path: Path) -> None:
    created: Path | None = None

    def fake_tts(text: str, output_path: str) -> str:
        nonlocal created
        created = Path(output_path)
        assert text == "speak"
        assert created.parent.stat().st_mode & 0o777 == 0o700
        created.write_bytes(b"ID3audio")
        os.chmod(created, 0o600)
        return json.dumps(
            {"success": True, "file_path": str(created), "file_paths": [str(created)]}
        )

    runtime = HermesRuntime(
        Settings(token=TOKEN, temp_dir=tmp_path),
        importer=importer_for({"tools.tts_tool": SimpleNamespace(text_to_speech_tool=fake_tts)}),
    )
    audio, content_type = await runtime.synthesize("speak")

    assert audio == b"ID3audio"
    assert content_type == "audio/mpeg"
    assert created is not None and not created.exists() and not created.parent.exists()


def test_tts_discovery_filters_unavailable_and_redacts_config() -> None:
    config = {
        "provider": "xai",
        "xai": {
            "voice_id": "eve",
            "voices": json.dumps(
                [
                    {"id": "eve", "name": "Eve"},
                    {"id": "ara", "name": "Ara"},
                    "/private/voice.wav",
                ]
            ),
            "api_key": "secret-xai-key",
        },
        "openai": {"voice": "alloy", "api_key": "secret-openai-key"},
        "elevenlabs": {"voice_id": "adam", "api_key": "secret-elevenlabs-key"},
        "providers": {
            "local-cli": {
                "type": "command",
                "command": "/private/bin/speak {input_path}",
                "name": "Local CLI",
                "voice": "desk",
            },
            "broken": {"type": "command", "command": ""},
        },
        "private_path": "/home/person/private.wav",
    }
    tts_module = SimpleNamespace()
    original_loader = lambda: config  # noqa: E731
    tts_module._load_tts_config = original_loader
    tts_module.BUILTIN_TTS_PROVIDERS = {"xai", "openai", "elevenlabs"}
    tts_module.DEFAULT_PROVIDER = "edge"
    tts_module.text_to_speech_tool = lambda _text, output_path: output_path
    tts_module.check_tts_requirements = lambda: tts_module._load_tts_config()[
        "provider"
    ] != "elevenlabs"

    class Plugin:
        name = "studio"
        display_name = "Studio Plugin"

        @staticmethod
        def is_available() -> bool:
            return True

        @staticmethod
        def default_voice() -> str:
            return "warm"

        @staticmethod
        def list_voices() -> list[dict[str, str]]:
            return [
                {"id": "warm", "display": "Warm"},
                {"id": "/private/voice.wav", "display": "Private"},
            ]

        @staticmethod
        def synthesize(
            _text: str, _path: str, *, speed: float | None = None, **extra: Any
        ) -> str:
            return "unused"

    modules = {
        "tools.tts_tool": tts_module,
        "hermes_cli.tools_config": SimpleNamespace(
            TOOL_CATEGORIES={
                "tts": {
                    "providers": [
                        {"tts_provider": "xai", "name": "xAI TTS"},
                        {"tts_provider": "openai", "name": "OpenAI TTS"},
                        {"tts_provider": "elevenlabs", "name": "ElevenLabs"},
                    ]
                }
            }
        ),
        "hermes_cli.plugins": SimpleNamespace(_ensure_plugins_discovered=lambda: None),
        "agent.tts_registry": SimpleNamespace(list_providers=lambda: [Plugin()]),
    }
    runtime = HermesRuntime(Settings(token=TOKEN), importer=importer_for(modules))

    capability = runtime.tts_capabilities()
    providers = {item["id"]: item for item in capability["providers"]}
    assert capability["default_provider"] == "xai"
    assert set(providers) == {"local-cli", "openai", "studio", "xai"}
    assert providers["xai"]["default_voice"] == "eve"
    assert providers["xai"]["voices"] == [
        {"id": "eve", "name": "Eve"},
        {"id": "ara", "name": "Ara"},
    ]
    assert providers["openai"]["label"] == "OpenAI TTS"
    assert providers["studio"]["voices"] == [{"id": "warm", "name": "Warm"}]
    assert providers["studio"]["supports_speed"] is True
    assert providers["studio"]["supports_instructions"] is True
    serialized = json.dumps(capability)
    assert "secret-" not in serialized
    assert "/home/" not in serialized
    assert "/private/" not in serialized
    assert tts_module._load_tts_config is original_loader


@pytest.mark.asyncio
async def test_tts_overrides_use_isolated_config_and_restore_loader(tmp_path: Path) -> None:
    original_config = {"provider": "openai", "xai": {"voice_id": "eve"}}
    observed: dict[str, Any] = {}
    tts_module = SimpleNamespace()
    original_loader = lambda: original_config  # noqa: E731
    tts_module._load_tts_config = original_loader
    tts_module.BUILTIN_TTS_PROVIDERS = {"openai", "xai"}
    tts_module.DEFAULT_PROVIDER = "edge"

    def fake_tts(
        text: str,
        output_path: str,
        speed: float | None = None,
        instructions: str | None = None,
        provider: str | None = None,
    ) -> str:
        observed.update(
            text=text,
            speed=speed,
            instructions=instructions,
            provider=provider,
            config=tts_module._load_tts_config(),
        )
        Path(output_path).write_bytes(b"ID3override")
        return json.dumps({"success": True, "file_path": output_path})

    tts_module.text_to_speech_tool = fake_tts
    runtime = HermesRuntime(
        Settings(token=TOKEN, temp_dir=tmp_path),
        importer=importer_for({"tools.tts_tool": tts_module}),
    )
    audio, content_type = await runtime.synthesize(
        "long-form entrypoint",
        provider="xai",
        voice="ara",
        speed=1.4,
        instructions="Speak brightly.",
    )

    assert audio == b"ID3override"
    assert content_type == "audio/mpeg"
    assert observed == {
        "text": "long-form entrypoint",
        "speed": 1.4,
        "instructions": "Speak brightly.",
        "provider": "xai",
        "config": {"provider": "openai", "xai": {"voice_id": "ara"}},
    }
    assert original_config == {"provider": "openai", "xai": {"voice_id": "eve"}}
    assert tts_module._load_tts_config is original_loader


@pytest.mark.asyncio
async def test_tts_rejects_untrusted_returned_path(tmp_path: Path) -> None:
    outside = tmp_path / "outside.mp3"
    outside.write_bytes(b"secret")

    def fake_tts(_text: str, output_path: str) -> str:
        Path(output_path).write_bytes(b"audio")
        return json.dumps({"success": True, "file_path": str(outside)})

    runtime = HermesRuntime(
        Settings(token=TOKEN, temp_dir=tmp_path),
        importer=importer_for({"tools.tts_tool": SimpleNamespace(text_to_speech_tool=fake_tts)}),
    )
    with pytest.raises(RuntimeFailure, match="unexpected"):
        await runtime.synthesize("speak")
    assert outside.read_bytes() == b"secret"


@pytest.mark.asyncio
async def test_stt_parses_dict_and_redacts_provider_failure(tmp_path: Path) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"wav")

    runtime = HermesRuntime(
        Settings(token=TOKEN),
        importer=importer_for(
            {
                "tools.transcription_tools": SimpleNamespace(
                    transcribe_audio=lambda path: {
                        "success": True,
                        "transcript": "heard it",
                        "language": "en",
                        "path": path,
                    }
                )
            }
        ),
    )
    assert await runtime.transcribe(audio) == ("heard it", "en")

    failed = HermesRuntime(
        Settings(token=TOKEN),
        importer=importer_for(
            {
                "tools.transcription_tools": SimpleNamespace(
                    transcribe_audio=lambda _path: {
                        "success": False,
                        "error": "/private/provider/key failed",
                    }
                )
            }
        ),
    )
    with pytest.raises(RuntimeFailure) as error:
        await failed.transcribe(audio)
    assert "/private" not in str(error.value)


def test_capability_probe_returns_false_without_hermes() -> None:
    runtime = HermesRuntime(Settings(token=TOKEN), importer=importer_for({}))
    assert runtime.capabilities() == {"inference": False, "tts": False, "stt": False}
    with pytest.raises(CapabilityUnavailable):
        runtime._load("tts")  # noqa: SLF001
