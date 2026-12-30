# Learning guide

Read this with the code open. Do one part a day. For each part: read the files, do the small task, then answer the questions aloud without looking.

## Part 1: Roles and errors

Read `core/dependencies.py`, `core/exceptions.py`, `main.py`.

**Task:** log in as a student in Swagger and call `GET /api/v1/users`. Find the line that gave you the 403.

1. What is a closure, and where do we use one?
2. What is the difference between 401 and 403?
3. Why do services raise `NotFoundError` instead of `HTTPException`?

## Part 2: Departments and profiles

Read `services/users.py`, `services/common.py`, `routers/profiles.py`.

**Task:** create the same department twice. Then find the row in `audit_logs`.

1. What is the difference between `flush()` and `commit()`?
2. We check for a duplicate before inserting. Why do we still catch `IntegrityError`?
3. Why can a student exist without a login?

## Part 3: Sections and CSV import

Read `services/academic.py`, `services/roster.py`.

**Task:** import a CSV with one wrong department code. Check that no student was added.

1. Why is "all rows or no rows" better than saving the good rows?
2. What does `on_conflict_do_nothing()` do?
3. Why does a teacher get 404, not 403, for a section they do not teach?

## Part 4: The sync engine (the most important part)

Read `services/sync.py` slowly, then the first half of `tests/test_attendance.py`.

**Task:** delete `.with_for_update()` in `process_operation` and think about what two requests at the same moment could now do. Put it back.

1. What is idempotency? What happens when the same operation arrives twice?
2. Why do we save a hash of the operation?
3. A device sends `base_version = 1`, but the server has version 2. What happens, and why is "last write wins" worse?
4. Why is each operation saved in its own transaction?

## Part 5: The ERP outbox

Read `services/erp.py`, `app/worker.py`, `erp_simulator/main.py`.

**Task:** stop the simulator, mark one student, and watch the ERP delivery page. Start it again.

1. Why not call the ERP directly inside the attendance request?
2. What does `SKIP LOCKED` do when two workers run?
3. A worker crashes after sending but before saving "delivered". What happens next, and why is it safe?
4. Why do we add randomness to the retry delay?
5. Why is a 503 retried, but a 422 is not?

## Part 6: Offline in the browser

Read `web/src/lib/db.ts`, `queue.ts`, `queue.test.ts`, `sync.ts`.

**Task:** open DevTools, choose Network, then Offline. Mark students, reload the page, and look at Application, then IndexedDB.

1. What does the service worker save, and what does IndexedDB save?
2. Why must a change with the state `sent` never be edited?
3. Why is `navigator.onLine` not enough to know that we can sync?
4. Two teachers use one computer. How is their data kept apart?

## Part 7: Packaging

Read `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`.

1. Why does the Dockerfile have two `FROM` lines?
2. Why does `migrate` run before `api`?
3. What does CI protect you from?

## Explain it in one minute

Practise this until you can say it in your own words:

> When a teacher taps a mark, it is saved in the browser with a unique operation id and the version the teacher saw. When the server is reachable, the browser sends the changes in batches. The server locks the class, checks whether it has seen the operation before, and compares versions. If everything is fine, it saves the attendance and an outbox message in one transaction. A separate worker delivers the message to the ERP and retries until the ERP confirms it.

Say honestly in interviews that the ERP is simulated and that you had AI help with the code. Then show that you understand it.
