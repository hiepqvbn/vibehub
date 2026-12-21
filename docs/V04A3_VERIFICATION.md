# VibeHub v0.4a.3 verification

The verified reference package was Inventory 1.2.0 on Docker Desktop's
Linux ARM64 engine. Its app ID is `local.hiepqvbn.inventory`, with manifest
specification 0.1, port 8787, health check `/api/health`, and a persistent
mount at `/data`. The local image tag `inventory-vibehub-test:local` resolved
to the same immutable image as the existing approval.

## Test results

| Check | Result |
| --- | --- |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test` | 98 passed, including Unix socket checks, real isolated Inventory lifecycle, candidate approval, and a disposable creator-build handoff. |
| `make build` | TypeScript and the production bundle passed. |
| `make test-browser` with the Inventory test image, Chromium, and `VIBEHUB_TEST_INVENTORY_GITHUB=1` | 8 passed, including the end-to-end distribution journey with live read-only GitHub metadata. |

The [v0.4a.2 baseline](V04A2_VERIFICATION.md) recorded 90 backend tests and
8 Chromium scenarios. The v0.4a.3 browser run expanded the managed
scenario to cover repository linking, duplicate detection, package
association and approval, and publication through the UI.

| Journey | Evidence |
| --- | --- |
| Import and identity | Re-importing an owned repository updates the same listing. Explicit separate import, manual linking, version separation, and cross-account scope passed. Renaming an application kept its associated package and existing copy usable. |
| Sharing | A source-only fixture passed moderation and appeared through the source filter. The public Inventory source link returned HTTP 200. Ordinary catalog endpoints returned useful listings with the runtime unavailable. |
| Package review | Tests checked explicit confirmation, altered-candidate rejection, malformed manifest rejection, stable approval IDs, unauthorized reviewers, and invalid or conflicting associations. The prepared Inventory candidate was also approved through the browser. |
| Private install | Chromium imported the real Inventory repository in a temporary catalog, linked the seed draft, installed a copy, opened it at a separate hostname, added a fictional item, and confirmed the listing was private. |
| Explore install | The test listing was submitted and approved through the Console. The operator filtered Explore, started the existing copy, and installed another copy. The first copy retained its item and the new one started empty. Docker tests also verified persistence after restart and container recreation. |
| Regression | Chromium exercised guest discovery, bookmarks, registration, external shortcuts, and staff workflows at mobile and desktop widths. The backend verified single-snapshot availability and owner-scoped runtime actions. |

Disposable tests used dedicated databases, private temporary agent
directories, spare loopback ports, and labeled Docker resources. The
creator-build test built its own fixture and supplied controlled GitHub
workflow metadata.

## Existing databases and runtime

Both populated databases started at `0004_viber_workspaces`. Verified
SQLite backups were used to rehearse the migration on copies. The local and
demo catalogs then migrated to `0006_application_distribution` and matched
their immediate pre-upgrade backups across all six original data tables.
Integrity and foreign-key checks passed in both catalogs. The backups are
under `data/backups/`.

| Catalog | Immediate pre-upgrade backup |
| --- | --- |
| Local | `vibehub-before-20261221T031928204227Z.sqlite3` |
| Demo | `demo-before-20261221T031928534262Z.sqlite3` |

The loopback site returned HTTP 200 for Explore. The runtime agent was
restarted to load the new review protocol. HipInventory's readiness returned
HTTP 200 before and after. The two existing containers, their start times,
image IDs and mounts, two volumes, two networks, and the existing agent
package and instance records matched across the restart.

The actual local Inventory listing was already published before the upgrade.
The verified publication actions ran in temporary catalogs. Use the existing
Inventory listing and approval for the manual check below.

## Check Inventory through the website

1. Sign in to [VibeHub on this Mac](http://127.0.0.1:5175) as the configured
   operator. In **Studio → Import application**, enter the Inventory
   repository URL and select **Reviewed Inventory 1.2.0**.
2. Choose **Preview GitHub import**. Review the commit and manifest details.
   Select the existing **Inventory** listing and choose **Update existing
   application**. Studio saves the inspected revision alongside the existing
   listing version.
3. From Studio, follow **Review packages in Admin Console**. Inspect the
   existing Inventory approval, confirm **Inventory** as the application,
   and choose **Associate package**.
4. Return to **Studio → Inventory** and choose **Install privately**. Use a
   distinct name, such as **Inventory distribution test**. Confirm and wait
   for **Running**. Open the copy and add a fictional item. Restart it from
   **My Apps** and check the item.
5. In **Explore**, select **Installable on this Mac** and open Inventory.
   Choose **Install another copy** and confirm that this new copy starts
   with independent data. Create and submit a separate test listing in a
   disposable catalog to try the full publication workflow.

## Boundaries of this verification

- The live package and container verification used Linux ARM64 and Chromium.
  AMD64, Safari, an actual iPhone, and hosted GitHub Actions execution remain
  outside these test runs.
- Browser approval is opt-in. Package preparation and local image loading
  remain terminal operations. The existing Inventory package can be linked
  and installed in the browser with browser approval disabled.
- Managed hosting remains limited to the configured loopback operator.
  v0.4b owns protected access to installed application origins.

[Distribution](APP_DISTRIBUTION.md) · [Package approval](PACKAGE_APPROVAL.md) ·
[Application identity](APP_IDENTITY.md)
