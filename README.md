# GB-Pips Trading Journal

A private, multi-customer trading journal and performance dashboard.

* **Frontend:** React, Vite, TypeScript, Tailwind CSS, Recharts and TanStack Table/Query
* **Backend:** FastAPI with SQLAlchemy. Uses SQLite locally and Postgres on Vercel through `DATABASE_URL`
* **Accounts:** email verification or optional administrator approval, password recovery, isolated workspaces, and up to three MT4/MT5 investor accounts by default
* **Broker connection:** MetaApi connects investor-password accounts and reports account currency; Excel, CSV and HTML imports are also supported

For step-by-step local setup and Vercel deployment, see [DEPLOYMENT.md](./DEPLOYMENT.md).

---

## 1. Run it on Windows (quick start)

You need **Python 3.11 to 3.14**. Python 3.13 is recommended, and the app is also tested on 3.14.
If Python isn't installed, get it from <https://www.python.org/downloads/windows/> and tick **"Add python.exe to PATH"**.

1. Unzip the release to a folder, for example `C:\TradingJournal`.
2. Double-click **`start.bat`**.
   * The first run creates a `.venv` folder and installs the packages, which takes about a minute.
   * It creates a `.env` file from `.env.example`.
   * The browser opens at **http://127.0.0.1:8000**.
3. Configure `INITIAL_OWNER_EMAIL` and a unique 12+ character `ADMIN_PASSWORD` in `.env`, then start the app. Create an account with your email and a 12+ character password. By default, the request is saved for administrator approval without signup email; after it is approved, sign in with those credentials. See [DEPLOYMENT.md](./DEPLOYMENT.md).
4. To connect an MT4/MT5 account, set `METAAPI_TOKEN` in `.env`, restart the app, and use **User Profile**. Only use an investor (read-only) password.

Every later start is just a double-click on `start.bat`. Your data lives in `data\journal.db`, so back up that file.

> Node.js is **not** needed for normal use, because the built web app is included in `frontend\dist`.
>
> If `data\journal.db` contains data from the old single-admin version, set
> `INITIAL_OWNER_EMAIL` and a strong `ADMIN_PASSWORD` (12+ characters) in `.env`
> before the first upgraded start. See [DEPLOYMENT.md](./DEPLOYMENT.md).

### Try it with sample data

