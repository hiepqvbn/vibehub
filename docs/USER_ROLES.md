# User roles

A **Guest** is signed out. A **Viber** is a registered member. **Admin** is the
platform operations role. Accounts use `user` or `admin` in the database and
API. The migration maps previous `creator` roles to `user` and keeps existing
account IDs, credentials, sessions, preferences, and ownership.

| Capability | Guest | Viber | Admin |
| --- | --- | --- | --- |
| Browse Home, Explore, links, and self-hosting instructions | Yes | Yes | Yes |
| Save public listings to an account | Sign in | Own bookmarks | Own bookmarks |
| Add, open, and manage shortcuts | Sign in | Own My Apps | Own My Apps |
| Create, edit, preview, and submit listings | Sign in | Own Studio | Own Studio |
| Install managed packages and operate instances | Sign in | When configured as local operator | When configured as local operator |
| Review and moderate public catalog listings | — | — | Public and explicitly submitted metadata |
| Manage accounts, roles, and categories | — | — | Admin Console |
| Read package and engine details in the Console | — | — | When configured as local operator |

## Navigation

- Guest · **Home**, **Explore**, **Sign in**, **Sign up** when enabled.
- Viber · **Home**, **Explore**, **My Apps**, **Saved**, **Studio**, **Account**.
- Admin · **Open Admin Console** in Viber View. **Switch to Viber View** in
  the Console. Both use the same account and session.

The API checks administrative roles, listing scope, and instance ownership on
each request. Admin overview counts are aggregates. Personal shortcuts,
launch destinations, saved lists, and private drafts are available only to
their owner. The server operator can read the local database and backups.

## Registration and hosting

Self-registration creates a Viber and signs them in. Use
`VIBEHUB_SELF_REGISTRATION=false` to turn it off for the local catalog. The demo
profile uses a separate database and disables sign-up. A configured runtime
operator username is reserved for terminal provisioning. Use `make create-user`
or `make create-admin` if that account has yet to be created.

Managed operations require the configured username, the local profile, and
both the browser and API request on loopback using `127.0.0.1`. Package
approval is an explicit terminal operation. [Runtime security](RUNTIME_SECURITY.md)
