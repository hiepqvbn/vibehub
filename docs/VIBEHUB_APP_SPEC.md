# VibeHub App Specification 0.1

VibeHub v0.4a.4 uses the existing `vibehub.yaml` format with the generic
`local` runtime profile. The contract is for a Linux container serving one
HTTP origin at `/`. FastAPI, Flask, Node.js, and a frontend served by its
backend use the same contract.

| Level | Evidence |
| --- | --- |
| 0 · Listed | Reviewed listing with a working source, download, website or self-hosting option |
| 1 · Connectable | A running HTTP(S) origin that a user can open from My Apps |
| 2 · Packageable | A reviewed manifest and matching built image or build artifact |
| 3 · Managed | A reviewed installation exercised for readiness, lifecycle and independent storage on the stated runtime |

## Manifest fields

Put `vibehub.yaml` in the repository root for Studio and the creator workflow.
The validator accepts a single UTF-8 YAML document up to 64 KiB. It rejects
unknown fields, duplicate keys, aliases, invalid paths and unsupported versions.

| Field | Required | Meaning |
| --- | --- | --- |
| `spec_version` | Yes | Quoted string `"0.1"` |
| `app.id` | Yes | Stable reverse-DNS-style identifier with at least three lowercase segments, such as `org.example.counter-journal`. Keep it across versions. |
| `app.name`, `app.version` | Yes | Display name and quoted version such as `"2.3.0"`. Prerelease and build suffixes are supported. |
| `app.description`, `app.license`, `app.repository` | No | Plain text description, license and optional HTTP(S) source URL without credentials. |
| `package.architectures` | Yes | Unique values from `arm64` and `amd64`. The image, declaration and Linux Docker engine must agree. |
| `package.image` or `package.build` | One | A reference hint for an image the operator supplies locally, or `context` and `dockerfile` paths relative to the repository root. Use `.` for a root context. Creator CI requires `package.build`. |
| `http.internal_port`, `http.health_path` | Yes | Container TCP port and literal origin-relative path. The runtime makes an unauthenticated GET and requires HTTP 2xx. |
| `storage` | No | Up to eight independent named mounts with unique `name`, absolute `path` and optional `config_key`. Mount paths must be disjoint and outside system and temporary directories. |
| `configuration` | No | Up to 32 unique uppercase environment `key` declarations. `required` and `secret` default to `false`. The manifest carries declarations. The image provides defaults. |
| `network.ingress`, `network.egress` | Yes | Use `loopback` and `deny` for local packages. `instance_gateway` and `allow` are recognized draft values outside generic local support. |
| `authentication.mode` | Yes | Use `none` when the app has no sign-in. Use `standalone` when the app manages its own sign-in. The profile preserves the declaration. |
| `capabilities` | Yes | Include `health`. Optional `backup` and `upgrade` describe facilities the app provides. |
| `upgrade` | No | `instructions` is a relative path to the app’s upgrade guide. `database_migration` is `on_start`, `manual` or `none` (default). `backup_required` defaults to `true`. |
| `resources` | No | `memory_mib` and `cpu_cores` are review estimates. The runtime applies fixed limits. |

The [Counter Journal test fixture](../backend/tests/fixtures/counter-journal/)
uses a root manifest, a Dockerfile at `container/Journal.Dockerfile`, and a
build context at `service/`. It serves port `7419`, checks `/readyz`, and stores
its entry at `/var/journal/entries` using `JOURNAL_DATA_DIR`. The
[creator guide](CREATOR_INTEGRATION_PROMPT.md) also shows an image-based Python app.

## Runtime requirements

- Listen on `0.0.0.0` **inside** the container and declare `EXPOSE <port>/tcp`.
  Use relative browser URLs or the given origin so the assigned host port can
  differ from the container port. Serve assets, routes and APIs from that origin.
- Provide a small readiness endpoint with no login, redirect or sensitive
  response data. The agent probes the approved path through the loopback relay.
  Image `HEALTHCHECK` instructions are disabled in the managed runtime.
- Declare a numeric nonzero `USER` and group such as `10021:10021`.
  The application runs with a read-only root, dropped capabilities,
  no new privileges, and 512 MiB memory, one CPU and 128 PID limits. The
  runtime provides a small ephemeral `/tmp` with execution disabled.
- Keep durable writes in declared mounts. Create each mount directory in the
  image with permissions for the app user. When a mount uses `config_key`,
  declare it as non-secret and set its default in the image to the mount path.
  Each required configuration key needs a usable non-secret image default.
  Set other configuration through your standalone deployment when applicable.
- Use a dedicated per-instance mount path for data and keep the app code
  outside those paths. The agent creates a fresh named volume per mount and
  retains it during container recreation and removal. Applications must
  support both fresh directories and their existing on-disk data formats.
- The app has an isolated network with denied egress. The trusted relay
  publishes one port on `127.0.0.1`. The Hub uses `127.0.0.1` and opens apps
  on `localhost` so Hub cookies stay on the Hub origin. Other local processes
  can still reach the app endpoint. An app’s own login is its access control.

### Unsupported in the local profile

VibeHub supplies no runtime secrets or custom environment values, host
bind mounts, additional services or ports, host networking, privileged
containers, or outbound access. The runtime does not provide app SSO,
authenticated gateway access, public managed hosting, backup automation,
automatic data migration, or in-place package upgrades. Approval pins a
locally available image ID. An image hint alone does not initiate a pull.
[Runtime security](RUNTIME_SECURITY.md) · [Package approval](PACKAGE_APPROVAL.md)

## Verify a package

From the VibeHub `backend` directory, run the same manifest validation used
by Studio and the terminal operator.

```sh
../.venv/bin/python -m runtime_agent validate-manifest /path/to/app/vibehub.yaml --profile local
```

A passing manifest confirms declarations. Studio can also inspect recipe
paths and workflow metadata at an exact public GitHub commit. A report or
ZIP alone cannot confirm execution. After exact-image approval, use disposable
data to verify startup, readiness, app behavior, storage after restart and
container recreation, and independence of a second copy. Report which Linux
architectures were built and which were run.

The app version in the manifest, latest GitHub release tag, catalog version
and immutable image ID are independent. Creator CI binds the image to the
source repository, exact commit and manifest digest. VibeHub associates
approved package UUIDs with listing IDs. [Application identity](APP_IDENTITY.md)

## Legacy Inventory exception

The `inventory-v03` profile is an explicit exception for the reviewed
Inventory 1.2.0 ARM64 draft. It checks the exact app identity and version,
port `8787`, health path `/api/health`, `/data` storage, the reviewed set of
`INVENTORY_*` declarations, and image user `10001:10001`. Inventory 1.2.0
has no login. The exception preserves its draft `standalone` and
`instance_gateway` declarations while applying the same isolated network
and loopback relay as the generic profile. It lives in
[legacy_inventory.py](../backend/runtime_agent/legacy_inventory.py).

For a future Inventory release, keep `local.hiepqvbn.inventory` and use
`network.ingress: loopback`, `network.egress: deny`, and
`authentication.mode: none` as long as the app has no sign-in. Keep the
existing HTTP and configurable `/data` layout when those values still match
the app. Bump the application version and validate using `--profile local`.
Create and approve a new package and verify a disposable install before any
separate migration of existing data. The old approval and instance keep their
original profile. [Migration steps](CREATOR_INTEGRATION_PROMPT.md#migrate-inventory-to-the-generic-profile)
