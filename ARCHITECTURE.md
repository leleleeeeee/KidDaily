# KidDaily architecture

## Executive summary

KidDaily is a NAS hosted daily practice app for a young child. The child opens one browser page and works through that day's pages in order. The parent can change what future days contain, but cannot change pages that already exist except by the explicit reset today action.

The source of truth is the SQLite database at `data/kiddaily.db` (or `DATA_DIR/kiddaily.db` in the container). Pages, questions, answers, attempts, page completions, check-ins and parent settings all live there. The frontend holds only temporary answer state for the current visit. If the page is refreshed, the server rebuilds the view from the database.

The most important rule: once a day's pages are generated, they do not change. Later visits, setting changes and code updates must not rewrite an existing day or a completed record. The one guarded exception is `_heal_literacy_pages`, which may rebuild a literacy page only while it is unlocked, incomplete and free of attempts.

### System architecture

```text
Child / parent browser (iPad Safari, or any modern browser)
        |
        |  HTTP, same origin, LAN
        v
Python stdlib HTTP server (backend/app/server.py)
        |
        +--> service.py --> generators (math, sudoku, literacy, poem, pinyin, english)
        |                   curriculum.py (weekday weekly theme split over 5 days)
        +--> db.py --> SQLite database + daily backup copies
        +--> static files from frontend/ (index.html, app.js, style.css, hanzi-data.js)
```

There is no framework, no CDN and no third party runtime dependency. The backend uses only the Python standard library. The frontend is one HTML file, one CSS file and one JavaScript file written for old Safari (ES5 style syntax, no modern CSS features that iOS 12 lacks).

### Dependency hierarchy

```text
main.py -> server.py -> service.py -> curriculum.py -> generators/
                   |-> kinds.py -> generators/
                   \-> db.py
frontend/app.js -> /api/* -> server.py
```

Kind metadata (max levels, default counts, the short/medium/long tiers and their units) has one backend home, `kinds.py`. The service resolution, the server plan validation and the frontend option lists all read it, the frontend through `GET /api/meta` or the parent settings payload. Before this consolidation the same tables were copied in four places and had already drifted once.

The server owns transport, request validation and static file serving. The service owns day generation, judging, check-in and history rules. Generators own question content and never touch the database. `curriculum.py` owns only the weekday split; it calls generator data but does not write pages. The frontend never decides correctness for the record: it may lock correct answers locally, but the server re-checks every submission and stores the attempt.

## Daily generation

1. `GET /api/today` calls `service.get_today`, which calls `ensure_day` first.
2. If pages already exist for that date, nothing is generated. Only the guarded literacy heal may run.
3. Otherwise a random generator seeded with `kiddaily:<date>` makes the day deterministic. Repeating the call on the same day yields the same pages.
4. Weekend days use the saved weekend plan. Each plan entry is resolved by `_resolve_spec`: an `auto` kind is chosen at random, an `auto` level is chosen at random within that kind, and the count falls back to `DEFAULT_ITEM_COUNTS` or is normalised (math counts are always multiples of 3, at most 15; out of range levels and counts from older saved plans are clamped to the `kinds.py` limits). Weekend and practice literacy pages are sampled with interval weights from `_literacy_weights`: characters not seen recently, or never seen, are drawn more often. The sampling happens once, at generation time, and the result is snapshotted in the questions table, so later history never rewrites a page. The weekday literacy roster in `curriculum.py` stays a pure weekly shuffle by design.
5. Weekday days ignore the weekend plan. `curriculum.day_items` shuffles the theme pool with a seed built from the ISO year and week, cuts the pool to the week's size when one is set (literacy uses 40 per week), and returns the slice for that weekday, so Monday to Friday together cover the week exactly once.
6. Pages and questions are inserted in one transaction guarded by `UNIQUE(day, seq)` and `UNIQUE(page_id, seq)`. A concurrent request that loses the race rolls back and reads the pages the other request created.
7. The same `GET /api/today` also runs `backup_if_needed`: if no backup file exists for today, the database is copied with the SQLite backup API into `data/backups/` and only the newest 30 files are kept.

Free practice uses separate day keys starting with `practice-` and a non deterministic random source. Practice pages are trimmed to the newest 20. They never enter the daily pages list and never affect check-in, streaks or the calendar. The review entry in the practice chooser is also a practice page, but its items are snapshotted from the most recent wrongly answered questions that have no correct attempt yet (`create_review_page`), most recent first, one kind per page.

