# Roadmap

## v0.1 · Local catalog

Search, filters, public listing pages, browser bookmarks, and administrative
review. App source and releases stay with their authors.

## v0.2 · Personal launcher

Owner-scoped shortcuts for independently running apps, with pinning and
launch history.

## v0.3 · Inventory compatibility

Inventory 1.2.0 implements the draft manifest and runs as independent ARM64
containers on Docker Desktop.

## v0.4a · Local managed runtime

One configured operator approves exact local images and manages independent
installations through the runtime agent. Each copy has its own retained data
volume and loopback browser ingress.

## v0.4a.1 · Product structure and user experience

Guest, Viber, and Admin experiences, self-registration, clear navigation,
account bookmarks, Studio, and a separate Admin Console. The current local
runtime remains available through My Apps, eligible Explore listings, and
Studio.

## v0.4a.2 · Creator integration

Studio previews public GitHub metadata and local manifests for private apps.
Compatibility reports separate manifest checks from local image and runtime
verification. Creators can copy a report or integration prompt and save the
reviewed metadata as a private draft. [Studio](STUDIO.md)

## v0.4a.3 · Distribution and installation

Studio recognizes owned applications by repository identity, preserves
inspections, and supports source-only publishing. The operator can associate
approved packages in the Admin Console, optionally approve locally prepared
candidates there, and install independent copies from Studio or Explore.
Creator builds can also follow the commit-pinned GitHub Actions handoff.
[Distribution](APP_DISTRIBUTION.md)

## v0.4a.4 · Application compatibility

Exercise a second independently developed app, document a reusable
compatibility contract, and narrow the legacy Inventory compatibility path.

## v0.4b · Authenticated application gateway

Protect the full installed app origin, including APIs, media, and downloads,
with VibeHub authentication and per-instance authorization.

## v0.4c · Published revisions and recovery

Keep the live approved listing available while its next revision is edited
and reviewed. Improve backup, restore, and installation recovery.

## v0.5 · Remote package distribution

Define package provenance, rights, and approved image retrieval. Support
reviewed upgrades and rollbacks.

## v0.6 · Multi-user managed hosting

Validate tenant isolation and recovery, then add quotas and resource
management for independent users.

## v0.7 · Trusted friends beta

Test everyday discovery, contribution, installation, and recovery with a
small invited group.

## Future

AI-assisted customization, public release, payments, donations, and creator
incentives.
