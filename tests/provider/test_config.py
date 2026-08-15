from __future__ import annotations

import pytest
from hermes_ha_provider.config import ConfigurationError, Settings

TOKEN = "correct-horse-battery-staple-token-123456"


def test_token_is_required_even_on_loopback() -> None:
    with pytest.raises(ConfigurationError, match="required"):
        Settings(token="")


def test_non_loopback_bind_requires_strong_non_placeholder_token() -> None:
    with pytest.raises(ConfigurationError, match="strong token"):
        Settings(token="change-me", host="0.0.0.0")
    with pytest.raises(ConfigurationError, match="strong token"):
        Settings(token="a" * 40, host="192.168.1.20")

    settings = Settings(token=TOKEN, host="::")
    assert settings.host == "::"


def test_loopback_addresses_are_accepted_with_a_token() -> None:
    assert Settings(token="local-only", host="localhost").host == "localhost"
    assert Settings(token="local-only", host="::1").host == "::1"


def test_hard_ceilings_cannot_be_relaxed() -> None:
    with pytest.raises(ConfigurationError, match="JSON limit"):
        Settings(token=TOKEN, json_limit=256 * 1024 + 1)
    with pytest.raises(ConfigurationError, match="text limits"):
        Settings(token=TOKEN, tts_text_limit=32 * 1024 + 1)


def test_optional_agent_api_configuration_fails_closed() -> None:
    with pytest.raises(ConfigurationError, match="configured together"):
        Settings(token=TOKEN, hermes_api_url="http://127.0.0.1:8643")
    with pytest.raises(ConfigurationError, match="without credentials"):
        Settings(
            token=TOKEN,
            hermes_api_url="http://user:secret@127.0.0.1:8643",
            hermes_api_token="internal-api-token",
        )
    settings = Settings(
        token=TOKEN,
        hermes_api_url="http://127.0.0.1:8643/",
        hermes_api_token="internal-api-token",
    )
    assert settings.hermes_api_url == "http://127.0.0.1:8643"


def test_environment_parsing_is_explicit_and_validated() -> None:
    settings = Settings.from_env(
        {
            "HERMES_HA_TOKEN": TOKEN,
            "HERMES_HA_PORT": "9000",
            "HERMES_HA_CONCURRENCY": "2",
            "HERMES_HA_REQUEST_TIMEOUT": "4.5",
        }
    )
    assert settings.port == 9000
    assert settings.concurrency == 2
    assert settings.request_timeout == 4.5

    with pytest.raises(ConfigurationError, match="integer"):
        Settings.from_env({"HERMES_HA_TOKEN": TOKEN, "HERMES_HA_PORT": "bad"})
