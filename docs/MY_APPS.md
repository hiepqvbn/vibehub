# My Apps

The catalog describes software and its public distribution options. My Apps
holds your private shortcuts to particular running apps. You can connect two
installations of the same software or register an app with no catalog listing.
Saved keeps public listings you want to find again.

## Connect a running app

Sign in, open **My Apps**, and choose **Add App**. Enter a name and the address
you already use to open the app. Add an icon, color, location, or version if
useful. Choose **Add to My Apps** on a catalog listing to prefill its name,
description, and icon. Use the catalog's public website if you intend to open
that existing service, or enter your own running instance URL.

| App location | Example address | What the opening device needs |
| --- | --- | --- |
| Same device | `http://localhost:8080` | The app must be running on the device opening the shortcut |
| Local network | `http://192.168.1.25:8080` | The device must be able to reach the private IP and port |
| Tailscale | `https://sample.example-tailnet.ts.net` | Existing tailnet access and any app-specific permissions |
| Web | `https://app.example.org` | Access to the external website |

Use app addresses with HTTP or HTTPS and omit credentials and signed access
links. VibeHub retains the chosen address. A localhost link opened from a PC
refers to the PC. Use the Mac's actual reachable app address for Wi-Fi access.

VibeHub and the external app need different hostnames or IP addresses during
launch. Browsers can send a host's cookies to more than one port. For
same-device testing, try opening VibeHub as `127.0.0.1` and using
`localhost` for the connected app, when both services accept those addresses.
For two LAN services on one machine, use a separate, already reachable
hostname or address for one of them. VibeHub never rewrites the saved URL.

## Manage shortcuts

Pin frequently used apps, sort the dashboard by last opened, name, or date
added, and use a card's menu to edit or remove it. Open starts a browser tab
and records when VibeHub issued the launch address. It gives no indication
of external service availability. Removing a shortcut affects the VibeHub
record only.

Choose **Account** to open My Apps after sign-in. Administrators can create
trusted user or creator accounts under **Account access**. Each account
gets its own blank launcher.

## Privacy boundary

VibeHub enforces instance ownership in its API, including when the signed-in
account is an admin. External apps still need their own authentication or
trusted private network access. A launch uses browser navigation without a
VibeHub referrer or injected credentials. External app data stays with the app.

VibeHub stores instance metadata and URLs in its local database. The OS user
or infrastructure operator who has direct access to that database or its
backups can read them. Keep secrets out of URL parameters, paths, and metadata.
Future managed hosting would need a separate storage and isolation design.
