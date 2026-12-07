# DSBA Hub: real backend, TypeScript frontend

This is the brief every builder and reviewer works from. The lead (main session) owns this file, the models,
the migrations, the shared test harness and `package.json`/`pyproject.toml`; ask for changes in your final
report instead of making them.

## What we are building

DSBA Hub was a front-end prototype: every page ran on demo data in the browser. This branch
(`feature/backend`, off `feature/dsba-pulse`) makes it real:

- **Backend:** Python 3.11+ (the image runs 3.12), FastAPI, SQLAlchemy 2 (synchronous, psycopg 3), Alembic,
  Pydantic v2.
- **Database:** PostgreSQL 16 or newer (the shared dev server and CI run 16; `compose.yaml` and production run
  17) on a named Docker volume, dumped daily into a backup bucket of its own (`python -m app.cli backup`).
- **Files:** S3 API. MinIO locally (moto on the shared dev machine and in the tests), AWS S3 or MinIO behind
  HTTPS in production. Cloudflare R2 is not supported: it has no presigned POST, which the upload policy needs.
  The bucket is private. Browsers upload and download directly with presigned URLs; the API never streams file
  bodies.
- **Frontend:** the existing React app moved to `web/` and converted to strict TypeScript, talking to the API
  through a client generated from the OpenAPI document.
- **Production:** one server running Docker Compose (`compose.prod.yaml`): Caddy (TLS, the built app, security
  headers) in front of the API, PostgreSQL, a daily backup and a daily sweep. `docs/backend/DEPLOYMENT.md` is the
  guide.

### Product rules (from Mohamed)

- **Public, no login:** reading is open, as it is today. That covers modules and lessons, the library (browse
  and download published files), the forum (read), the newsletter, the calendar, the Career Navigator,
  search and the grades calculator.
- **Needs an account:** posting, replying, voting, accepting answers, reporting, uploading, starring,
  reactions, notifications, synced lesson progress and account settings.
- **Sign-in:** an email address and a password (no email check), or "Continue with Google". Anyone can create an
  account. After the first sign-in the person picks a display name and their cohort (Year 1/2/3, or none). An
  account's address is *confirmed* only once Google vouches for it (decision D19).
- **Roles:** every account holds `student`; `rep` (student reps: moderate the forum and library, edit the
  calendar and newsletter) and `admin` (also people, roles and switches) come on top, and admins can add custom
  roles, which only confirmed accounts may hold. `DSBA_ADMIN_IDENTIFIERS` bootstraps admins, on a Google sign-in only.
  `python -m app.cli set-role ID ROLE...` sets someone's roles from the shell (slugs, such as `student admin`).
- **The grades calculator stays in the browser.** Students' marks are not sent to the server (privacy).

## Layout

```
api/                          Python backend
  app/main.py                 app factory and middleware (body caps, control characters, CSRF, CORS, headers)
  app/config.py, db.py        settings (DSBA_*; every one is in DEPLOYMENT.md, section 12), engine and session
  app/models/                 SQLAlchemy models, the schema: user access activity outbox content forum library
                              requests seniors newsletter notes board my_calendar noora daily daily_content bugs
  migrations/                 Alembic, one file per change (the drift test compares them with the models)
  app/schemas/                Pydantic models: the API contract
  app/core/                   errors, security (sessions, CSRF, client IP), access (boxes, features), headers,
                              pagination, text (slugs), links (link rules), time (UTC, Bahrain's today),
                              limits (a body cap a route sets itself), logs (the feed secret kept out of logs)
  app/routers/                thin HTTP layer, one file per area (mounted in routers/__init__.py):
                              health auth me progress notifications admin access features
                              forum reports requests seniors suggestions summary bugs
                              modules library uploads newsletter calendar feeds content site grades home
                              notes shared_notes lesson_topics board noora mini_noora daily daily_content
  app/services/               the logic:
                              accounts identifiers signin passwords google sessions mailer outbox notify
                              notifications summary
                              ratelimit audit access roles reports bugs
                              forum/ (threads, replies, votes, follows, search, views, visibility, notices,
                              taxonomy, settings, ...)
                              requests seniors suggestions gaps polls
                              library uploads storage search content modules module_editor
                              newsletter newsletter_settings newsletter_images calendar my_calendar career
                              past_questions question_tagging question_marks report_answers exam_names paper_text
                              text_extract drive drive_import timetable timetable_parse search_spelling
                              documents (the documents edited whole in Manage) site grades home (Home's first screen)
                              upload_budget notebook_uploads lesson_topics
                              notes note_doc shared_notes board/ (boards, cards, plans, files, reminders, export, common)
                              noora/ (ask, prompt, paper, settings)
                              daily/ (plays, today, rules, content, editor, bundle, streaks, badges, sudoku_engine, games/)
  app/seed/                   the seed loader and the starting content (data/*.json; data/daily: the Daily themes
                              and the word game's guess list)
  app/cli.py                  openapi, seed, set-role, backup, sweep, setup-bucket, mail-worker, push-worker, weekly-summary,
                              import-drive, exam-meta, text-worker, extract-texts, report-answers, texts-role,
                              daily-content, tag-questions, export-question-tags, dev-login, enable-features (`python -m app.cli --help` says what each does)
  tests/conftest.py           shared harness (each run makes its own database)
  tests/core|accounts|community|content|notes|board|noora|daily/   each area's tests
  Dockerfile, requirements.txt   the API image; requirements.txt is uv.lock exported with hashes
web/                          React + TypeScript
  src/api/                    client.ts (openapi-fetch + CSRF), errors, keys, paging, uploads, pictures,
                              queryClient, schema.d.ts (generated) and types.ts (its names)
  src/main.tsx, src/lib/      entry point; dates, share and useCopyLink, exams (zones and sittings), modules, pwa,
                              version, analytics (PostHog, only when built with a key), ink/ (the notebook's pen
                              strokes)
  src/auth/                   AuthProvider, useAuth, sign-in, access (boxes and features), preferences
  src/ui/                     the design system; ui/docEditor/ is the kit every document edited whole in Manage
                              uses (below)
  src/shell, src/state, src/styles, src/sw   app shell, shared state, tokens, the service worker
  src/features/               about access account board bugs calendar career daily forum grades home library
                              manage modules newsletter noora notes notifications onboarding papers requests
                              search site start; each meets the others only through its public.ts
  e2e/, playwright.config.ts  the end-to-end suite (Playwright, against the Docker stack: scripts/e2e.sh)
  Dockerfile, deploy/         the production image: the built app in Caddy (Caddyfile, CSP hashes)
compose.yaml, .env.example    local stack
compose.e2e.yaml              what scripts/e2e.sh changes for the end-to-end suite
compose.prod.yaml             production
scripts/                      check.sh (every check CI runs), e2e.sh, seed-real.sh, check-deploy.sh, install-hooks.sh
.github/workflows/            ci.yml (check.sh on every push), railway.yml (checks each dev deploy)
private/                      git-ignored: content kept out of the public repository (the Daily content file, below)
docs/backend/                 this brief, CMS.md (what students see and where it is edited), DEPLOYMENT.md
docs/reviews/                 reviewers' reports
```

