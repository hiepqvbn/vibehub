# My Apps

My Apps is your private launcher for managed installations and external
shortcuts. You can keep several independent copies of an app. Saved holds
account bookmarks for public listings.

## Add an app

Choose **My Apps → Add App**.

| Choice | Where it leads |
| --- | --- |
| Browse applications | Explore. Open a listing to see its available distribution options and eligible local install actions. |
| Install from Studio | Your own active Studio listings with associated and available packages. **Available packages** also shows standalone approvals. |
| Add shortcut | A form for the name and address of an app that is already running. |

**Add shortcut** on a public detail page prefills the listing metadata. Use
the public website or enter the address of your own running app. Choose
**Account** to open My Apps by default after sign-in.

| App location | Example address | What the opening device needs |
| --- | --- | --- |
| Same device | `http://localhost:8080` | The app running on the device opening the shortcut |
| Local network | `http://192.168.1.25:8080` | Access to the private IP and port |
| Tailscale | `https://sample.example-tailnet.ts.net` | Existing tailnet and app permissions |
| Web | `https://app.example.org` | Access to the external website |

Use HTTP or HTTPS addresses with credentials and signed access links omitted.
A localhost link opened from another device points to that device. To open an
app on a separate port on the same Mac, use different hostnames for the app
and VibeHub, such as `localhost` and `127.0.0.1` when both services accept
those addresses.

## Use the launcher

Use **Open** to launch in a browser tab and **Pin** to keep a card at the
top. Sort by recently opened, name, or date added. The three-dot menu keeps
the other actions together. Shortcuts offer **Edit** and **Remove from My
Apps**. The external app keeps its own hosting, authentication, and data.

Managed cards show their observed state. Use **Start** when a copy is
stopped, or choose **Restart** or **Stop** from the menu. **Edit** renames the
instance. **Instance details → Refresh status** checks runtime state.
**Advanced information** measures CPU, memory, and uptime on demand.
**Recreate container** preserves the approved image and storage. **Remove
instance** removes runtime containers and networks while retaining storage.

## Install on this Mac

Sign in as the configured local operator on the Mac at `127.0.0.1`. Choose
**Install** from a compatible public listing, **Install privately** in
Studio, or open **Available packages** from Add App. Review the package
version, hosting destination, storage, and permissions. Enter an optional
instance name and confirm. The installer displays the stages reported by
the agent and offers **Open** and **Go to My Apps** when the app is ready.
For a failed attempt, **Retry installation** reuses the same installation
request and any reserved storage. Existing copies can be selected from a
listing when there are several. [Local runtime guide](LOCAL_RUNTIME.md)

## Privacy

Only an instance's owner can manage it and resolve its launch address.
VibeHub opens the separate app origin without sending a VibeHub referrer.
The app manages its own session and content. The local OS user can read
instance metadata and external URLs from the database or its backups.

Managed Inventory opens at `localhost` with no app sign-in. Other processes
on that Mac can reach its HTTP endpoint. VibeHub authorizes management
actions. The authenticated application gateway is planned for v0.4b.
[Runtime security](RUNTIME_SECURITY.md)
