"""Minimal Home Assistant 2026.8-compatible stubs for focused tests."""

from __future__ import annotations

import sys
from enum import StrEnum
from types import ModuleType
from typing import Any

import voluptuous as vol


def _module(name: str) -> ModuleType:
    module = ModuleType(name)
    sys.modules[name] = module
    return module


homeassistant = _module("homeassistant")
config_entries = _module("homeassistant.config_entries")
const = _module("homeassistant.const")
core = _module("homeassistant.core")
exceptions = _module("homeassistant.exceptions")
helpers = _module("homeassistant.helpers")
aiohttp_client = _module("homeassistant.helpers.aiohttp_client")
selector = _module("homeassistant.helpers.selector")
components = _module("homeassistant.components")
diagnostics = _module("homeassistant.components.diagnostics")

homeassistant.config_entries = config_entries
homeassistant.const = const
homeassistant.core = core
homeassistant.exceptions = exceptions
homeassistant.helpers = helpers
homeassistant.components = components
helpers.aiohttp_client = aiohttp_client
helpers.selector = selector
components.diagnostics = diagnostics


class Platform(StrEnum):
    CONVERSATION = "conversation"
    STT = "stt"
    TTS = "tts"


const.Platform = Platform
const.CONF_NAME = "name"


class ConfigEntry:
    """Runtime-generic config entry stub."""

    def __class_getitem__(cls, item: Any) -> type[ConfigEntry]:
        return cls


class ConfigFlow:
    """Small flow result façade."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        kwargs.pop("domain", None)
        super().__init_subclass__(**kwargs)

    async def async_set_unique_id(self, unique_id: str) -> None:
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self) -> None:
        return None

    def async_create_entry(self, *, title: str, data: dict[str, Any]) -> dict[str, Any]:
        return {"type": "create_entry", "title": title, "data": data}

    def async_show_form(self, **kwargs: Any) -> dict[str, Any]:
        return {"type": "form", **kwargs}

    def _get_reauth_entry(self) -> Any:
        return self.reauth_entry

    def async_update_reload_and_abort(
        self, entry: Any, *, data_updates: dict[str, Any]
    ) -> dict[str, Any]:
        return {"type": "abort", "reason": "reauth_successful", "data": data_updates}


class OptionsFlow(ConfigFlow):
    pass


class ConfigEntryAuthFailed(Exception):
    pass


class ConfigEntryNotReady(Exception):
    pass


config_entries.ConfigEntry = ConfigEntry
config_entries.ConfigFlow = ConfigFlow
config_entries.ConfigFlowResult = dict[str, Any]
config_entries.OptionsFlow = OptionsFlow
exceptions.ConfigEntryAuthFailed = ConfigEntryAuthFailed
exceptions.ConfigEntryNotReady = ConfigEntryNotReady
core.HomeAssistant = object

aiohttp_client.async_get_clientsession = lambda hass, verify_ssl=True: hass.session


class TextSelectorType(StrEnum):
    PASSWORD = "password"


class TextSelectorConfig:
    def __init__(self, *, type: TextSelectorType) -> None:  # noqa: A002
        self.type = type


class TextSelector:
    def __init__(self, config: TextSelectorConfig) -> None:
        self.config = config


class SelectSelectorConfig:
    def __init__(self, *, options: list[dict[str, str]]) -> None:
        self.options = options


class SelectSelector:
    def __init__(self, config: SelectSelectorConfig) -> None:
        self.config = config

    def __call__(self, value: str) -> str:
        valid = {item["value"] for item in self.config.options}
        if value not in valid:
            raise vol.Invalid("invalid selection")
        return value


selector.TextSelectorType = TextSelectorType
selector.TextSelectorConfig = TextSelectorConfig
selector.TextSelector = TextSelector
selector.SelectSelectorConfig = SelectSelectorConfig
selector.SelectSelector = SelectSelector


def async_redact_data(value: Any, keys: set[str]) -> Any:
    if isinstance(value, dict):
        return {
            key: "**REDACTED**" if key in keys else async_redact_data(item, keys)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [async_redact_data(item, keys) for item in value]
    return value


diagnostics.async_redact_data = async_redact_data
