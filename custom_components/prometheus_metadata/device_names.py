"""Resolve display names without exporting hardware identifiers or calling APIs."""

import re
from collections import defaultdict
from collections.abc import Iterator

from homeassistant.helpers import device_registry as dr

DISPLAY_NAME_METRIC = "homeassistant_device_display_name_info"
_BLE = "switchbot"
_CLOUD = "switchbot_cloud"
_CONNECTION_TYPES = frozenset({dr.CONNECTION_NETWORK_MAC, dr.CONNECTION_BLUETOOTH})
_MAC_RE = re.compile(
    r"(?:[0-9a-fA-F]{12}|(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}|"
    r"(?:[0-9a-fA-F]{2}-){5}[0-9a-fA-F]{2})"
)


def _mac(value: str) -> str | None:
    """Normalize an exact 48-bit identifier, rejecting non-MAC cloud IDs."""
    if not _MAC_RE.fullmatch(value):
        return None
    return value.replace(":", "").replace("-", "").lower()


def _build_cloud_mac_index(
    registry: dr.DeviceRegistry, readable: dict[str, set[str]]
) -> dict[str, set[str]]:
    """Index readable SwitchBot Cloud devices by normalized 48-bit identifier."""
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
    return cloud_by_mac


def _resolve_switchbot_cloud_name(
    registry: dr.DeviceRegistry,
    device: dr.DeviceEntry,
    cloud_by_mac: dict[str, set[str]],
) -> str | None:
    """Return an unambiguous matching SwitchBot Cloud device name, if any."""
    matches: set[str] = set()
    for connection_type, value in device.connections:
        if connection_type in _CONNECTION_TYPES and (mac := _mac(value)):
            matches.update(cloud_by_mac.get(mac, ()))
    matches.discard(device.id)
    if len(matches) != 1:
        return None
    cloud_device = registry.async_get(next(iter(matches)))
    if cloud_device is not None and cloud_device.name:
        return cloud_device.name
    return None


def iter_device_display_names(
    registry: dr.DeviceRegistry, readable: dict[str, set[str]]
) -> Iterator[tuple[str, str, str]]:
    """Return one name per readable device; pair only unambiguous SwitchBot IDs."""
    cloud_by_mac = _build_cloud_mac_index(registry, readable)
    for device_id, integrations in sorted(readable.items()):
        device = registry.async_get(device_id)
        if device is None:
            continue
        name = device.name_by_user or device.name or ""
        source = "homeassistant"
        if (
            _BLE in integrations
            and isinstance(device, dr.DeviceEntry)
            and (
                cloud_name := _resolve_switchbot_cloud_name(
                    registry, device, cloud_by_mac
                )
            )
        ):
            name = cloud_name
            source = _CLOUD
        yield device_id, name, source
