# Application identity

| Record | Identity and lifecycle |
| --- | --- |
| Application | Database ID for the logical listing. Its slug provides the browser URL. Name, description, and version can change independently of this identity. |
| Application source | One owner-confirmed repository association per listing, with GitHub's numeric repository ID when returned, normalized repository address, inspected commit, manifest version, and latest release tag. |
| Application package | The runtime agent's approved UUID identifies an exact manifest and local application and relay image IDs. The catalog associates that UUID with an application ID. |
| Application instance | A particular owner's shortcut or installation. A managed copy references the agent package UUID and has its own runtime reservation and volumes. |
| Saved application | The owner's bookmark for an application ID. It follows the listing through metadata edits. |

An application can exist without a package or link multiple approved
versions. Each approved package can be used by several independent copies.
Changing a listing's metadata, refreshing its source, or staging a newer
package does not update the image of an existing installation.

## Import matching

The importer normalizes root GitHub URLs with different casing, a trailing
slash, or a `.git` suffix. GitHub's repository ID takes precedence when
both the inspection and stored source have it. Older records can match
through their stated repository address. Duplicate suggestions are scoped to
the current owner. An unlinked draft can be selected and linked explicitly.
An explicit separate import creates a separate listing ID even when the
repository ID is the same.

The branch inspected, manifest version, release tag, published listing
version, and approved image ID describe different observations. Fetching a
repository never proves ownership, execution permission, or the origin of a
previously approved local image. The optional creator build workflow has
separate evidence for the specific artifact it stages.

## Migration and compatibility

`0006_application_distribution` adds source and package relation tables and an
optional compatibility report to existing listings. It imports unambiguous
package UUID references from already approved tracked releases when present.
An explicit slug recorded by an earlier terminal approval still resolves
against the legacy listing. Confirm that link in **Admin Console → Packages**
to record it under the application ID. An approval that belongs to another
listing requires a separate approval for a different association. Display
names, manifest IDs, tags, and versions never establish relationships on
their own.

The migration retains accounts, sessions, bookmarks, listings, slugs, and
instance references. The agent's package records and Docker volumes keep
their own lifecycle. SQLite upgrades take a checked backup before applying
the schema change. [Architecture](ARCHITECTURE.md)
