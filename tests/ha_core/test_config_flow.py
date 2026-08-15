"""Tests for the Hermes Agent config and options flows."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
import voluptuous as vol

from custom_components.hermes_agent.config_flow import HermesAgentOptionsFlow
from custom_components.hermes_agent.models import (
    ConversationCapability,
    HermesAgentRuntimeData,
    HermesCapabilities,
    STTCapability,
    TTSCapability,
    TTSProvider,
    TTSVoice,
)


@pytest.mark.asyncio
async def test_options_schema_uses_serializable_timeout_validators() -> None:
    """Options forms must not expose bare callables HA cannot serialize."""
    flow = HermesAgentOptionsFlow()
    capabilities = HermesCapabilities(
        api_version="1",
        companion_version="test",
        conversation=ConversationCapability(available=True),
        tts=TTSCapability(
            available=True,
            options=("provider", "voice", "speed", "instructions"),
            default_provider="openai",
            providers=(
                TTSProvider(
                    id="openai",
                    label="OpenAI",
                    voices=(TTSVoice(id="alloy", name="Alloy"),),
                ),
            ),
        ),
        stt=STTCapability(available=True),
    )
    flow.config_entry = SimpleNamespace(
        data={},
        options={},
        runtime_data=HermesAgentRuntimeData(
            client=SimpleNamespace(),  # type: ignore[arg-type]
            capabilities=capabilities,
            platforms=(),
        ),
    )

    result = await flow.async_step_init()

    validators: list[Any] = list(result["data_schema"].schema.values())
    assert sum(isinstance(value, vol.All) for value in validators) == 4
    assert not any(
        callable(value)
        and not isinstance(value, (type, vol.All))
        and not hasattr(value, "config")
        for value in validators
    )
    selectors = [value for value in validators if hasattr(value, "config")]
    assert len(selectors) == 2
    assert selectors[0].config.options[0] == {
        "value": "",
        "label": "Hermes default",
    }


@pytest.mark.asyncio
async def test_options_reject_voice_from_another_provider() -> None:
    flow = HermesAgentOptionsFlow()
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
    flow.config_entry = SimpleNamespace(
        data={},
        options={},
        runtime_data=HermesAgentRuntimeData(
            client=SimpleNamespace(),  # type: ignore[arg-type]
            capabilities=capabilities,
            platforms=(),
        ),
    )

    result = await flow.async_step_init(
        {"default_provider": "one", "default_voice": "second"}
    )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_tts_provider_voice"}