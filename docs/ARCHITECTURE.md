# Architecture

```mermaid
flowchart LR
  Browser["Guest or staff browser"] --> UI["React UI and Vite proxy"]
  Browser --> Saved["Browser bookmarks"]
  UI --> API["FastAPI /api/v1"]
  API --> Services["Catalog, listings, accounts, categories"]
  Services --> DB["SQLAlchemy and SQLite"]
  Browser --> Source["Creator's app, GitHub, or setup guide"]
  Browser --> External["Owner's external app"]
  Services -->|"Authenticated Unix socket"| Agent["Local runtime agent"]
  Agent --> Docker["Local Docker Engine"]
  Agent --> Registry["Private approvals and resource records"]
  Browser -->|"localhost"| Relay["Per-instance loopback relay"]
  Relay -->|Isolated bridge| Managed["Approved app container"]
  Managed --> Volume["Dedicated named storage"]
```

## Responsibilities

`frontend/src/api` holds typed requests and contracts. Public features render
the same published card data across Home, Explore, Saved, and Related apps.
Explore keeps search, filters, sort, and page in the URL. The saved-apps
provider manages stable slugs in localStorage, keyed by catalog profile.
Shared labels live in `frontend/src/copy.ts`. Feature-specific English copy
stays with the screen that uses it.

`backend/app/api/v1` adapts HTTP requests to services. Services own publication
requirements, status changes, access methods, normalized search, and account
handling. The repository module owns shared query scopes and transaction
conflict handling. SQLAlchemy models and Alembic migrations define persistence.

## Data

| Table | Purpose |
| --- | --- |
| `users` | Local administrators, creators, and invited users, with Argon2id password hashes and a sign-in preference |
| `login_sessions` | Token digests, owner, and expiration |
| `categories` | Stable category slugs, display names, icons, and order |
| `applications` | Stable app slugs, owner and category references, listing fields, publication and review state |
| `app_instances` | Owner-scoped external shortcuts and managed installations, with optional catalog references and launch history |

Freeform tags, search phrases, feature lists, supported platforms, screenshots,
and typed access links are short JSON values owned by a listing. Foreign keys
protect owners and category references. The status/publication index narrows
catalog reads. Public search filters the published subset, folds accents
(including Vietnamese **đ**), matches text locally, and paginates results.
This keeps SQLite setup small for the expected catalog size.

Slugs stay stable through edits. An application keeps its first publication
date for recency sorting. Version checks guard concurrent edits and review
actions. An admin can publish a complete draft or approve a submission.
Archives can be restored as drafts. Creator edits to a published listing
move it back to draft. The homepage shows distinct featured and recent cards
when there are enough listings.

Each instance belongs to one account and can link to a published catalog app
at registration. Multiple instances can point to the same catalog listing.
Ownership queries always filter by the authenticated account. Admin access to
the public catalog and user directory confers no access to other accounts'
instances. List responses omit launch addresses, and only the owner can view
or change an address or resolve a launch destination.

The v0.2 Alembic upgrade adds `app_instances` and widens the user role
constraint. SQLite rebuilds the account table in a migration transaction.
The transaction checks foreign keys before commit so existing creator and
session references survive the rebuild.

The v0.4a upgrade extends the same table with the package reference, runtime
ID, owner-specific installation request key, and removal timestamp. Managed
installations resolve their launch address from the agent's observed state.
The catalog database holds neither the Docker API credentials nor the
application's data. SQLite schema upgrades use a consistent backup before
changing existing tables. Browser bookmarks keep their existing origin keys.

## API and sessions

- Catalog reads use `GET /api/v1/catalog`, `/apps`, and `/apps/{slug}`.
  They return published app information. The metadata endpoint also serves
  database-driven categories and available tags.
- Session endpoints live under `/auth`. Creator listing operations live under
  `/manage/apps`. Category and account administration lives under `/admin`.
  Each path is relative to `/api/v1`.
- The API uses Pydantic request and response schemas. Validation issues
  identify fields. Permission checks and ownership run on the server.
- Staff sign-in issues an expiring, opaque cookie. The API keeps only the token
  digest, checks account access on each request, and revokes sessions when
  access is disabled. The browser sends a same-origin request marker for
  writes. The API checks request origins and uses strict, HttpOnly cookies.
- Descriptions and installation instructions render as plain text. The
  application validates public HTTP(S) URLs and GitHub release paths
  syntactically. Reviewers verify ownership, link behavior, and listing claims.
  External images can load in the visitor's browser without sending the page
  address as a referrer.

The external runtime is a browser navigation resolved by
`POST /api/v1/me/apps/{id}/open`. It checks the owner and records when the
destination was issued. Separate browser hostnames keep host-scoped VibeHub
cookies away from the connected app, including when apps use separate ports.
The app's own server and login remain responsible for the external session.

### Local runtime

The package, install, lifecycle, and usage routes under `/api/v1/me/apps`
are private to My Apps. The service gates managed operations on the configured
operator, request loopback, and ownership. It saves an installation reservation
before dispatching to the agent. Retrying the same request key returns that
reservation, including across API restarts.

`backend/runtime_agent` runs separately. The backend imports the IPC contract
and client. The agent verifies local image approval, provisions named volumes
and isolated networks, and reconciles real container and readiness state.
Private JSON files in the agent directory record approvals and resource
ownership. Named volumes persist through container replacement and removal.
The browser connects directly to the instance's loopback relay.
[Runtime security](RUNTIME_SECURITY.md)

## Growth paths

GitHub OAuth can add a provider identity and issue the same local session once
an account is resolved. Keep account and ownership checks independent of the
sign-in provider. Account bookmark sync can build on the stable slug and the
saved-apps provider. VibeHub can add translated message dictionaries and
localized listing fields when Vietnamese and Japanese are introduced.

The schema uses portable relational columns and SQLAlchemy JSON. A future
PostgreSQL move will need a driver, a data migration, and database-specific
acceptance tests. Move search to a database index when measured catalog
performance calls for it. Keep third-party managed hosting as a separate
system with its own security model.

An authenticated gateway is the next access milestone. Package distribution,
upgrades, and multi-user validation build on separate decisions about creator
rights, storage migration, and isolation.
[App Specification](VIBEHUB_APP_SPEC.md)
