# VibeHub

VibeHub is a local catalog for useful personal apps. Guests can explore and
bookmark listings. Invited creators can prepare listings, and an administrator
decides what appears in the catalog. App source code and release files stay
with their creators on GitHub.

## Run locally on macOS

Use Python 3.12 or newer and a supported Node.js version with npm
(20.19+ on the Node 20 line, or 22.12 and newer). Run these commands from the
project root.

```sh
make setup
make create-admin
make dev
```

`make setup` creates a Python virtual environment, installs dependencies and
runs the database migrations. If your Python 3.12+ executable has a different
name, run `make setup PYTHON=python3`.

`make create-admin` prompts for a username, display name, and password in
the terminal. Use at least 12 characters. The first administrator owns the
editable **Inventory**, **Babylog**, and **Asset Management** drafts.

Open [VibeHub](http://127.0.0.1:5175) and choose **Creator sign in**. The API runs
on port 8800. By default both servers listen on loopback. Use Ctrl+C in the terminal
running `make dev` to stop them.

## Open VibeHub from another device on Wi-Fi

Find the Mac's IPv4 address in Wi-Fi settings. On the Mac, run the following
with that address. Use `make dev-demo` for the fictional catalog.

```sh
VIBEHUB_LAN_IP=192.168.1.25 make dev
```

On the other device, open the printed URL, for example
`http://192.168.1.25:5175`. LAN mode serves the built frontend at the selected
private address and proxies requests to the API on loopback. Run it on a
trusted network because the LAN connection uses HTTP. If a local instance is
already running, choose a spare backend port with `VIBEHUB_BACKEND_PORT`.

## Publish your first application

1. Sign in as an administrator and edit **Inventory**, **Babylog**, or
   **Asset Management**. Use **Add application** for a new listing.
2. Fill in the overview, the problem the app solves, supported platforms, data
   storage and privacy information, version, and license. Add a working public
   app URL, a GitHub Releases URL, or a GitHub repository with self-host
   instructions. Add image URLs and descriptions when you have them.
3. Save, open **Preview listing**, and check the text and links. Return to the
   editor and choose **Publish**. The listing gets a public catalog page at
   `/apps/{slug}` on your local instance.
4. Choose **Feature app** if it belongs on the homepage. Use **Creator access**
   to create invited accounts and **Review queue** to review their submissions.

Creators can save a draft while they are collecting details. Editing a published
listing as a creator moves it back to draft until an administrator publishes it
again. Admin edits to a published listing stay visible when the edited listing
meets the publication requirements.

## Preview the fictional catalog

```sh
make seed-demo
make dev-demo
```

The demo command adds six labeled, fictional listings to `data/demo.sqlite3`.
The regular catalog uses `data/vibehub.sqlite3`. The demo entries have no
working distribution links. To view both catalogs at once, run the demo on
alternate ports.

```sh
VIBEHUB_FRONTEND_PORT=5176 VIBEHUB_BACKEND_PORT=8801 make dev-demo
```

## Development commands

| Command | Purpose |
| --- | --- |
| `make setup` | Install dependencies and migrate the database |
| `make dev` | Start the catalog UI and API with local reload |
| `make create-admin` | Create a local administrator interactively |
| `make seed-demo` | Add fictional listings to the separate demo database |
| `make dev-demo` | Start the application using the demo database |
| `make migrate` | Apply outstanding Alembic migrations |
| `make test` | Run backend regression tests against temporary databases |
| `make test-browser` | Run Playwright against a temporary catalog on open ports |
| `make build` | Type-check and bundle the UI into `frontend/dist/` |

Install Chromium for the browser suite from the project root with
`npm --prefix frontend exec -- playwright install chromium`. The browser suite
can also use an installed Chromium via `VIBEHUB_BROWSER_EXECUTABLE`.

## Configuration and database

Copy `.env.example` to `.env` if you need to change the ports or local data
directory. Shell environment variables override these settings. The frontend
proxies `/api/v1` to FastAPI, so the UI and API share the browser origin. The
backend exposes its contract at `/api/v1/openapi.json`.

Back up your SQLite catalog before a schema change. SQLite's backup command
produces a consistent copy while the application is running.

```sh
sqlite3 data/vibehub.sqlite3 ".backup 'data/vibehub-backup.sqlite3'"
make migrate
```

Use a different backup filename to keep multiple backups. To restore, stop
VibeHub, move the current database aside, copy the backup to the original
database path, and run `make migrate`. Run Alembic authoring commands from
`backend/` after activating `.venv`. Use
`alembic revision --autogenerate -m "describe change"` and review the generated
migration before applying it.

## Troubleshooting

- If a port is in use, set `VIBEHUB_FRONTEND_PORT` or `VIBEHUB_BACKEND_PORT`.
  A start failure leaves other services running.
- If the browser cannot reach the API, check the output from `make dev` and
  use the frontend URL printed there.
- If the catalog looks empty, check **My applications** or **Applications**.
  Drafts appear there. Use the demo command for a populated example.
- If you switch between `localhost` and `127.0.0.1` or change frontend ports,
  sign in and check bookmarks on the original address. Bookmarks are scoped to
  the browser origin.

[Product](docs/PRODUCT.md) · [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Reuse assessment](docs/REUSE.md)
