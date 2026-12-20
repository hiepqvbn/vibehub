# VibeHub v0.4a.2 verification

## Checks

| Command | Result |
| --- | --- |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test` | 90 passed, including the private socket and an isolated Docker installation. |
| `make build` | TypeScript and the production bundle passed. |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test-browser` | 8 Chromium scenarios passed, including Studio import and managed Inventory. |

Chromium used the installed executable via `VIBEHUB_BROWSER_EXECUTABLE`.
Docker tests used VibeHub's checked-in test manifest, separate catalogs and
agent directories, and disposable resources. The import screen was checked
at 320, 390, 768, and 1440 pixels.

## Creator journeys

- The GitHub smoke test used read-only API calls for the public GitHub CLI
  repository. It loaded repository and release metadata and handled the
  missing root manifest. [GitHub CLI repository](https://github.com/cli/cli)
- Backend tests checked authenticated previews, fixed GitHub URLs, failed
  lookups, rate limits, and partial previews. They also checked native and
  reviewed Inventory manifests, required secret declarations, malformed YAML,
  input size, and exclusion of unrecognized manifest text from diagnostics.
- The browser previewed GitHub metadata with a controlled API response.
  It used an explicit homepage selection, reviewed the draft before saving,
  and checked an existing listing again. A separate mobile scenario uploaded
  a local manifest, copied the report and prompt, and saved a private draft.
- The existing Docker and browser lifecycle checks exercised independent
  Inventory installations and retained storage.

## Local workflow

Use **Studio → Import application**. Paste a public GitHub repository's URL
or choose a UTF-8 `vibehub.yaml` from your local checkout. Review the report,
then choose **Review draft** to edit and save metadata. To rerun a check for
an existing listing, use **Check compatibility** in its Studio editor.
[Studio guide](STUDIO.md)

This milestone uses the existing listing schema. Image approval continues
through the local terminal, and image, readiness, and storage checks require
a separate runtime verification. [Package approval](PACKAGE_APPROVAL.md)

## Running local catalog

The checked-out source passed the production build. The loopback server
served Studio import and the v0.4a.2 API, and an unauthenticated manifest
inspection received HTTP 401.

Read-only SQLite snapshots before and after the source update matched for
both catalogs. Both remained at `0004_viber_workspaces` and passed integrity
and foreign-key checks. The local configuration matched the baseline.
HipInventory returned HTTP 200 from its health endpoint with the same
running containers, start times, images, named volume, and network.
