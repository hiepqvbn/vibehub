# VibeHub development instructions

- Keep VibeHub local by default. Ask before public deployment or changes to
  external resources. Leave adjacent projects and their data alone.
- Prioritize finding, understanding, and using apps for everyday problems.
  Keep creation and review flows subordinate to public discovery.
- Keep the modular monolith small. Put HTTP adapters under `backend/app/api`,
  business rules in services, and data access in SQLAlchemy. Use Alembic for
  schema changes and version routes under `/api/v1`.
- Centralize browser requests and API types in `frontend/src/api`. Use typed
  props, keep shared user-facing labels in `copy.ts`, and build accessible
  components that work at iPhone, tablet, and desktop widths.
- Enforce authorization on the backend. Keep credentials and local databases
  out of Git. Validate URLs, render metadata as plain text, and keep app source
  and releases in their creator repositories.
- Scope every My Apps operation to the authenticated owner, including for
  admins. Keep private instance fields out of the catalog, account management,
  and application logs. Open external apps through the browser. Keep URL
  fetching, process execution, and lifecycle management out of the backend.
- Back up populated SQLite databases before migrations and verify preservation
  of existing accounts, sessions, and listings across schema upgrades.
- Only publish real listings with reviewed metadata and working links.
  Never introduce fake engagement or placeholder production content.
  Explicitly seed fictional examples into the separate demo database.
- Run `make test` and `make build` before handing off a change. Use
  `make test-browser` for changes to public or staff workflows. Add a focused
  regression test when existing coverage leaves a changed behavior unverified.
- Review upstream licenses and preserve attribution before reusing code,
  data, fonts, or assets. Record substantial reuse decisions in
  `docs/REUSE.md`.
