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
links point to the creator's source. Automatic GitHub import, manifest
inspection, and compatibility reports are planned for v0.4a.2.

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
