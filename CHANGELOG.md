# Changelog

## [Unreleased]

### Added
- Native Home Assistant Conversation, TTS, and STT providers.
- Authenticated Hermes provider companion with bounded inference and audio APIs.
- Config, options, and reauthentication flows with redacted diagnostics.
- Dynamic Hermes TTS provider and provider-scoped voice discovery.
- Integration defaults and per-automation provider, voice, speed, and instruction overrides.
- Optional profile-owned voice inventories for providers without enumeration APIs.

### Fixed
- Normalize wildcard languages for Home Assistant voice entities.
- Use frontend-serializable validators in the options flow.
- Read streamed TTS response bodies through EOF while enforcing the audio-size limit.