On the **Import** page you can:
* click **Load demo data** to get about 360 trades with deposits, withdrawals and journal notes in account `10012345`, or
* upload the files in the `samples\` folder:
  * `sample-mt5-report.xlsx` uses the same layout as an MT5 History report. It has the same tickets as the demo data, so uploading it after loading the demo shows **0 new, 362 unchanged**, which proves re-imports don't duplicate.
  * `sample-exness-style.csv` has one trade per row with Exness-style column names.
  * `sample-template.xlsx` is a simple template with journal columns (Setup, Tags, Justification, Mistakes, Rating, Notes).

Remove the demo later under **Settings → Data → Remove demo data**.

---

## 2. Getting your real history in

### From MT5 (desktop terminal) - recommended
1. Press **Ctrl+T** and open the **History** tab.
2. Right-click, choose **Positions**, and set the period to **All history**.
3. Right-click, choose **Report**, then **Open XML (MS Office Excel 2007)**. HTML also works.
4. Upload the file on the **Import** page.

The importer reads the **Positions** table (one row per closed trade) and the **Deals** table (deposits and withdrawals), so growth % is correct. The account number is taken from the report header.

### From the Exness Personal Area
Export the trade history as CSV or Excel and upload it. Columns are recognised by name: ticket, opening/closing time, type, lots, symbol, prices, SL/TP, commission, swap, profit. Exness times are UTC.

### From your own spreadsheet
Use one row per trade. Required columns are **Ticket, Open Time, Symbol, Type (buy/sell), Profit**. Recommended: Close Time, Volume, Open/Close Price, Commission, Swap. Journal columns are optional. See `samples\sample-template.xlsx`.

**Re-uploading is always safe.** Trades are stored by *(account, ticket)*, so uploading the same or an overlapping file only adds new trades and updates changed ones. Journal notes written in the app are never overwritten by an import.

Supported files: `.xlsx`, `.xlsm`, `.csv`, `.txt`, `.html`/`.htm` (MT5 report). Old binary `.xls` isn't supported, so save it as `.xlsx` first.

---

## 3. What's in the app

| Page | Who | What |
|---|---|---|
| **Overview** | signed-in customer | Growth %, net profit, win rate, profit factor, max drawdown, equity/growth curve, drawdown chart, streaks, monthly P/L, recent trades |
| **Progress** | signed-in customer | Daily P/L calendar heatmap, weekly/monthly/yearly results with return %, green/red day streaks, best/worst day |
| **Analysis** | signed-in customer | Performance by symbol, session, weekday, hour, holding time, buy/sell, plus journal analytics |
| **Journal** | signed-in customer | Sortable and searchable trade table, notes and manual trades |
| **Import** | signed-in customer | Upload files, see import history, download samples, load demo data |
| **Settings** | signed-in customer | Dashboard, currency, time zone, journal presets, data reset |
| **User Profile** | signed-in customer | Change/reset password, connect/disconnect trading accounts; default package limit is three |
| **Approvals** | administrator | Approve or reject signup requests when manual approval mode is enabled |
| **Copy Trade** | signed-in customer | Coming-soon landing page |

Filters at the top (account, symbol, All/YTD/90D/30D/custom range) apply to every dashboard.

**Growth %** is time-weighted: each trade's result is divided by the balance at that moment, then compounded. Deposits and withdrawals don't count as profit. If a file has no deposits, for example an Exness CSV, set **Starting balance** in Settings.

### Refresh: full history once, then incremental
The first visit downloads the full trade history once and keeps it in the browser.
The **Refresh** button (top right) first asks the API for a tiny `data_version`. If nothing changed it stops there ("Up to date"). Otherwise it downloads only trades changed since the last refresh (`/api/trades?since=…`) and merges them. Double-click Refresh to force a full reload.

### Customer privacy
Registration is saved for administrator approval by default, so signup does not require SMTP. The administrator must approve each account; there is no automatic next-day approval or notification. Each customer has a separate workspace for trades, journal notes, settings, imports and connected accounts. Password-reset links expire after one hour. All workspace API routes require an active customer session.

---

## 4. Developer mode (optional, needs Node.js 20+)

```bat
dev.bat
```
This runs the API with auto-reload on :8000 and the Vite dev server on http://localhost:5173, which proxies `/api` to :8000.

To rebuild the bundled web app after changing the frontend:
```bat
cd frontend
npm install
npm run build
```
API docs (Swagger): http://127.0.0.1:8000/docs

### Project layout
```
backend/
  app/
    main.py            FastAPI app; also serves frontend/dist locally
    config.py          env settings (.env)
    models.py          users, trading accounts, trades, journal, cash flows, settings
    analytics.py       all statistics (pure Python)
    importers/         reader.py (xlsx/csv/html -> grid), parsers.py (MT5 report + flat tables), service.py (upsert)
    routers/           auth_routes.py, accounts.py (MetaApi), public.py, admin.py, sync.py
    sample.py          demo data + sample Excel generators
  run.py               local server entry
  requirements.txt     pinned versions
frontend/              React app (src/pages, src/components, src/lib)
api/index.py           Vercel serverless entry
vercel.json            Vercel build + routing
samples/               test files
start.bat / dev.bat    Windows launchers (start.sh for macOS/Linux)
```

### Main API endpoints
| Method | Path | Auth |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/verify`, `/api/auth/login` | email registration, verification, login |
| POST | `/api/auth/forgot-password`, `/api/auth/reset-password` | email recovery |
| PUT | `/api/auth/password` | change password (signed in) |
| GET/POST/DELETE | `/api/accounts` | connected customer trading accounts |
| POST | `/api/accounts/{id}/refresh` | refresh connection and account currency |
| GET | `/api/meta`, `/api/stats`, `/api/trades` | customer-scoped dashboard data |
| POST | `/api/import` | signed-in customer, multipart `file` |
| PUT | `/api/trades/{id}/journal` | signed-in customer; only own trades |
| POST/PUT/DELETE | `/api/trades[/{id}]` | signed-in customer; only own trades |
| GET/PUT | `/api/settings` | signed-in customer; per-workspace |

---

## 5. Deploying to Vercel

Follow [DEPLOYMENT.md](./DEPLOYMENT.md) for the full setup. Vercel requires a
persistent PostgreSQL database, SMTP settings for customer email, a stable
`SECRET_KEY`, and a configured `METAAPI_TOKEN` for live broker connections.
Uploading MT5/Exness history remains available from the Import page.

---

## Troubleshooting

* **`start.bat` closes straight away or says Python not found:** install Python 3.13 with "Add to PATH" ticked.
* **Package install fails on Python 3.14:** delete the `.venv` folder, install Python 3.13, and run `start.bat` again. The launcher prefers 3.13, then 3.12, 3.14 and 3.11.
* **Port 8000 in use:** set `PORT=8010` in `.env`.
* **Times look shifted:** in Settings, set the broker server offset (Exness is 0) and your display time zone.
* **Forgot the password:** use **Forgot password?** on the sign-in page and follow the email link.
* **Start over:** close the app and delete `data\journal.db`.
