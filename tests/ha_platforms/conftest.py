"""Minimal Home Assistant 2026.8.1 contract stubs for platform tests."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from enum import Enum, StrEnum
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _module(name: str) -> ModuleType:
    module = ModuleType(name)
    module.__path__ = []  # type: ignore[attr-defined]
    sys.modules[name] = module
    return module


custom_components_package = _module("custom_components")
custom_components_package.__path__ = [str(_PROJECT_ROOT / "custom_components")]
hermes_package = _module("custom_components.hermes_agent")
hermes_package.__path__ = [
    str(_PROJECT_ROOT / "custom_components" / "hermes_agent")
]
custom_components_package.hermes_agent = hermes_package

homeassistant = _module("homeassistant")
components = _module("homeassistant.components")
conversation = _module("homeassistant.components.conversation")
tts = _module("homeassistant.components.tts")
stt = _module("homeassistant.components.stt")
config_entries = _module("homeassistant.config_entries")
const = _module("homeassistant.const")
core = _module("homeassistant.core")
exceptions = _module("homeassistant.exceptions")
helpers = _module("homeassistant.helpers")
intent = _module("homeassistant.helpers.intent")
entity_platform = _module("homeassistant.helpers.entity_platform")
hermes_api = _module("custom_components.hermes_agent.api")


class HermesApiError(Exception):
    """Client boundary placeholder."""


hermes_api.HermesApiError = HermesApiError

homeassistant.components = components
components.conversation = conversation
components.tts = tts
components.stt = stt
homeassistant.config_entries = config_entries
homeassistant.const = const
homeassistant.core = core
homeassistant.exceptions = exceptions
homeassistant.helpers = helpers
helpers.intent = intent
helpers.entity_platform = entity_platform


class ConfigEntry:
    """Typing placeholder."""


class HomeAssistant:
    """Typing placeholder."""


config_entries.ConfigEntry = ConfigEntry
core.HomeAssistant = HomeAssistant
const.MATCH_ALL = "*"
entity_platform.AddConfigEntryEntitiesCallback = object


class HomeAssistantError(Exception):
    """HA-native provider error."""


exceptions.HomeAssistantError = HomeAssistantError


class IntentResponseErrorCode(StrEnum):
    FAILED_TO_HANDLE = "failed_to_handle"


class IntentResponse:
    def __init__(self, language: str) -> None:
        self.language = language
        self.speech: str | None = None
        self.error_code: IntentResponseErrorCode | None = None

    def async_set_speech(self, speech: str) -> None:
        self.speech = speech

    def async_set_error(self, code: IntentResponseErrorCode, message: str) -> None:
        self.error_code = code
        self.speech = message


intent.IntentResponse = IntentResponse
intent.IntentResponseErrorCode = IntentResponseErrorCode


@dataclass
class ConversationInput:
    text: str
    conversation_id: str | None
    language: str
    agent_id: str = "conversation.hermes_agent"


@dataclass
class ConversationResult:
    response: IntentResponse
    conversation_id: str | None = None


@dataclass(frozen=True)
class SystemContent:
    content: str
    role: str = "system"


@dataclass(frozen=True)
class UserContent:
    content: str
    role: str = "user"


@dataclass(frozen=True)
class AssistantContent:
    agent_id: str
    content: str | None = None
    role: str = "assistant"


class ChatLog:
    """Minimal tagged ChatLog contract."""

    def __init__(self, content: list[object] | None = None) -> None:
        self.content = content or [SystemContent("")]

    def async_add_assistant_content_without_tools(
        self, content: AssistantContent
    ) -> None:
        self.content.append(content)


class ConversationEntity:
    hass: object
    entity_id: str | None = None

    async def async_added_to_hass(self) -> None:
        return None

    async def async_will_remove_from_hass(self) -> None:
        return None

    async def async_process(self, user_input: ConversationInput) -> ConversationResult:
        return await self._async_handle_message(user_input, ChatLog())

    async def _async_handle_message(
        self, user_input: ConversationInput, chat_log: ChatLog
    ) -> ConversationResult:
        raise NotImplementedError


conversation.ConversationEntity = ConversationEntity
conversation.ConversationInput = ConversationInput
conversation.ConversationResult = ConversationResult
conversation.ChatLog = ChatLog
conversation.SystemContent = SystemContent
conversation.UserContent = UserContent
conversation.AssistantContent = AssistantContent


def async_get_result_from_chat_log(
    user_input: ConversationInput, chat_log: ChatLog
) -> ConversationResult:
    response = IntentResponse(user_input.language)
    assistant = chat_log.content[-1]
    response.async_set_speech(assistant.content)
    return ConversationResult(response, user_input.conversation_id)


conversation.async_get_result_from_chat_log = async_get_result_from_chat_log
conversation._set_calls = []
conversation._unset_calls = []
conversation.async_set_agent = (
    lambda hass, entry, agent: conversation._set_calls.append((hass, entry, agent))
)
conversation.async_unset_agent = lambda hass, entry: conversation._unset_calls.append(
    (hass, entry)
)


class TextToSpeechEntity:
    """Tagged entity contract placeholder."""

    @property
    def supported_languages(self):
        return self._attr_supported_languages

    @property
    def default_language(self):
        return self._attr_default_language

    @property
    def supported_options(self):
        return self._attr_supported_options

    @property
    def default_options(self):
        return self._attr_default_options


tts.TextToSpeechEntity = TextToSpeechEntity
tts.TtsAudioType = tuple[str | None, bytes | None]


class AudioFormats(StrEnum):
    WAV = "wav"
    OGG = "ogg"


class AudioCodecs(StrEnum):
    PCM = "pcm"
    OPUS = "opus"


class AudioBitRates(int, Enum):
    BITRATE_8 = 8
    BITRATE_16 = 16
    BITRATE_24 = 24
    BITRATE_32 = 32


class AudioSampleRates(int, Enum):
    SAMPLERATE_8000 = 8000
    SAMPLERATE_16000 = 16000
    SAMPLERATE_48000 = 48000


class AudioChannels(int, Enum):
    CHANNEL_MONO = 1
    CHANNEL_STEREO = 2


class SpeechResultState(StrEnum):
    SUCCESS = "success"
    ERROR = "error"


@dataclass
class SpeechMetadata:
    language: str
    format: AudioFormats
    codec: AudioCodecs
    bit_rate: AudioBitRates
    sample_rate: AudioSampleRates
    channel: AudioChannels


@dataclass
class SpeechResult:
    text: str | None
    result: SpeechResultState


class SpeechToTextEntity:
    """Tagged entity contract placeholder."""


for name, value in {
    "AudioFormats": AudioFormats,
    "AudioCodecs": AudioCodecs,
    "AudioBitRates": AudioBitRates,
    "AudioSampleRates": AudioSampleRates,
    "AudioChannels": AudioChannels,
    "SpeechResultState": SpeechResultState,
    "SpeechMetadata": SpeechMetadata,
    "SpeechResult": SpeechResult,
    "SpeechToTextEntity": SpeechToTextEntity,
}.items():
    setattr(stt, name, value)
