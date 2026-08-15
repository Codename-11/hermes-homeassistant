# Development Log

## 2026-08-15
- Created the standalone project under the repository and workspace policies.
- Chose HA domain `hermes_agent` to avoid collision with prior public `hermes_assistant` work.
- Audited existing public projects; neither supplies the required native TTS/STT surface, and the closest integration has no repository license file.
- Verified Hermes inference routes remain available in core while legacy audio HTTP routes are retired.
- Chose a companion-service boundary because Hermes plugins cannot register HTTP routes.
- Identified a local port conflict during deployment; kept the existing Hermes gateway unchanged and selected a separate companion port.
- Implemented and integrated the authenticated companion plus native Conversation, TTS, and STT entities, config flow, options, reauthentication, diagnostics, translations, HACS metadata, and brand assets.
- Verified 23 provider tests, 4 HA client tests, 10 platform tests, Ruff, mypy, and exact Home Assistant 2026.8.1 container imports/config checks.
- Deployed the supervised companion and custom integration to production Home Assistant after a private rollback backup and valid live config checks.
- Verified native HA Conversation end to end and generated/fetched valid MP3 audio through HA's TTS media-source path.
- Fixed wildcard voice-language normalization after production exposed HA rejecting the companion's `*` capability marker.
- Completed audible native TTS verification on an approved non-production speaker; the production automation target remained untouched.
- Fixed the live options-flow 500 by replacing a bare timeout validator function with a Home Assistant-serializable `vol.All` schema; verified the production options endpoint returns its form and bounded timeout fields.
- Added capability-driven TTS routing: the companion dynamically discovers configured Hermes built-in, command, and plugin providers; advertises safe provider-scoped voices and controls; and validates isolated per-request provider, voice, speed, and instruction overrides. Home Assistant now supports Hermes-default, integration-default, and native per-automation overrides.
- Fixed live TTS truncation after the first dynamic-route test spoke only the first word. The HA client had treated one `aiohttp` `read(n)` result as the complete response; the bounded reader now consumes all network chunks through EOF and has a multi-write regression test.
- Live-verified Hermes-default/xAI and explicit Edge synthesis, deterministic invalid-provider rejection, and native HA `tts.speak` with explicit provider/voice overrides. The final HA proxy contained complete audio and the approved test speaker returned to idle.
- Added optional profile-owned voice inventories for providers without enumeration APIs. Direct companion and muted native HA synthesis both passed with a non-default xAI voice while retaining the profile default.
- Migrated a real household announcement automation to Hermes Conversation and xAI TTS after testing both generated content and a deterministic fallback on an approved non-production speaker. Added a 45–70-word/error-response content gate before promotion.
- Remaining before 0.1 release: diagnostics/reauth and availability UX checks, release packaging, and HACS submission. Native STT pipeline verification is deferred to a later slice.
