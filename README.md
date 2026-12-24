# Prometheus Metadata for Home Assistant

Expose Home Assistant entity and device registry metadata as Prometheus metrics. Join your existing sensor measurements with integration, manufacturer, model, area, and device names without changing Home Assistant's built-in Prometheus integration.

- Separate, authenticated endpoint: `GET /api/prometheus_metadata`
- Fresh registry metadata on each scrape, including disabled registered entities
- Device display names, including matching SwitchBot Bluetooth devices to names already present in the SwitchBot Cloud registry
- No additional device polls, external API calls, databases, or background services
- Existing `/api/prometheus` metrics remain unchanged

**Compatibility:** Home Assistant Core 2026.12.3 is the tested minimum. Prometheus and VictoriaMetrics can scrape the endpoint. This is an independent custom integration, not an official Home Assistant or Prometheus product.

## Installation

### Home Assistant Marketplace / HACS

Add this repository as a custom repository with type **Integration**, then install **Prometheus Metadata**. Use the built-in Marketplace on supported Home Assistant versions. The package also follows the HACS custom integration layout.

Repository URL: `https://github.com/syuchan1005/ha-prometheus-metadata`

Install from a tagged release; a default Marketplace/HACS catalog listing is not required for custom-repository installation.

### Manual installation

Copy `custom_components/prometheus_metadata/` into the `custom_components/` directory alongside your Home Assistant `configuration.yaml`.

### Configuration

Add the following to `configuration.yaml`:

~~~yaml
prometheus_metadata:
~~~

If you also want measurement metrics, enable the [built-in Prometheus integration](https://www.home-assistant.io/integrations/prometheus/) independently:

~~~yaml
prometheus:
prometheus_metadata:
~~~

Check the configuration and restart Home Assistant. This integration is intentionally YAML-only: no credentials or options are needed in its own configuration.

## Scraping

Create a Home Assistant long-lived access token for an appropriately restricted user. Prefer a dedicated read-only user. Store the token outside your repository and use HTTPS on any untrusted network.

Example Prometheus/VictoriaMetrics scrape configuration:

~~~yaml
scrape_configs:
  - job_name: hass
    scrape_interval: 60s
    metrics_path: /api/prometheus
    scheme: https
    authorization:
      credentials_file: /etc/prometheus/secrets/ha.token
    static_configs:
      - targets: ["homeassistant.example:443"]

  - job_name: hass_metadata
    scrape_interval: 60s
    metrics_path: /api/prometheus_metadata
    scheme: https
    authorization:
      credentials_file: /etc/prometheus/secrets/ha.token
    static_configs:
      - targets: ["homeassistant.example:443"]
~~~

Adapt the host, port, token path and TLS to your environment. Both jobs must have the same `instance` label to join their metrics correctly. If adding metadata to existing monitoring, leave the existing measurement job in place.

Verify the HTTP endpoint from a trusted machine:

~~~sh
curl --fail --silent --show-error \
  -H "Authorization: Bearer ${HA_TOKEN}" \
  https://homeassistant.example/api/prometheus_metadata
~~~

A successful authenticated request returns HTTP 200 and Prometheus exposition text. An unauthenticated request returns 401. See [Security](SECURITY.md) for information about the exported data.

## Metrics

All examples below are fictional.

### `homeassistant_entity_registry_info`

One gauge with value 1 per entity registry entry that the authenticated user can read.

~~~text
homeassistant_entity_registry_info{entity="sensor.example_temperature",domain="sensor",integration="switchbot",device_id="example-device-id",device_name="Meter Example",manufacturer="SwitchBot",model="Meter",area="living_room",area_name="Living Room",device_class="temperature",enabled="true"} 1
~~~

| Label | Description |
| --- | --- |
| `entity` | Entity ID; join key for the built-in Prometheus integration |
| `domain` | Entity domain, such as `sensor` |
| `integration` | Entity registry platform, such as `switchbot`, `matter`, or `template` |
| `device_id` | Opaque Home Assistant device registry ID |
| `device_name` | User-provided device name or original registry name |
| `manufacturer`, `model` | Device registry manufacturer and model (inherited from the parent device for child devices) |
| `area`, `area_name` | Entity's effective area ID and display name; entity assignment takes precedence |
| `device_class` | Configured or original device class |
| `enabled` | `false` for disabled registry entries; `true` otherwise |

Empty values are represented by empty strings. A registered disabled or unavailable entity can have metadata without a corresponding measurement. Helpers or entities without an entity registry entry are not included.

### `homeassistant_device_display_name_info`

One gauge with value 1 per device with at least one readable registered entity.

~~~text
homeassistant_device_display_name_info{device_id="example-device-id",display_name="Living Room Meter",name_source="switchbot_cloud"} 1
~~~

| Label | Description |
| --- | --- |
| `device_id` | Opaque Home Assistant device registry ID |
| `display_name` | Resolved device display name |
| `name_source` | `homeassistant` or `switchbot_cloud` |

For most devices, the integration uses the Home Assistant device name. For a SwitchBot Bluetooth device, it can use the original name from a matching SwitchBot Cloud registry entry. The match uses an exact normalized hardware identifier internally, only when the matching device has a readable entity. Ambiguous or missing matches fall back to the Home Assistant name. Raw hardware identifiers are never exported. Names reflect Home Assistant's existing registry; they are not retrieved directly from SwitchBot.

The Bluetooth and Cloud integrations can coexist. Use Bluetooth for measurement, and disable redundant Cloud sensor entities if appropriate for your setup. Disabled but readable Cloud registry entries can still supply names. This integration does not switch to Cloud measurements when Bluetooth becomes unavailable.

## PromQL / MetricsQL examples

### Filter measurements by integration

~~~promql
homeassistant_sensor_temperature_celsius{job="hass"}
and on(instance, entity)
homeassistant_entity_registry_info{job="hass_metadata", integration="switchbot", enabled="true"}
~~~

### Attach device and area metadata

~~~promql
homeassistant_sensor_temperature_celsius{job="hass"}
* on(instance, entity) group_left(device_id, device_name, manufacturer, model, area_name)
homeassistant_entity_registry_info{job="hass_metadata", enabled="true"}
~~~

### Use the resolved display name

~~~promql
(
  homeassistant_sensor_temperature_celsius{job="hass"}
  * on(instance, entity) group_left(device_id)
  homeassistant_entity_registry_info{job="hass_metadata", integration="switchbot", enabled="true"}
)
* on(instance, device_id) group_left(display_name, name_source)
homeassistant_device_display_name_info{job="hass_metadata"}
~~~

In Grafana, use `{{display_name}}` as the legend. For a dynamic selector, use the stable `device_id` as its value and the resolved display name as its label. See [Grafana examples](docs/GRAFANA.md).

## Limitations

- This endpoint describes registry metadata, not device connectivity or historical state.
- Renames and other label changes create new metadata time series; existing measurement series are not rewritten.
- There is no historical metadata backfill. Queries using the metadata join only have results for times when both jobs have data.
- Home Assistant registry APIs can change between releases. The supported minimum is deliberately conservative until more versions are tested.

## Development

See [Development](docs/DEVELOPMENT.md) for architecture, local tests and release checks. See [Contributing](CONTRIBUTING.md) for reporting issues and changes.

## License

[MIT](LICENSE).
