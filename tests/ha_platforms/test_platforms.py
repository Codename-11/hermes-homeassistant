"""Contract and behavior tests for the Hermes HA voice platforms."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.components import conversation, stt
from homeassistant.exceptions import HomeAssistantError

from custom_components.hermes_agent import conversation as hermes_conversation
from custom_components.hermes_agent import stt as hermes_stt
from custom_components.hermes_agent import tts as hermes_tts
from custom_components.hermes_agent.models import (
    ConversationCapability,
    HermesCapabilities,
    STTCapability,
    TTSCapability,
    TTSProvider,
    TTSVoice,
)


class StubClient:
    """Record platform calls and return configurable response shapes."""

    inference_result: object = {"text": "Hello from Hermes"}
    tts_result: tuple[str, bytes] = ("audio/mpeg", b"audio")
    stt_result: object = {"text": "heard it", "success": True}

    def __init__(self) -> None:
        self.inference_calls: list[dict[str, Any]] = []
        self.tts_calls: list[dict[str, Any]] = []
        self.stt_calls: list[dict[str, Any]] = []

    async def async_inference(self, **kwargs: Any) -> object:
        self.inference_calls.append(kwargs)
        return self.inference_result

    async def async_tts(self, **kwargs: Any) -> tuple[str, bytes]:
        self.tts_calls.append(kwargs)
        return self.tts_result

    async def async_stt(self, **kwargs: Any) -> object:
        self.stt_calls.append(kwargs)
        return self.stt_result


@dataclass
class StubEntry:
    entry_id: str
    runtime_data: object
    options: dict[str, Any]
    title: str = "Hermes Agent"


def make_entry(capabilities: object, *, options: dict[str, Any] | None = None):
    client = StubClient()
    entry = StubEntry(
        "entry-1",
        SimpleNamespace(client=client, capabilities=capabilities),
        options or {},
    )
    return entry, client


def run(coro):
    return asyncio.run(coro)


def test_entities_use_config_entry_title_as_primary_entity_name() -> None:
    entry, _ = make_entry({"conversation": True, "tts": True, "stt": True})
    entities = (
        hermes_conversation.HermesConversationEntity(entry),
        hermes_tts.HermesTTSEntity(entry),
        hermes_stt.HermesSTTEntity(entry),
    )
    assert all(entity._attr_has_entity_name is False for entity in entities)  # noqa: SLF001
    assert all(entity._attr_name == "Hermes Agent" for entity in entities)  # noqa: SLF001


def test_wildcard_voice_languages_use_home_assistant_fallback() -> None:
    entry, _ = make_entry(
        {
            "tts": {"available": True, "languages": ["*"], "formats": ["mp3"]},
            "stt": {
                "available": True,
                "languages": ["*"],
                "formats": ["wav"],
                "codecs": ["pcm"],
                "bit_rates": [16],
                "sample_rates": [16000],
                "channels": [1],
            },
        }
    )
    assert hermes_tts.HermesTTSEntity(entry).supported_languages == ["en"]
    assert hermes_stt.HermesSTTEntity(entry).supported_languages == ["en"]


def test_setup_entry_respects_explicit_capability_false() -> None:
    """Voice entities must not register if the companion disables them."""
    for setup, platform in (
        (hermes_conversation.async_setup_entry, "conversation"),
        (hermes_tts.async_setup_entry, "tts"),
        (hermes_stt.async_setup_entry, "stt"),
    ):
        entry, _ = make_entry({platform: False})
        added: list[object] = []
        run(setup(object(), entry, added.extend))
        assert added == []


def test_conversation_uses_tagged_entity_hook_and_preserves_metadata() -> None:
    """The 2026.8.1 ConversationEntity hook gets HA ID/language unchanged."""
    entry, client = make_entry(
        {"conversation": {"languages": ["en", "de"]}},
        options={"system_prompt": " Be concise. "},
    )
    entity = hermes_conversation.HermesConversationEntity(entry)
    assert isinstance(entity, conversation.ConversationEntity)
    assert entity.supported_languages == ["en", "de"]

    user_input = conversation.ConversationInput(
        text="Hi", conversation_id="ha-session", language="de"
    )
    chat_log = conversation.ChatLog(
        [
            conversation.SystemContent(""),
            conversation.UserContent("Earlier question"),
            conversation.AssistantContent(
                agent_id="conversation.hermes_agent", content="Earlier answer"
            ),
            conversation.UserContent("Hi"),
        ]
    )
    result = run(entity._async_handle_message(user_input, chat_log))

    assert client.inference_calls == [
        {
            "messages": [
                {"role": "system", "content": "Be concise."},
                {"role": "user", "content": "Earlier question"},
                {"role": "assistant", "content": "Earlier answer"},
                {"role": "user", "content": "Hi"},
            ],
            "conversation_id": "ha-session",
            "language": "de",
        }
    ]
    assert result.conversation_id == "ha-session"
    assert result.response.language == "de"
    assert result.response.speech == "Hello from Hermes"


def test_conversation_returns_ha_native_redacted_error() -> None:
    """Invalid companion responses become FAILED_TO_HANDLE responses."""
    entry, client = make_entry({"conversation": True})
    client.inference_result = {"unexpected": "shape"}
    entity = hermes_conversation.HermesConversationEntity(entry)
    result = run(
        entity._async_handle_message(
            conversation.ConversationInput("Hi", "session", "en"),
            conversation.ChatLog([conversation.UserContent("Hi")]),
        )
    )
    assert result.response.error_code.value == "failed_to_handle"
    assert result.response.speech == "Hermes Agent could not process the request."


def test_conversation_registers_and_unregisters_agent() -> None:
    """Entity lifecycle uses tagged HA conversation registration helpers."""
    entry, _ = make_entry({"conversation": True})
    entity = hermes_conversation.HermesConversationEntity(entry)
    entity.hass = object()
    conversation._set_calls.clear()
    conversation._unset_calls.clear()
    run(entity.async_added_to_hass())
    run(entity.async_will_remove_from_hass())
    assert conversation._set_calls == [(entity.hass, entry, entity)]
    assert conversation._unset_calls == [(entity.hass, entry)]


def test_tts_advertises_languages_filters_options_and_normalizes_mime() -> None:
    """Integration defaults merge with per-automation controls."""
    capabilities = HermesCapabilities(
        api_version="1",
        companion_version="test",
        conversation=ConversationCapability(available=False),
        tts=TTSCapability(
            available=True,
            languages=("en-US", "fr-FR"),
            default_language="fr-FR",
            options=("provider", "voice", "speed", "instructions"),
            default_provider="openai",
            providers=(
                TTSProvider(
                    id="openai",
                    label="OpenAI",
                    voices=(TTSVoice(id="alloy", name="Alloy"),),
                    supports_speed=True,
                    supports_instructions=True,
                ),
                TTSProvider(
                    id="eleven",
                    label="ElevenLabs",
                    voices=(TTSVoice(id="rachel", name="Rachel"),),
                    supports_speed=True,
                    supports_instructions=True,
                ),
            ),
        ),
        stt=STTCapability(available=False),
    )
    entry, client = make_entry(
        capabilities,
        options={"default_provider": "openai", "default_voice": "alloy"},
    )
    entity = hermes_tts.HermesTTSEntity(entry)
    assert entity.supported_languages == ["en-US", "fr-FR"]
    assert entity.default_language == "fr-FR"
    assert entity.supported_options == ["provider", "voice", "speed", "instructions"]
    assert entity.default_options == {"provider": "openai", "voice": "alloy"}

    result = run(
        entity.async_get_tts_audio(
            "Speak",
            "fr-FR",
            {
                "provider": "eleven",
                "voice": "rachel",
                "speed": 1.1,
                "instructions": "Warm and clear",
                "unknown": "drop",
            },
        )
    )
    assert result == ("mp3", b"audio")
    assert client.tts_calls == [
        {
            "text": "Speak",
            "language": "fr-FR",
            "provider": "eleven",
            "voice": "rachel",
            "speed": 1.1,
            "instructions": "Warm and clear",
        }
    ]


def test_tts_rejects_invalid_provider_voice_pair_before_client_call() -> None:
    capabilities = HermesCapabilities(
        api_version="1",
        companion_version="test",
        conversation=ConversationCapability(available=False),
        tts=TTSCapability(
            available=True,
            options=("provider", "voice"),
            default_provider="one",
            providers=(
                TTSProvider(
                    id="one",
                    label="One",
                    voices=(TTSVoice(id="first", name="First"),),
                ),
                TTSProvider(
                    id="two",
                    label="Two",
                    voices=(TTSVoice(id="second", name="Second"),),
                ),
            ),
        ),
        stt=STTCapability(available=False),
    )
    entry, client = make_entry(capabilities)
    entity = hermes_tts.HermesTTSEntity(entry)

    with pytest.raises(HomeAssistantError, match="does not belong"):
        run(
            entity.async_get_tts_audio(
                "Speak", "en", {"provider": "one", "voice": "second"}
            )
        )
    assert client.tts_calls == []


def test_tts_invalid_audio_raises_ha_native_error() -> None:
    """Malformed provider audio is an actionable HA-native error."""
    entry, client = make_entry({"tts": True})
    client.tts_result = ("not/a/valid/type", b"")
    entity = hermes_tts.HermesTTSEntity(entry)
    try:
        run(entity.async_get_tts_audio("Speak", "en", {}))
    except HomeAssistantError as err:
        assert str(err) == "Hermes Agent returned invalid speech audio"
    else:
        raise AssertionError("expected HomeAssistantError")


def metadata() -> stt.SpeechMetadata:
    return stt.SpeechMetadata(
        language="en-US",
        format=stt.AudioFormats.WAV,
        codec=stt.AudioCodecs.PCM,
        bit_rate=stt.AudioBitRates.BITRATE_16,
        sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
        channel=stt.AudioChannels.CHANNEL_MONO,
    )


async def chunks(*values: bytes):
    for value in values:
        yield value


def test_stt_contract_content_type_and_response_mapping() -> None:
    """Tagged HA metadata is mapped completely and transcript is native."""
    entry, client = make_entry(
        {
            "stt": {
                "languages": ["en-US"],
                "formats": ["wav", "future"],
                "codecs": ["pcm"],
                "bit_rates": [16],
                "sample_rates": [16000],
                "channels": [1],
            }
        }
    )
    entity = hermes_stt.HermesSTTEntity(entry)
    result = run(entity.async_process_audio_stream(metadata(), chunks(b"one", b"two")))

    assert result == stt.SpeechResult("heard it", stt.SpeechResultState.SUCCESS)
    call = client.stt_calls[0]
    assert call["audio"].startswith(b"RIFF")
    assert b"WAVE" in call["audio"][:16]
    assert call["audio"].endswith(b"onetwo")
    assert call["content_type"] == (
        "audio/wav; codecs=audio/pcm; samplerate=16000; "
        "bitspersample=16; channels=1"
    )
    assert call["language"] == "en-US"
    assert call["sample_rate"] == 16000
    assert call["channels"] == 1
    assert entity.supported_formats == [stt.AudioFormats.WAV]


def test_stt_bounded_buffer_stops_before_client_call() -> None:
    """Oversized input is rejected while streaming, before provider invocation."""
    entry, client = make_entry({"stt": {"max_audio_bytes": 5}})
    entity = hermes_stt.HermesSTTEntity(entry)
    result = run(entity.async_process_audio_stream(metadata(), chunks(b"123", b"456")))
    assert result == stt.SpeechResult(None, stt.SpeechResultState.ERROR)
    assert client.stt_calls == []
