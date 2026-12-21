# Local runtime security

v0.4a is for a trusted single operator on the Mac running Docker Desktop.
Use packages whose source, image, dependencies, and behavior the operator
trusts. The local boundary includes the Mac account, the runtime agent,
Docker Desktop, and the approved images.

## Control and ownership

The web backend calls the agent over a Unix socket. The agent directory has
owner-only access, the socket and token are owner-only, and each request
presents the local token. The control socket has a fixed schema for package
queries, candidate review and approval, and instance operations. The Docker socket is used by the agent
process and stays outside the web server and both application containers.

The web API gates management on the explicitly configured account, the local
catalog, and a loopback request to VibeHub at `127.0.0.1`. Staff roles alone
give no managed permissions. Every operation checks the instance owner.
Public catalog, account-management responses, and runtime request logs omit
private instance configuration and Docker identifiers.

Browser package approval is opt-in on both the web server and the loopback
agent. Package operations in Admin Console also require the Admin role.
Candidate files live in the agent's owner-only runtime directory and come
from the terminal preparation command. The browser supplies an opaque ID,
the matching review token, and explicit confirmation. The agent rechecks
the reviewed manifest and immutable application and relay images before
approval. Candidate requests have no fields for paths, image references,
commands, mounts, environment overrides, or container settings.

For tracked creator builds, the web backend reads public GitHub workflow and
artifact metadata at the saved commit. The operator downloads the ZIP and
stages it from the Mac terminal. The terminal checks the ZIP digest and image
metadata. Adding a reviewed relay image creates a browser candidate pinned to
the listing, commit and artifact. On approval, the web API checks the current
candidate and listing scope before and after the agent's image review. It
commits the approval reference and listing association together. If the link
is interrupted, the recorded image approval stays unavailable for installs
until the same current candidate is confirmed and linked. The Admin Console
queues candidates for owned or catalog-shared listings. Terminal approval is
also available. Install requests resolve the selected package by its durable
application association or the legacy approved slug. The catalog stores
package UUID references and the agent retains executable package authority.

The agent checks its records, generated names, image IDs, and Docker labels
before acting. It uses dedicated local named volumes and exact container
resources. Container options impose non-root users, no new privileges,
dropped capabilities, read-only roots, and CPU, memory, and PID limits.
The agent supplies no user-controlled commands, mounts, or environment
values. The approved app starts with its image's original entrypoint and
command. The relay runs a fixed VibeHub TCP forwarder in the reviewed Python
base. Anyone who can use the Mac account's Docker socket can act directly on
Docker resources.

## Browser access and egress

An application attaches only to its per-instance internal IPv4 bridge in
Docker's isolated gateway mode. It has no published ports or external DNS
resolver configured. The trusted relay connects that bridge to a separate
ingress bridge. Its one fixed target is the application's current IPv4
address and approved TCP port. Its forwarding code binds to the ingress
interface inside the relay, and IP forwarding is disabled in the relay
namespace. The only host publication is `127.0.0.1:<port>`. Docker Desktop
29.5.2 did not publish ports for an internal-only container in local probes.
[Docker port publishing](https://docs.docker.com/engine/network/port-publishing/) ·
[Docker internal bridge networks](https://docs.docker.com/reference/cli/docker/network/create/#network-internal-mode---internal)

The readiness probe goes through the recorded loopback port after the agent
checks Docker's actual binding. It issues one HTTP GET to the manifest's
validated path and expects 2xx. The browser opens the app on `localhost`
while the Hub uses `127.0.0.1`. The launcher keeps host-scoped Hub cookies
off that application hostname. Loopback ports still accept connections from
other processes and potentially other users on this Mac.

Inventory has no application login. A client reaching its HTTP endpoint can
read, modify, and export its data. My Apps login authorizes management and
opening the shortcut. Keep these endpoints off LAN, Tailscale, and public
reverse proxies. The authenticated gateway planned for v0.4b owns protected
application access. The v0.4a boundaries target the standard local Docker
Desktop setup and trusted packages.
