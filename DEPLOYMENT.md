# Local run and Vercel deployment

## Run locally on Windows

1. Install Python 3.11–3.14. Python 3.13 is recommended.
2. Double-click `start.bat`, or run it from PowerShell:

   ```powershell
   .\start.bat
   ```

   The first run creates `.venv`, installs the backend dependencies, and copies
   `.env.example` to `.env`. By default, the journal uses SQLite at
   `data\journal.db`.
3. Open <http://127.0.0.1:8000> and create an account. By default, the request
   is stored for administrator approval without sending email. After approval,
   sign in with the email and password used at registration.
4. To connect an MT4/MT5 account, set `METAAPI_TOKEN` in `.env` and restart the
   app. Use an investor (read-only) password in the profile page. MetaApi
   provisions the account and returns its account currency after connection.
   The default customer package allows three connected accounts.

### Existing journal data

If `data\journal.db` already contains trades from the previous single-admin
version, assign that data to its owner before registering:

1. Stop the app.
2. In `.env`, set `INITIAL_OWNER_EMAIL` to the owner's email and set
   `ADMIN_PASSWORD` to a strong password of at least 12 characters.
3. Start the app again. It creates a verified initial-owner login, migrates the
   existing trades/settings to that workspace, and keeps the existing data.
4. Sign in with that email and the `ADMIN_PASSWORD` value.

On an old database with unassigned data, registration is blocked until the owner
email is configured so a new customer cannot accidentally claim someone else's
journal. Set these values on a new installation too if you want an administrator
account or plan to use manual approval.

### Signup without SMTP (administrator approval)

Set these values in `.env` before starting the app:

```dotenv
INITIAL_OWNER_EMAIL=your-admin-email@example.com
ADMIN_PASSWORD=replace-with-your-own-private-password
REGISTRATION_MODE=admin_approval
```

The first setting bootstraps the administrator account (verified automatically)
on a new or existing database. Sign in with that email and password. New
customers can submit a signup request without receiving email; use the
**Approvals** page to approve or reject it. Admin approval does not verify that
the customer owns the submitted email address, so review requests accordingly.
This mode avoids SMTP for registration and approval only. Forgot-password email
and password-reset links still require SMTP; signed-in users can change their
password from Profile.

The approval is manual, not automatic: the user sees a message to try signing
in the next day, and can log in only after you approve them. No notification is
sent, since this mode does not use email. Do not use a placeholder or shared
administrator password in a deployed `.env`.

To switch to email verification instead, set `REGISTRATION_MODE=email` and
configure SMTP as described below.

### SMTP setup and cost

