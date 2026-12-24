"""Test the registered endpoint through Home Assistant's HTTP stack."""

from http import HTTPStatus
from unittest.mock import patch

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from prometheus_client.parser import text_string_to_metric_families
from pytest_homeassistant.common import MockConfigEntry

from custom_components.prometheus_metadata import API_PATH, DOMAIN, METRIC_NAME
from custom_components.prometheus_metadata.device_names import DISPLAY_NAME_METRIC


def parsed_samples(body: str, metric: str = METRIC_NAME):
    """Parse actual Prometheus wire format instead of matching text strings."""
    return [
        sample
        for family in text_string_to_metric_families(body)
        for sample in family.samples
        if sample.name == metric
    ]


async def setup_metadata(hass: HomeAssistant):
    assert await async_setup_component(hass, DOMAIN, {DOMAIN: {}})
    await hass.async_block_till_done()


async def scrape(client):
    response = await client.get(API_PATH)
    assert response.status == HTTPStatus.OK
    assert response.headers["Content-Type"].startswith("text/plain")
    assert response.headers["Cache-Control"] == "no-store"
    return await response.text()


async def test_metadata(
    hass, hass_client, entity_registry, device_registry, area_registry
):
    """Join metadata, preserve label escaping, and keep missing fields empty."""
    config = MockConfigEntry(domain="switchbot")
    config.add_to_hass(hass)
    kitchen = area_registry.async_create("Kitchen")
    office = area_registry.async_create("Office")
    model = 'Meter "Plus" \\ prototype\n温度'
    device = device_registry.async_get_or_create(
        config_entry_id=config.entry_id,
        identifiers={("switchbot", "synthetic-identifier-not-exported")},
        connections={("mac", "02:00:00:00:AA:12")},
        serial_number="synthetic-serial-not-exported",
        manufacturer="SwitchBot",
        model=model,
        name="Original Name",
    )
    device_registry.async_update_device(
        device.id, area_id=kitchen.id, name_by_user="Kitchen Meter"
    )
    temperature = entity_registry.async_get_or_create(
        "sensor",
        "switchbot",
        "private-temperature-id",
        config_entry=config,
        device_id=device.id,
        original_device_class="temperature",
        suggested_object_id="custom_named_temperature",
    )
    humidity = entity_registry.async_get_or_create(
        "sensor",
        "switchbot",
        "private-humidity-id",
        config_entry=config,
        device_id=device.id,
        original_device_class="humidity",
        suggested_object_id="custom_named_humidity",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    entity_registry.async_update_entity(
        humidity.entity_id, name="Office Humidity", area_id=office.id
    )
    no_area = entity_registry.async_get_or_create(
        "sensor", "test", "orphan", suggested_object_id="no_area"
    )
    hass.states.async_set(temperature.entity_id, "unavailable")

    await setup_metadata(hass)
    client = await hass_client()
    body = await scrape(client)
    samples = parsed_samples(body)
    by_entity = {sample.labels["entity"]: sample for sample in samples}

    assert len(samples) == len(by_entity)
    assert all(sample.value == 1 for sample in samples)
    assert by_entity[temperature.entity_id].labels == {
        "entity": temperature.entity_id,
        "domain": "sensor",
        "integration": "switchbot",
        "device_id": device.id,
        "device_name": "Kitchen Meter",
        "manufacturer": "SwitchBot",
        "model": model,
        "area": kitchen.id,
        "area_name": "Kitchen",
        "device_class": "temperature",
        "enabled": "true",
    }
    assert by_entity[humidity.entity_id].labels["enabled"] == "false"
    assert by_entity[humidity.entity_id].labels["area"] == office.id
    assert by_entity[no_area.entity_id].labels["area"] == ""
    assert by_entity[no_area.entity_id].labels["device_id"] == ""
    assert by_entity[no_area.entity_id].labels["manufacturer"] == ""
    for private_data in (
        "02:00:00:00:aa:12",
        "synthetic-identifier-not-exported",
        "synthetic-serial-not-exported",
        "private-temperature-id",
    ):
        assert private_data.lower() not in body.lower()


async def test_fresh_registry(hass, hass_client, entity_registry):
    """Renames and removals appear immediately; discarded labels never linger."""
    entry = entity_registry.async_get_or_create(
        "sensor", "test", "fresh", suggested_object_id="before"
    )
    await setup_metadata(hass)
    client = await hass_client()
    assert entry.entity_id in {
        s.labels["entity"] for s in parsed_samples(await scrape(client))
    }

    entity_registry.async_update_entity(entry.entity_id, new_entity_id="sensor.after")
    labels = {s.labels["entity"] for s in parsed_samples(await scrape(client))}
    assert "sensor.before" not in labels
    assert "sensor.after" in labels

    entity_registry.async_remove("sensor.after")
    labels = {s.labels["entity"] for s in parsed_samples(await scrape(client))}
    assert "sensor.after" not in labels


async def test_authentication(hass, hass_client_no_auth):
    """An unauthenticated scrape must not reveal any registry data."""
    await setup_metadata(hass)
    client = await hass_client_no_auth()
    response = await client.get(API_PATH)
    assert response.status == HTTPStatus.UNAUTHORIZED
    assert METRIC_NAME not in await response.text()


async def test_read_only_account(
    hass, hass_client, hass_read_only_access_token, entity_registry
):
    """A valid read-only HA user can scrape permitted metadata."""
    entry = entity_registry.async_get_or_create("sensor", "test", "safe")
    await setup_metadata(hass)
    client = await hass_client(hass_read_only_access_token)
    assert entry.entity_id in {
        s.labels["entity"] for s in parsed_samples(await scrape(client))
    }
    response = await client.post(API_PATH, json={"entity": entry.entity_id})
    assert response.status == HTTPStatus.METHOD_NOT_ALLOWED


async def test_entity_permissions(hass, hass_client, hass_admin_user, entity_registry):
    """Do not expose metadata for an entity the requester cannot read."""
    allowed = entity_registry.async_get_or_create("sensor", "test", "allowed")
    denied = entity_registry.async_get_or_create("sensor", "test", "denied")
    await setup_metadata(hass)
    client = await hass_client()
    with patch.object(
        type(hass_admin_user.permissions),
        "check_entity",
        autospec=True,
        side_effect=lambda _, entity_id, policy: (
            policy == POLICY_READ and entity_id != denied.entity_id
        ),
    ):
        labels = {s.labels["entity"] for s in parsed_samples(await scrape(client))}
    assert allowed.entity_id in labels
    assert denied.entity_id not in labels


async def test_standard_prometheus_unmodified(hass, hass_client, entity_registry):
    """Both independent scrape endpoints work simultaneously."""
    entry = entity_registry.async_get_or_create(
        "sensor",
        "test",
        "temperature",
        suggested_object_id="demo_temperature",
        original_device_class="temperature",
    )
    hass.states.async_set(
        entry.entity_id,
        "23.5",
        {
            "device_class": "temperature",
            "unit_of_measurement": "°C",
            "friendly_name": "Demo Temperature",
        },
    )
    assert await async_setup_component(hass, "prometheus", {"prometheus": {}})
    await setup_metadata(hass)
    client = await hass_client()
    response = await client.get("/api/prometheus")
    assert response.status == HTTPStatus.OK
    body = await response.text()
    standard_samples = parsed_samples(body, "homeassistant_sensor_temperature_celsius")
    assert any(
        sample.labels["entity"] == entry.entity_id and sample.value == 23.5
        for sample in standard_samples
    )
    assert not parsed_samples(body)
    metadata = await scrape(client)
    assert any(
        sample.labels["entity"] == entry.entity_id
        for sample in parsed_samples(metadata)
    )
    assert not parsed_samples(metadata, "homeassistant_sensor_temperature_celsius")


async def test_switchbot_display_names(
    hass, hass_client, hass_admin_user, entity_registry, device_registry
):
    """Pair exact BLE/cloud identities, preserve original data and permissions."""
    ble = MockConfigEntry(domain="switchbot")
    cloud = MockConfigEntry(domain="switchbot_cloud")
    ble.add_to_hass(hass)
    cloud.add_to_hass(hass)
    local = device_registry.async_get_or_create(
        config_entry_id=ble.entry_id,
        connections={("bluetooth", "02:00:00:00:AA:12"), ("mac", "02:00:00:00:AA:12")},
        name="Meter AA12",
    )
    remote = device_registry.async_get_or_create(
        config_entry_id=cloud.entry_id,
        identifiers={("switchbot_cloud", "02000000aa12")},
        name="Bedroom",
    )
    extra = device_registry.async_get_or_create(
        config_entry_id=ble.entry_id,
        connections={("bluetooth", "02:00:00:00:BB:12")},
        name="Other Meter",
    )
    local_entry = entity_registry.async_get_or_create(
        "sensor", "switchbot", "local", config_entry=ble, device_id=local.id
    )
    remote_entry = entity_registry.async_get_or_create(
        "sensor",
        "switchbot_cloud",
        "remote",
        config_entry=cloud,
        device_id=remote.id,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    entity_registry.async_get_or_create(
        "sensor", "switchbot", "extra", config_entry=ble, device_id=extra.id
    )
    await setup_metadata(hass)
    client = await hass_client()

    def names(body):
        samples = parsed_samples(body, DISPLAY_NAME_METRIC)
        assert len({s.labels["device_id"] for s in samples}) == len(samples)
        return {s.labels["device_id"]: s.labels for s in samples}

    body = await scrape(client)
    assert names(body)[local.id] == {
        "device_id": local.id,
        "display_name": "Bedroom",
        "name_source": "switchbot_cloud",
    }
    assert names(body)[extra.id]["display_name"] == "Other Meter"
    assert names(body)[extra.id]["name_source"] == "homeassistant"
    assert (
        next(
            s
            for s in parsed_samples(body)
            if s.labels["entity"] == local_entry.entity_id
        ).labels["device_name"]
        == "Meter AA12"
    )
    assert "02:00:00:00:aa:12" not in body.lower()
    assert "02000000aa12" not in body.lower()

    device_registry.async_update_device(remote.id, name="Renamed Bedroom")
    assert names(await scrape(client))[local.id]["display_name"] == "Renamed Bedroom"
    with patch.object(
        type(hass_admin_user.permissions),
        "check_entity",
        autospec=True,
        side_effect=lambda _, entity_id, policy: (
            policy == POLICY_READ and entity_id != remote_entry.entity_id
        ),
    ):
        result = names(await scrape(client))
        assert remote.id not in result
        assert result[local.id]["display_name"] == "Meter AA12"

    entity_registry.async_remove(remote_entry.entity_id)
    assert names(await scrape(client))[local.id]["display_name"] == "Meter AA12"


async def test_switchbot_ambiguous_names(
    hass, hass_client, device_registry, entity_registry
):
    """Multiple different cloud matches must not select an arbitrary name."""
    ble = MockConfigEntry(domain="switchbot")
    cloud = MockConfigEntry(domain="switchbot_cloud")
    ble.add_to_hass(hass)
    cloud.add_to_hass(hass)
    local = device_registry.async_get_or_create(
        config_entry_id=ble.entry_id,
        connections={
            ("bluetooth", "02:00:00:00:11:11"),
            ("mac", "02:00:00:00:22:22"),
        },
        name="Ambiguous Meter",
    )
    entity_registry.async_get_or_create(
        "sensor", "switchbot", "ambiguous", config_entry=ble, device_id=local.id
    )
    for address in ("020000001111", "020000002222"):
        device = device_registry.async_get_or_create(
            config_entry_id=cloud.entry_id,
            identifiers={("switchbot_cloud", address)},
            name="Cloud " + address[-4:],
        )
        entity_registry.async_get_or_create(
            "sensor",
            "switchbot_cloud",
            address,
            config_entry=cloud,
            device_id=device.id,
        )
    await setup_metadata(hass)
    body = await scrape(await hass_client())
    samples = parsed_samples(body, DISPLAY_NAME_METRIC)
    assert [s.labels for s in samples if s.labels["device_id"] == local.id] == [
        {
            "device_id": local.id,
            "display_name": "Ambiguous Meter",
            "name_source": "homeassistant",
        }
    ]


async def test_child_device_metadata(
    hass, hass_client, entity_registry, device_registry, area_registry
):
    """Handle ChildDeviceEntry without accessing DeviceEntry-only attributes."""
    config = MockConfigEntry(domain="switchbot")
    config.add_to_hass(hass)
    living_room = area_registry.async_create("Living Room")
    parent = device_registry.async_get_or_create(
        config_entry_id=config.entry_id,
        identifiers={("switchbot", "synthetic-parent")},
        manufacturer="ExampleCorp",
        model="Smart Strip",
        name="Power Strip",
    )
    device_registry.async_update_device(parent.id, area_id=living_room.id)
    child = device_registry.async_get_or_create_child(
        config_entry_id=config.entry_id,
        identifiers={("switchbot", "synthetic-child-1")},
        parent_device_id=parent.id,
        name="Outlet 1",
    )
    entry = entity_registry.async_get_or_create(
        "sensor",
        "switchbot",
        "child-power",
        config_entry=config,
        device_id=child.id,
        original_device_class="power",
        suggested_object_id="outlet_1_power",
    )

    await setup_metadata(hass)
    with patch("homeassistant.helpers.device_registry.report_usage") as mock_report:
        body = await scrape(await hass_client())
    mock_report.assert_not_called()

    by_entity = {
        sample.labels["entity"]: sample.labels for sample in parsed_samples(body)
    }
    assert by_entity[entry.entity_id] == {
        "entity": entry.entity_id,
        "domain": "sensor",
        "integration": "switchbot",
        "device_id": child.id,
        "device_name": "Outlet 1",
        "manufacturer": "ExampleCorp",
        "model": "Smart Strip",
        "area": living_room.id,
        "area_name": "Living Room",
        "device_class": "power",
        "enabled": "true",
    }
    display_samples = {
        s.labels["device_id"]: s.labels
        for s in parsed_samples(body, DISPLAY_NAME_METRIC)
    }
    assert display_samples[child.id] == {
        "device_id": child.id,
        "display_name": "Outlet 1",
        "name_source": "homeassistant",
    }


async def test_switchbot_same_device_does_not_self_match(
    hass, hass_client, device_registry, entity_registry
):
    """A merged BLE/cloud device must not overwrite its own user-defined name."""
    ble = MockConfigEntry(domain="switchbot")
    cloud = MockConfigEntry(domain="switchbot_cloud")
    ble.add_to_hass(hass)
    cloud.add_to_hass(hass)
    merged = device_registry.async_get_or_create(
        config_entry_id=ble.entry_id,
        identifiers={("switchbot_cloud", "02000000cc34")},
        connections={("bluetooth", "02:00:00:00:CC:34")},
        name="Original Meter",
    )
    device_registry.async_update_device(merged.id, name_by_user="Custom Meter")
    entity_registry.async_get_or_create(
        "sensor", "switchbot", "merged-ble", config_entry=ble, device_id=merged.id
    )
    entity_registry.async_get_or_create(
        "sensor",
        "switchbot_cloud",
        "merged-cloud",
        config_entry=cloud,
        device_id=merged.id,
    )

    await setup_metadata(hass)
    body = await scrape(await hass_client())
    samples = {
        s.labels["device_id"]: s.labels
        for s in parsed_samples(body, DISPLAY_NAME_METRIC)
    }
    assert samples[merged.id] == {
        "device_id": merged.id,
        "display_name": "Custom Meter",
        "name_source": "homeassistant",
    }
