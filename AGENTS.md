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
- Use Guest for visitors, Viber for the authenticated `user` role, and Admin
  for `admin`. Every active account can use Studio. Scope Studio to its owner
  and moderation to explicitly shared catalog listings. Keep interface
  switching independent of authorization and runtime eligibility.
- Self-registration creates Viber accounts. Reserve the configured operator
  username for terminal provisioning. Scope Saved to its owner and import
  legacy browser bookmarks only after that account explicitly opts in.
- Keep Studio imports as previews until the owner saves a private draft.
  Read public GitHub metadata through fixed HTTPS API paths. Inspect private
  manifests from supplied text, use the shared validator, and distinguish
  manifest findings from image approval and verified runtime behavior.
- Scope every My Apps operation to the authenticated owner, including for
  admins. Keep private instance fields out of the catalog, account management,
  and application logs. Open apps through the browser on a separate hostname.
  The web backend may send typed requests to the local agent over its private
  Unix socket. Keep readiness probes, Docker access, process execution, and
  lifecycle management inside the agent.
- Enable managed hosting only for the configured local operator and a
  loopback-only local catalog. Approve exact local image IDs in the terminal.
  Keep app networks isolated, browser ingress bound to loopback, and instance
  storage separate. Retain volumes during failure recovery, replacement, and
  removal. Use fresh labeled test resources for Docker verification.
- Back up populated SQLite databases before migrations and verify preservation
  of accounts, sessions, listings, preferences, and installation references.
- Only publish real listings with reviewed metadata and working links.
  Never introduce fake engagement or placeholder production content.
  Explicitly seed fictional examples into the separate demo database.
- Run `make test` and `make build` before handing off a change. Use
  `make test-browser` for changes to public or staff workflows. Add a focused
  regression test when existing coverage leaves a changed behavior unverified.
- Review upstream licenses and preserve attribution before reusing code,
  data, fonts, or assets. Record substantial reuse decisions in
  `docs/REUSE.md`.
