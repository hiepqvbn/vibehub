# Application distribution

A listing can offer any combination of these options. Complete the public
listing details in Studio and submit it for review when it is ready to share.

| Option | Creator provides | Visitor action |
| --- | --- | --- |
| Source | A GitHub repository URL | Open **GitHub** from the app page |
| Download | A GitHub release page or asset link | Choose **Download** |
| External web app | A working public URL | Choose **Open app** |
| Self-hosting | A setup guide URL, or GitHub source with installation instructions | Choose **Self-host** |
| Managed hosting | A reviewed, available local package associated with the listing | The eligible operator chooses **Install** or opens an existing copy |

Source is sufficient on its own when the listing meets the publication
requirements. Guests can use all supplied external options. A Viber can
save a public listing or connect a shortcut in My Apps. The local operator
can filter Explore by **Installable on this Mac**. Explore continues to
display other distribution options while the runtime is offline.

## Import and install on the Mac

1. Sign in as the configured operator at the loopback site. Open
   **Studio → Import application** and enter the public GitHub repository
   address. For a private repository, choose **Local manifest** and supply
   the file or paste its contents.
2. Review the manifest checks and the commit and release information. Update
   the existing listing, explicitly link an unlinked draft, or save a new
   draft. A source check can be saved while the existing listing is published.
3. Under **Admin Console → Packages**, inspect the trusted approved package.
   Select the Studio listing, confirm the relationship, and choose
   **Associate package**. If the terminal has prepared a fresh candidate
   and browser approval is enabled, review and approve it first.
4. Return to the listing in **Studio**. Choose **Install privately** and give
   the copy a recognizable name. Review the storage and permissions. When
   the health check passes, choose **Open** or **Go to My Apps**.

Each copy has its own storage. An app without its own login, including
Inventory 1.2.0, can be reached by other processes on the Mac through its
loopback endpoint. [Runtime security](RUNTIME_SECURITY.md)

## Share and install from Explore

1. In Studio, complete the app overview, problem, category, privacy details,
   version, license, supported platforms, and distribution choices. Choose
   **Submit for review**.
2. An Admin opens **Review queue**, checks the listing and its working links,
   and chooses **Approve and publish**. For changes to the listing, return
   feedback through the review action.
3. In **Explore**, open the app. An eligible operator can choose **Install**
   to create a copy. For existing copies, use the installation picker and
   choose **Open** or **Start**. Choose **Install another copy** to get
   independent storage.

## Operations

| Person | Where they act |
| --- | --- |
| Guest or Viber | Browse and use available distribution methods in the browser. Vibers can save listings and manage their My Apps shortcuts. |
| Creator | Import or inspect, edit distribution details, and submit in Studio. The creator maintains the repository, release, and any build workflow. |
| Admin | Review listing submissions. Package association and browser approval also require the configured loopback operator. |
| Mac operator | Set the local runtime operator, install runtime prerequisites, and start the runtime agent. To enable browser approval, set `VIBEHUB_RUNTIME_GUI_APPROVAL=true` and prepare each candidate in the terminal. |

The existing Inventory approval can be inspected, linked, and installed
through the website. New image builds or loads and terminal preparation
remain local operator tasks. The optional creator ZIP handoff uses
`stage-package` and `approve-staged-package`. Trusted remote distribution
could later remove manual ZIP transfer and local image loading. Deployment
and service configuration remain server operator tasks. [Package approval](PACKAGE_APPROVAL.md)