The app sends verification and password-reset links through the SMTP provider
you choose. Some providers offer free plans with sending limits; paid plans,
limits, and sender-verification requirements vary and can change. For example,
Brevo currently advertises a free plan and paid plans on its
[pricing page](https://www.brevo.com/pricing/). A personal Gmail account may
also work with an app password, but Google requires 2-Step Verification and
recommends using its sign-in flow where available; see
[Google's app-password guidance](https://support.google.com/accounts/answer/185833?hl=en).

Get the SMTP hostname, port, username, password/API key, and a verified sender
address from your chosen provider, then set the matching `.env` or Vercel
variables. Typical secure SMTP settings use port `587`, `SMTP_USE_TLS=true`,
and `SMTP_USE_SSL=false`; use the port and security mode specified by your
provider. Keep SMTP credentials private and never commit them.

### Frontend and API development servers

Install Node.js 20+ and run `start.bat` once to create the Python environment.
Close the app, then run:

```powershell
.\dev.bat
```

This starts the API at <http://127.0.0.1:8000> and the Vite frontend at
<http://localhost:5173>. Vite proxies `/api` requests to the API. Close the
terminal windows opened by `dev.bat` to stop the servers.

To rebuild the bundled frontend:

```powershell
cd frontend
npm ci
npm run build
cd ..
```

## Deploy to Vercel

Vercel serves the built React app and routes `/api/*` to FastAPI using
`vercel.json`. Configure a hosted PostgreSQL database; Vercel's local filesystem
is not persistent, so SQLite must not be used for deployed data.

1. **Create a PostgreSQL database** with Neon, Supabase, or another provider.
   Copy its SSL-enabled connection URL.
2. **Push the project to GitHub.** Never commit `.env`, SMTP credentials,
   MetaApi tokens, database URLs, or account passwords.
3. **Import the repository in Vercel** and set the repository root as the
   project root. Keep the checked-in `vercel.json` build/routing configuration.
4. **Set environment variables** in Project Settings → Environment Variables
   for Production (and Preview if required):

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | PostgreSQL connection URL |
   | `SECRET_KEY` | Stable, long random value used for session signing and encrypting stored investor passwords |
   | `APP_BASE_URL` | The deployed HTTPS project URL, e.g. `https://your-project.vercel.app` |
   | `METAAPI_TOKEN` | Operator's MetaApi token; required for MT4/MT5 connections |
   | `ACCOUNT_LIMIT` | `3` for the default package |
   | `INITIAL_OWNER_EMAIL` | Administrator login email; set for manual approval or legacy data |
   | `ADMIN_PASSWORD` | Unique administrator password (12+ characters); required with the email above |
   | `REGISTRATION_MODE` | `admin_approval` (default, no signup SMTP) or `email` |
   | `DEV_EMAIL_LINKS` | `false` in production; local-only link logging |
   | `SMTP_HOST` | SMTP server hostname |
   | `SMTP_PORT` | Usually `587` for STARTTLS, or `465` for SSL |
   | `SMTP_USERNAME` | SMTP account username |
   | `SMTP_PASSWORD` | SMTP account password |
   | `SMTP_FROM` | Verified sender address |
   | `SMTP_USE_TLS` | `true` for port 587; otherwise `false` |
   | `SMTP_USE_SSL` | `true` for port 465; otherwise `false` |

   Generate `SECRET_KEY` locally:

   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

   Keep it stable after deployment: changing it invalidates login sessions and
   prevents decrypting investor passwords already stored in the database.
5. **Deploy** from Vercel. Its build installs frontend and backend dependencies
   and creates the frontend bundle. Database tables are initialized by the API.
6. **Verify** the deployment: open the project URL, register with an email,
   approve the request from the administrator's **Approvals** page, then sign
   in. The public health endpoint at `<your-project-url>/api/health`
   should return `{"ok":true}`.
7. **Connect a trading account** from User Profile. The account connection is
   sent to MetaApi, so set up a MetaApi account/token and review its pricing
   before enabling this feature for customers.

Set `INITIAL_OWNER_EMAIL` and a strong `ADMIN_PASSWORD` before the first
deployment to create the administrator login. For an existing database with
legacy shared data, this also assigns old records to that administrator.
Customers should register normally after the administrator has been created.

## Troubleshooting

- **`start.bat` reports Python is missing:** install Python 3.11–3.14 and enable
  “Add python.exe to PATH”.
- **Registration reports email is not configured:** use the default
  `REGISTRATION_MODE=admin_approval` to avoid signup email, or configure SMTP
  and set `REGISTRATION_MODE=email`.
- **Registration reports no administrator is configured:** set
  `INITIAL_OWNER_EMAIL` and a unique `ADMIN_PASSWORD`, then restart the API.
- **A customer cannot sign in in admin-approval mode:** approve the request from
  the administrator's **Approvals** page.
- **Registration is blocked because data is unassigned:** set
  `INITIAL_OWNER_EMAIL` and a strong `ADMIN_PASSWORD`, then restart the API.
- **MetaApi connection fails:** verify the API token, platform, investor
  password, exact broker/server name, and MetaApi account status.
- **Vercel cannot connect to PostgreSQL:** verify `DATABASE_URL`, SSL
  requirements, and database provider access.
- **Vercel email links point to localhost:** set `APP_BASE_URL` to the deployed
  HTTPS URL and redeploy.
