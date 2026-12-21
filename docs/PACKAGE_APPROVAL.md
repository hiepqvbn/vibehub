# Approve a local package

Package approval gives the configured local operator an **Install** action
for a reviewed image. Publication has its own review. Review the manifest's
storage, network, and authentication requirements alongside both exact
local images.

## Associate an existing approval

Open **Admin Console → Packages** as the configured loopback operator with
the Admin role. Inspect the approved package, select an application, confirm
the relationship, and choose **Associate package**. You can select one of
your own active Studio listings or a listing already shared for moderation.
A package UUID has one association. An application can link several
approved versions. Existing slug links remain usable and can be confirmed in
the console. [Application identity](APP_IDENTITY.md)

## Enable browser approval

Set `VIBEHUB_RUNTIME_GUI_APPROVAL=true` in the ignored `.env` on the Mac and
restart VibeHub and the runtime agent. Sign in to the loopback-only catalog
at `127.0.0.1` as the configured operator with the Admin role. The agent
reads candidates from its private runtime directory. The terminal still
handles local files and image references.

## Prepare a local image for browser approval

Make the reviewed app and Python relay images available in Docker. Prepare
the candidate from the terminal.

```sh
cd backend
../.venv/bin/python -m runtime_agent prepare-package /path/to/vibehub.yaml \
  --image notebook:reviewed \
  --relay-base your-reviewed-python-base:local \
  --profile local
```

Open **Admin Console → Packages → Review prepared package**. Check the
manifest, app version, architecture, permissions, and exact local image
IDs. Confirm the review and select **Approve package**. The agent compares
the reviewed candidate, checks both images again by immutable ID, and saves
the approval. Changes require a new review. Then associate the package
under **Approved packages**. The agent only inspects images during
preparation and approval.

## Stage and approve a creator build

1. Open the listing's **Package review** in Studio and choose **Refresh
   build**. Download the original ZIP for the local Docker architecture
   from the successful GitHub Actions run.
2. Expand **Prepare for browser review** and copy the command. Use the
   listing's slug, the downloaded ZIP and a reviewed relay image already
   available on the local engine. Run it from VibeHub's `backend/` directory.

   ```sh
   ../.venv/bin/python -m runtime_agent stage-package my-notebook \
     "/path/to/vibehub-arm64.zip" --relay-base your-reviewed-python-base:local
   ```

3. Open **Admin Console → Packages → Review prepared build**. Confirm the
   listing, repository, pinned commit, artifact digest, manifest, runtime
   permissions and both immutable image IDs. Select **Approve for this
   listing**. Approval links the package UUID to that listing. When you can
   install it, choose **Install privately**.

Staging compares the original ZIP with the recorded artifact digest. It
checks the image source, commit, manifest digest and architecture, then
loads the single untagged image and checks local image metadata. The
candidate pins the relay ID at preparation. Approving rechecks both images
and the current staged build. Installing is a separate action with its own
readiness check.

If the tracked commit or preparation changes, refresh Packages and review the
current candidate. If an approval was interrupted, retry it from the same
candidate while its build remains current. Older approvals and installations
keep their original images and volumes.

### Use the terminal for both steps

Use the same download and stage the ZIP without a relay argument.

```sh
../.venv/bin/python -m runtime_agent stage-package my-notebook /path/to/vibehub-arm64.zip
```

Review the creator's workflow and source, the pinned manifest, and the local
image. Approve the exact local ID shown by staging and use a reviewed local
Python relay base.

```sh
../.venv/bin/python -m runtime_agent approve-staged-package my-notebook \
  --image sha256:EXACT_STAGED_ID \
  --relay-base your-reviewed-python-base:local --approve
```

This command records the package approval and listing association.

## Validate and register a standalone image

From `backend/`, validate the manifest by itself.

```sh
../.venv/bin/python -m runtime_agent validate-manifest /path/to/vibehub.yaml
```

Validation parses YAML and checks the versioned contract. Add
`--profile inventory-v03` to check the draft Inventory profile, or
`--profile local` to check the native loopback policy. Validation needs
neither the agent nor Docker.

To register a compatible local package, run the following with your
reviewed image references.

```sh
../.venv/bin/python -m runtime_agent approve-package /path/to/vibehub.yaml \
  --image notebook:reviewed \
  --relay-base your-reviewed-python-base:local \
  --profile local --approve
```

Approval reads the images already present on the local engine and resolves
their tags to immutable SHA-256 image IDs. It checks platform, the app user
and port, and compatibility with the declared default storage and
configuration. The relay base must supply Python 3.11 or newer at
`/usr/local/bin/python` for its fixed forwarding program and have no declared
volumes. The Inventory image supplies this interpreter for the v0.3 profile.
Approval itself only inspects image metadata.

The registry keeps the validated manifest, image IDs, architecture, approval
time and status, and optional catalog slug in the private runtime directory.
Repeating an exact approval returns the same package record. A tag pointing
to a different image requires a new explicit approval. Existing installations
keep their original approval. If Docker loses the reviewed image, restore an
archive of that exact image ID to make the original package usable again.
The registry never pulls or builds an image. The web install request only
selects an approved package and supplies an optional display name.

Use **Admin Console → Packages** to associate new approvals. The terminal
option `--catalog-slug` remains available for legacy workflows. An approved
unlinked standalone package appears under **Available packages** in My Apps.

## Review the application contract

- Verify the reviewed image starts as a numeric non-root user and can write
  to each declared mount. It should be able to boot and run offline.
- Verify its HTTP readiness path after a fresh boot and with existing data.
  Review the behavior of a second independent instance before relying on it.
- Declare `authentication.mode: none` when the app has no login. The draft
  Inventory exception is limited to the explicit `inventory-v03` profile.
- Keep credentials out of the manifest and image defaults. This runtime
  supports defaults already configured in the image and named storage.

Repository URLs, license declarations, and measured resource estimates
are optional for private local testing. Obtain explicit usage rights from
the creator before future public distribution or commercial hosting.
Keep the image and application source with their creator.
[Manifest specification](VIBEHUB_APP_SPEC.md)
