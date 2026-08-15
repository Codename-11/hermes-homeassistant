# Product and Technical Specification

## Product

**Name:** Hermes Agent for Home Assistant
**Repository:** `hermes-homeassistant`
**Home Assistant domain:** `hermes_agent`
**Tracking:** Internal issue tracker
**Initial release:** 0.1.0

## Problem

Home Assistant can use cloud and local conversation/voice providers, but cannot consume Hermes Agent's configured inference, OAuth-backed TTS, or STT as native Assist providers. Retired Hermes audio HTTP routes cannot be used as a stable contract.

## Outcome

A user installs one HA custom integration and one lightweight provider companion beside Hermes. The HA setup flow verifies connectivity/authentication, displays detected capabilities, and creates native Conversation/TTS/STT entities. Hermes remains the source of truth for provider credentials and defaults.

## User flow

1. Operator installs and starts the companion for a selected Hermes profile.
2. Companion prints a local URL and token setup instructions.
3. In HA, operator selects **Add Integration → Hermes Agent**.
4. Form asks for URL, API token, and display name; TLS verification defaults on.
5. HA probes health and capabilities.
6. Success screen identifies available providers; unavailable platforms are omitted, not broken.
7. Operator selects Hermes Agent in an Assist pipeline or a `tts.speak` automation.
8. Options flow changes timeouts, prompts, default voice controls, and capability choices without re-entering secrets.
9. Reauth flow handles token changes. Diagnostics redact URL credentials/token and provider secrets.

## Functional requirements

### Companion
- `GET /health` remains safe for liveness probes.
- Protected `/v1/capabilities`, `/v1/inference`, `/v1/tts`, `/v1/stt` endpoints.
- Constant-time token comparison.
- Refuse non-loopback bind with missing/placeholder token.
- JSON request limit 256 KiB; inference text limit 32 KiB; TTS limit derives from Hermes with a 32 KiB hard ceiling; STT upload default 25 MiB.
- Bounded concurrency and timeouts.
- Use Hermes profile/provider configuration without returning raw config.
- Return stable error codes: `unauthorized`, `invalid_request`, `capability_unavailable`, `provider_error`, `timeout`, `busy`, `internal_error`.
- TTS returns bytes and content type; no path in response or logs.
- STT uses private temporary files and guaranteed cleanup.
- Capability response includes API version, companion version, platform booleans, safe provider labels, formats, limits, and dynamically discovered TTS provider/voice controls.
- TTS provider discovery reads the selected Hermes profile and plugin registry without returning credentials or raw configuration. Unavailable providers are omitted.
- TTS requests may override only advertised provider, voice, speed, and instructions values. Omitting controls preserves the Hermes-configured defaults.

### HA integration
- Unique config entry by normalized companion URL.
- Config flow errors: `cannot_connect`, `invalid_auth`, `unsupported_api`, `no_capabilities`, `unknown`.
- Shared aiohttp session; no per-request ClientSession.
- Typed API client with bounded error body reads and no secret logging.
- Conversation entity preserves HA conversation IDs and language, applies optional concise system prompt, and returns HA-native errors.
- TTS entity advertises supported languages/options and returns extension plus bytes.
- Options flow may set integration-level TTS provider/voice defaults. Standard `tts.speak` calls may override advertised controls per automation through the native `options` mapping.
- STT entity advertises formats/codecs/languages and streams input to a bounded upload.
- Capability-driven platform forwarding.
- Options flow, reauth, config-entry reload, diagnostics, translations, and device/service metadata.
- No YAML-only configuration required.

## UX requirements
- Use HA-native forms and selectors; no custom panel for 0.1.
- Human labels, short descriptions, and remediation in errors.
- Advanced controls are collapsed/optional where HA supports it.
- Never ask the user to paste provider credentials already managed by Hermes.
- Distinguish connection, authentication, API compatibility, and unavailable capability failures.

## Security requirements
- Token never appears in diagnostics, entity state, logs, issue templates, or generated filenames.
- TLS verification defaults enabled; insecure HTTP is allowed only with an explicit warning for local/private destinations.
- Prevent redirects to unrelated hosts when sending authenticated requests.
- Reject oversized bodies before provider invocation.
- Normalize URL and reject embedded credentials/fragments.
- No remote arbitrary provider/path/module selection.

## Verification
- Unit tests for auth, limits, cleanup, capability detection, provider adapters, API client, config/reauth/options flows, and all native platforms.
- Ruff, mypy, Bandit, pytest, Hassfest, and HACS validation.
- Compatibility test against HA 2026.8.1.
- Live companion health/capabilities and real Hermes inference/TTS/STT where configured.
- HA UI config flow visual verification.
- Real TTS playback on a non-production speaker before any household production automation target is changed.
- Timestamped HA rollback backup and explicit uninstall steps.

## Delivery slices
1. Repository and API contract.
2. Companion runtime plus tests.
3. HA client/config flow/lifecycle/diagnostics.
4. Conversation/TTS/STT entities plus tests/translations.
5. Integration hardening and CI.
6. Live deployment and alarm migration.
7. Documentation/release preview.

## Deferred
- Full Hermes agent/tool session mode.
- HACS default repository submission and HA Brands submission.
- Public GitHub repository creation until operator preview approval.
- Add-on packaging for running Hermes inside HAOS.
