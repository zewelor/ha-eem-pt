"""Diagnostics for EEM Online."""

from typing import TYPE_CHECKING, Any

from homeassistant.helpers.redact import async_redact_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import EemOnlineConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: EemOnlineConfigEntry,
) -> dict[str, Any]:
    """Report data freshness and availability without disclosing household readings."""
    result: dict[str, Any] = {
        "entry": {
            "version": entry.version,
            "state": str(entry.state),
            "data": async_redact_data(entry.data, set(entry.data)),
        },
        "coordinator": None,
    }
    if not hasattr(entry, "runtime_data"):
        return result

    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    result["coordinator"] = async_redact_data(
        {
            "last_update_success": coordinator.last_update_success,
            "update_interval": str(coordinator.update_interval),
            "latest_day": str(data.latest_day) if data and data.latest_day else None,
            "latest_consumption": data.latest_consumption if data else None,
            "latest_meter_day": str(data.latest_meter_day) if data and data.latest_meter_day else None,
            "latest_meter_reading": data.latest_meter_reading if data else None,
            "summary_available": data.summary_available if data else None,
            "meter_readings_available": data.meter_readings_available if data else None,
        },
        {"latest_consumption", "latest_meter_reading"},
    )
    return result