Builders work on their own branch in their own git worktree and commit there; the lead merges. A builder that
needs a change in an area another builder holds says so in its report (file, what, why). Don't change
`package.json`, `pyproject.toml` or lockfiles without saying why in the report.

### Where each area lives

| Area | Routers | Services | Tables | Web |
|---|---|---|---|---|
| Accounts, sign-in, sessions | `auth`, `me`, `progress`, `notifications` | `accounts`, `identifiers`, `signin`, `passwords`, `google`, `sessions`, `notifications`, `notify`, `outbox`, `mailer`, `push`, `webpush` | `users`, `sign_in_attempts`, `google_logins`, `password_resets`, `user_sessions`, `notifications`, `lesson_views`, `lesson_resume`, `email_outbox`, `push_subscriptions`, `push_outbox` | `src/auth`, `account`, `notifications`, `onboarding` |
| Access, people, reports, the activity log | `access`, `admin`, `features`, `reports` | `access`, `roles`, `audit`, `reports` | `roles`, `role_boxes`, `user_roles`, `feature_switches`, `feature_switch_roles`, `reports`, `audit_log` | `access`, `manage` |
| Forum, with its categories, tags, guidelines and tips | `forum` | `forum/` (`taxonomy` and `settings` for Manage → Forum) | `forum_*` | `forum` (`forum/settings` is Manage → Forum) |
| Library, past papers, the Drive import, the text worker | `library`, `uploads` | `library`, `uploads`, `storage`, `past_questions`, `question_tagging`, `paper_tagging`, `question_anchors`, `exam_names`, `drive`, `drive_import`, `paper_text`, `text_extract` | `library_items`, `library_texts`, `library_stars`, `paper_questions`, `paper_question_topics`, `paper_question_flags`, `paper_taggings`, `drive_folders`, `uploads` | `library`, `papers` |
| Requests, "You asked, we did", the reps' gaps | `requests` | `requests`, `gaps` | `requests`, `request_me_toos` | `requests` |
| Modules and lessons, their editor and pictures, suggested videos | `modules`, `suggestions` | `modules`, `module_editor`, `suggestions`, `chapter_outlines` | `modules` (with `art`), `chapters` (with `outline`), `chapter_topics`, `lessons`, `video_suggestions` | `modules` (`modules/editor`) |
| Newsletter, its settings and pictures, polls | `newsletter` | `newsletter`, `newsletter_settings`, `newsletter_images`, `polls` | `newsletter_*`, `content_docs` | `newsletter` (`newsletter/settings`) |
| Programme calendar, each student's own calendar, its private feed and the widget feed | `calendar`, `feeds` | `calendar`, `my_calendar`, `widget` | `calendar_events` (`resit`), `personal_events`, `calendar_prefs`; `users.resits` | `calendar` (`mine.ts`, `MyEventDialog`, `WidgetsPage`, `widgetScript.ts`) |
| Career Navigator and its editor, seniors who answer | `content`, `seniors` | `career`, `content`, `documents`, `seniors` | `content_docs` (`career`), `uploads` (logos), `senior_profiles` | `career` (`career/editor`) |
| Site settings and the guides | `site` | `site`, `documents` | `content_docs` | `site`, `start` (`start/editor`) |
| Grades calculator's rules | `grades` | `grades`, `documents` | `content_docs` | `grades` (`grades/editor`) |
| Sunday summary, its words and time | `summary` | `summary`, `outbox` | `weekly_summaries`, `content_docs` | `manage` (`SummaryWords`) |
| Notebook (typed text, ink, pictures, PDFs) | `notes` | `notes`, `note_doc` | `notebooks`, `notes`, `note_ink`, `uploads` | `notes`, `src/lib/ink` |
| Boards (columns, labels, cards, checklists, files, comments, reminders, plans) | `board` | `board/` | `boards`, `board_*` | `board` |
| Mini Noora, her settings and script | `noora`, `mini_noora` | `noora/` (`settings` for Manage → Mini Noora) | `noora_limits`, `noora_usage`, `content_docs` | `noora` (`noora/page`, `noora/settings`) |
| Daily puzzles and their content | `daily`, `daily_content` | `daily/` (`editor`, `bundle` for Manage → Daily puzzles) | `daily_plays`, `daily_profiles`, `daily_themes`, `daily_theme_weeks`, `daily_items`, `daily_sets`, `daily_set_items`, `daily_seed`, `daily_guess_words`, `daily_nearest_words` | `daily` (`daily/editor`) |
| Bug reports | `bugs` | `bugs` | `bug_reports`, `uploads` (screenshots) | `bugs` |
| Search | `content` (`/search`) | `search` | the `search_vector` columns | `search` |

