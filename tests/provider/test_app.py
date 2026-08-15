from __future__ import annotations

import asyncio
import stat
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer
from hermes_ha_provider.app import create_app
from hermes_ha_provider.config import Settings
from hermes_ha_provider.runtime import RuntimeFailure

TOKEN = "correct-horse-battery-staple-token-123456"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


class FakeRuntime:
    def __init__(self) -> None:
        self.inference_calls: list[list[dict[str, str]]] = []
        self.inference_metadata: list[tuple[str | None, str | None]] = []
        self.tts_calls: list[dict[str, Any]] = []
        self.stt_path: Path | None = None
        self.stt_mode: int | None = None

    def capabilities(self) -> dict[str, bool]:
        return {"inference": True, "tts": True, "stt": True}

    def tts_capabilities(self) -> dict[str, Any]:
        return {
            "default_provider": "openai",
            "providers": [
                {
                    "id": "openai",
                    "label": "OpenAI TTS",
                    "default_voice": "alloy",
                    "voices": [{"id": "alloy", "name": "Alloy"}],
                    "supports_speed": True,
                    "supports_instructions": True,
                },
                {
                    "id": "studio",
                    "label": "Studio Voice",
                    "default_voice": "calm",
                    "voices": [{"id": "calm", "name": "Calm"}],
                    "supports_speed": True,
                    "supports_instructions": False,
                },
            ],
        }

    async def infer(
        self,
        messages: list[dict[str, str]],
        *,
        conversation_id: str | None = None,
        language: str | None = None,
    ) -> str:
        self.inference_calls.append(messages)
        self.inference_metadata.append((conversation_id, language))
        return "answer"

    async def synthesize(
        self,
        text: str,
        *,
        language: str | None = None,
        provider: str | None = None,
        voice: str | None = None,
        speed: float | None = None,
        instructions: str | None = None,
    ) -> tuple[bytes, str]:
        self.tts_calls.append(
            {
                "text": text,
                "language": language,
                "provider": provider,
                "voice": voice,
                "speed": speed,
                "instructions": instructions,
            }
        )
        return b"ID3audio", "audio/mpeg"

    async def transcribe(self, path: Path) -> tuple[str, str | None]:
        self.stt_path = path
        self.stt_mode = stat.S_IMODE(path.stat().st_mode)
        assert path.read_bytes() == b"audio"
        return "transcript", "en"


@pytest_asyncio.fixture
async def client() -> AsyncIterator[tuple[TestClient, FakeRuntime]]:
    runtime = FakeRuntime()
    test_client = TestClient(TestServer(create_app(Settings(token=TOKEN), runtime)))
    await test_client.start_server()
    try:
        yield test_client, runtime
    finally:
        await test_client.close()


@pytest.mark.asyncio
async def test_health_is_public_and_minimal(client: tuple[TestClient, FakeRuntime]) -> None:
    test_client, _ = client
    response = await test_client.get("/health")
    assert response.status == 200
    assert await response.json() == {"status": "ok"}
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.asyncio
@pytest.mark.parametrize("authorization", [None, "Basic bad", "Bearer wrong"])
async def test_protected_routes_use_stable_unauthorized_error(
    client: tuple[TestClient, FakeRuntime], authorization: str | None
) -> None:
    test_client, _ = client
    headers = {} if authorization is None else {"Authorization": authorization}
    response = await test_client.get("/v1/capabilities", headers=headers)
    assert response.status == 401
    assert await response.json() == {
        "error": {
            "code": "unauthorized",
            "message": "valid bearer authentication is required",
        }
    }


