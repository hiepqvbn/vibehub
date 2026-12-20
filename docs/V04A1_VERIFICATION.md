# VibeHub v0.4a.1 verification

## Automated checks

| Command | Result |
| --- | --- |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test` | 70 passed, including the private Unix socket and isolated Docker scenario. |
| `make build` | TypeScript and the production bundle passed. |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test-browser` | 6 Chromium scenarios passed, including the real managed Inventory flow. |
| `make test-runtime` | 1 Docker integration scenario passed against the locally available Inventory image. |

The browser run used the installed Chromium via
`VIBEHUB_BROWSER_EXECUTABLE`. Both Docker suites used VibeHub's checked-in test
manifest via `VIBEHUB_TEST_INVENTORY_MANIFEST`, separate catalogs and agent
directories, fresh labeled resources, and spare loopback ports. The browser
checked public layout at 320, 375, 390, 768, and 1440 pixels, and exercised
Studio, My Apps, and the Console on desktop and iPhone-sized viewports.

## Journeys checked

- **Guest** browsed by search, category, tag, distribution, and platform.
  Opened an intercepted public app and copied the share link. The public
  listing also exposed its GitHub release and self-host information.
- **Viber** registered from a protected action and returned to the intended
  app or Studio form. Saved, removed, and explicitly imported bookmarks.
  Bookmark isolation and persistence after a server restart were checked
  through authenticated API tests.
- **Studio** saved a private listing with minimal metadata, previewed complete
  metadata, submitted and withdrew review, and displayed rejection feedback.
  Private listings stayed out of public and other accounts' views.
- **Admin** switched between views, reviewed and featured a submission,
  managed a category and account access, and viewed the runtime and settings
  data. Direct API tests covered role changes, last-admin protection,
  disabled sessions, and owner-scoped private records.
- **My Apps** connected, pinned, edited, and launched external test shortcuts.
  The managed browser suite installed an Inventory copy from Studio and a
  second from its public detail page. It verified separate data, Stop, Start,
  Restart, resource usage, and removal. The Docker suite also exercised
  recovery and container replacement with retained volumes.

## Local upgrade and HipInventory

The SQL migration test covered upgrades from the previous catalog schema,
including a creator account with a session, private and shared listings,
and a managed instance reference.

| Catalog | Upgrade | Preserved |
| --- | --- | --- |
| Local | `0003_managed_runtime` to `0004_viber_workspaces` | 1 Admin account, 2 sessions, 3 listings, 7 categories, 1 external shortcut, and 1 managed instance |
| Demo | `0002_my_apps` to `0004_viber_workspaces` | 1 account mapped from creator to Viber, 6 published demo listings, and 7 categories |

Both SQLite backups passed an integrity check, and both upgraded databases
passed an integrity and foreign-key check. Existing columns match the
backups, accounting for the creator role conversion. The local catalog's
backup is `data/backups/vibehub-before-20261220T132841688912Z.sqlite3`.
The demo backup is `data/backups/demo-before-20261220T132841961458Z.sqlite3`.

The running loopback frontend and API responded after the upgrade.
Self-registration was enabled, the seven categories loaded, and the published
listing stayed visible. HipInventory's managed record reported **Running**
and healthy. Docker inspection matched the pre-upgrade container IDs, start
times, images, volume, and network. The existing Inventory health endpoint
returned HTTP 200. The external shortcut address was preserved in SQLite,
and the shortcut launch workflow was checked in the isolated browser suite.

Use a private browser window for Guest mode. Use a new local Viber account
for Saved and Studio. Sign in with your existing Admin for `/admin`. To
check your own HipInventory data, use the loopback operator's **My Apps →
HipInventory → Open** while the card shows **Running**. Reserve lifecycle
tests for disposable installations. [User journeys](USER_JOURNEYS.md)

## Current scope

Managed hosting requires the configured local operator and loopback VibeHub.
Terminal review is required for local package approval. GitHub metadata
import, manifest inspection, and compatibility reports are scheduled for
v0.4a.2. The authenticated app gateway is scheduled for v0.4b.
[Roadmap](ROADMAP.md)
