"""Resolve display names without exporting hardware identifiers or calling APIs."""

import re
from collections import defaultdict
from collections.abc import Iterator

from homeassistant.helpers import device_registry as dr

DISPLAY_NAME_METRIC = "homeassistant_device_display_name_info"
_BLE = "switchbot"
_CLOUD = "switchbot_cloud"


def _mac(value: str) -> str | None:
    """Normalize an exact 48-bit identifier, rejecting non-MAC cloud IDs."""
    if not re.fullmatch(
        r"(?:[0-9a-fA-F]{12}|(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}|"
        r"(?:[0-9a-fA-F]{2}-){5}[0-9a-fA-F]{2})",
        value,
    ):
        return None
    return value.replace(":", "").replace("-", "").lower()


def iter_device_display_names(
    registry: dr.DeviceRegistry, readable: dict[str, set[str]]
) -> Iterator[tuple[str, str, str]]:
    """Return one name per readable device; pair only unambiguous SwitchBot IDs."""
    cloud_by_mac: dict[str, set[str]] = defaultdict(set)
    for device_id, integrations in readable.items():
        if _CLOUD not in integrations:
            continue
        device = registry.async_get(device_id)
        if device is None:
            continue
        for domain, value in device.identifiers:
            if domain == _CLOUD and (mac := _mac(value)):
                cloud_by_mac[mac].add(device_id)

    for device_id, integrations in sorted(readable.items()):
        device = registry.async_get(device_id)
        if device is None:
            continue
        name = device.name_by_user or device.name or ""
        source = "homeassistant"
        if _BLE in integrations:
            matches: set[str] = set()
            for connection_type, value in device.connections:
                if connection_type in {"mac", "bluetooth"} and (mac := _mac(value)):
                    matches.update(cloud_by_mac.get(mac, ()))
            if len(matches) == 1:
                cloud_device = registry.async_get(next(iter(matches)))
                if cloud_device is not None and cloud_device.name:
                    name = cloud_device.name
                    source = _CLOUD
        yield device_id, name, source
