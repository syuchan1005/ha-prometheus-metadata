# Contributing

Thanks for helping improve Prometheus Metadata. Please explain the problem, expected behavior, Home Assistant version and integration version when opening an issue. Use fictional examples or redact entity names, device IDs, addresses and tokens.

For code changes, run the checks in [Development](docs/DEVELOPMENT.md). Prefer tests using synthetic registry fixtures over recordings from a live home. Keep the measurement and metadata endpoints independent, preserve permission checks, and avoid device-specific polling or additional outbound API calls.

Changes should maintain the existing metric names and labels unless a documented migration is provided.