@pytest.mark.asyncio
async def test_capabilities_contain_only_safe_labels(
    client: tuple[TestClient, FakeRuntime],
) -> None:
    test_client, _ = client
    response = await test_client.get("/v1/capabilities", headers=AUTH)
    payload = await response.json()
    assert response.status == 200
    assert payload["api_version"] == 1
    assert payload["platforms"] == {"inference": True, "tts": True, "stt": True}
    assert payload["capabilities"]["conversation"]["available"] is True
    assert payload["capabilities"]["tts"]["formats"] == ["mp3"]
    assert payload["capabilities"]["tts"]["options"] == [
        "provider",
        "voice",
        "speed",
        "instructions",
    ]
    assert payload["capabilities"]["tts"]["default_provider"] == "openai"
    assert payload["capabilities"]["tts"]["providers"][0]["voices"] == [
        {"id": "alloy", "name": "Alloy"}
    ]
    assert payload["capabilities"]["stt"]["max_audio_bytes"] > 0
    assert set(payload["providers"].values()) == {"Hermes configured provider"}
    assert TOKEN not in str(payload)
    assert "/home/" not in str(payload)


@pytest.mark.asyncio
async def test_inference_validates_shape_and_text_limit(
    client: tuple[TestClient, FakeRuntime]
) -> None:
    test_client, runtime = client
    response = await test_client.post(
        "/v1/inference",
        headers=AUTH,
        json={
            "messages": [{"role": "user", "content": "hello"}],
            "conversation_id": "school-alarm",
            "language": "en-US",
            "system_prompt": "Be concise.",
        },
    )
    assert response.status == 200
    assert await response.json() == {
        "text": "answer",
        "conversation_id": "school-alarm",
        "language": "en-US",
    }
    assert runtime.inference_calls[0] == [
        {"role": "system", "content": "Be concise."},
        {"role": "user", "content": "hello"},
    ]

    assert runtime.inference_metadata == [("school-alarm", "en-US")]

    bad = await test_client.post(
        "/v1/inference",
        headers=AUTH,
        json={"messages": [{"role": "tool", "content": "bad"}]},
    )
    assert bad.status == 400
    assert (await bad.json())["error"]["code"] == "invalid_request"


@pytest.mark.asyncio
async def test_json_and_text_limits_reject_before_provider_invocation() -> None:
    runtime = FakeRuntime()
    settings = Settings(token=TOKEN, json_limit=128, inference_text_limit=8, tts_text_limit=8)
    test_client = TestClient(TestServer(create_app(settings, runtime)))
    await test_client.start_server()
    try:
        inference_response = await test_client.post(
            "/v1/inference",
            headers=AUTH,
            json={"messages": [{"role": "user", "content": "x" * 9}]},
        )
        tts_response = await test_client.post(
            "/v1/tts", headers=AUTH, json={"text": "é" * 5}
        )
        huge_response = await test_client.post(
            "/v1/inference", headers=AUTH, data=b"{" + b"x" * 200
        )
        assert inference_response.status == 413
        assert tts_response.status == 413
        assert huge_response.status == 413
        assert runtime.inference_calls == []
        assert runtime.tts_calls == []
    finally:
        await test_client.close()


@pytest.mark.asyncio
async def test_tts_returns_only_bytes_and_safe_content_type(
    client: tuple[TestClient, FakeRuntime]
) -> None:
    test_client, _ = client
    response = await test_client.post("/v1/tts", headers=AUTH, json={"text": "hello"})
    assert response.status == 200
    assert response.content_type == "audio/mpeg"
    assert await response.read() == b"ID3audio"
    assert "Location" not in response.headers


@pytest.mark.asyncio
async def test_tts_validates_and_forwards_advertised_per_request_controls(
    client: tuple[TestClient, FakeRuntime],
) -> None:
    test_client, runtime = client
    response = await test_client.post(
        "/v1/tts",
        headers=AUTH,
        json={
            "text": "hello",
            "language": "en-US",
            "provider": "studio",
            "voice": "calm",
            "speed": 1.25,
            "instructions": "Speak gently.",
        },
    )
    assert response.status == 200
    assert runtime.tts_calls[-1] == {
        "text": "hello",
        "language": "en-US",
        "provider": "studio",
        "voice": "calm",
        "speed": 1.25,
        "instructions": "Speak gently.",
    }

    invalid_payloads = [
        {"text": "hello", "unknown": True},
        {"text": "hello", "provider": "missing"},
        {"text": "hello", "provider": "studio", "voice": "alloy"},
        {"text": "hello", "speed": 0.24},
        {"text": "hello", "speed": True},
        {"text": "hello", "instructions": "x" * 4097},
        {"text": "hello", "instructions": "\x00bad"},
    ]
    call_count = len(runtime.tts_calls)
    for payload in invalid_payloads:
        invalid = await test_client.post("/v1/tts", headers=AUTH, json=payload)
        assert invalid.status == 400
        assert (await invalid.json())["error"]["code"] == "invalid_request"
    assert len(runtime.tts_calls) == call_count