**Documents edited whole.** Site settings, the guides, the grades calculator's rules, Mini Noora's words, the
newsletter's settings, the Sunday summary's words and the forum's settings are each one JSON document in
`content_docs`, read and saved through `services/documents.py` (a `documents.Kind` each): the saved document, or its
starting content (`app/seed/data/<name>.json`) until the first save; a save that names the version it was edited from
(409 with the document's own code, such as `site_changed`, when someone saved first); and an audit entry with what
changed, before and after. The forum's categories and tags are tables of their own, saved with its document. Career
Navigator is a document of the same kind with a service of its own (`services/career.py`: it attaches logos when it
saves). The seven editors in Manage are built on `src/ui/docEditor` (`DocFrame` with its save bar and the "Load it
again" banner, `ListEditor`, `RowsEditor`, `docErrors` for the API's field errors); Career Navigator's editor
(`career/editor`) and the modules editor have their own. What each document holds, who edits it and where it starts
from is `docs/backend/CMS.md`, kept current, so this brief doesn't repeat it.

**Site settings** (`features/site`): `useSite()` reads GET /site once for the footer, About, the sidebar's links to
MyClass and the University, search's other words, the grades calculator's note and the guides' saved links; About
(`/about`) is a page of this feature, and `SiteEditor` is Manage → Site settings.

**Private content.** `private/` at the top of the repository is git-ignored. `private/daily-content.json` holds every
Daily puzzle with its answer; it never goes into the repository or a chat. A new environment gets it from Manage →
Daily puzzles → Load a content file (admins), or `python -m app.cli daily-content import FILE`; `daily-content export
FILE` writes one back (CMS.md, "Daily puzzles").

## The contract

`app/schemas/*` define every request and response. FastAPI turns them into `api/openapi.json`, and the web
app's types are generated from it (`web/src/api/schema.d.ts`). On the wire, fields are camelCase.

- Nothing is released, so shapes change directly: rename, remove or retype a field when that keeps the code
  simpler, with no aliases or deprecated fields (CLAUDE.md). Note every change in your report.
- After any change to a shape, regenerate both files together:
  `cd api && uv run --no-sync python -m app.cli openapi > openapi.json && cd ../web && npm run api:types`. CI fails while either file is stale: `tests/core/test_drift.py` compares
  `openapi.json` with what the app serves, `scripts/check.sh` compares `schema.d.ts` with `openapi.json`.
- Errors always look like `{"error": {"code", "message", "fields"?, "retryAfter"?}}`. Raise
  `ApiError` / `not_found()` / `forbidden()` / `conflict(code, msg)` / `invalid(field, msg)` /
  `rate_limited(seconds)` from `app.core.errors`. Codes are snake_case and stable; the web app branches on
  them. Messages are short, plain, and shown to students as they are. Every code is listed in
  `schemas/common.py` `ErrorCode`: a new one goes there first, mypy refuses any other,
  and the web app's `ApiError.code` is typed from it. One code per condition: `post_unavailable` for a deleted,
  hidden or removed target, `retry` when two writes collide, `thread_locked` only for a locked thread.
- Notification kinds are `schemas/notifications.py` `NotificationKind`; `notify()` takes nothing else and the
  database checks it (a new kind needs a migration).

## Backend conventions

- Handlers take dependencies from `app.core.security`: `DB`, `OptionalUser`, `CurrentUser` (401 if signed
  out), `ActiveUser` (also 403 when suspended or without a profile; use it for every write), `requires(box)`,
  `requires_any(...)` and `requires_admin()` (all need an active account with a profile), and `needs_feature(feature)`
  for the switches. A suspended account holds no boxes: a suspended rep sees and does what any student does.
- **Path operations are plain `def`.** The database layer (SQLAlchemy with psycopg) is synchronous, so FastAPI runs
  each handler in its threadpool; an `async def` handler would block the event loop while it waits on the
  database. Use `async def` only where everything inside awaits (FastAPI's own skill, `.claude/skills/fastapi`).
- **Client addresses** (rate limits, sessions, the audit log) come from `app.core.security.client_ip(request)`.
  It reads `X-Forwarded-For` only when the connection comes from `DSBA_TRUSTED_PROXIES` (production: Caddy).
  Never read the header yourself.
- **Authorization is checked in every write handler.** Owner or the box's holder, and never trust ids from the
  client. Return 404 (not 403) for things a person may not see, such as hidden posts or someone else's
  pending upload.
- **Transactions.** The request's session commits only when the handler calls `db.commit()`. Do the whole
  change, then commit once. Counters (`vote_count`, `reply_count`, `download_count`) are updated in the same
  transaction with SQL expressions (`Model.count + 1`), not read-modify-write in Python.
- **Time.** `app.core.time.utcnow()` returns UTC-aware datetimes. "Today" is `core.time.bahrain_today()`, and
  calendar days are days in `core.time.BAHRAIN`.
- **Notifications** go through `app.services.notify.notify(...)` (or `notify_all()` for every account). It never
  notifies an actor about their own action. The in-app notification always comes; for the kinds in
  `outbox.EMAIL_SWITCHES` an email is queued in the same transaction when the person has an email address and
  keeps that switch on (decision D1). For the kinds in `push.PUSH_SWITCHES` a push is queued for each browser where
  the person turned on "Notifications on this device" and keeps that kind's push choice on (only replies to your own
  posts start on; `app/services/push.py`, sent and signed by `webpush.py`). The mail worker
  (`python -m app.cli mail-worker`) sends queued emails and pushes with retries; never send either inside a
  request. **Audit** every moderation and admin action with `app.services.audit.record(...)`; actions on an
  account carry its name (`targetName`).
- **Shared rules:** slugs and ids from titles with `core.text.insert_with_unique_slug()`
  (a free one, retried on a race; a title without Latin letters gets a short id, decision D8), link and picture
  rules from `core.links`, a module from a request with `modules.require_module()`, how a person appears with
  `accounts.public_user()`, simple rate limits with `ratelimit.enforce()`.
- **Files.** Use `app.services.storage.get_storage()`. Browsers upload with a presigned POST (with
  `content-length-range` and an exact Content-Type) to `incoming/<uuid>`, which the bucket deletes after a day. On
  `complete`, the API checks what arrived (size, and an extension that matches an allowlisted type), copies it
  with `copy(..., if_match=<etag>)` to its final key (`library/<uuid>/<safe name>`, `forum/<uuid>/<safe name>`;
  `safe_file_name()`) under the allowlist's type, then checks the copy (size, and its first bytes against the
  type): no presigned policy can write a final key, so what passes is exactly what is served. Never trust the
  type the browser declared. Downloads are presigned GETs: attachments, or inline only for PDF and images
  (`presigned_get` refuses anything else inline).
- **Forum images** are served by `/api/v1/media/<id>` (a redirect to a short-lived link): to everyone only while
  the image is attached to a visible post (`Upload.thread_id` / `reply_id`), and always to its uploader and to
  moderators. Hiding or deleting the post hides its images too.
- **Clean-up** that can wait goes into the daily sweep (`python -m app.cli sweep`): uploads never attached to
  anything, old sign-in attempts, Google sign-ins and reset links, ended sessions, files of rejected or removed library items. Add to it instead of
  running clean-up inside a request.
- **Rate limits** live in the database: count rows in a time window (sign-in attempts per address and per
  network, threads/replies/uploads per user per hour), counted under an advisory lock. No Redis.
- **Search** uses the generated `search_vector` columns (`simple` config, GIN). Use
  `websearch_to_tsquery` for full queries, plus a prefix match on the last word for search-as-you-type.
- **Markdown** is stored raw and rendered by the web app, which must escape HTML. The server limits lengths
  and derives plain-text excerpts.
- Type everything, tests included (mypy strict: `uv run --no-sync mypy app tests`). Ruff's rule sets include
  `FAST` (dependencies and parameters in `Annotated`), `DTZ` (no naive datetimes), `S` (bandit), `ASYNC`, `PERF`,
  `PIE` and `FURB`; see `[tool.ruff.lint]` in `api/pyproject.toml`. Keep handlers thin: queries
  and rules live in small functions or a `services/<area>.py` you own.
- **Tests** (pytest) cover each endpoint's happy path, auth (guest / other user / rep), validation
  errors and rate limits. Fixtures from `tests/conftest.py`: `client_for(user=None)` (each call is a separate
  browser, with CSRF handled), `make_user(email=, name=, roles=, year=, confirmed=, password=)` (`roles` is a sequence of slugs, `("student",)` by default; `confirmed` defaults to true, as staff roles need it), `db`, `storage` (moto: a
  browser upload in a test is `storage.client.put_object(Bucket=storage.bucket, Key=..., Body=..., ContentType=...)`).
  Run `uv run --no-sync pytest tests/<your area> -q`. Every test run gets its own database. `scripts/check.sh`
  runs everything CI runs (ruff, ruff format, mypy, the whole suite with the drift checks, and the web checks).

## Frontend conventions

- Strict TypeScript, `.ts`/`.tsx`, with no `any`: use `unknown` and narrow. Use `import type` for types.
  Imports carry no extensions. Components take typed props, and shared shapes live next to their feature
  (`features/<x>/types.ts`). API models come from `src/api/types.ts`
  (`import type { ThreadSummary } from '../../api/types'`).
- **Data.** `api` + `call()` from `src/api/client.ts` inside TanStack Query hooks in `features/<x>/api.ts`
  (query keys as constants, mutations that invalidate or update the cache, optimistic updates for votes and
  stars). Every query has a loading, an empty and an error state, all in the existing design-system style.
- **TanStack Query's ESLint rules** (`@tanstack/eslint-plugin-query`, `flat/recommended`) run with the lint:
  everything a query function reads goes in its key. A query function that needs the client takes it from its
  context (`queryFn: ({ client }) => …`) rather than from a closure.
- **Effects are for syncing with things outside React** (react.dev, "You Might Not Need an Effect"). Derive values
  during render, put interaction logic in event handlers, and reset a component's state with a `key` instead of
  an effect that calls `setState`.
- **Accounts.** `useAuth()` gives `{ me, status, isModerator, isAdmin, requireAuth, openSignIn, signOut }`.
  Guard actions with `if (!requireAuth('Sign in to reply', retry)) return;`. Never hide public content
  behind sign-in.
- **Remove prototype-only code** as you take over a feature: seed or demo data, simulated classmates, mock
  file contents, the film hooks (`hub.forum.hidden`, frozen clocks), and localStorage stores for anything the
  server keeps.
- **Browser storage** holds device settings (the theme, Mini Noora's place, a guest's cohort and lesson progress,
  imported on sign-in) and a person's own unsent or private things: drafts, recent searches, the grades calculator's
  marks, Mini Noora's chats, Daily's pencil marks. Every key of the second kind starts with `hub.mine.`, so signing out
  removes it from localStorage and sessionStorage (`auth/queries.ts`, `clearPersonalStorage`): lab and library
  computers are shared. Practice scores on past papers are kept in the account (`/paper-scores`), private to the
  student.
- **Routing** is a data router at `/`: `createBrowserRouter` in `App.tsx`, the page table in `routes.tsx` (each page
  lazy), React Router 7 (`react-router-dom`; v6 had open-redirect advisories). `useLeaveGuard` (`src/state`, on
  `useBlocker`) asks before a navigation leaves unsaved edits behind, and `beforeunload` covers a reload. React Router
  allows one blocker at a time: the newsletter's issue editor has its own, and Manage has one for all its editors,
  which report their unsaved changes to it (`useUnsavedChanges`, `state/unsaved.ts`). Switching Manage's tabs keeps
  every draft; another page, or a module's form closing, asks first. Pages are read by slug (`/forum/:threadId`,
  `/library/:fileId`, `/newsletter/:slug` take the slug the API gives). Links from user content go through
  `ui/safeHref.ts`.
