# Creator integration guide

VibeHub helps people discover useful apps and can install reviewed Linux
containers privately for the configured operator on a Mac. The generic
contract works with a containerized HTTP app regardless of its language or
framework. [App Specification 0.1](VIBEHUB_APP_SPEC.md)

## Share your app now

Open **Studio → Import application** and preview your public GitHub
repository. Choose **Review draft** or update the listing you already own.
Complete the overview, problem, category, privacy details, version, license,
platforms and distribution links. A GitHub source link is sufficient.
Downloads, a hosted app URL and a self-hosting guide are also supported.
Select **Save draft**, then **Submit for review** when the listing is ready.
Managed hosting has its own review and can be added later. [Studio](STUDIO.md)

## Prepare for a managed install

1. Choose **Check compatibility** on an existing listing, or preview the
   repository from **Import application**. For a private app, choose
   **Local manifest** and upload or paste `vibehub.yaml`. Studio reads public
   repository paths at the exact commit it shows under **Application information**.
2. Review the suggested next action. Expand **Build readiness** to see
   recipe, workflow and artifact checks. Expand **Runtime compatibility** to
   see whether the declared port, health path, storage, configuration, network
   and login fit local hosting. **Verification** covers approval and evidence
   from reviewed images or installations. The browser also shows an
   existing installation’s live status in My Apps.
3. Select **Copy integration prompt**. Paste it into a new Codex conversation
   in your application's checkout. The prompt carries the compatibility
   findings, the specification and the workflow template. It also works
   before you add a manifest. Review the edits and run the app's normal
   tests before committing changes.
4. Add a root `vibehub.yaml`. Preserve an existing stable `app.id` and declare
   the version you intend to package. Containerize the existing HTTP app
   with a small readiness route, a numeric non-root user and group,
   configurable data directories, and defaults that match the declared
   mounts and port. Check that the app works with a read-only root and denied
   egress. Put personal databases and credentials outside the build context
   and exclude them from Git and Docker inputs.
5. Run manifest validation and build on each architecture you intend to
   declare. Use a disposable database or volume for standalone, readiness,
   restart and recreation tests. See the [runtime requirements](VIBEHUB_APP_SPEC.md#runtime-requirements).

## Build on GitHub and request review

1. Copy the [creator workflow template](creator-ci/vibehub-package.yml) to
   `.github/workflows/vibehub-package.yml` in your app repository. Declare
   `package.build.context` and `package.build.dockerfile` relative to the
   root. Use `.` for the root context. The workflow builds the triggering
   commit and creates `vibehub-arm64` or `vibehub-amd64` ZIPs for the
   architectures in the manifest. It uses standard Linux runners and
   read-only repository permissions. [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
2. Push the integration commit to the default branch or run the registered
   workflow for that ref in GitHub Actions. Open the run’s failed job if the
   build stops. Check the first error and any artifact upload messages.
   Recheck after pushing a fix. A completed run needs an unexpired ZIP
   with the expected name and digest for the operator’s architecture.
3. Reopen the listing’s **Check compatibility** and choose
   **Preview GitHub import**. Confirm the source commit and app version,
   then choose **Track this commit** to save the report and follow that
   revision. You can save an inspection alone with **Update existing application**.
   Use **Refresh build** under **Package review** to update the results as
   the run completes. Existing approvals and copies keep their own versions.
4. Give the Mac operator the listing and ZIP for the local engine. Sign in
   to GitHub to download the ZIP from **Package review**. Under
   **Mac terminal commands**, use `stage-package` to inspect the handed-off
   artifact and `approve-staged-package` to approve the exact local image.
   The terminal verifies the artifact matches the tracked commit and
   manifest. The operator should review the app and the image before
   approval. [Package approval](PACKAGE_APPROVAL.md#stage-and-approve-a-creator-build)
5. On the loopback catalog, use **Install privately** as the eligible
   operator. Give the copy a name, check readiness, then choose **Open**.
   Add a second disposable copy, write and read sample data, and verify
   storage after restart and recreation. Use the listing’s ordinary review
   process if you also want the app published in the catalog.

For private apps or locally built images, an operator can instead review and
approve an exact local image with `approve-package` or optionally use the
prepared-candidate flow. An Admin who is also the configured operator can
associate that package with the appropriate listing under **Admin Console →
Packages**. [Approve a local image](PACKAGE_APPROVAL.md)

## Examples

### Counter Journal · Node.js, creator CI

The [test fixture](../backend/tests/fixtures/counter-journal/) has a complete
manifest, Dockerfile and Node.js server with no framework dependencies. Docker
builds from `service/` using `container/Journal.Dockerfile`. The app serves
port `7419`, probes `/readyz`, and writes through `JOURNAL_DATA_DIR` to
`/var/journal/entries` as user and group `10021`. Its `PUT /entry` and
`GET /entry` routes test retained data. Use it as a code example in a
throwaway checkout or test catalog.

### Reading List · Python HTTP app, reviewed local image

Suppose your Flask app already has its own login and listens on port `9050`
with a public readiness route at `/status/ready`. Package it in a Dockerfile
that sets `ENV READING_DATA_DIR=/srv/reading-data`, creates that writable
path, sets a numeric non-root `USER`, and exposes `9050/tcp`. Set your
existing server to bind `0.0.0.0:9050` in the image. Here is an example
manifest for a locally built image.

```yaml
spec_version: "0.1"
app:
  id: org.example.reading-list
  name: Reading List
  version: "1.0.0"
  description: Keep books to read in a private list.
package:
  architectures: [arm64]
  image: reading-list:1.0.0
http:
  internal_port: 9050
  health_path: /status/ready
storage:
  - name: books
    path: /srv/reading-data
    config_key: READING_DATA_DIR
configuration:
  - key: READING_DATA_DIR
    required: true
network:
  ingress: loopback
  egress: deny
authentication:
  mode: standalone
capabilities: [health]
```

Build from the app repository root, then inspect the image before using the
operator’s local approval path. Switch `package.image` to `package.build`
and add the template if you want creator CI.

```sh
docker buildx build --load --platform linux/arm64 -t reading-list:1.0.0 .
docker image inspect reading-list:1.0.0 --format '{{.Id}} {{.Architecture}} {{.Config.User}} {{json .Config.ExposedPorts}}'
```

## Current boundaries

Managed hosting needs a trusted, reviewed image, the configured Mac operator,
a loopback-only catalog and Docker Desktop. Apps that need outbound networking,
secret injection, extra services, privileged mode or an authenticated VibeHub
gateway should use their standalone or external distribution paths. The
operator reviews and approves images explicitly. Studio reads GitHub
metadata without cloning or running creator code. Backups, upgrades and data
migration need the app’s instructions and separate operator action.
[Runtime security](RUNTIME_SECURITY.md)

## Migrate Inventory to the generic profile

1. In a future Inventory release, preserve the app ID and review the
   existing configurable storage and HTTP settings. Keep compatible data
   layout and standalone behavior. Set ingress to `loopback` and keep egress
   `deny`. Declare `none` while this version has no app login.
2. Bump the version, add the creator workflow if desired and validate the
   manifest under `local`. Declare each architecture after a build and test.
3. Review and approve a new image for the same listing. Verify a fresh
   disposable copy and, separately, restore and read a backup of test data.
   The existing legacy package and installation continue using their
   original profile. Plan and back up any personal data transfer before
   changing an existing deployment.
