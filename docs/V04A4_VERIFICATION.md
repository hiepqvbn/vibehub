# v0.4a.4 verification

## Results on the ARM64 Mac

| Check | Result |
| --- | --- |
| `make test` | 109 passed. Three Docker cases and one private socket case skipped in the sandbox and passed in their separate runs below. |
| `make build` | TypeScript and production bundle passed. |
| `make test-browser` | Eight Chromium scenarios passed with the reviewed Inventory image and live public Inventory import enabled. Creator workflow responses and ZIP metadata used fixtures. |
| `make test-runtime` | Three passed with temporary databases, runtime directories and labeled Docker resources. Counter Journal used the standard Python relay image. The legacy Inventory tests covered approval and independent retained storage. |
| Private Unix socket | The temporary socket authorization case passed outside the filesystem sandbox. |
| Local AMD64 build | The creator workflow build step exported and inspected a Linux AMD64 fixture image. Managed runtime and persistence were exercised on ARM64. |

Counter Journal used the generic manifest, port `7419`, `/readyz` and its
own journal volume. The test staged the commit’s ZIP, rejected approval with
a different image reference, approved the exact image, and associated it
with the temporary listing. It opened two private copies and verified
independent data, restart and persisted data after recreation. Tracking and
staging a second revision left the first approval and its copies available.

HipInventory and standalone Inventory returned HTTP 200 before and after
testing. The existing Inventory container IDs, start times and mounts matched.
Both existing catalog database files kept their sizes, modification times
and inodes. This release requires zero schema migrations. The fixture’s
containers, volumes, networks and image outputs were cleaned up, and the
public base images remain in the local Docker cache.

## Manual browser check

From the VibeHub checkout, start a loopback catalog with a temporary database
and spare ports. Use a private browser window so the test sign-in has its own
cookie store. The runtime is disabled in this catalog.

```sh
vibehub_check_dir=$(mktemp -d /tmp/vibehub-creator-check.XXXXXX)
VIBEHUB_PROFILE=local VIBEHUB_LAN_IP= \
VIBEHUB_RUNTIME_OPERATOR= VIBEHUB_RUNTIME_GUI_APPROVAL=false \
VIBEHUB_SELF_REGISTRATION=true VIBEHUB_PASSWORD_MIN_LENGTH=12 \
VIBEHUB_DATA_DIR="$vibehub_check_dir" \
VIBEHUB_DATABASE_URL="sqlite+pysqlite:///$vibehub_check_dir/catalog.sqlite3" \
VIBEHUB_VITE_CACHE_DIR="$vibehub_check_dir/vite-cache" \
VIBEHUB_FRONTEND_PORT=5179 VIBEHUB_BACKEND_PORT=8809 make dev
```

1. Navigate to `http://127.0.0.1:5179/studio/import` and sign up with a
   disposable Viber account. Choose **Local manifest**, paste
   `spec_version: "0.1"`, and choose **Inspect manifest**. Expect **Changes
   needed** with missing field details. Choose **Copy integration prompt**
   and verify the clipboard includes the findings and the workflow template.
2. Choose **Choose manifest file** and select the fixture at
   `backend/tests/fixtures/counter-journal/vibehub.yaml`. Choose **Inspect
   manifest**. Expect **Manifest ready for review**. Open **Runtime
   compatibility** to see port `7419`, `/readyz` and `/var/journal/entries`.
   Open **Verification** and check that approval, image, installation,
   health and persistence show **Not verified**. Repeat at an iPhone-sized
   viewport and at desktop width.
3. Choose **Review draft** and **Save draft**. The fixture appears in the
   owner’s Studio. Keep it private in the temporary catalog. A second Viber
   account has its own Studio and sees none of the first account’s drafts.
4. Start another import with the public Inventory GitHub source and the
   default **Local runtime** profile. Choose **Preview GitHub import** and
   inspect the network finding. Under **Advanced options**, choose
   **Reviewed Inventory 1.2.0**, then preview again. Expand **Application
   information** to see the pinned commit. Review the GitHub link and the
   independent build-file findings. A source listing can still be saved
   for an app whose hosting check needs changes.
5. For a real app with a completed creator workflow, open its existing
   listing, choose **Check compatibility → Preview GitHub import**, inspect
   the pinned revision, and choose **Track this commit**. Choose **Refresh
   build** under **Package review** and open the run and matching ZIP link.
   For installation testing use an isolated operator catalog and the
   [staging and approval steps](PACKAGE_APPROVAL.md#stage-and-approve-a-creator-build).
   In the listing, choose **Install privately**, enter a unique name, confirm
   and choose **Open** when the app is ready. Use **My Apps → Actions →
   Instance details** to inspect the running copy.

Stop the temporary dev server with Ctrl+C when finished. The catalog lives
in the directory printed by `printf '%s\n' "$vibehub_check_dir"`.

## Verification boundaries

The Docker suite runs the actual creator workflow’s build step on a local
commit and uses fixture responses for GitHub’s run and artifact APIs. Real
Docker images, exact-image terminal approval, listing association, HTTP
readiness, restart, independent volumes and recreation run in the disposable
environment. The browser’s Inventory import reads the real public repository
when the opt-in GitHub check is enabled. A creator-owned hosted GitHub
Actions run and installation on a Linux AMD64 engine require separate
verification.
