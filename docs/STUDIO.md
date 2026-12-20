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
2. Choose a compatibility profile and preview. **Local runtime** checks the
   native loopback contract. **Reviewed Inventory 1.2.0** is for the exact
   legacy Inventory manifest.
3. Review the **Compatibility report**. It distinguishes manifest validation,
   profile and configuration issues, and checks that need an actual reviewed
   image and installation. Use **Copy compatibility report** for your notes
   or **Creator integration prompt** to prepare or revise the app.
4. Choose **Review draft** for an available metadata preview. Edit the listing
   and choose **Save draft**. Submission remains a separate action in Studio.

GitHub import reads the public repository description, license, topics, the
latest full release, and root `vibehub.yaml` on the default branch. A valid
manifest can supply the display name and fill missing app metadata. The draft
version uses the release tag when a usable release is present, then the manifest
version. Check the repository homepage before choosing to use it as a live
app URL. You can save public repository metadata when the manifest is missing.
Public lookups use GitHub's unauthenticated API.
[GitHub repository metadata](https://docs.github.com/en/rest/repos/repos#get-a-repository) ·
[GitHub release selection](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)

A local manifest preview uses app name, description, version, and license.
Choose distribution links yourself in the editor. The catalog saves the
reviewed listing fields when you save the draft. Use **Check compatibility**
from an existing listing to run another report and return to the same listing.
[App specification](VIBEHUB_APP_SPEC.md)

## Publication and visibility

| Status | Where the listing is available |
| --- | --- |
| Private draft | In the owner's Studio and preview. |
| In review | In Studio and the Admin Console review queue. Use **Withdraw submission** to return it to a private draft. |
| Rejected | In Studio with review feedback and in moderation. Editing sends it back to private draft. |
| Published | In Explore, Home, and the public detail page. A Studio edit returns it to private draft for another review. |
| Archived | In Studio. An archive created by moderation remains in the moderation record. **Restore draft** returns it to the owner as a private draft. |

A submission requires the short description, category, overview, problem
statement, privacy information, license, version, supported platforms, and
a working distribution option. Reviewers check the metadata and links before
choosing **Approve and publish**. Owners can archive listings and view the
public page while they are published. My Apps installations and storage
retain their own lifecycle.

## Install privately

A local terminal approval can use `--catalog-slug` with the Studio listing's
stable slug. When the configured operator owns a compatible active listing,
**Install privately** leads to its approved packages. An unlinked approval
is available through **My Apps → Add App → Install from Studio → Available
packages**. Editing metadata leaves the approved image and installed copy
as they were. [Package approval](PACKAGE_APPROVAL.md)
