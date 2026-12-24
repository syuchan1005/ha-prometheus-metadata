# Grafana examples

Use a Prometheus-compatible data source (including VictoriaMetrics). The examples assume matching `instance` labels across the state and metadata scrape jobs.

## Temperature dashboard

Use a time series panel with this expression:

~~~promql
(
  homeassistant_sensor_temperature_celsius{job="hass"}
  * on(instance, entity) group_left(device_id)
  homeassistant_entity_registry_info{job="hass_metadata", enabled="true"}
)
* on(instance, device_id) group_left(display_name)
homeassistant_device_display_name_info{job="hass_metadata"}
~~~

Set the legend to `{{display_name}}`, and the unit to degrees Celsius. If more than one entity on a device exposes temperature, use `{{display_name}} / {{entity}}` to distinguish them.

## Device selection variable

Create a query variable called `device`, select **Query result** (or the classic `query_result(...)` wrapper), and use:

~~~promql
max by (device_id, display_name) (
  (
    homeassistant_sensor_temperature_celsius{job="hass"}
    * on(instance, entity) group_left(device_id)
    homeassistant_entity_registry_info{job="hass_metadata", enabled="true"}
  )
  * on(instance, device_id) group_left(display_name)
  homeassistant_device_display_name_info{job="hass_metadata"}
)
~~~

Use this regex to extract a stable ID and human-readable label:

~~~text
/.*device_id="(?<value>[^"]+)".*display_name="(?<text>[^"]+)".*/
~~~

If your data source orders labels differently, reverse the two captures in the expression. This example is for a single Home Assistant instance; for multiple instances, add a separate instance selector and filter both scrape jobs.

Filter the metadata side of the temperature expression with `device_id=~"${device:regex}"`. This supports single, multi-value and All selections.

## Troubleshooting

- Check both scrape jobs with `up{job=~"hass|hass_metadata"}`.
- Check that measurement and metadata series have identical `instance` and `entity` labels.
- A registered device may show no measurement when it is offline or its entity is disabled.
- Do not fill unavailable measurements with zero; zero is a valid measured value.
- Use area IDs rather than display names for stable room selection.
