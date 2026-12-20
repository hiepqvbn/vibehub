# Roadmap

## v0.1 · Local catalog

Search, filters, published app pages, and device-local bookmarks. Invited
creators prepare listings and administrators review what appears in the
catalog. Source code and releases stay with their creators.

## v0.2 · External application launcher

My Apps saves owner-scoped shortcuts for independently running applications,
with pinning and launch history.

## v0.3 · Inventory packaging compatibility experiment

Inventory 1.2.0 implements the draft manifest and runs as separate ARM64
containers with independent storage on Docker Desktop.

## v0.4a · Local approved container runtime

The local operator approves exact images, starts fresh instances from My
Apps, and manages lifecycle and storage through the local agent. Inventory's
browser endpoint is loopback-only.

## v0.4b · Authenticated application gateway

Authorize access to the full app origin, including API, media, and downloads.
Keep app backends behind the gateway.

## v0.5 · Simplified package distribution and installation

Define creator rights, package provenance, distribution, and reviewed upgrade
and rollback workflows.

## v0.6 · Multi-user hosting validation

Evaluate tenant isolation, resource accounting, recovery, and support for
independent users before expanding hosting.
