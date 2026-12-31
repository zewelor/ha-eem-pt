"""Expose the HA test helpers for both sides of the 2026.11 rename.

The only test-package imports are relative imports of these common helpers.
Keep Ruff's ban on importing tests elsewhere, especially in the integration.
"""

from importlib.util import find_spec

if find_spec("pytest_homeassistant") is None:
    from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
    from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse
    from pytest_homeassistant_custom_component.typing import ClientSessionGenerator
else:
    from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
    from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
    from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse
    from pytest_homeassistant.typing import ClientSessionGenerator

__all__ = [
    "AiohttpClientMockResponse",
    "AiohttpClientMocker",
    "ClientSessionGenerator",
    "MockConfigEntry",
    "async_fire_time_changed",
    "get_diagnostics_for_config_entry",
]
