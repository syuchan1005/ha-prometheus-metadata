# Security

Prometheus Metadata provides an authenticated, read-only HTTP endpoint in Home Assistant. It honors the requesting user's entity read permissions. A device alias from another registry entry is only used when that entry has a readable entity.

The metrics can still reveal entity IDs, internal device IDs, device names, models and room names. Treat this metadata and your monitoring storage as private. Use TLS, avoid publicly exposing the scraper, keep long-lived access tokens secret, and use an appropriately restricted account.

The integration does not export raw MAC addresses, unique identifiers, serial numbers, configuration entry contents, credentials or state attributes. A user-defined name can itself contain sensitive information; redact names before sharing screenshots or metric samples.

To report a security concern, use GitHub's private vulnerability reporting feature if enabled. Do not include tokens, private URLs, or real registry dumps in public issues.
