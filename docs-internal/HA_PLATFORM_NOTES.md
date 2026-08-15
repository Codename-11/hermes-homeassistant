# Home Assistant platform compatibility notes

Verified against the Home Assistant Core `2026.8.1` tag (`53998d7710b4ac280658511c24a2a3e2651f9873`).

## Conversation

Source: `homeassistant/components/conversation/entity.py` (cached SHA-256 `44a284797beea59e2aea7640a1698298eb649a7b04c238b98644ee0084de9eff`).

- `ConversationEntity` is defined at line 16.
- `supported_languages` returns `list[str] | Literal["*"]` at lines 59-62.
- The native `async_process` implementation opens the HA chat session/log and delegates to `_async_handle_message(user_input, chat_log)` at lines 64-78.
- Hermes subclasses `ConversationEntity`, implements that hook, and uses `conversation.async_set_agent`/`async_unset_agent` for config-entry lifecycle registration.

## TTS

Source: `homeassistant/components/tts/entity.py` (cached SHA-256 `2208f5250b1bbdd4b143542278e6568a11db62834ff7f05a05f7c7a4c5a46737`).

- The native class is `TextToSpeechEntity` at line 53 (not a class literally named `TTSEntity`).
- It requires `_attr_default_language` and `_attr_supported_languages`; options use `_attr_default_options` and `_attr_supported_options` (lines 59-62).
- `async_get_tts_audio(message, language, options)` returns `TtsAudioType`, an extension/data tuple (lines 212-220).
- Hermes advertises only companion-provided option names and forwards only scalar values for those names.

## STT

Source: `homeassistant/components/stt/__init__.py` (cached SHA-256 `ab1c6dba4c894a32f38ff2550d8373ec9a27932b8cbb52860b8c4fc13efedf20`).

- `SpeechToTextEntity` is defined at line 159.
- Required properties are `supported_languages`, `supported_formats`, `supported_codecs`, `supported_bit_rates`, `supported_sample_rates`, and `supported_channels` (lines 174-202).
- `async_process_audio_stream(metadata, AsyncIterable[bytes]) -> SpeechResult` is the required async hook (lines 233-240).
- Hermes maps every `SpeechMetadata` field into the request, bounds buffering to the smaller of the advertised limit and 25 MiB, and wraps headerless WAV/PCM frames in a valid RIFF container.

Focused tests use contract stubs matching the tagged method/property shapes above. Exact-image validation runs separately against the Home Assistant 2026.8.1 container.
