# Local managed runtime

VibeHub v0.4a installs reviewed local container packages for one configured
operator. Each installation gets its own named volumes, isolated app network,
and loopback port. The catalog and external shortcuts also work with Docker
and the runtime agent turned off.

## Install your first Inventory instance

Start Docker Desktop on the Mac. The local runtime uses Docker Engine 28 or
newer with Linux containers. The Inventory 1.2.0 package requires an ARM64
engine and the existing `inventory-vibehub-test:local` image.

1. From the VibeHub checkout, prepare the catalog and agent dependencies.
   Run `make create-admin` if this is your first VibeHub setup and you need
   an account. `make setup` applies catalog migrations and backs up a
   populated SQLite catalog first.

   ```sh
   make setup
   make setup-runtime
   ```

2. Review and approve the local Inventory package from the sibling checkout.
   The same local image supplies the Python interpreter for the fixed relay.
   The approval command prints both immutable image IDs. The optional
   `--catalog-slug inventory` provides the legacy listing link. Use the Admin
   Console to associate the approval by application ID. An existing Inventory
   approval can be reused directly in the console.

   ```sh
   cd backend
   ../.venv/bin/python -m runtime_agent validate-manifest \
     ../../inventory_man/vibehub.yaml --profile inventory-v03
   ../.venv/bin/python -m runtime_agent approve-package \
     ../../inventory_man/vibehub.yaml \
     --image inventory-vibehub-test:local \
     --relay-base inventory-vibehub-test:local \
     --profile inventory-v03 --catalog-slug inventory --approve
   cd ..
   ```

3. Run `make runtime-agent` in a terminal. In a second terminal, from the
   VibeHub checkout, check the agent and start the web app. Replace
   `your-username` with your existing VibeHub username. The empty LAN setting
   makes this session loopback-only.

   ```sh
   make runtime-status
   VIBEHUB_LAN_IP= VIBEHUB_RUNTIME_OPERATOR=your-username make dev
   ```

4. Open [VibeHub on this Mac](http://127.0.0.1:5175) and sign in with that
   account. Open **My Apps → Add App → Install from Studio → Available
   packages** and choose **Install** on Inventory. An eligible Studio listing
   also offers **Install privately**. Enter an optional name and confirm.
   When the launcher shows **Running**, choose **Open** to use it.
5. In a test installation, add a fictional item. Use **Stop** or **Restart**
   from the three-dot menu and **Start** from the card. Open the app again
   and check the item. Install Inventory again with a second name to get
   an empty instance with separate storage.

Use the address printed by `make dev` if you use a custom frontend port.
The managed app opens on `localhost` and VibeHub stays on `127.0.0.1` to keep
browser cookies on separate hostnames. Inventory has no sign-in of its own.
Other users and processes on the Mac may reach loopback endpoints.
[Runtime security](RUNTIME_SECURITY.md)

## Status and recovery

| What My Apps shows | What you can do |
| --- | --- |
| Runtime unavailable | Start the agent and Docker Desktop, then select **Refresh status** |
| Package unavailable | Read the message beside the package. Restore the approved local image or use a compatible engine |
| Stopped | Choose **Start** |
| Unhealthy | Wait for readiness or choose **Restart** and check the result |
| Missing container | Choose **Start** to recreate it using its original volume and port |
| Assigned port busy | Free the reported installation's assigned port through its current owner, then choose **Start** |
| Missing storage | Restore the original volume before retrying. The runtime refuses to replace missing registered storage with an empty volume |

The agent waits up to about 25 seconds for the application to be ready after
starting the containers. Running status comes from Docker inspection and the
HTTP health check. **Refresh status** observes the current state after agent,
VibeHub, or Docker restarts. The agent records the requested state and leaves
the next lifecycle action to the operator if Docker returns in a different
state. Existing running containers can continue while VibeHub or the agent
is stopped.

Custom development settings belong in the ignored `.env` file. Set
`VIBEHUB_RUNTIME_PORT_START` and `VIBEHUB_RUNTIME_PORT_END` to select a range.
The default is 19000–19999. Use a range disjoint from other listeners.
The runtime reserves an instance's port even while it is stopped and excludes
5175, 8800, 8787, 18787, 18788, and the configured Hub ports. An alternate
local Docker socket can be set with `VIBEHUB_RUNTIME_DOCKER_SOCKET`. Keep
`VIBEHUB_DATA_DIR` short enough for a macOS Unix socket path and use the same
data directory for both processes.

## Storage and resource use

**Recreate container** keeps the installation and its volume. **Remove
instance** removes the runtime containers, networks, and card, and retains the
volume. A new install always gets fresh storage. To keep a working
installation linked to its data, use **Stop** or **Recreate container**. Export
an Inventory backup from its **Settings** before removal if you need to
import the data elsewhere. This milestone retains volume ownership records in
`data/runtime` and provides no import, reattach, or delete-volume command.

The app gets one CPU core, 512 MiB of RAM, a 128 PID limit, and a 64 MiB
temporary filesystem. Its relay gets one quarter of a CPU core, 64 MiB of
RAM, and a 32 PID limit. Both containers use read-only roots. Only the app
has persistent mounts.

**Actions → Advanced information → Measure resource usage** samples Docker's
actual CPU, memory usage, and time since the app container started. Image
size is disk space for image layers, which copies can share. Runtime memory
is RAM Docker reports for the current app container. Persistent storage is
the separate volume's disk use and can grow independently. The agent samples
CPU, runtime memory, and uptime. Volume usage and time-series metrics are
outside this milestone.

## Run the verification suites

```sh
make test
make build
make test-browser
make test-runtime
VIBEHUB_TEST_IMAGE=inventory-vibehub-test:local make test-browser
```

`make test-runtime` defaults to the Inventory development image. Both live
suites accept `VIBEHUB_TEST_INVENTORY_MANIFEST` for a different local path.
They use a temporary catalog, a private agent directory, fresh test volumes,
and spare ports. At cleanup they remove their own test resources.

`make test-runtime` also builds a disposable Git repository with the creator
workflow's build step. It simulates GitHub's metadata responses, stages the
ZIP with a reviewed relay, and exercises the browser approval API through the
private agent socket. It verifies exact-image approval, listing association,
terminal fallback and two independent copies on the real Docker engine.
[Verification record](V04A_VERIFICATION.md)
