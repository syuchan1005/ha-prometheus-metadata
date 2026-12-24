"""Expose Home Assistant registry metadata without changing state metrics."""

from http import HTTPStatus

from aiohttp import web
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components.http import KEY_HASS, KEY_HASS_USER, HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Gauge,
    generate_latest,
)

from .device_names import DISPLAY_NAME_METRIC, iter_device_display_names

DOMAIN = "prometheus_metadata"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
API_PATH = "/api/prometheus_metadata"
METRIC_NAME = "homeassistant_entity_registry_info"
METRIC_LABELS = (
    "entity",
    "domain",
    "integration",
    "device_id",
    "device_name",
    "manufacturer",
    "model",
    "area",
    "area_name",
    "device_class",
    "enabled",
)


def _device_hardware_info(
    device_registry: dr.DeviceRegistry, device: dr.AnyDeviceEntry | None
) -> tuple[str, str]:
    """Return manufacturer and model without triggering ChildDeviceEntry shims."""
    if isinstance(device, dr.ChildDeviceEntry):
        device = device_registry.async_get(
            device.parent_device_id, include_child_devices=False
        )
    if isinstance(device, dr.DeviceEntry):
        return device.manufacturer or "", device.model or ""
    return "", ""


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the read-only, authenticated endpoint."""
    hass.http.register_view(MetadataView())
    return True


class MetadataView(HomeAssistantView):
    """Render a fresh registry snapshot on demand."""

    url = API_PATH
    name = "api:prometheus_metadata"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        """Return only metadata about entities readable by this user."""
        hass = request.app[KEY_HASS]
        user = request.get(KEY_HASS_USER)
        if user is None:
            return web.Response(status=HTTPStatus.UNAUTHORIZED)

        entity_registry = er.async_get(hass)
        device_registry = dr.async_get(hass)
        area_registry = ar.async_get(hass)

        # Build a new registry for every scrape. Renames, removals, device
        # changes and area changes need no separate event processing.
        registry = CollectorRegistry()
        info = Gauge(
            METRIC_NAME,
            "Home Assistant entity registry metadata",
            METRIC_LABELS,
            registry=registry,
        )
        readable_device_integrations: dict[str, set[str]] = {}
        for entry in sorted(
            entity_registry.entities.values(), key=lambda item: item.entity_id
        ):
            if not user.permissions.check_entity(entry.entity_id, POLICY_READ):
                continue

            device = (
                device_registry.async_get(entry.device_id) if entry.device_id else None
            )
            if device is not None:
                readable_device_integrations.setdefault(device.id, set()).add(
                    entry.platform
                )
            manufacturer, model = _device_hardware_info(device_registry, device)
            area_id = entry.area_id
            if area_id is None and device is not None:
                area_id = dr.async_get_effective_area_id(hass, device)
            area = area_registry.async_get_area(area_id) if area_id else None

            # Deliberately omit unique IDs, connections (MACs), serials,
            # config entry contents, credentials and current state attributes.
            info.labels(
                entity=entry.entity_id,
                domain=entry.domain,
                integration=entry.platform,
                device_id=entry.device_id or "",
                device_name=(device.name_by_user or device.name or "")
                if device
                else "",
                manufacturer=manufacturer,
                model=model,
                area=area_id or "",
                area_name=area.name if area else "",
                device_class=entry.device_class or entry.original_device_class or "",
                enabled="false" if entry.disabled_by is not None else "true",
            ).set(1)

        display_names = Gauge(
            DISPLAY_NAME_METRIC,
            "Home Assistant device display name with registry-based aliases",
            ("device_id", "display_name", "name_source"),
            registry=registry,
        )
        for device_id, display_name, source in iter_device_display_names(
            device_registry, readable_device_integrations
        ):
            display_names.labels(device_id, display_name, source).set(1)

        body = await hass.async_add_executor_job(generate_latest, registry)
        return web.Response(
            body=body,
            headers={
                "Content-Type": CONTENT_TYPE_LATEST,
                "Cache-Control": "no-store",
            },
        )
