# Changelog

## 0.2.1

- Use a minimum Prometheus client version in the Home Assistant manifest so Home Assistant can manage its own compatible dependency version. No metric or API changes.

## 0.2.0

- Added `homeassistant_device_display_name_info` for readable devices.
- Resolve SwitchBot Bluetooth names from matching existing SwitchBot Cloud registry entries without extra API calls.
- Preserve the existing entity registry metric and Home Assistant's built-in measurements.
- Added public installation, security and development documentation.

## 0.1.0

- Initial authenticated registry metadata endpoint.
- Entity, integration, device, manufacturer, model, area and enabled-state labels.
