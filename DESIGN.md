# Design

## Components

### Home Assistant custom integration

`custom_components/hermes_agent/` contains a config-entry integration with native Conversation, TTS, and STT platforms. It uses Home Assistant's shared HTTP session, translates transport failures into HA-native config-flow and provider errors, and registers only capabilities advertised by the companion.

### Hermes provider companion

`provider/hermes_ha_provider/` is an independently runnable HTTP service installed beside Hermes Agent. It is the compatibility boundary around Hermes runtime APIs:

- Inference uses Hermes provider/model resolution without exposing arbitrary tools. An optional Agent API proxy mode is available for deployments with a dedicated, voice-safe API tool policy.
- TTS uses Hermes' configured text-to-speech dispatcher.
- STT uses Hermes' configured transcription dispatcher.
- Filesystem paths and raw provider credentials never cross the API.

## API v1

All protected routes require `Authorization: Bearer <token>`.

- `GET /health` — liveness only; no secrets or detailed configuration.
- `GET /v1/capabilities` — provider availability, dynamically discovered TTS providers/voices, supported media formats, limits, and API version.
- `POST /v1/inference` — bounded message list; returns generated text and non-sensitive model metadata.
- `POST /v1/tts` — bounded text and optional advertised provider, voice, speed, and instructions controls; returns audio bytes. Missing controls preserve Hermes defaults.
- `POST /v1/stt` — bounded audio upload; returns transcript and language metadata.

## Trust boundary

The companion may read one configured Hermes profile. Home Assistant receives no Hermes filesystem access. Error responses are stable codes plus redacted messages. Temporary audio is created with restrictive permissions and deleted after each request.

Provider and voice selection is capability-driven. The companion reads safe metadata from Hermes' configured TTS providers and plugin registry, filters unavailable providers, and validates every override against the advertised set. Providers without a voice-list API may declare a non-secret `voices` inventory in their selected-profile provider section; CLI-compatible JSON strings and native YAML lists are both accepted and sanitized. Per-request overrides use an isolated configuration copy and never mutate the Hermes profile or expose provider credentials.

## Conversation modes

Version 0.1 defaults to Hermes-managed inference without arbitrary agent tool execution. Operators may explicitly configure the authenticated Hermes Agent API proxy only when its `platform_toolsets.api_server` policy is safe for voice access. Voice announcements must not silently gain terminal, filesystem, desktop, or Home Assistant control authority.

## Non-goals for 0.1

- Lovelace chat card
- Gateway restart buttons or SSH from Home Assistant
- Hermes installation inside HAOS
- Public internet exposure
- Private automation templates
- Home Assistant device control by the raw provider companion
