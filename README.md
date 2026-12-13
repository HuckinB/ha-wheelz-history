# Wheelz History

Home Assistant integration that polls the [Wheelz](https://apps.apple.com/app/wheelz) drive-tracking
app for your own drives and your accepted friends' drives, and keeps them in a local SQLite
database for long-term history.

## What it does

- Authenticates with Firebase using a refresh token captured from your own signed-in session
  (never your Apple ID password - Wheelz's sign-in is just the login screen, this only reuses
  the session token it already issues your phone).
- Polls `getFriendsOverview` for live driving position/status, and `getDrives` / `getFriendDrives`
  for finished-drive stats (distance, speed, G-forces, stops, idle time, elevation).
- Stores everything in `/config/wheelz_history/wheelz.db` (included in HA backups).
- Keeps 365 days by default; change it under the integration's options.

## Install

1. Marketplace (HACS) → Custom repositories → `HuckinB/ha-wheelz-history`, category Integration.
2. Download, restart Home Assistant.
3. Settings → Devices & services → Add integration → Wheelz History.
4. Enter your Wheelz username and refresh token. The Firebase Web API key and API base URL
   have working defaults - only change them if your account uses a different Wheelz project.
5. Use the integration's options to list which friends' usernames to pull drives for.

Read-only: it never writes anything back to Wheelz.