## Judging and check-in

1. `POST /api/submit` carries `page_id` and an answers object. The server checks the page exists and loads its real day from the database, so the client cannot forge the day.
2. `service.submit_page` rejects a page whose earlier pages are not yet passed (`PageLocked`, HTTP 409).
3. Auto judged kinds (math, sudoku, pinyin, english) are compared with the stored answer. Every attempt, right or wrong, is inserted into `attempts`. Already solved questions are reported locked and are not judged again.
4. Self check kinds (literacy, poem) take no answers. Submitting inserts one row into `page_completions`.
5. A page passes when every question has a correct attempt, or when its completion row exists. The day passes when every page passes. Only then is a check-in row written.
6. Stars come from the day's total wrong attempts: 0 wrong gives 3 stars, 1 or 2 gives 2, more gives 1. An existing passed check-in is never overwritten.
7. Current streak counts consecutive passed check-in days backwards from today, or from yesterday when today is not yet passed.

Unsubmitted answers are kept as a draft: the frontend debounces `POST /api/draft` writes into the `drafts` table, `GET /api/today` returns the draft per page, and any submit for that page deletes the draft so cleared wrong answers cannot resurrect on reload. Drafts never take part in judging.

Answers are stored in the `questions.answer` column and are not sent to the client. The sudoku solution is added to the payload only after that question is solved. Wrong answers are visible to the child only through the cleared input and the toast count; the server keeps the full attempt history even though no feature reads it back today except the star calculation.

## Storage model

One SQLite file, WAL mode, foreign keys on, one connection per request.

| Table | Owns |
|---|---|
| `pages` | One row per page. `day` is a date or a `practice-` key, `seq` orders pages in a day, `kind` is the page kind |
| `questions` | One row per item. `prompt` and `answer` are JSON text. `difficulty` stores the resolved level number |
| `attempts` | Every submitted answer with `is_correct`. Practice and daily attempts share this table, separated by the question's day |
| `drafts` | Latest unsubmitted answers per page, replaced on every save and deleted on submit |
| `page_completions` | Completion rows for self check pages only |
| `checkins` | One row per passed day, with stars, wrong count and completion time |
| `settings` | Key value store. Keys in use: `weekday_curriculum`, `weekend_plan` (JSON) |

There is no migration framework. `init_db` runs `CREATE TABLE IF NOT EXISTS`, so schema changes must be additive or handled by explicit heal code, as literacy pages already are.

## Parent settings and permissions

Parent endpoints require the PIN from the `PARENT_PIN` environment variable (default `1234`). The PIN is compared with `hmac.compare_digest`. `GET /api/parent/settings` takes it in the `X-Parent-Pin` header; the two POST endpoints take it in the JSON body. There is no session and no rate limiting; the PIN is re-sent with every parent request and held in frontend memory only.

`POST /api/parent/settings` validates through `_valid_plan` before anything is stored: 1 to 10 pages, known kinds, known levels per kind, math counts only in (3, 6, 9, 12, 15), sudoku at most 3 boards, pinyin and english at most 15. Invalid input gets HTTP 400 and nothing is written. The weekday curriculum key must exist in `curriculum.CURRICULA`.

Saved settings apply only to days generated afterwards. `POST /api/parent/reset-today` is the deliberate exception: it deletes today's pages, attempts and check-in, then regenerates today under the current settings. `RESET_ON_START=1` clears all pages, attempts, completions and check-ins at startup while keeping settings; it exists for local testing and must not be set in production. `GET /api/parent/report` is a read only weekly aggregate over existing attempts, questions and check-ins (this week's check-in days, per kind accuracy, literacy coverage where seen means presented at least once, not mastered). The weekend presets and the estimated minutes shown in the parent editor are frontend templates over the same plan shape; saving them goes through the same validated endpoint.

Child facing APIs (`/api/today`, `/api/submit`, `/api/practice`, `/api/history`) are unauthenticated by design. The deployment assumes a trusted home LAN. Question answers are still never exposed in payloads, so a curious child cannot read tomorrow's answers from the page source.

## Frontend state

`frontend/app.js` is a single immediately invoked function. Its mutable `state` object holds the loaded day, the currently viewed page, per question answers, locally locked correct ids, the selected math and sudoku cells, and the practice page when one is open.

