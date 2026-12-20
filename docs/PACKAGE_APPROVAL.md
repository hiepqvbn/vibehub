# Approve a local package

Package approval gives the configured local operator an **Install** action
for a reviewed image. It is separate from publishing a catalog listing.
Approve from the Mac terminal after reviewing the application, its image,
and the manifest's storage, network, and authentication requirements.

## Validate and register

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

Use `--catalog-slug` to link the approval to a Studio listing owned by the
configured operator or a published catalog page. Standalone approvals
appear under **My Apps → Add App → Install from Studio → Available
packages**. Keep the production catalog limited to reviewed listings with
working links.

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
