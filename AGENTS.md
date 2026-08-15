# AGENTS.md

## Project
Hermes Agent for Home Assistant is a public, general-use integration. It exposes Hermes as native Home Assistant Conversation, TTS, and STT providers through a small authenticated provider companion.

## Rules
- Read `docs-internal/SPEC.md` and `DESIGN.md` before editing.
- Never add private hostnames, IPs, identities, credentials, private paths, or private automation names.
- Do not use retired Hermes `/api/audio/*` or `/voice/*` routes.
- Keep the HA component dependency-light and fully async; use HA's shared aiohttp session.
- The companion owns Hermes-runtime imports and filesystem access. HA must never receive server paths.
- Bearer auth is required. Bind safely; non-loopback operation must fail closed without a token.
- Keep API payloads bounded, temporary media private, and errors actionable but redacted.
- Add tests with every behavior change. Run `scripts/verify.sh` before handoff.
- Update `DEVLOG.md` for meaningful implementation decisions.
- Preserve the repository's configured Git author identity; do not override it per command.

## Ownership lanes
- `provider/`, `tests/provider/`: Hermes provider companion.
- `custom_components/hermes_agent/api.py`, config flow, lifecycle, diagnostics: HA integration core.
- Conversation/TTS/STT platform modules and translations: HA provider platforms.
- Lead owns cross-lane integration, releases, deployment, and verification.
