# v0.4a verification

The local verification used Docker Desktop Engine **29.5.2**, Linux ARM64,
and Inventory **1.2.0** from the sibling checkout's actual `vibehub.yaml`.
The existing `inventory-vibehub-test:local` tag resolved to image
`sha256:c4ac9a4d3f86a1a1d68f45eb30b0671333e57226fb551d8170651cc44b8ac32a`.
The image declares UID/GID 10001 and port 8787. It became ready on
`/api/health` with an independent `/data` volume for each test instance.

## Results

| Command | Result |
| --- | --- |
| `make test` | 63 passed, with the opt-in Docker test skipped in this command |
| `make build` | Type-checking and production bundle passed |
| `make test-browser` | Four catalog, staff, and external shortcut flows passed with Docker integration disabled |
| `VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test-browser` | Five passed, including the real managed Inventory flow |
| `make test-runtime` | Real Inventory API and lifecycle integration passed |

Playwright used the installed Chromium via `VIBEHUB_BROWSER_EXECUTABLE`.
The backend socket test ran with permission to bind a private Unix socket.

- **Website workflow.** The operator installed Inventory A, added a fictional
  item in its own tab, stopped, started and restarted it, and opened the
  same item afterward. Inventory B opened empty on a different local port.
  The test sampled resource usage and removed B through the browser. It also
  checked layout widths at 375, 768, and 1440 pixels.
- **Storage and lifecycle.** The Docker integration verified different
  volume names, persistence across recreation and missing-container
  recovery, genuine stopped and unhealthy states, port conflict handling,
  retained storage after removal, and reconciliation after constructing a
  new web app and agent from the same state. Docker unavailability was
  exercised with an isolated agent pointed at an absent socket.
- **Approval and ownership.** Validation accepted Inventory's reviewed
  profile and rejected invalid manifests. The API denied unapproved package
  IDs, arbitrary install inputs, and lifecycle access by another user,
  creator, or admin. Concurrent duplicate requests shared one reservation.
  The agent rejected an unrelated test container occupying a generated name
  and verified its socket token and permissions.
- **Network boundary.** The app had no published port and an IPv4 connection
  to the test destination failed with `ENETUNREACH` inside its isolated
  network. A separate CLI smoke test verified the existing image approval,
  Unix-socket agent, readiness and stats, and a real relay binding. The
  relay accepted loopback TCP and rejected TCP on both detected LAN addresses
  and the detected tailnet address on this Mac.
- **Preservation.** Backups and migrations verified every preexisting row
  in temporary copies of the current local and demo SQLite databases. The
  source files had the same digests afterward. The schema regression also
  exercised an existing login session, listing, and pinned connection.
  Browser bookmarks continued to work at the same test origin.
- **Existing Inventory.** The sibling checkout was read-only. The standalone
  listener kept the same LaunchAgent PID, and the preexisting Inventory
  Compose containers kept their IDs, start times, and volume attachments.
  The test suites removed their own fresh labeled resources after verification.

## Scope

This run covers the Mac's native ARM64 engine and one trusted local
operator. The checked Inventory image uses direct loopback browser access.
Protected application access, untrusted tenant isolation, image upgrades,
and package distribution are later milestones. The production catalog's
migration runs when the operator next runs local setup.

[Local runtime setup](LOCAL_RUNTIME.md) · [Runtime security](RUNTIME_SECURITY.md)
