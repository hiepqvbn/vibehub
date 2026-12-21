# VibeHub

VibeHub is a local catalog for useful personal apps. Guests can browse and
use public distribution options. Register as a **Viber** to save listings,
launch personal apps, and share software through **VibeHub Studio**. Admins
review and operate the catalog in the **Admin Console**.

**My Apps** is the private launcher for shortcuts and managed installations.
It connects to apps already running on your Mac, Wi-Fi network, tailnet, or
the web. The configured operator can also install approved local container
packages.

## Run locally on macOS

Use Python 3.12 or newer and a supported Node.js version with npm
(20.19+ on the Node 20 line, or 22.12 and newer). Run these commands from the
project root for a new setup.

```sh
make setup
make create-admin
make dev
```

`make setup` creates a Python virtual environment, installs dependencies,
and runs database migrations. If your Python executable has a different
name, use `make setup PYTHON=python3`.

`make create-admin` prompts for a username, display name, and password. The
first administrator owns the editable **Inventory**, **Babylog**, and
**Asset Management** starter drafts in Studio. With an existing account, use
your current sign-in after upgrading.

Open [VibeHub on this Mac](http://127.0.0.1:5175). By default both the frontend
and API listen on loopback. Use Ctrl+C in the terminal running `make dev`
to stop the development servers.

## Guest and Viber

- Visit **Home** or **Explore** to search and filter public listings. Open a
  listing to use its website, release, GitHub source, or self-hosting guide.
  The local operator can filter Explore by **Installable on this Mac**.
- Choose **Sign up** and enter a username, display name, and password
  twice. Choose **Save** on a public app to keep it under **Saved**. An
  explicit import appears if this browser has legacy bookmarks for the
  current catalog profile.
- Open **My Apps → Add App** to browse applications, install from Studio, or
  add a shortcut using its existing address. Open, pin, or manage a card.
- Open **Studio → Import application** to preview metadata from a public GitHub
  repository or inspect a local `vibehub.yaml` for a private app. Review the
  pinned source and compatibility report. Choose an existing listing to
  update or explicitly save a separate private draft. Use the creator
  integration prompt to carry the findings, manifest contract and creator CI
  template into Codex in the app repository.
  [Studio guide](docs/STUDIO.md) · [User journeys](docs/USER_JOURNEYS.md)

## Admin Console

Sign in with the administrator account. Choose **Open Admin Console** from
Viber View or visit `/admin`. Review submissions, moderate catalog
applications, feature listings, manage categories, and administer accounts
under **Vibers**. Use **Switch to Viber View** to return to your own Studio and
My Apps. [Roles](docs/USER_ROLES.md) · [Admin Console](docs/ADMIN_CONSOLE.md)

Use `make create-user` to create a Viber from the terminal and
`make reset-password` to change an existing account's password and revoke
its sessions. Local sign-up is enabled by default. Set
`VIBEHUB_SELF_REGISTRATION=false` in the ignored `.env` to disable it.
The default password minimum is 12 characters and is configurable for local
testing with `VIBEHUB_PASSWORD_MIN_LENGTH`.

## Managed apps

Managed installations require Docker Desktop, the separate local runtime
agent, an approved image, and the configured operator at
`http://127.0.0.1:5175`. The operator can choose **Install** on an eligible
public detail page, **Install privately** in Studio, or **Available
packages** through My Apps. The installer waits for the app's health check
and offers **Open** and **Go to My Apps** when it is ready.
Use **Admin Console → Packages** to inspect and associate standalone approvals.
With browser approval enabled, the configured Admin operator can stage a
creator ZIP with its relay image in one terminal command and approve it for
the tracked listing in Packages. [Distribution](docs/APP_DISTRIBUTION.md) ·
[Package approval](docs/PACKAGE_APPROVAL.md) · [My Apps](docs/MY_APPS.md)

An existing **HipInventory** should remain in the operator's My Apps.
Choose **Actions → Instance details → Refresh status**, then **Open** when
the card shows **Running**. The app opens on `localhost`. Inventory uses its
own loopback endpoint and data volume. [Migration verification](docs/V04A1_VERIFICATION.md)

## Optional private LAN access

On the Mac, find its IPv4 address in Wi-Fi settings and use it when starting
the existing LAN mode. Use the printed URL on the other device.

```sh
VIBEHUB_LAN_IP=192.168.1.25 make dev
```

LAN mode serves the built frontend on that private address and keeps FastAPI
on loopback. Use it on a trusted network because the LAN connection uses
HTTP. Managed operations require the loopback-only local configuration.

## Preview the fictional catalog

```sh
make seed-demo
make dev-demo
```

The demo command seeds fictional listings into `data/demo.sqlite3` and uses
a separate session cookie. The regular catalog defaults to
`data/vibehub.sqlite3`. Sign-up uses the local catalog. To view both catalogs
at once, run the demo on alternate ports.

```sh
VIBEHUB_FRONTEND_PORT=5176 VIBEHUB_BACKEND_PORT=8801 make dev-demo
```

## Development commands

| Command | Purpose |
| --- | --- |
| `make setup` | Install dependencies and migrate the catalog |
| `make setup-runtime` | Install the optional Docker SDK in the existing virtual environment |
| `make runtime-agent` | Start the agent on its private Unix socket |
| `make runtime-status` | Check the agent and local Docker availability |
| `make dev` | Start the local UI and API |
| `make create-admin` | Create an administrator in the terminal |
| `make create-user` | Create a Viber in the terminal |
| `make reset-password` | Reset an account password and revoke sessions |
| `make seed-demo` | Seed fictional listings in the demo database |
| `make dev-demo` | Start the demo catalog |
| `make migrate` | Apply outstanding Alembic migrations |
| `make test` | Run backend tests with temporary databases |
| `make test-browser` | Run Playwright against a temporary catalog using spare loopback ports |
| `make test-runtime` | Exercise the generic Node.js creator build and legacy Inventory using fresh labeled Docker resources |
| `make build` | Type-check and bundle the frontend into `frontend/dist/` |

Install Chromium with `npm --prefix frontend exec -- playwright install chromium`
or set `VIBEHUB_BROWSER_EXECUTABLE` to an installed Chromium executable.
Use `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test-browser` to
include the managed-browser scenario. Add `VIBEHUB_TEST_INVENTORY_GITHUB=1`
to verify the real public repository import within that disposable catalog.
[v0.4a.3 verification](docs/V04A3_VERIFICATION.md)

`make test-runtime` uses the reviewed local Inventory test image for legacy
coverage. It builds Counter Journal from the official Node.js Alpine image
and uses a local `python:3.12-alpine` relay base. Fetch the relay base with
`docker pull python:3.12-alpine`, or set `VIBEHUB_TEST_RELAY_IMAGE` to another
reviewed Python relay base. Use `make test-runtime VIBEHUB_TEST_IMAGE=` for
the generic test alone. The creator workflow build step runs locally with
mock GitHub API responses. [Creator integration guide](docs/CREATOR_INTEGRATION_PROMPT.md) ·
[v0.4a.4 verification](docs/V04A4_VERIFICATION.md)

## Configuration and database upgrades

Copy `.env.example` to `.env` when changing local settings. Shell environment
variables override that file. The frontend proxies `/api/v1` to FastAPI. The
API contract is at `/api/v1/openapi.json`.

An online SQLite schema upgrade creates and checks a consistent private
backup in the database's sibling `backups/` directory. Run `make migrate`
for the local catalog and `VIBEHUB_PROFILE=demo make migrate` for an existing
demo catalog. v0.4a.3 adds source inspections and package associations. The
migration retains the existing listing, account, and instance records. Restart
the web and runtime agent processes after updating the checkout to load the
new package review protocol. [Application identity](docs/APP_IDENTITY.md)

To restore an earlier version, stop VibeHub, move the current database
aside, and restore a pre-upgrade backup with the earlier code. Inventory
storage is managed in its separate Docker volume.

## Troubleshooting

- If a port is in use, choose a spare `VIBEHUB_FRONTEND_PORT` or
  `VIBEHUB_BACKEND_PORT`.
- If the browser cannot reach the API, use the frontend URL printed by
  `make dev`.
- If Explore is empty, check **Studio** for your drafts or use the demo
  catalog for fictional examples.
- If you have older browser bookmarks at another address or port, sign in
  there and import them before switching origins. Account bookmarks then
  follow the account for this catalog profile.

[Product](docs/PRODUCT.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Roadmap](docs/ROADMAP.md) · [Reuse](docs/REUSE.md) · [App specification](docs/VIBEHUB_APP_SPEC.md)
