# SyncRoll 2.0

SyncRoll is an attendance register for colleges that keeps working when the internet, our own server or the college ERP is down. A teacher's marks are saved on the device first. They are then sent to PostgreSQL, and from there to the ERP.

The college ERP in this project is **simulated**. Connecting a real ERP needs access to its API and a change in one class (`ERPClient` in `backend/app/services/erp.py`).

## What it does

- **Teachers** mark attendance online or offline, see what is not synced yet, and decide what to do when somebody else changed the same student.
- **Students** see their percentage for each subject, and how many classes they need to reach 75%.
- **Administrators** manage logins, students, sections and classes, import students from CSV, download reports, and watch ERP delivery.

## How a mark travels

```
Teacher taps "Present"
  -> IndexedDB on the device          (works offline)
  -> POST /api/v1/sync/attendance     (when the server is reachable)
  -> one PostgreSQL transaction:
       attendance record + ERP outbox row + audit log
  -> worker sends the outbox row      (retries until the ERP confirms it)
  -> college ERP
```

| Problem | Solution | Code |
|---|---|---|
| The answer is lost and the device sends again | Every change has a UUID, and the server remembers its answer | `services/sync.py` |
| Two people change the same student | Version numbers. The second change becomes a conflict | `services/sync.py` |
| Two requests arrive at the same moment | The class row is locked during the change | `services/sync.py` |
| The server stops between saving and telling the ERP | Transactional outbox | `services/sync.py`, `services/erp.py` |
| The ERP is down | Retries with exponential backoff | `services/erp.py` |
| The teacher taps again while a change is being sent | Sent changes are frozen, and the new tap waits behind them | `web/src/lib/queue.ts` |

## Technology

FastAPI, SQLAlchemy, Alembic, PostgreSQL, JWT, Argon2, React, TypeScript, Tailwind CSS, Dexie.js (IndexedDB), a PWA service worker, Pytest, Vitest, Playwright, Docker and GitHub Actions.

## Run it on your computer

You need Python 3.12 or newer, PostgreSQL and Node.js 22.12 or newer.

1. Copy `.env.example` to `.env` and fill in your own values.
2. Install, create the tables, and create the first administrator:

   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r backend/requirements.txt
   python -m alembic upgrade head
   python -m backend.app.core.create_admin
   ```

3. Optional demo data. It prints a password for a demo teacher and student:

   ```
   python -m backend.app.core.seed_demo
   ```

4. Build the web app:

   ```
   cd web
   npm install
   npm run build
   cd ..
   ```

5. Start the API, the worker and the simulated ERP together:

   ```
   python run_all.py
   ```

Open the app at http://127.0.0.1:8000/app/ and the API docs at http://127.0.0.1:8000/docs.

To change the web app, keep `run_all.py` running and use `npm run dev` inside `web`. It shows changes at once, at http://localhost:5173/app/. Offline page loading only works in the built version.

### Put it online

`render.yaml` describes a free deployment on Render, with the database on Neon. One container runs the API, the worker and the simulated ERP (`backend/app/hosted.py`). Set `DATABASE_URL`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` and `DEMO_PASSWORD` when Render asks. The demo password is shown to every visitor, so never reuse it.

### With Docker

```
docker compose up --build
docker compose exec api python -m backend.app.core.create_admin
```

## Tests

```
python -m pytest backend/tests -v      # API, sync, ERP and permissions
cd web
npm test                               # offline queue
$env:DEMO_PASSWORD="..."; npm run e2e  # real browser, needs the app running and demo data
```

Run `npx playwright install chromium` once before the browser tests. The backend tests use your database but undo every change.

## Known limits

- The ERP is simulated and keeps its data in memory.
- An access token works for 30 minutes and cannot be cancelled early, except by deactivating the account. Changing a password does not end other sessions.
- Failed logins are counted in memory, for each server process.
- Student names and unsynced marks are stored unencrypted in the teacher's browser, so the device itself should have a password.
- For real use, put the API behind HTTPS. Offline mode needs HTTPS everywhere except on localhost.
- It has not been deployed to AWS yet.

The first version of the project is still in `Back-end/`, `frontend/` and `Sql_Codes/`.
