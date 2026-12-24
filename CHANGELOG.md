# Changelog

## 0.2.2

- Handle `ChildDeviceEntry` safely without triggering Home Assistant deprecation shims, inheriting `manufacturer` and `model` from the parent device.
- Offload Prometheus exposition serialization to the executor so scraping does not block the event loop, and guard missing request user context defensively.
- Prevent a merged SwitchBot BLE/Cloud device from self-matching and overwriting its own `name_by_user`.
- Update GitHub Actions workflows (`actions/checkout@v7`, `astral-sh/setup-uv@v7`, concurrency) and expand lint and test coverage.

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
