"""API client contract tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from aiohttp import ClientSession, web

from custom_components.hermes_agent.api import (
    AuthenticationError,
    HermesAgentClient,
    InvalidResponseError,
    InvalidUrlError,
    RemoteError,
    RequestError,
    UnsupportedApiError,
    normalize_url,
)
from custom_components.hermes_agent.models import InferenceMessage


@asynccontextmanager
async def companion(
    *, capabilities: dict[str, Any] | None = None
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    seen: dict[str, Any] = {"redirect_target": 0}
    caps = capabilities or {
        "api_version": "1.0",
        "companion_version": "0.1.0",
        "capabilities": {
            "conversation": {"available": True, "languages": ["en-US"]},
            "tts": {
                "available": True,
                "languages": ["en-US"],
                "voices": ["calm"],
                "formats": [
                    {"content_type": "audio/mpeg", "extension": "mp3"}
                ],
                "options": ["provider", "voice", "speed", "instructions"],
                "default_provider": "openai",
                "providers": [
                    {
                        "id": "openai",
                        "label": "OpenAI",
                        "default_voice": "calm",
                        "voices": [{"id": "calm", "name": "Calm"}],
                        "supports_speed": True,
                        "supports_instructions": True,
                        "api_key": "must-not-be-parsed",
                    }
                ],
            },
            "stt": {
                "available": True,
                "languages": ["en-US"],
                "formats": ["wav"],
                "codecs": ["pcm"],
                "sample_rates": [16000],
                "channels": [1],
                "max_audio_bytes": 8,
            },
        },
        "providers": {"inference": "Configured provider"},
        "limits": {"stt_max_bytes": 8},
    }

    async def auth(request: web.Request) -> web.Response | None:
        seen["authorization"] = request.headers.get("Authorization")
        if request.headers.get("Authorization") != "Bearer good-token":
            return web.json_response(
                {"error": {"code": "unauthorized", "message": "no"}}, status=401
            )
        return None

    async def health(request: web.Request) -> web.Response:
        return web.json_response({"status": "ok", "api_version": "1"})

    async def capabilities_handler(request: web.Request) -> web.Response:
        if failure := await auth(request):
            return failure
        return web.json_response(caps)

    async def inference(request: web.Request) -> web.Response:
        if failure := await auth(request):
            return failure
        seen["inference"] = await request.json()
        return web.json_response(
            {"text": "Hello", "conversation_id": "conversation-1", "model": "safe-label"}
        )

    async def tts(request: web.Request) -> web.StreamResponse:
        if failure := await auth(request):
            return failure
        seen["tts"] = await request.json()
        if seen["tts"]["text"] == "Chunked response":
            response = web.StreamResponse(headers={"Content-Type": "audio/mpeg"})
            await response.prepare(request)
            await response.write(b"a" * 20000)
            await response.write(b"b" * 20000)
            await response.write_eof()
            return response
        return web.Response(body=b"audio", content_type="audio/mpeg")

    async def stt(request: web.Request) -> web.Response:
        if failure := await auth(request):
            return failure
        seen["stt"] = await request.read()
        seen["stt_headers"] = dict(request.headers)
        return web.json_response({"text": "transcript", "language": "en-US"})

    async def redirect(request: web.Request) -> web.Response:
        return web.Response(status=302, headers={"Location": "http://example.invalid/steal"})

    async def redirect_target(request: web.Request) -> web.Response:
        seen["redirect_target"] += 1
        return web.Response()

    async def huge_error(request: web.Request) -> web.Response:
        return web.Response(status=500, body=b"secret" * 10000)

    app = web.Application()
    app.add_routes(
        [
            web.get("/health", health),
            web.get("/v1/capabilities", capabilities_handler),
            web.post("/v1/inference", inference),
            web.post("/v1/tts", tts),
            web.post("/v1/stt", stt),
            web.get("/redirect/v1/capabilities", redirect),
            web.get("/steal", redirect_target),
            web.get("/huge/v1/capabilities", huge_error),
        ]
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    sockets = site._server.sockets  # type: ignore[union-attr]
    url = f"http://127.0.0.1:{sockets[0].getsockname()[1]}"
    try:
        yield url, seen
    finally:
        await runner.cleanup()


def test_normalize_url() -> None:
    assert normalize_url(" HTTPS://Example.COM:443/hermes/ ") == "https://example.com/hermes"
    for value in (
        "ftp://host",
        "https://user:pass@host",
        "https://host/path#fragment",
        "https://host/path?target=other",
        "relative/path",
    ):
        with pytest.raises(InvalidUrlError):
            normalize_url(value)


@pytest.mark.asyncio
async def test_all_api_v1_methods_and_typed_capabilities() -> None:
    async with companion() as (url, seen), ClientSession() as session:
        client = HermesAgentClient(session, url, "good-token")
        health = await client.async_health()
        capabilities = await client.async_capabilities()
        inference = await client.async_inference(
            [InferenceMessage(role="user", content="Hi")],
            conversation_id="conversation-1",
            language="en-US",
            system_prompt="Be concise",
        )
        extension, audio = await client.async_tts(
            "Hello",
            language="en-US",
            provider="openai",
            voice="calm",
            speed=1.25,
            instructions="Sound cheerful",
        )
        transcript = await client.async_stt(
            b"12345678", content_type="audio/wav", language="en-US"
        )

    assert health.status == "ok"
    assert capabilities.available_platforms == ("conversation", "tts", "stt")
    assert capabilities.tts.voices == ("calm",)
    assert capabilities.tts.default_provider == "openai"
    assert capabilities.tts.providers[0].label == "OpenAI"
    assert capabilities.tts.providers[0].voices[0].name == "Calm"
    assert not hasattr(capabilities.tts.providers[0], "api_key")
    assert capabilities.stt.formats == ("wav",)
    assert capabilities.stt.max_audio_bytes == 8
    assert inference.text == "Hello"
    assert seen["inference"]["system_prompt"] == "Be concise"
    assert (extension, audio) == ("mp3", b"audio")
    assert seen["tts"] == {
        "text": "Hello",
        "language": "en-US",
        "provider": "openai",
        "voice": "calm",
        "speed": 1.25,
        "instructions": "Sound cheerful",
    }
    assert transcript.text == "transcript"
    assert seen["stt"] == b"12345678"
    assert seen["authorization"] == "Bearer good-token"


@pytest.mark.asyncio
async def test_auth_version_limits_redirect_and_bounded_error() -> None:
    async with companion() as (url, _seen), ClientSession() as session:
        with pytest.raises(AuthenticationError):
            await HermesAgentClient(session, url, "bad-token").async_capabilities()

    async with companion(capabilities={"api_version": "2", "capabilities": {}}) as (
        url,
        _,
    ), ClientSession() as session:
        with pytest.raises(UnsupportedApiError):
            await HermesAgentClient(session, url, "good-token").async_capabilities()

    async with companion() as (url, seen), ClientSession() as session:
        client = HermesAgentClient(session, f"{url}/redirect", "good-token")
        with pytest.raises(RemoteError) as redirect_error:
            await client.async_capabilities()
        assert redirect_error.value.code == "redirect_refused"
        assert seen["redirect_target"] == 0

        huge = HermesAgentClient(session, f"{url}/huge", "good-token")
        with pytest.raises(RemoteError) as huge_error:
            await huge.async_capabilities()
        assert "secret" not in str(huge_error.value)

    async with companion() as (url, _), ClientSession() as session:
        client = HermesAgentClient(session, url, "good-token")
        await client.async_capabilities()
        with pytest.raises(RequestError):
            await client.async_stt(b"123456789", content_type="audio/wav")


@pytest.mark.asyncio
async def test_tts_preserves_hermes_default_and_rejects_invalid_pairing() -> None:
    async with companion() as (url, seen), ClientSession() as session:
        client = HermesAgentClient(session, url, "good-token")
        await client.async_capabilities()
        await client.async_tts("Default route")
        assert seen["tts"] == {"text": "Default route"}

        with pytest.raises(RequestError, match="selected provider"):
            await client.async_tts("Wrong", provider="openai", voice="other")


@pytest.mark.asyncio
async def test_tts_reads_complete_chunked_audio_response() -> None:
    """A bounded response read must consume every network chunk through EOF."""
    async with companion() as (url, _seen), ClientSession() as session:
        client = HermesAgentClient(session, url, "good-token")
        await client.async_capabilities()
        extension, audio = await client.async_tts("Chunked response")

    assert extension == "mp3"
    assert audio == b"a" * 20000 + b"b" * 20000


@pytest.mark.asyncio
async def test_invalid_success_json_is_stable_error() -> None:
    async def invalid(request: web.Request) -> web.Response:
        return web.Response(text="not json")

    app = web.Application()
    app.add_routes([web.get("/v1/capabilities", invalid)])
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    try:
        async with ClientSession() as session:
            client = HermesAgentClient(session, f"http://127.0.0.1:{port}", "token")
            with pytest.raises(InvalidResponseError):
                await client.async_capabilities()
    finally:
        await runner.cleanup()
