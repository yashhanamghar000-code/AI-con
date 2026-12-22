# Admiro admin panel and Google login

This guide covers the admin panel at **`/admin`** on the website and Google sign-in for students.
It is written for the repository owner and Om. Both of you can follow it on a laptop or on the server.

---

## 1. The admin login (email + password from the server)

There is **one administrator login**, and it comes **only from the server's environment variables**:

| Variable | Example | Meaning |
|---|---|---|
| `ADMIN_EMAIL` | `admin@admiro.live` | The email you type on the admin login page |
| `ADMIN_PASSWORD_HASH` | `pbkdf2_sha256$600000$...` | One-way hash of the admin password (recommended) |
| `ADMIN_PASSWORD` | (plain password) | Allowed instead of the hash, e.g. on your laptop; 10+ characters, letters and numbers |

- **Student accounts can never be admins.** Registering with the admin email, changing a role in the database,
  `ADMIN_USER_IDS`, an API request or editing the website: none of these give admin access. Every admin API on the
  server checks for an admin session made with the email and password above; anything else gets 401 or 403.
- **Nothing is hardcoded.** If `ADMIN_EMAIL` or the password is missing, nobody can log in as admin.
- The admin password is **never** sent to the website or the app, returned by the API or written to logs.
  Never put it in a `VITE_*` variable: those end up in the website's files.
- **To change the email or password:** change the environment and restart the server. All admin sessions end.
  (The panel has no "change password" button for this login on purpose.)

### Set it up
1. Make the hash (it asks for the password twice and doesn't show it):
   ```bash
   python scripts/manage_admins.py hash
   ```
   In Docker: `docker compose exec api python scripts/manage_admins.py hash`.
2. Put both values in the server's environment (secret store, or the server's `.env` file, never in git):
   ```
   ADMIN_EMAIL=admin@admiro.live
   ADMIN_PASSWORD_HASH=pbkdf2_sha256$600000$...
   ```
   On your own laptop you can use `ADMIN_PASSWORD=...` in `.env` instead of the hash.
3. Restart the backend. Check it with:
   ```bash
   python scripts/manage_admins.py check      # "Admin login is ON for admin@admiro.live"
   ```

### First login
1. Open `https://<your site>/admin` (locally `http://localhost:5173/admin`).
2. Log in with the admin email and password.
3. **Two-step login** is required on every real server (`ADMIN_REQUIRE_2FA=true` is the default outside tests).
   The panel shows a setup key. Add it in Google Authenticator / Microsoft Authenticator / Authy
   (choose *Enter a setup key*, time-based), then type the 6-digit code. From then on every login asks for a code.

### If something goes wrong
| Problem | Fix (on the server) |
|---|---|
| Forgot the password | Make a new hash (`manage_admins.py hash`), put it in `ADMIN_PASSWORD_HASH`, restart |
| Lost the phone with the authenticator | `python scripts/manage_admins.py reset-2fa admin@admiro.live` (or start once with `ADMIN_RESET_2FA=true`), then set it up again at next login |
| "Too many wrong passwords" | Wait 15 minutes, or `python scripts/manage_admins.py unlock admin@admiro.live` |
| Is admin login on? | `python scripts/manage_admins.py check` |

Five wrong passwords lock an admin account for 15 minutes (`ADMIN_MAX_FAILED_LOGINS`, `ADMIN_LOCK_MINUTES`).
An admin session lasts 2 hours (`ADMIN_SESSION_MINUTES`) and ends when the browser tab is closed.

---

## 2. What the panel does

| Page | What you can do |
|---|---|
| **Overview** | Users (by role, status, sign-in method), active users today / 7 days, sign-ups and questions per day, answers by result, tool use, 👍/👎 feedback, speed of each API route, system info. All numbers come from the database. |
| **Users** | Search and filter all accounts. Open one to see activity and profile. Suspend or ban (with a reason; the student is logged out at once), make active again, log out on every device, give or cancel a plan, change role, export their data (JSON), delete the account (type the email to confirm). |
| **View chats** | Chats are private. To open a student's chats you must write a reason (10+ characters); your name, the time and the reason go into the audit log. Only the super admin can do this. |
| **Feature switches** | Turn any feature off for the website, the mobile app, or both: sign-ups, Google login, AI chat, voice, PDF upload, simulator, cost calculator, allotment advisor, option form, colleges, journey, family view, referrals, WhatsApp bot. Buttons hide within a minute and the server refuses the request. |
| **Stop app / versions** | Maintenance mode stops the website and the app for students and shows your message in English / मराठी / हिन्दी. This panel, health checks and staff accounts keep working. Also set the minimum app version: older apps show an "Update required" screen with your Play Store / App Store link. |
| **Announcements** | Banner at the top of the website and the app home screen, in three languages, for everyone / students / parents / website only / app only, with optional start and end times. |
| **Chat quality** | Answers marked 👎 (question, answer, comment), questions the bot could not fully answer, safety-filter hits, and test-set results. |
| **Data status** | Which cutoff years are loaded (with college counts and dates), data files, cache stats, and a button to clear the cache after loading new CAP data. |
| **Audit log** | Every admin action, admin login, student login, block and account change, with filters. |
| **Admin team** | Give teammates their own login with limited rights (only the super admin can do this). |
| **My account** | Two-step login (the admin password itself is set on the server). |

