# Development

## Architecture

This repository contains a single custom integration, loaded inside Home Assistant Core rather than in a separate container or add-on.

~~~text
Home Assistant Core
  built-in prometheus  -> /api/prometheus           (measurements)
  prometheus_metadata  -> /api/prometheus_metadata  (registry metadata)
                               |
                        Prometheus / VictoriaMetrics
                               |
                            Grafana
~~~

The exporter uses the Home Assistant entity, device and area registries and serves a fresh authenticated snapshot through a Home Assistant HTTP view. It does not modify the device registry, create entities, poll devices, or call external services.

- `custom_components/prometheus_metadata/manifest.json`: integration metadata and dependencies.
- `__init__.py`: setup, permission-filtered registry enumeration, metric exposition.
- `device_names.py`: derived display name resolution, including conservative SwitchBot registry matching.
- `tests/`: integration tests against a real in-process Home Assistant HTTP server with synthetic registry entries.
- `dev/`: optional isolated Home Assistant container for interactive testing.

## Test environment

Use Linux or WSL with Python 3.14.2 and [uv](https://docs.astral.sh/uv/). The project pins the official `pytest-homeassistant` package to the supported Home Assistant Core version. Do not install the old community test plugin into the same environment.

~~~sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
~~~

The tests cover authentication, read permissions, disabled/unavailable entities, registry edits and removal, label escaping, coexistence with the built-in endpoint, exact SwitchBot identifier matching, ambiguity, privacy and fallback.

For an isolated interactive installation:

~~~sh
docker compose -f dev/compose.yaml up -d
# Open http://127.0.0.1:18123, onboard a test user, and create a test token.
docker compose -f dev/compose.yaml down
~~~

Only use synthetic configuration and a dedicated test account. Do not copy a real Home Assistant configuration, registry, access tokens or diagnostics into the development instance.

## Release preparation

- Update the integration manifest and project version together; regenerate the lockfile and test.
- Ensure the minimum Home Assistant version in `hacs.json` matches the supported version.
- Validate the repository with hassfest, the HACS action and the local test suite.
- Publish a GitHub release with a tag matching the manifest version.
- Install the published release as a custom repository and verify the authenticated endpoint.
- Only after successful release testing, optionally submit to the default catalog.

See [Publishing](PUBLISHING.md) for the distinction between custom-repository installation and catalog inclusion.

## Official references

- [Integration concepts](https://contributors.home-assistant.io/core/integrations/concepts/)
- [Integration manifest](https://contributors.home-assistant.io/core/integrations/manifest/)
- [REST API and HTTP views](https://contributors.home-assistant.io/core/internals/rest-api/)
- [Permissions](https://contributors.home-assistant.io/core/internals/permissions/)
- [Custom integration testing](https://contributors.home-assistant.io/marketplace/guides/testing/)
- [Publish a custom integration](https://contributors.home-assistant.io/marketplace/guides/integrations/)