@pytest.mark.asyncio
async def test_tts_no_override_preserves_hermes_default(
    client: tuple[TestClient, FakeRuntime],
) -> None:
    test_client, runtime = client
    response = await test_client.post("/v1/tts", headers=AUTH, json={"text": "hello"})
    assert response.status == 200
    assert runtime.tts_calls[-1]["provider"] is None
    assert runtime.tts_calls[-1]["voice"] is None


@pytest.mark.asyncio
async def test_stt_uses_private_temp_file_and_guaranteed_cleanup(
    client: tuple[TestClient, FakeRuntime]
) -> None:
    test_client, runtime = client
    response = await test_client.post(
        "/v1/stt", headers={**AUTH, "Content-Type": "audio/wav"}, data=b"audio"
    )
    assert response.status == 200
    assert await response.json() == {"text": "transcript", "language": "en"}
    assert runtime.stt_mode == 0o600
    assert runtime.stt_path is not None and not runtime.stt_path.exists()


@pytest.mark.asyncio
async def test_stt_cleanup_occurs_after_provider_failure(tmp_path: Path) -> None:
    class FailingRuntime(FakeRuntime):
        async def transcribe(self, path: Path) -> tuple[str, str | None]:
            self.stt_path = path
            raise RuntimeFailure("secret /private/path")

    runtime = FailingRuntime()
    settings = Settings(token=TOKEN, temp_dir=tmp_path)
    test_client = TestClient(TestServer(create_app(settings, runtime)))
    await test_client.start_server()
    try:
        response = await test_client.post(
            "/v1/stt", headers={**AUTH, "Content-Type": "audio/wav"}, data=b"audio"
        )
        payload = await response.json()
        assert response.status == 502
        assert payload == {
            "error": {"code": "provider_error", "message": "Hermes provider request failed"}
        }
        assert runtime.stt_path is not None and not runtime.stt_path.exists()
        assert "/private" not in str(payload)
    finally:
        await test_client.close()


@pytest.mark.asyncio
async def test_request_timeout_and_busy_errors_are_stable() -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    class BlockingRuntime(FakeRuntime):
        async def infer(
            self,
            messages: list[dict[str, str]],
            *,
            conversation_id: str | None = None,
            language: str | None = None,
        ) -> str:
            entered.set()
            await release.wait()
            return "done"

    runtime = BlockingRuntime()
    settings = Settings(
        token=TOKEN, concurrency=1, busy_timeout=0.01, request_timeout=1
    )
    test_client = TestClient(TestServer(create_app(settings, runtime)))
    await test_client.start_server()
    payload = {"messages": [{"role": "user", "content": "hello"}]}
    try:
        first = asyncio.create_task(
            test_client.post("/v1/inference", headers=AUTH, json=payload)
        )
        await entered.wait()
        second = await test_client.post("/v1/inference", headers=AUTH, json=payload)
        assert second.status == 503
        assert (await second.json())["error"]["code"] == "busy"
        release.set()
        assert (await first).status == 200
    finally:
        release.set()
        await test_client.close()

    class SlowRuntime(FakeRuntime):
        async def infer(
            self,
            messages: list[dict[str, str]],
            *,
            conversation_id: str | None = None,
            language: str | None = None,
        ) -> str:
            await asyncio.sleep(1)
            return "late"

    timeout_client = TestClient(
        TestServer(create_app(Settings(token=TOKEN, request_timeout=0.01), SlowRuntime()))
    )
    await timeout_client.start_server()
    try:
        response = await timeout_client.post("/v1/inference", headers=AUTH, json=payload)
        assert response.status == 504
        assert (await response.json())["error"]["code"] == "timeout"
    finally:
        await timeout_client.close()