### Team roles (off by default)
Only the `ADMIN_EMAIL` login works unless you set `ADMIN_TEAM_ENABLED=true`. With it on, the admin can create extra
logins with fewer rights on the **Admin team** page:

| Role | Can open |
|---|---|
| **super** (only the `ADMIN_EMAIL` login) | Everything |
| **support** | Overview, Users (view and manage, not delete or read chats), Chat quality |
| **content** | Overview, Announcements, Chat quality, Data status |
| **viewer** | Overview, Users (view only), Chat quality, Data status |

New teammates must set up two-step login at their first login. The `ADMIN_EMAIL` login cannot be changed or
disabled from the panel. Team logins never reach the older `/api/admin/*` endpoints.

### Notes
- Admin logins are separate from student logins: an admin session does not work on the student app, and a student
  session (even one with an old `admin` role in the database) does not open the panel or any admin API.
- Feature switches, maintenance and announcements are cached for up to 5 seconds on the server, and the apps re-read
  them every minute (and right away when the server says "maintenance" or "switched off").
- The panel is English only (it is an internal tool). Everything students see is in English, Marathi and Hindi.

---

## 3. Google login

Students can sign up and log in with **Continue with Google** on the website and in the app. The button stays
hidden until you add the client IDs below; nothing breaks without them.

### Step 1: Google Cloud Console (free)
1. Go to <https://console.cloud.google.com/>, create a project named **Admiro**.
2. **APIs & Services → OAuth consent screen**: user type *External*, app name **Admiro**, support email, the
   logo from `brand/`, links to the Privacy Policy and Terms pages, scopes `openid`, `email`, `profile`.
   Publish the app when you go live (while it is in *Testing*, only the test users you list can log in).
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**, three times:
   - **Web application**: *Authorised JavaScript origins* = `https://admiro.live`, `https://www.admiro.live`,
     and `http://localhost:5173` for local testing. No redirect URI is needed (the button uses a popup).
   - **Android**: the app's package name and the SHA-1 of your signing key (`eas credentials`, or Play Console →
     App integrity for the Play signing key).
   - **iOS**: the app's bundle ID.

   `admiro-app/app.json` does not set these IDs yet. Choose them once before the first store build (for example
   `live.admiro.app`) as `android.package` and `ios.bundleIdentifier`, and use the same values here. They cannot
   be changed after the app is published.

### Step 2: put the IDs on the server
Client IDs are not secret, but keep them in the server's environment like the rest of the settings:
```
GOOGLE_WEB_CLIENT_ID=1234-abc.apps.googleusercontent.com
GOOGLE_ANDROID_CLIENT_ID=1234-def.apps.googleusercontent.com
GOOGLE_IOS_CLIENT_ID=1234-ghi.apps.googleusercontent.com
```
Restart the backend. The website and the app read the IDs from `GET /api/config`, so you do **not** need to rebuild
the website. The mobile app needs a new build only the first time (it includes the Google sign-in library).

### How it works
- The browser or the phone gets an ID token from Google. The backend checks its signature with Google's public keys,
  the audience (one of your three client IDs), the issuer and that the email is verified.
- **New email** → a new Admiro account is created (no password; the student always uses Google).
- **Email already has a password account** → the student types that password once to link Google; after that
  both ways work.
- Suspended or banned accounts cannot log in with Google either.
- You can turn Google login off at any time in **Feature switches**.
- The backend must reach `www.googleapis.com` (for Google's public keys).

---

## 4. Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `ADMIN_EMAIL` | (empty) | The admin login email. Empty = no admin login at all |
| `ADMIN_PASSWORD_HASH` | (empty) | Hash from `manage_admins.py hash` (recommended) |
| `ADMIN_PASSWORD` | (empty) | Plain password instead of the hash (local use) |
| `ADMIN_RESET_2FA` | `false` | Start once with `true` to clear the admin's two-step login, then remove it |
| `ADMIN_TEAM_ENABLED` | `false` | Allow extra team logins made in the panel |
| `ADMIN_REQUIRE_2FA` | `true` (except tests) | Every admin must use two-step login |
| `ADMIN_SESSION_MINUTES` | `120` | Admin session length |
| `ADMIN_MAX_FAILED_LOGINS` / `ADMIN_LOCK_MINUTES` | `5` / `15` | Lockout after wrong passwords |
| `GOOGLE_WEB_CLIENT_ID` / `GOOGLE_ANDROID_CLIENT_ID` / `GOOGLE_IOS_CLIENT_ID` | (empty) | Google sign-in; the button is hidden while empty |

Older names still work: `ADMIN_SUPER_USERNAME` = `ADMIN_EMAIL`, `ADMIN_SUPER_PASSWORD_HASH` = `ADMIN_PASSWORD_HASH`,
`ADMIN_SUPER_RESET` = `ADMIN_RESET_2FA`. `ADMIN_USER_IDS` and `ADMIN_EMAILS` are ignored (they used to make student
accounts admins).
