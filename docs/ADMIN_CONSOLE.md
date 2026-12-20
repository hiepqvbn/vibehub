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
| Packages | Approved local package versions and availability for the eligible operator. Exact-image approval stays in the terminal. |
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