Rendering is full re-render on every interaction (`renderAll` rebuilds the strip, the page and the actions). That is simple and correct at this size, and it is also the main cost of any future feature: page renderers for six kinds, the parent plan editor and the practice modal all share this one file and this one state object. Practice and daily flows duplicate the submit result handling in `applyPracticeResults` and `applyPageResults`.

Two browser features are used opportunistically and must stay optional: `speechSynthesis` voices are detected at runtime (Mandarin, Cantonese and English buttons appear only when a matching voice exists), and `hanzi-data.js` (841 characters, about 1.5 MB) is lazy loaded the first time a stroke animation is needed.

Static serving sends HTML with `no-store` and everything else with `no-cache` plus an ETag. The asset version is the newest modification time of `app.js`, `style.css` and `hanzi-data.js`; it is substituted into `index.html`, returned by `GET /api/version`, and polled by the frontend once a minute so an open iPad page can offer a refresh after an update.

## Deployment

One container from `python:3.14-slim`. The image contains `backend/` and `frontend/`; runtime data lives only in the `/data` volume, so replacing the image cannot lose records as long as the compose file keeps `./data:/data`. GitHub Actions builds `ghcr.io/leleleeeeee/kiddaily:latest` and a per commit tag on every push to `main`. The NAS compose file pulls `latest` and runs Watchtower hourly with `DOCKER_API_VERSION=1.40` for the UGOS Docker daemon.

## Invariants a change must preserve

1. Existing days and passed check-ins are immutable outside reset today. New generator or word bank changes reach only future days, through deterministic seeds.
2. The client never receives stored answers before solving. Any new kind must follow the same rule, including its practice mode.
3. Kind metadata lives only in `backend/app/kinds.py`. A new kind touches: its generator levels, `kinds.py` (max level, default and tier counts, validation caps), the `_resolve_spec` branch in `service.py`, and the two frontend kind lists (parent editor chips and the practice chooser select). Option labels and tiers are fetched from `/api/meta`, never re-typed in the frontend.
4. Self check pages (literacy, poem, and read/write language items) pass by the child's own confirmation recorded server side. They must remain required pages: the day cannot pass until every page passes.
5. Math counts stay multiples of 3 up to 15. Sudoku stays at most 3 boards per page. Pinyin and english pages stay single type. These limits are enforced in both `_valid_plan` and `_resolve_spec`.
6. Frontend code must remain runnable on iOS 12 Safari: ES5 syntax, no framework, no external requests, large touch targets, works in portrait and landscape.

## Source map

| Concept | Authoritative file |
|---|---|
| Day generation, judging, check-in, practice, review, drafts, report, backup | `backend/app/service.py` |
| Kind metadata single source | `backend/app/kinds.py` |
| Weekday theme split over 5 days | `backend/app/curriculum.py` |
| HTTP routes, PIN check, plan validation, static files | `backend/app/server.py` |
| Schema and connections | `backend/app/db.py` |
| Question content per kind | `backend/app/generators/` (`math_gen.py`, `sudoku.py`, `literacy.py`, `poem.py`, `pinyin.py`, `english.py`) |
| All frontend behaviour | `frontend/app.js`; layout and density `frontend/style.css`; structure `frontend/index.html` |
| Stroke data generation | `scripts/build_hanzi_data.py` -> `frontend/hanzi-data.js` |
| Deployment | `Dockerfile`, `docker-compose.nas.yml`, `.github/workflows/docker.yml` |

## Verification

- `backend/tests/` holds 60 unittest cases across generators, service rules, curriculum coverage, healing safeguards (completed literacy pages are never rewritten, and current format pages keep their configured character count), practice isolation, review page derivation from wrong attempts, draft save and clear, the parent report aggregate and HTTP behaviour including PIN, page locking and caching headers.
- The HTTP end to end test solves pages from the prompt alone, like a child, and asserts the check-in lands. It must pass on weekdays and weekends alike; weekday theme pages are read/write items answered with `ok`.
- Test count and coverage gaps: the frontend has no automated tests. Changes to `app.js` are checked with `node --check frontend/app.js` and manual browser runs at iPad sizes.
- Evidence gap: Watchtower behaviour on the NAS (`DOCKER_API_VERSION=1.40`) is documented in the README but was not re-verified from this machine. Stroke data is missing for the character in the poem Yuan Ri that the build script reports; that character shows enlarged without animation.