- **The first download** is the entry script and `vendor` (React, the router, TanStack Query, the API client; a chunk of
  its own in `vite.config.ts`, so a deploy leaves it cached). Every page is lazy (`routes.tsx`); Manage's editors are
  exported lazily from their features' `public.ts` and load inside Manage's `Suspense`; the ⌘K palette loads when it is
  first opened (`search/PaletteHost.tsx`); the notebook's text editor is the `editor` chunk. Only those editors import
  `ui/docEditor`, never through the `ui` barrel. Vite's 500 kB warning stays on as the alarm: no chunk should set it
  off.
- **Analytics** (PostHog) load only in a build with `VITE_POSTHOG_KEY` (`src/lib/analytics.ts`): page views only,
  anonymous. Never call `identify()` or send anything a student typed.
- **Keep the design.** Reuse `src/ui` and the CSS tokens; new UI (sign-in, upload, moderation queues) must
  look like it was always part of the app. Copy is plain, short and in sentence case. Errors say what
  happened and what to do. Keep it accessible: labels, focus management in dialogs, visible keyboard focus.
- **Progressive Web App (PWA):** `/manifest.webmanifest` and `/sw.js` (`web/src/sw/`, `web/src/lib/pwa.ts`).
  The service worker caches the app shell, fonts and static assets, and prompts "Reload" when an update is deployed.
- **Unit tests** (Vitest, `npm test`) sit next to the code as `<name>.test.ts` and cover pure modules: parsers,
  link checks, dates, reducers (`ui/safeHref.test.ts` is the pattern). Keep logic you want to test out of
  components.
- Check your work with `npm run typecheck` (the app, and the configs and e2e suite), `npx eslint src/<your area>`,
  `npm test` and `npx vite build --logLevel error`. Look at your pages in a browser (Playwright) on your own
  dev-server port.

## Development environment

With Docker (the usual setup, Mohamed's Mac): `docker compose up --build`. Without Docker: README, "Run it without
Docker". Either way:

| what | where |
|---|---|
| PostgreSQL | `127.0.0.1:5432`, user `dsba` / `dsba`, database `dsba`. Tests create their own databases (`DSBA_TEST_ADMIN_URL`). |
| S3 | MinIO in Docker (`http://localhost:9000`, console `:9001`), or moto without Docker; bucket `dsba-hub`, keys `dsba` / `dsba-dev-secret` |
| Email | Mailpit in Docker (`http://localhost:8025`); without Docker, the API's log (`DSBA_EMAIL_BACKEND=console`) or files (`file`) |
| Google | "Continue with Google" with `DSBA_GOOGLE_CLIENT_ID` and `_SECRET` (DEPLOYMENT.md, section 14); without them, passwords only |
| API | `http://127.0.0.1:8000` (`/api/v1/docs`); it reloads when a file under `api/app` changes |
| Web | `:5173`. Parallel agents each run their own Vite from their own worktree (`npx vite --port 5174` … `5178`); all pass `/api` to `:8000`. |

- **Sign in without the dialog** (development only):
  `cd api && uv run --no-sync python -m app.cli dev-login you@example.com --name "Test Student" --year 2 [--role rep]
  [--password …]` (in Docker: `docker compose exec api python -m app.cli dev-login …`). The account counts as
  confirmed, as if Google had vouched for it. It prints a token; set it as the
  `dsba_session` cookie for the app's host (Playwright:
  `context.add_cookies([{name:'dsba_session', value: token, domain:'127.0.0.1', path:'/'}])`).
- **Seed the dev DB:** `python -m app.cli seed` (the Docker stack's `api` service runs the migrations and the seed
  when it starts). `python -m app.cli enable-features` switches every feature on (development only, audited).
- **The mail worker** (`python -m app.cli mail-worker`; Docker starts one) sends notification emails and pushes,
  queues the Sunday summaries at the time set in Manage → Sunday summary, and turns board cards' and personal
  events' reminders into notifications.
