# Publishing and catalog checklist

This integration follows Home Assistant's custom integration layout. There are two separate publication stages.

## 1. Custom repository installation

1. Review the source, documentation, license, and initial commit metadata. Search for secrets, real device IDs, hostnames, access tokens, and private paths.
2. Create a public GitHub repository, with description, topics and Issues enabled. Use the GitHub repository owner and name in the manifest's documentation, issue tracker and codeowners fields.
3. Publish the first versioned GitHub release. Use the same version as `custom_components/prometheus_metadata/manifest.json`.
4. Add the repository URL as an **Integration** custom repository in Home Assistant Marketplace or HACS and test installation on a supported Home Assistant version.
5. Verify restart, the authenticated metadata endpoint and existing measurement endpoint.

The integration files, `hacs.json` and documentation must be present in the release. The catalog is not required to install a custom repository.

## 2. Default Marketplace/HACS catalog

Once the release and installation have been verified, optionally request inclusion in [hacs/default](https://github.com/hacs/default) as the repository owner.

Checklist:

- One integration under `custom_components/prometheus_metadata/`.
- Valid manifest: domain, name, version, documentation, issue tracker, and codeowners.
- Root `hacs.json` with a name and tested minimum Home Assistant version.
- Local brand icon in `custom_components/prometheus_metadata/brand/icon.png`.
- Public, unarchived repository with a description, topics, Issues and README.
- At least one published release.
- Passing HACS validation and hassfest workflows, without ignored checks.
- Passing local unit/integration tests; verified installation from the release.

A submission requires review and approval by the catalog maintainers. It is not automatically accepted, and the integration must not replace a built-in integration.

Official docs: [Repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/), [validation](https://contributors.home-assistant.io/marketplace/reference/validation/), and [catalog submission](https://contributors.home-assistant.io/marketplace/guides/catalog/).
