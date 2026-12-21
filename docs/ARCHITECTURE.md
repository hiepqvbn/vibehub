# Architecture

```mermaid
flowchart LR
  Browser["Guest, Viber, or Admin browser"] --> UI["React UI and Vite proxy"]
  UI --> API["FastAPI /api/v1"]
  API --> Services["Catalog, Studio, moderation, accounts, Saved, My Apps"]
  Services --> DB["SQLAlchemy and SQLite"]
  Browser --> Source["Author's app, GitHub, or setup guide"]
  Browser --> External["Owner's external app"]
  Services -->|"Authenticated Unix socket"| Agent["Local runtime agent"]
  Agent --> Docker["Local Docker Engine"]
  Agent --> Registry["Private approvals and resource records"]
  Browser -->|"localhost"| Relay["Per-instance loopback relay"]
  Relay -->|Isolated bridge| Managed["Approved app container"]
  Managed --> Volume["Dedicated named storage"]
```

## Boundaries

`frontend/src/api` holds typed contracts and requests. Home, Explore, public
detail, and Saved use the same catalog card data. Explore keeps its filters
and page in the URL. Public navigation, Studio, and the Admin Console share
components for listings and forms. Interface switching changes routes within
one session. Shared labels live in `frontend/src/copy.ts`.

`backend/app/api/v1` adapts HTTP to services. Services enforce registration,
publication requirements, revision checks, instance ownership, and runtime
eligibility. SQLAlchemy query scopes distinguish published listings,
owner-only Studio data, and material explicitly shared with moderation.

## Data

| Store | Purpose |
| --- | --- |
| `users` and `login_sessions` | Viber and Admin accounts, password hashes, preferences, and expiring session digests |
| `categories` | Stable category slugs, display names, icons, and ordering |
| `applications` | Listing metadata, owner, stable slug, visibility, review status, and revision |
| `application_sources` | Owner-confirmed GitHub identity, inspected commit, declared manifest version, and release tag |
| `application_packages` | Reviewed associations between application IDs and opaque approved package UUIDs |
| `saved_applications` | Unique account and application pairs with save timestamps |
| `app_instances` | Personal shortcuts and managed installations with optional references to an application and package |
| Runtime approval and resource registry | Exact approved image IDs, manifests, and resource ownership, managed by the local agent |

Visibility records whether listing metadata is private or shared with
catalog moderation. Review status tracks draft, review, publication,
rejection, and archive. Public queries require catalog visibility and
published status. A submission explicitly shares its metadata with
moderation. Withdrawing or restoring a listing returns it to private draft.
The publication checks require complete catalog metadata and a distribution
option. Drafts can start with a name and optional metadata.

Public search filters the published set, folds accents including Vietnamese
**đ**, and paginates results. Featured and related queries use the same
published scope. Slugs and first publication times survive edits. Revision
checks keep simultaneous edits and review actions consistent.

Bookmarks use authenticated account and application IDs and are returned
while the listing is published. A bookmark and an installation are
independent. Local storage is consulted only when the Viber explicitly
imports legacy bookmarks for the current profile.

## API and sessions

- Catalog reads use `GET /api/v1/catalog`, `/apps`, and `/apps/{slug}`.
- `/auth` handles local registration, sign-in, preferences, and logout.
- `/manage/apps` is the owner-only Studio API for all authenticated accounts.
  Admin moderation uses `/admin/apps` and the catalog visibility scope.
- `/manage/imports` previews public GitHub metadata and supplied manifests
  for authenticated Studio users. An owner-bound expiring preview ID
  selects the exact report. Saving through `/manage/apps` creates a draft
  or applies explicitly selected fields to an owned listing.
- `/me/saved` and `/me/apps` resolve records from the authenticated owner.
- `/admin` exposes the account directory, categories, aggregate statistics,
  active settings, and operator-restricted runtime information.

Sign-in and sign-up issue expiring, opaque cookies with HttpOnly and strict
same-site behavior. Disabling an account or resetting its password revokes
its sessions. Request origins and a same-origin marker protect writes.
Registration uses the existing password hashing implementation and a
separate rate limit. Public URLs are validated and listing metadata renders
as plain text. Studio previews use the same rendering.

Studio import uses authenticated same-origin POST requests. The GitHub adapter
uses rate-limited, time-bounded reads to `api.github.com` for repository
metadata, the default branch's commit SHA, the root manifest at that SHA,
and release metadata. Reports preserve these observations independently of
listing version and approved image ID. The shared YAML validator accepts
bounded text in memory. [Application identity](APP_IDENTITY.md)
[GitHub contents API](https://docs.github.com/en/rest/repos/contents#get-repository-content)

Opening an instance resolves its destination only for the owner through
`POST /api/v1/me/apps/{id}/open`. It records when the address was issued.
The browser opens a separate hostname without forwarding VibeHub credentials
or a referrer. An administrator's platform role grants aggregate runtime
counts and authorized moderation data. The OS user who can read SQLite or
its backups can read the stored metadata.

## Local runtime

The backend checks the configured operator username, loopback catalog and
request, and instance ownership before dispatching over the private Unix
socket. Runtime approval, Docker access, readiness probes, and lifecycle
actions stay in `backend/runtime_agent`. The agent uses exact approved
images, isolated networks, loopback relays, and dedicated volumes. Each
installation saves a reservation before Docker work so retrying an install
request reuses the reservation.

The catalog resolves approved UUIDs through the application ID. An explicit
legacy slug on an older approval can still resolve a listing and can be
recorded as a durable association in Admin Console. Install requests check
both the package relationship and visibility for the current session.
Unlinked standalone approvals remain selectable in My Apps. Explore uses a
single package snapshot per eligible catalog request to compute availability.
Catalog reads work when that snapshot is unavailable.

The agent optionally accepts candidate review and approval requests from
the same private socket. The Admin API also requires local operator
eligibility. Candidates originate in the agent's private staging records
after a terminal operator validates a local manifest or stages a creator
ZIP with its relay image. The agent checks the review token and immutable
IDs before recording an approval. For a creator build, the API rechecks the
listing scope and staged build while committing the approval reference and
package association together. Publication uses the catalog review flow.
[Runtime security](RUNTIME_SECURITY.md) · [Package approval](PACKAGE_APPROVAL.md)

## Schema upgrades

Online SQLite upgrades create and verify a private, consistent backup before
changing a populated database, then check foreign keys before committing.
Revision `0004_viber_workspaces` maps historical creator roles to Viber,
backfills visibility from publication state, permits a draft without a
category, adds account bookmarks, and preserves managed install request
names independently of display name edits. The upgrade retains existing
primary keys, password hashes, login sessions, listings, preferences, and
runtime references. The demo database has its own upgrade and backup.
[Verification](V04A1_VERIFICATION.md)