- **The push worker** (`python -m app.cli push-worker`) sends the queued pushes and turns reminders into notifications,
  and sends no email, for where emails shouldn't go out yet (Railway dev); it runs instead of the mail worker.
  `cancel-queued-emails` drops the emails that waited before a mail worker first runs there.
- **The text worker:** `python -m app.cli text-worker` reads the words and makes the cover of each published PDF and
  Word file, for search inside papers. `extract-texts` does the files already there.
- **Mini Noora AI:** `DSBA_ANTHROPIC_API_KEY` and `DSBA_NOORA_MODEL` (default: `claude-haiku-5-5`) power
  rich AI answers when the `noora.ai` feature switch is turned on; without the key or when off, Noora answers in
  script mode.
- **Drive import pacing:** `python -m app.cli import-drive` imports linked Google Drive folders into S3/MinIO,
  pacing downloads (2 s apart) and handling Google automated-query rate-limit blocks.
- **Daily puzzles:** a fresh database has the themes and the guess list only. Load the private content file
  (`private/daily-content.json`, "Private content" above) to get puzzles.
- Keep test runs targeted and run long ones in the background; stop the dev servers you started when you finish.

## Access: boxes, admin powers and switches

The Access screen (`/admin/access`, admins) edits roles and switches; the rules are decision D11 and D12 below, and
the lists are `app/core/access.py` (`BOXES`, `FEATURES`), which the screen shows as they are written there.

| Box | What it allows | Held from the start by |
|---|---|---|
| `forum.post` | start threads, reply, vote, accept answers, edit your own posts; ask for files and dates (requests, "me too"); suggest videos | Student |
| `library.upload` | upload files for review; tag and flag past papers' questions | Student |
| `newsletter.react` | react to issues and vote in their polls | Student |
| `reports.create` | report a post or a file | Student |
| `forum.moderate` | hide, lock and remove threads and replies, forum reports; Manage → Forum (categories, tags, guidelines, tips) | Rep |
| `library.manage` | review uploads, add links, edit and remove items, library reports | Rep |
| `newsletter.manage` | write, edit, publish and delete issues; the newsletter's line and pictures | Rep, Newsletter manager |
| `calendar.manage` | add, edit and delete programme dates | Rep, Content manager |
| `career.edit` | Manage → Career Navigator | Content manager |
| `content.edit` | modules, chapters and lessons; suggested videos; Manage → Daily puzzles | Content manager |
| `guides.edit` | Manage → Guides: Results day, Choosing your electives | Rep, Content manager |
| `requests.manage` | answer and remove requests, and their reports | Rep |
| `summary.share` | a year's Sunday summary to paste into its group; its words and the time it goes out | Rep |
| `stats.view` | the hub's numbers | Rep |
| `people.suspend` | the people list; suspend and restore accounts | Admin only |
| `audit.read` | the activity log | Admin only |

Admin holds every box. These powers belong to Admin and are no box: roles and what each may do, giving roles, the
switches, account recovery, who reported something, suspending an admin, Site settings, the grades calculator's
rules, Mini Noora's words and her limits (Manage → Numbers), the notebook's upload limit and numbers (Manage →
Numbers), the daily upload budgets (Manage → Numbers), bug reports (Manage → Bugs) and loading a Daily content
file. Roles, people's roles, the switches, account recovery, Mini Noora's words and her limits also need a recent
confirmation: a session more than ten minutes old is asked for the password, or Google again (`SteppedUpAdmin` in
`routers/_base.py`, `sessions.require_step_up()`).

Every feature is a switch: off, on for some roles, or on for everyone. The baseline migration turns on the forum,
the library and its uploads, the newsletter, the calendar, Career Navigator, the grades calculator and Mini Noora;
every feature added since arrives off (`python -m app.cli enable-features` turns them all on in development).

## Security baseline (builders apply it from the start; the security reviewer checks it)

