# Admin Console

Open **Admin Console** from the Viber header or visit `/admin` as an Admin.
**Switch to Viber View** returns to the same account's personal experience.

| Section | What it provides |
| --- | --- |
| Overview | Registered account count, published applications, pending submissions, approved packages where measured, managed installation count, and runtime availability. |
| Vibers | Account directory, account creation, role changes, and enabling or disabling access. |
| Applications | Public catalog entries and explicitly submitted listings. Edit complete published metadata, feature an app, or archive a listing. |
| Review queue | Inspect submitted metadata, approve and publish, or reject with written feedback. |
| Categories | Add, edit, and remove unused categories. |
| Packages | Inspect local approvals and associate them with an owned or catalog-shared application. Approve prepared candidates if browser approval is enabled for the local operator. |
| Infrastructure | Local Docker availability and architecture for the eligible operator, plus the catalog's aggregate installation count. |
| Settings | Active profile, registration policy, password minimum, session duration, and access mode. Change them in local configuration and restart the service. |

A disable action revokes the account's sessions. The API rejects a change
that would disable or demote the last active administrator. Run
`make reset-password` on the Mac to reset a password and revoke its sessions.

Administration grants access to moderation metadata, account directory
fields, and aggregate instance counts. Private Studio drafts, Saved, My Apps
cards, instance usage, and launch URLs are owner-scoped. Runtime package and
engine detail also require the configured loopback operator. CPU, memory,
and uptime for your own installations are available on their My Apps cards.
[User roles](USER_ROLES.md) · [Runtime security](RUNTIME_SECURITY.md)

## Associate a package with an application

Open **Packages** as the configured local operator at the loopback site.
Choose **Inspect approved package** to review the manifest, architecture,
permissions, and immutable images. Choose an application, confirm the match,
and select **Associate package**. For an existing listing link, the same
button records the relationship under the application's stable ID. Each
application may have more than one approved version.

When browser approval is enabled, choose **Review prepared build** for a
creator ZIP staged with its relay image. Check the pinned source, listing
and both exact images, then choose **Approve for this listing**. For a
standalone image, choose **Review prepared package**, approve it, and select
its association under **Approved packages**. Publication uses **Review
queue**. [Package approval](PACKAGE_APPROVAL.md)
