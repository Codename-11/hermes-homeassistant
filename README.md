# Hermes Agent for Home Assistant

[![CI](https://github.com/Codename-11/hermes-homeassistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Codename-11/hermes-homeassistant/actions/workflows/ci.yml)

A native Home Assistant integration that exposes [Hermes Agent](https://hermes-agent.nousresearch.com/) as Conversation, text-to-speech, and speech-to-text providers.

> **Status:** pre-release `0.1.0`. Live-verified against Home Assistant `2026.8.1`.

## Why a companion service?

Home Assistant should not import Hermes runtime internals or read its profile files. This project therefore has two parts:

1. `custom_components/hermes_agent/` — the Home Assistant integration.
2. `provider/hermes_ha_provider/` — a small authenticated companion that runs beside Hermes.

The companion owns Hermes runtime access and provider credentials. Home Assistant stores only the companion URL, its bearer token, and non-secret provider preferences.

## Features

- Native Home Assistant `ConversationEntity`, `TextToSpeechEntity`, and `SpeechToTextEntity`
- UI config, options, and reauthentication flows
- Capability-driven platform registration
- Dynamic Hermes TTS provider and provider-scoped voice discovery
- Hermes-default, integration-default, and per-automation TTS routing
- Per-call `provider`, `voice`, `speed`, and `instructions` options when advertised
- Authenticated, bounded companion API with redacted errors
- Request-owned temporary audio with restrictive permissions and cleanup
- Diagnostics with credential and URL-secret redaction
- No provider credentials copied into Home Assistant

## Requirements

- Home Assistant `2026.8.1` or newer
- A working Hermes Agent installation and profile
- Python `3.11` or newer for the companion
- Network reachability from Home Assistant to the companion
- A strong bearer token

## 1. Install the companion

Clone the repository on the machine that runs Hermes:

```bash
git clone https://github.com/Codename-11/hermes-homeassistant.git
cd hermes-homeassistant
```

Install the companion into the Python environment that can import your Hermes runtime. For a source-based Hermes installation, that is normally the Hermes virtual environment:

```bash
/path/to/hermes-agent/venv/bin/python -m pip install .
```

Create a private environment file:

```bash
install -m 600 .env.example provider.env
python -c 'import secrets; print(secrets.token_urlsafe(32))'
```

Set at least:

```dotenv
HERMES_HA_TOKEN=<generated-token>
HERMES_HA_HOST=127.0.0.1
HERMES_HA_PORT=8765
HERMES_SOURCE=/path/to/hermes-agent
HERMES_HOME=/path/to/hermes-home
HERMES_PROFILE=default
```

`127.0.0.1` is the safest default. If Home Assistant runs on another host, bind to a trusted LAN/VPN interface and keep the required strong token. Use TLS through a reverse proxy whenever traffic leaves a trusted private network.

Probe the selected Hermes profile without exposing credentials:

```bash
set -a
. ./provider.env
set +a
hermes-ha-provider --probe
```

Run the service:

```bash
hermes-ha-provider
```

### Optional systemd user service

```ini
[Unit]
Description=Hermes Agent provider companion for Home Assistant
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
EnvironmentFile=%h/.config/hermes-ha-provider/provider.env
ExecStart=/path/to/hermes-agent/venv/bin/hermes-ha-provider
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
```

Place it at `~/.config/systemd/user/hermes-ha-provider.service`, then run:

```bash
systemctl --user daemon-reload
systemctl --user enable --now hermes-ha-provider.service
curl http://127.0.0.1:8765/health
```

## 2. Install the Home Assistant integration

### HACS custom repository

Until the project is listed in the default HACS catalog:

1. Open HACS → Integrations → three-dot menu → **Custom repositories**.
2. Add `https://github.com/Codename-11/hermes-homeassistant` as an **Integration** repository.
3. Install **Hermes Agent**.
4. Restart Home Assistant.

### Manual installation

Copy `custom_components/hermes_agent` into Home Assistant's `config/custom_components/` directory, then restart Home Assistant.

## 3. Configure Home Assistant

1. Open **Settings → Devices & services → Add integration**.
2. Search for **Hermes Agent**.
3. Enter the companion URL and the same bearer token from `provider.env`.
4. Keep TLS verification enabled for HTTPS endpoints.
5. Choose optional Conversation and TTS defaults, or leave them as **Hermes default**.

The integration creates the available native providers, typically:

- `conversation.hermes_agent`
- `tts.hermes_agent`
- `stt.hermes_agent`

Exact entity IDs can vary if Home Assistant must resolve an existing registry collision.

## Dynamic TTS routing

Hermes remains the source of truth for TTS credentials and provider defaults. Omit `provider` and `voice` to use the Hermes default, or override advertised controls through standard `tts.speak` options:

```yaml
action: tts.speak
target:
  entity_id: tts.hermes_agent
data:
  media_player_entity_id: media_player.example_speaker
  message: "This announcement uses an explicit Hermes voice route."
  options:
    provider: xai
    voice: eve
    speed: 1.0
```

Only providers, voices, and controls advertised by the companion are accepted. Invalid explicit selections fail instead of silently switching voices.

### Providers without a voice-list API

A Hermes provider can declare additional non-secret voice choices in its selected-profile configuration while retaining its existing default:

```bash
hermes config set tts.xai.voices '[{"id":"leo","name":"Leo"},{"id":"eve","name":"Eve"}]'
```

The companion accepts this CLI-compatible JSON value or an equivalent YAML list, sanitizes it, and advertises the provider-scoped choices to Home Assistant.

## Companion API

The versioned API is intentionally narrow:

- `GET /health`
- `GET /v1/capabilities`
- `POST /v1/inference`
- `POST /v1/tts`
- `POST /v1/stt`

All `/v1/*` routes require `Authorization: Bearer <token>`. See [DESIGN.md](DESIGN.md) and [SECURITY.md](SECURITY.md) for trust boundaries and deployment constraints.

## Troubleshooting

### Integration cannot connect

- Confirm `/health` responds from the Home Assistant host.
- Confirm the URL uses the companion port, not the Hermes gateway/API port.
- Check firewall and container/VM routing.
- Do not disable TLS verification unless you understand the private-network risk.

### Authentication failed

- Ensure Home Assistant and `provider.env` use the same bearer token.
- Reload or restart the companion after changing its environment file.
- Use the integration's reauthentication flow to replace the stored token.

### A provider or voice is missing

- Run `hermes-ha-provider --probe` in the companion environment.
- Verify the provider is configured and available in the selected Hermes profile.
- Add a safe profile-owned `voices` inventory when the provider cannot enumerate voices.
- Reload the Home Assistant config entry after capability changes.

### TTS is unavailable or incomplete

- Confirm the selected provider works directly through Hermes.
- Check companion logs for a redacted actionable error.
- Confirm Home Assistant can fetch its generated TTS proxy media.
- Avoid redirects on the authenticated companion URL; the client intentionally refuses them.

## Development

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
scripts/verify.sh
```

The verification script runs provider tests, Home Assistant client/config tests, platform tests, Ruff, mypy, and whitespace checks.

## Security

Do not expose the companion directly to the public internet. Use a trusted LAN/VPN, a strong bearer token, and TLS through a hardened reverse proxy when traffic leaves localhost. Never put Hermes provider credentials into Home Assistant. See [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Keep public reports and fixtures free of private infrastructure, credentials, account identifiers, and household-specific automation details.

## License

MIT. See [LICENSE](LICENSE).