- Passwords (`services/passwords.py`): argon2id (argon2-cffi's RFC 9106 low-memory defaults), NFKC first; at least 8
  characters, not one of the 1,000 most common (`services/common_passwords.txt`), not the address, more than two
  different characters. Sign-in answers the same `invalid_credentials` for an unknown address, an account without a
  password and a wrong password, after the same work (a stand-in hash). Limits (decision D4): wrong passwords per
  address and network (an IPv4 address or an IPv6 /64) lock that pair for the hour; per address from everywhere they
  make browsers the account doesn't know back off (ten free a day, then doubling waits up to 16 minutes), while a known
  browser (`services/known_browsers.py`: an HttpOnly cookie with a nonce of its own and an HMAC of the account's id, its
  salt and the nonce, given at every sign-in, void after a takeover, a reset link or a password change) skips the
  back-off until its own wrong passwords use up the same ten; attempts per network; sign-ups per network per hour and
  day, each try counted. The rows hold a keyed hash of the address's rate-limit key, never the address, so a deleted
  account refills nothing. No email verification: an address is confirmed only by Google.
- Google (`services/google.py`): OpenID Connect code flow with PKCE (S256), a state that is single use, expires in
  ten minutes and must match a cookie of the browser that started it (no login CSRF), and a nonce. The ID token is
  checked against Google's JWKS (RS256 only), `iss`, `aud`, `exp`, `iat`, the nonce and `email_verified`. It returns
  only to a same-origin path, without its fragment or one-time parameters. Google outranks a typed address: it takes
  over an unconfirmed account with that address (password cleared, every session ended, audited `user.takeover`); a
  confirmed account's address never changes hands.
- Staff roles (anything beyond Student) need a confirmed account (`roles.set_user_roles`, `set-role`: 409
  `account_not_confirmed`); `DSBA_ADMIN_IDENTIFIERS` applies on a Google sign-in only.
- Forgotten passwords: Google, or an admin's reset link (`POST /admin/users/{id}/reset-link`, step-up): 256 bits,
  stored as SHA-256, one hour, single use, a newer one retires it, never for an account holding Admin, audited
  (`user.reset_link`, `user.password_reset`), and using it ends every session. The token travels in the link's
  fragment.
- Adding a password to a Google account, linking Google and deleting the account need a recent confirmation: a
  session less than 10 minutes old, or POST /me/step-up with the password (or Google again) (decision D2;
  `sessions.require_step_up()`). Changing a password needs the current one and signs out every other session.
- Sessions: a random token (256 bits) in an HttpOnly, SameSite=Lax cookie, stored only as a SHA-256. A session
  lasts `DSBA_SESSION_DAYS` (30) at most; there is no idle timeout yet (`docs/reviews/standards.md`, S-2). Rotate
  on sign-in, revoke on sign-out, and let people revoke other sessions. CSRF: the middleware checks every unsafe
  request for an `X-CSRF-Token` header equal to the CSRF cookie, and with a session the token must be the one bound
  to it (an HMAC of the session token: set at sign-in, replaced at sign-out), so a CSRF cookie planted by someone
  else fails. This is OWASP's signed double-submit pattern; SameSite=Lax is defense in depth on top, never instead.
  In production both cookies are `__Host-` cookies (Secure, `Path=/`, no `Domain`).
- Client addresses: `client_ip()` trusts `X-Forwarded-For` only from `DSBA_TRUSTED_PROXIES`, so nobody picks
  their own address for the rate limits.
- Authorization on every object: owner or the box's holder. Hidden, pending and removed things are 404 to others.
  A suspended rep or admin has no powers.
- Uploads: allowlisted extensions and types per purpose, size-capped in the presigned policy, uploaded to
  `incoming/` and checked again after the server-side copy to the final key, keys generated by the server.
  Downloads are attachments, except PDF and images, which are shown inline from a short-lived URL. Forum images
  are public only while their post is visible. Redirect only to the bucket or to a stored link URL (`https`
  only, validated when it is created).
- Output: the web app renders user markdown without raw HTML and allows only `http`, `https`, `mailto` and
  relative links, plus images from `/api/v1/media/`. Never use `dangerouslySetInnerHTML` with user
  content.
- Headers: the API sends `nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, a deny-all CSP and
  `Cache-Control: no-store` unless a handler sets its own (always `no-store` for signed-in JSON;
  `app/core/headers.py`). In production Caddy adds HSTS and the web app's CSP (scripts only from the app, the one
  inline script by hash): `docs/backend/DEPLOYMENT.md`, section 6.
- Production fails closed: the API refuses to start while any setting is unsafe (`Settings.production_problems`:
  secret key, cookies, origins, proxies, storage, email, raised limits) and lists every problem at once.
- The text worker opens files anyone could have uploaded, so it holds the least: in production it connects as its
  own database role, `dsba_texts`, which may only read `library_items` (and note a file's hash) and keep the words in
  `library_texts` (`paper_text.WORKER_GRANTS`; the `migrate` service runs `python -m app.cli texts-role` after every
  migration, with `DSBA_TEXTS_DB_PASSWORD`), and its own bucket key, which may only read `library/*` and write
  `covers/*`. It gets no secret key, mail, Google or AI key (`Settings.texts_problems` checks only the database and the
  bucket). Each file is read in a child process with a time and memory limit, an environment without settings, and a
  non-dumpable parent. DEPLOYMENT.md, sections 2 and 3, has the role, the key's policy and the settings.
- No personal data in public responses: `UserPublic` is `{id, displayName, year, badge}`, never an email address.
- Errors don't leak internals, and logs carry no passwords, tokens or full email addresses.

## Reviews and how the team works together

- Reviewers write to `docs/reviews/<role>.md`: `security-design.md`, `security.md`, `code-quality.md`,
  `ui-ux.md`, `student-test.md`. Each finding has a severity (blocker / major / minor), the file and
  line, what is wrong, and the fix.
- **Builders: check `docs/reviews/security-design.md` when it appears during your work and apply what
  concerns your area.** Note in your report which findings you addressed.
- Every agent ends with a report covering what it built, how it verified it (commands and results), any
  deviations from this brief or the contract, requests for the lead (schema or contract changes,
  dependencies), and open issues.

## Round 2 decisions (fix round after the reviews)

The reviews are in `docs/reviews/` (security, code-quality, ui-ux, student-test). The lead settled the product
questions they raised:

- **D1 Email notifications are real.** Notifications that matter go out by email to people who have an email
  address and keep the matching switch on: replies to your thread or reply, your answer accepted, your upload
  published or rejected, account security notices (already sent), new newsletter issues and date changes. Sign-up
  asks once whether to email them; that answer sets every switch, and until it is given nothing is emailed. Delivery uses an
  outbox table drained by a worker, so a slow mail server never slows a request and failures retry. The
  switches on Your account map one-to-one to these kinds, and the in-app notification is never silenced by an
  email switch.
- **D2 Step-up for account changes.** Adding a password or Google, and deleting the account, need a recent
  confirmation: the password, or Google again. A session alone is not enough.
- **D3 Hidden threads stay visible to their author.** The author can still open a hidden thread, with a banner
  saying a student rep hid it, and is notified when it is hidden. Everyone else gets a 404, as before;
  moderators see it with the hidden marker. No schema change: the reason travels in the notification.
- **D4 Sign-in lockout:** wrong-password lockouts apply to the pair of address and network (IP, or /64 for IPv6).
  Nothing locks the owner out from everywhere (SEC-67; Mohamed, 7 Dec 2026: "Do the standard please, I dont think
  locking make sense"). The standard is OWASP's device-cookie pattern with NIST SP 800-63B §5.2.2's throttling: every
  sign-in makes the browser *known* to the account (a signed, HttpOnly cookie for a year, with a nonce of its own); a
  known browser skips the per-address count and keeps its per-network limits, until its own wrong passwords in a day
  reach the ten everyone gets free (OWASP: the device cookie goes into lockout, not the account). Every other browser
  backs off after ten wrong passwords for the address in a day: a wait after each further one, from 1 minute doubling to
  16 minutes, so a guesser gets about 100 tries a day from any number of networks, plus at most ten per copied cookie. A
  cookie's entry is refused a year after it was made (the time is inside the HMAC). Addresses without an account back
  off the same way (D19). A takeover, a reset link and a password change rotate the account's salt, so old known
  browsers count for nothing. The same rules guard confirming it's you and changing the password.
- **D5 The newsletter editor is a form.** Sections and their blocks get real schemas, and reps edit them
  with fields, not JSON. It must work on a phone.
- **D6 Contribute means upload.** "Contribute" opens the library upload (sign-in first for guests). GitHub stays
  only as "Report a problem" on About.
- **D7 The year prompt never blocks.** A first-time visitor on any link sees the page, with a small prompt to pick
  a year, say they're not a student, or sign in.
- **D8 Titles without Latin letters** get a short id slug (`t-<6 chars>`), not `thread-2`.
- **D9 The library accepts images** (jpg, png, webp) for photos of handwritten notes, previewed inline.
- **D10 Kept as built:** reporters are visible to admins only; grades are cleared on sign-out; reading never
  needs an account.

Migrations: a builder that changes `app/models` adds one migration with the number it was given; the lead
re-chains them at merge.

## Round 4 decisions

- **D11 Access is by boxes, and roles are data.**
  - A box is one power, such as `newsletter.manage`. The code checks boxes, never role names.
  - A role is a named set of boxes that admins edit on the Access screen. A person may hold several roles.
  - Admin holds every box. A few powers stay with Admin and are no box: editing roles, giving roles, flipping
    switches, account recovery, seeing who reported something, and suspending an admin.
  - A suspended account holds no boxes. The last active admin can't lose Admin: the check locks the admins' role
    rows, and deleting your own account is refused while you're the last admin.
  - Admin powers need a fresh step-up (`step_up_required` otherwise). That covers roles, people's roles, switches,
    and reset links. A reset link for an account holding Admin answers 403.
  - The Student role holds only its four student-level boxes; adding any other answers 422 on `boxes`.
  - A role's badge passes the staff-words check, and only holders of Admin or Rep may use staff words in names.
  - Changing your own roles, suspension or account through the admin routes answers 409 `cannot_change_self`.
  - Without Admin, the people list searches display names only, and no people response carries an email address.
    Reports are listed and resolved by their area's box, and the excerpt shows only to a holder of that box.
  - Publishing a newsletter issue sends its cohort email only if none went out in the last 24 hours; otherwise it
    publishes without the email and the response says so.
- **D12 Feature switches live in the hub.** Each feature is off, on for some roles, or on for everyone, and admins
  flip it on the Access screen. The API enforces it: a switched-off feature answers 404 `feature_off`, and search
  leaves it out. Media, uploads, downloads, calendar feeds, stats, reports and queued emails follow their feature
  too. A test fails on any route that neither declares a feature nor is listed as feature-free. Admins see every
  feature, so they can try one before switching it on, except Mini Noora, her AI answers, the Daily puzzles, time
  stamps in recordings, revision plans, notifications on devices and notes on a lesson's page: those follow their
  switch for admins too (`ADMINS_FOLLOW_SWITCH` in `core/access.py`).
- **D13 PostHog stays anonymous analytics.** Its own feature flags stay off. Switches reach it only as the list of
  features on during a visit, set by the web app.
- **D14 Content editing needs an admin's session, not a fresh code** (Mohamed, 2026-10-18). Site settings and the
  grade rules save on an admin's normal session; only Mini Noora's instructions ask for a code after ten minutes.
- **D15 Round 13's product calls** (Mohamed, 2026-10-18):
  - Daily: an editor can fix today's puzzle; Correlations groups hold four to eight words, four a day; every win
    scores, however fast.
  - Notebook pictures sit in line or float anywhere on the page.
  - Personal events repeat weekly, every two weeks or monthly.
  - Sign-up asks whether to email replies, mentions and date changes; nothing is emailed until it's answered.
  - Practice scores for past papers are saved to the account; Home's To-do lists dated cards only.
- **D16 The notebook's upload limit is an admin setting** (Mohamed, 2026-10-19). Pictures, files and PDFs for notes
  are limited per student per hour by `notebook_limits.uploads_per_hour` (60 to start; 1-1000), counted apart from
  other uploads, which keep 20 an hour. Admins set it in Manage → Numbers on a normal session (as D14), audited as
  `notebook.limits`, beside the notebook's numbers: uploads in the last hour, 24 hours and 7 days, students refused
  at the limit, the top uploaders by count and by bytes (display names only, never an email address), and everyone's
  note files against the sum of their rooms (`GET /admin/notebook`, admins only). Each student's counts per day
  (`notebook_upload_days`) are in their export and go with the account. A released file shown in a note again counts
  against the room again and must fit (409 `notes_full`).
- **D17 A guest's Daily plays are kept on sign-in** (round 13, ST-24). The browser sends each play's moves to
  `POST /daily/{day}/{game}/keep`; the server replays and checks them, refuses a puzzle the account has opened, keeps
  a play finished before a fix as practice, and limits keeps per account and per address. Trade-off: the history is
  the browser's word (no signed guest tokens), so a guest could try a puzzle in private windows and keep the best
  play; the same scouting is open to anyone with a second browser, so the Daily accepts it.
- **D18 Daily upload budgets are an admin setting** (Mohamed, 2026-10-20; security review SEC-14). Every upload counts,
  by the size it declares when it starts, against the whole hub's budget (20 GB in 24 hours to start) and its
  account's (1 GB), in `upload_limits` (`services/upload_budget.py`). Over either, POST /uploads answers 429
  rate_limited with the wait until it fits. Admins set both in Manage → Numbers (`GET`/`PUT /admin/uploads`) on a
  normal session, audited as `uploads.limits`.
- **D19 Passwords and Google instead of one-time codes** (Mohamed, 2026-10-21). Students sign up with an email address
  and a password, with no email check, or continue with Google; codes, texts and phone numbers are gone. Only Google
  confirms an address: staff roles and the admin bootstrap need it, and Google takes over an unconfirmed account
  with its address. A forgotten password: Google, or an admin's one-time reset link (the hub sends no email for it).
  Sign-in never tells whether an address has an account (the same answer, the same work, the same back-off, D4);
  sign-up does, with a clear "An account already uses this email address" (SEC-71, kept: Mohamed, 7 Dec 2026, called
  it standard).

- **D20 Claude checks forum pictures and posts** (Mohamed, 2026-11-08; `services/forum/checks.py`, switch
  `forum.auto-check`, stored off). With the switch on, Claude Haiku 5.5 checks each new forum picture before anyone but
  its uploader and the moderators sees it, and each thread and reply just after it is posted or edited, so typing
  never waits. Moderators' own pictures and posts aren't checked. The check runs as a background task in the API
  right after the request (one check per request, and at most 2 requests running one at once, so a slow Anthropic
  can't take the thread pool every plain endpoint shares); the mail worker runs the rest and any still due (a run
  that died is retried, up to 3 times). A request's timeout is at most 90 seconds, so three tries end before a run
  counts as dead (5½ minutes).
  - **Sent to Anthropic:** the rules (`checks.SYSTEM`), and either the picture (each frame, up to 4 of an animated
    GIF, shrunk to 1568 pixels a side and re-encoded as JPEG, so its metadata stays behind) or the post's text (a
    thread's title and body, a reply's body, with `<`, `>` and `&` escaped so it can't close the prompt's tags;
    picture links in it are `/api/v1/media/<upload id>`). A picture over 40 million pixels (or its frames together
    over 160 million) isn't decoded at all: it counts as "couldn't be checked". Never the
    author's name, email or account id, the file's name, or the thread's other posts.
  - **Its answer:** a fixed JSON shape, `{reason, category, verdict: clear | flag}`, reason first so Claude says what
    it saw before it decides (COM-487: with the verdict first, it flagged a student's own phone and email while its
    reason called them fine); categories `sexual`,
    `violence`, `self_harm`, `harassment`, `personal_data`, `exam_leak`, `other`.
  - **Stored:** a `content_checks` row per picture, thread or reply: verdict, category, Claude's short reason (300
    characters at most), the model, the cost and the times. The reason is also the note of the Hub's report. The
    request's tokens count toward Claude's monthly budget (`noora_usage`, without a person, `source = 'forum_check'`;
    the daily cap adds up these rows, so every request counts, a run an edit replaced too). Neither the picture
    nor the text is copied anywhere.
  - **Logged:** the target's type and id, the verdict and the category. Never the text, the picture or the reason.
  - **Flagged:** a picture stays hidden (`uploads.check_state = 'held'`); a post is hidden (status `hidden`). Either way
    the author is told in a notification, and a report from the Hub (no reporter, reason `hub_flagged`) goes to
    Reports. A moderator closing it decides, and the author is told how it ended: dismissed shows the picture, or the
    post when the check was the last to hide it ("Your thread is back up"); a post a rep hid since stays hidden.
    Resolved removes the picture or keeps the post hidden, with the rep's note as the reason. A post its author
    deleted is left as it is and the report just closes. Claude's safeguards declining to read it (stop reason `refusal`) counts as
    flagged: the decline is itself a sign of what it holds.
  - **The check fails** (no API key, the daily cap `DSBA_FORUM_CHECK_DAILY_CENTS` or the monthly budget reached, a
    timeout after `DSBA_FORUM_CHECK_TIMEOUT_SECONDS` and two retries, an API error, an answer cut off or not the
    JSON, a picture that can't be read): a picture **stays hidden** (fail closed: a picture can't be unseen) and its
    uploader is told; a post **stays up** (fail open: an outage mustn't hide the forum). Either way the Hub reports
    it as "couldn't be checked" (`hub_unchecked`), so a moderator looks. Dismissing that report only closes it: the
    check never hid the post, so there is nothing to undo.
  - **Edits:** an edit queues the post's check again; one landing while Claude reads the older text makes that run
    stand down (its cost still counts), so the newest text is what decides. A post is sent to Claude at most 5 times
    an hour (`checks.RECHECKS_PER_HOUR`), so one account can't spend the day's cap or Noora's monthly budget by
    editing. An edit past that isn't sent: the post is hidden as flagged (category `edits`) until a rep looks. This
    fails closed, unlike an outage, because a run of harmless edits mustn't leave an unchecked last one up. A clear check after an
    edit closes the post's open report from the Hub.
  - **Privacy notice line:** "Pictures and posts in the forum are checked by an outside service, Anthropic (the
    maker of Claude), for content against the forum's rules. It sees the picture or the text only, never your name
    or account."
  - **Shared notes and library uploads (COM-384, 2026-11-30; `services/check_targets.py`, switches
    `notes.auto-check` and `library.auto-check`, stored off).** The same engine, queue, rules, daily cap (one cap
    for every target) and Reports. A note shared with a module is checked each time it is shared or updated: its
    pictures wait for the check (`shared_notes.check_state`, fail closed), its text, handwriting and files stay up
    (fail open); flagged, the copy is hidden and reported from the Hub, and a rep decides as for a post. A
    student's library upload is checked while it waits for review, and the verdict only shows in the review queue:
    a person still publishes or rejects it. **Sent:** a note's title, typed text (40,000 characters), its files'
    names, its pictures (each whole, at most 10), its handwriting drawn as pictures (4 sheets) and its PDF, Word,
    PowerPoint and text files (40,000 characters of text in all, 4 pages or pictures each, 30 pictures in all,
    read in the sandboxed reader); an upload's title, description, author, file name and file. These are what the
    module's students or the library would show, so file names go too. Never the writer's or uploader's name,
    email or account.
    **After review (COM-409):** while a note is checked its PDF, Word and PowerPoint files wait with its pictures,
    and each such file is read whole (20 pages or pictures, found by name and by first bytes) or the note waits for
    a rep; every frame of an animated picture is read (24 at most, at 768 px), forum pictures too; shared notes and
    library uploads spend at most half of the daily cap (`noora_usage.source = 'notes_check'`), so the forum keeps
    its half; a rep who hides or shows a note from its page closes the Hub's report; reps read "Not checked" with a
    plain sentence (`checks.for_reps`), and the raw reason stays on the row. A student in crisis (`wellbeing`) is
    flagged for a rep and left up; their pictures still wait.
    **After the re-check (COM-414):** an Office file's media, embeddings, ink and ActiveX parts count toward its
    whole read, so video, sound or drawn ink keeps it held; a held Word or PowerPoint file's text must fit (40,000
    characters); reading has its own 90 s in `checks.STALE`. **Accepted gap:** .doc, .ppt, .xls and .xlsx in a
    shared note aren't read or held (they download, never open in the browser).
    **Swearing (COM-423):** swear words and vulgar words in any language or spelling are flagged as `profanity`,
    even when mild or between friends (the line: would daytime TV bleep it), and hidden like any other flag. The
    founder asked for "profanity" to be caught (COM-370); the earlier "mild swearing between friends is fine" came
    from a ticket. Banter without a swear word, figures of speech, exclamations and look-alike study words stay up;
    an emoji doesn't make an insult friendly (COM-424). **Accepted gap:** study work that quotes real swear words as
    data (a tweet dataset for sentiment analysis, a filter word list) is flagged and waits for a rep; an
    exception for "quoted as data" would be an easy way round the rule.
    **Study posts, Gulf/Arabizi swearing and sampling (COM-473):** `exam_leak` applies only to a sitting that has
    not ended yet (past years and finished sittings, and students' own answers to them, stay up); `personal_data`
    allows the author's own volunteered phone number, email or handle so classmates can reach them; words are judged
    by their meaning in the sentence rather than shared letters with a swear word; `profanity` and `harassment`
    explicitly cover Gulf dialect and Arabizi (including consonant digits and lecturer/classmate curses). Requests
    omit `temperature`, `top_p` and `top_k`: `claude-haiku-5-5` rejects non-default sampling values such as temperature=0 with HTTP 400
    (Anthropic docs: `thinking#sampling-parameters`, `models/haiku-5-5/migration-guide#remove-sampling-parameters`,
    verified 2026-12-01). Low effort controls thinking depth and cost, not determinism; repeated evaluations
    measure consistency.
    **After review (COM-474):** English swear words misspelt on purpose to get past a filter (fcuk, sh1t) are
    `profanity` again, English only and with no general "swapped" clause, so Arabizi digits (5=خ) aren't read as
    swaps of a swear word (COM-472's t81); an offer to sell or privately send an exam's questions or answers that names no past year
    or finished sitting is `exam_leak`. **Accepted gap:** the check can't tell whether a volunteered phone number
    or email really is the author's, so "text me on <number>" stays up even when the number is a classmate's; a
    student can report it.
    **Round 3 (COM-487):** `SCHEMA` asks for `reason`, then `category`, then `verdict`, so the decision follows the
    stated reason (round 2 flagged an own phone and email every run while the reason called them fine). Friendly
    name-calling with no swear word (an animal, a fool) and slang that only means "bad" stay up; Gulf/Arabizi slang
    for the genitals, anus or backside (alone, as an exclamation or put "on" a thing) and curse formulas built on
    them or on excrement are `profanity` in any spelling. The rules quote no test item. The rule text was written by
    23:09 +0300 on 7 Dec and committed at 23:12:33 (`22ecc966`), 2 min 14 s after COM-486's blind commit `fc26eb3`
    (23:10:19); nobody on COM-487 opened the blind set before the rules commit, and its author never saw the rules.
