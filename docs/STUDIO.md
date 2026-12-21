# VibeHub Studio

Studio is the personal listing workspace for every Viber, including an Admin
using Viber View. The application list and every edit or preview use the
signed-in account's ownership scope.

## Create and preview

Choose **Create application**. A private draft needs an app name. Add
optional links to the live website, GitHub repository and releases,
documentation, and self-hosting guide. **Import listing metadata** also
accepts pasted JSON listing fields, such as the following.

```json
{
  "name": "My application",
  "links": { "repository": "https://github.com/your-account/your-repository" }
}
```

VibeHub validates the fields and saves them to your private draft. Repository
links point to the creator's source.

## Import an existing app

1. Open **Studio → Import application**. Choose **Public GitHub repository**
   and paste its root GitHub URL, or choose **Local manifest** and upload or
   paste `vibehub.yaml`. Use the local option for private repositories. It
   accepts UTF-8 YAML up to 64 KiB.
2. Choose **Preview GitHub import** or **Inspect manifest**. The default
   **Local runtime** profile checks the generic contract. Under **Advanced
   options**, **Reviewed Inventory 1.2.0** accepts the exact legacy manifest.
3. Review the next action in the **Compatibility report**. Expand
   **Application information** for the pinned commit, **Build readiness**
   for the Dockerfile, context, workflow and ZIPs, and **Runtime compatibility**
   for the declared settings. **Verification** shows available approval and
   image evidence alongside installation, readiness and persistence checks. Choose
   **Copy integration prompt** to take the findings and contract into Codex.
4. Choose **Update existing application** when Studio finds a listing you
   own for that repository. Review any proposed field changes and choose
   which to apply. Choose **Import as separate application** for a deliberate
   second listing. Use **Link an existing draft** to attach a repository to
   an unlinked draft you select yourself.
5. For a new application, choose **Review draft**, edit the listing, and
   choose **Save draft**.

GitHub import reads the public repository description, license, topics, the
latest full release, and root `vibehub.yaml` at the resolved default-branch
commit. A valid manifest can supply the display name and suggest a listing
version. Studio displays the latest release tag and the manifest's version
separately. Source-only listings can enter a version in the editor. Check the
repository homepage before choosing it as a live app URL. Preview IDs are
scoped to the signed-in owner and expire after 15 minutes or a web restart.
Public lookups use GitHub's unauthenticated API.
[GitHub repository metadata](https://docs.github.com/en/rest/repos/repos#get-a-repository) ·
[GitHub release selection](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)

A local manifest preview uses app name, description, version, and license.
Choose distribution links yourself in the editor. The compatibility findings
are saved with the draft. Use **Check compatibility** from an existing listing
to save a fresh report. For a published listing, refreshing its report keeps
the public listing version and visibility. Draft metadata changes require
an explicit selection.
[App specification](VIBEHUB_APP_SPEC.md) · [Creator guide](CREATOR_INTEGRATION_PROMPT.md)

## Follow a creator build

Add the [creator workflow](creator-ci/vibehub-package.yml) to your public
repository at `.github/workflows/vibehub-package.yml`. Commit it with the root
manifest and the Dockerfile declared in `package.build`. Both recipe paths
are relative to the repository root. GitHub Actions builds each declared
architecture on its corresponding Linux runner and uploads a ZIP named
`vibehub-arm64` or `vibehub-amd64`. Push the prepared commit or run the
workflow on that ref in GitHub Actions. The workflow checks out the triggering
commit and uses read-only repository permissions.

Saving a prepared GitHub import starts tracking the previewed commit. Use
**Refresh build** in the listing's **Package review** to check its workflow
run and get the architecture-specific ZIP link. Sign in to GitHub to download
the ZIP. To track a newer commit, run **Check compatibility** from the
listing and choose **Track this commit** in the new preview. This saves the
inspection and tracks the selected commit in one action. Keep the app ID
across releases. Existing approvals and installations retain their versions.

The configured Admin operator can open **Prepare for browser review** in
**Package review** to copy the terminal staging command. After staging the
ZIP with the reviewed relay base, choose **Review prepared build** to open
Admin Console. Explicit approval links the exact images to the listing.
**Mac terminal commands** also shows the terminal approval path.
[Package approval](PACKAGE_APPROVAL.md)

## Publication and visibility

| Status | Where the listing is available |
| --- | --- |
| Private draft | In the owner's Studio and preview. |
| In review | In Studio and the Admin Console review queue. Use **Withdraw submission** to return it to a private draft. |
| Rejected | In Studio with review feedback and in moderation. Editing sends it back to private draft. |
| Published | In Explore, Home, and the public detail page. A Studio edit returns it to private draft for another review. |
| Archived | In Studio. An archive created by moderation remains in the moderation record. **Restore draft** returns it to the owner as a private draft. |

A creator can submit a listing before or after package review. A submission
requires the short description, category, overview, problem
statement, privacy information, license, version, supported platforms, and
a working distribution option. A GitHub source link can stand on its own.
Reviewers check the metadata and links before
choosing **Approve and publish**. Owners can archive listings and view the
public page while they are published. My Apps installations and storage
retain their own lifecycle.

## Install privately

In **Packages**, an eligible operator can follow the link to Admin Console
and associate an existing approved package with the current listing. Return
to Studio and choose **Install privately** when the package is available.
Give the copy a name, confirm, and open it after readiness. Existing copies
can be opened directly from Studio. Publication and local installation can
be completed in either order. [Application identity](APP_IDENTITY.md) ·
[Distribution](APP_DISTRIBUTION.md)
