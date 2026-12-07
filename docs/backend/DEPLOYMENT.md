# Deploying DSBA Hub

Production runs on one server with Docker Compose (`compose.prod.yaml`): Caddy in front, the API, PostgreSQL, the
mail and text workers, and two daily jobs (backup, sweep). Files live in an S3 bucket outside the server. Local
development uses `compose.yaml` instead.

```
browser ──https──▶ web (Caddy: TLS, the built app, /api/* and the MCP sign-in's /.well-known/oauth-* proxied, security headers, 1 MB body cap)
   │                  └──▶ api (FastAPI, no published port) ──▶ db (PostgreSQL 17, volume pgdata)
   └──presigned POST/GET──▶ bucket (AWS S3, or MinIO behind HTTPS)
mail: the email outbox (in db) ──SMTP──▶ your mail relay      (DSBA_EMAIL_BACKEND=off: no email; the worker still runs)
texts: published library files ──extract text──▶ search index (in db)
backup (daily): pg_dump ──▶ backup bucket (its own key)      sweep (daily): uploads, sign-in records, sessions, old files
sign-in: email and password, or Google ──OpenID Connect──▶ accounts.google.com (section 14)
```

## 1. Before you start

- A server with Docker and the Compose plugin, ports 80 and 443 open, and a DNS name pointing at it
  (`DSBA_DOMAIN`, e.g. `hub.example.com`). Caddy gets and renews the certificate itself.
- An S3 bucket for files and a second bucket for backups (section 3), with a key for the API, one for the text
  worker that can only read the library's files and write their covers (section 3), and one for backups (section 7).
- An SMTP account for notification emails, account notices and the Sunday summary (any provider's relay), or none:
  with `DSBA_EMAIL_BACKEND=off` the hub sends no email at all (section 4, "Running without email").
- For "Continue with Google": an OAuth client in Google Cloud Console (section 14). Without it students sign in with
  an email address and a password only, and nobody can become an admin through `DSBA_ADMIN_IDENTIFIERS`.
- An Anthropic API key (`DSBA_ANTHROPIC_API_KEY`) if Mini Noora's AI answers (`noora.ai`) or the forum's automatic check
  (`forum.auto-check`) are turned on (section 11). Without it, the check holds every new forum picture for a student rep.

## 2. Settings

Copy `.env.example` to `.env` next to `compose.prod.yaml`, keep only its production block and fill it in.
Compose stops at once if a required variable is missing, and the API refuses to start while any setting is unsafe
for production. It lists every problem in one go, for example:

```
app.config.ConfigError: DSBA Hub won't start in production until these settings are fixed:
  - DSBA_SECRET_KEY must be a random string of at least 32 characters, not the development one (...)
  - DSBA_EMAIL_BACKEND must be smtp or off (it is 'console'): the console and file backends don't deliver notifications.
```

What production refuses (`app/config.py`, `Settings.production_problems`):

| Setting | Rule |
|---|---|
| `DSBA_SECRET_KEY` | at least 32 characters, not the development value |
| `DSBA_DATABASE_URL` | set (compose builds it from `POSTGRES_PASSWORD`) |
| `DSBA_COOKIE_SECURE` | true (the default in production) |
| `DSBA_SESSION_DAYS` | 1 to 30 |
| `DSBA_SESSION_COOKIE`, `DSBA_CSRF_COOKIE` | start with `__Host-` (the defaults in production are `__Host-dsba_session` and `__Host-dsba_csrf`); `DSBA_COOKIE_DOMAIN` empty |
| `DSBA_WEB_ORIGINS`, `DSBA_WEB_BASE_URL` | `https://` only; `*` is refused in every environment |
| `DSBA_TRUSTED_PROXIES` | set (the reverse proxy's address, or `127.0.0.1/32` with no proxy), never `0.0.0.0/0` or `::/0` |
| `DSBA_SIGN_IN_FAILURES_PER_ADDRESS_NETWORK_PER_HOUR`, `DSBA_SIGN_IN_FREE_FAILURES_PER_ADDRESS`, `DSBA_SIGN_INS_PER_NETWORK_PER_HOUR`, `DSBA_SIGN_UPS_PER_NETWORK_PER_*`, `DSBA_GOOGLE_STARTS_PER_NETWORK_PER_HOUR`; `DSBA_SIGN_IN_BACKOFF_SECONDS`, `DSBA_SIGN_IN_BACKOFF_MAX_SECONDS` | the first ones at their defaults or lower, the two waits at their defaults or longer, unless `DSBA_ALLOW_RAISED_LIMITS=true` says otherwise is on purpose (the launch fortnight, section 13) |
| `DSBA_GOOGLE_CLIENT_ID`, `DSBA_GOOGLE_CLIENT_SECRET` | set together or not at all (in every environment); both empty turns "Continue with Google" off |
| `DSBA_S3_*` | bucket and keys set, not the development keys; the endpoint set explicitly (empty for AWS S3); what browsers use (`DSBA_S3_PUBLIC_ENDPOINT_URL`, else `DSBA_S3_ENDPOINT_URL`) is `https://`; `DSBA_S3_CREATE_BUCKET` false (the default in production) |
| `DSBA_EMAIL_BACKEND` | `smtp`, with `DSBA_SMTP_HOST` set and `DSBA_EMAIL_FROM` on your own domain; `DSBA_SMTP_STARTTLS` true, unless `DSBA_SMTP_PORT` is 465 (TLS from the start). Or `off`: no email, and no SMTP setting is checked (section 4, "Running without email") |
| `DSBA_VAPID_PRIVATE_KEY`, `DSBA_VAPID_SUBJECT` | both or neither (section 11); the key a P-256 private key, the subject `mailto:` or `https://` |

Every other setting, the optional ones included, is in section 12.

Also in production: the API docs (`/api/v1/docs`) and `/api/v1/openapi.json` are off (the web app's types come
from `api/openapi.json` in the repository), and `python -m app.cli dev-login` refuses to run. The API image sets
`DSBA_ENV=production` itself, so a container started without settings fails instead of running in development mode.

**The text worker** (`texts`) gets only `DSBA_ENV`, its database URL and the bucket settings, and checks only those
(`Settings.texts_problems`): it opens files anyone could have uploaded, so it holds no secret key, mail, Google or AI
key. Its database URL uses its own role, `dsba_texts`, with the password `DSBA_TEXTS_DB_PASSWORD` (letters, digits,
`-` and `_`: it goes in the URL as it is). The `migrate` service creates the role after the migrations, or sets its
password again, with only what the worker needs: reading `library_items` and noting each file's hash, and keeping
the words in `library_texts` (`python -m app.cli texts-role`, `paper_text.WORKER_GRANTS`). Its bucket key is its own
too (section 3).

## 3. Object storage

**Supported stores:** AWS S3, and MinIO (served over HTTPS to browsers). Browsers upload with a presigned POST
(the policy pins the type and the size range), which **Cloudflare R2 does not support**: R2 only takes presigned
PUT/GET. Moving to R2 would need a presigned-PUT upload path in the API and in the web app's two uploaders; until
then R2 is not supported.

Browsers reach the bucket on the store's own host (`*.amazonaws.com`, or a MinIO host on another domain),
never on a subdomain of the app: a file served from there could otherwise set cookies for the app.

**Set the bucket up once** (CORS for the app's origin, and a lifecycle rule that deletes what is left under
`incoming/` after a day: uploads that were never completed):

```sh
docker compose -f compose.prod.yaml run --rm api python -m app.cli setup-bucket
```

It needs a key that may change the bucket's configuration; run it with an admin key in the environment if the API's
own key can't (`-e DSBA_S3_ACCESS_KEY_ID=... -e DSBA_S3_SECRET_ACCESS_KEY=...`). If the store refuses lifecycle
rules, the command says so: then delete old `incoming/` objects another way (the daily sweep deletes the uploads'
rows and the objects it knows about).

**The API's key** needs `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` on `arn:aws:s3:::<bucket>/*`
(presigned uploads and downloads, the checks and the server-side copy after an upload, removals) and
`s3:ListBucket` on `arn:aws:s3:::<bucket>` (the health check's HEAD on the bucket). Nothing on the backup bucket.

**The text worker's key** (`DSBA_TEXTS_S3_ACCESS_KEY_ID`, `DSBA_TEXTS_S3_SECRET_ACCESS_KEY`) only reads the
library's files and writes their covers:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::<bucket>/library/*" },
    { "Effect": "Allow", "Action": "s3:PutObject", "Resource": "arn:aws:s3:::<bucket>/covers/*" }
  ]
}
```

On AWS, attach it to an IAM user of its own. On MinIO, the same JSON is a policy:
`mc admin policy create <alias> dsba-texts texts.json`, then `mc admin user add <alias> <key> <secret>` and
`mc admin policy attach <alias> dsba-texts --user <key>`.

**`DSBA_BUCKET_ORIGIN`** is the origin presigned URLs point at; the Content-Security-Policy allows uploads to it,
and images, PDF previews and media from it. With `DSBA_S3_FORCE_PATH_STYLE=false` the URLs use the bucket's own
host: on AWS `https://<bucket>.s3.<region>.amazonaws.com`, on a Railway bucket `https://<bucket>.t3.storageapi.dev`;
with path-style URLs (MinIO) it is the endpoint's origin, e.g. `https://files.example.com`.

## 4. Start

```sh
docker compose -f compose.prod.yaml up -d --build          # migrate runs first, then the API and Caddy
docker compose -f compose.prod.yaml run --rm api python -m app.cli setup-bucket
docker compose -f compose.prod.yaml run --rm api python -m app.cli seed
docker compose -f compose.prod.yaml run --rm api python -m app.cli set-role you@example.com student admin   # after you continue with Google once
```

`scripts/seed-real.sh --prod` does the seed and also brings the files of the library's Google Drive folders into the
library (section 10).

`DSBA_ADMIN_IDENTIFIERS` gives the Admin role to a listed address only when its owner **continues with Google** while
the hub has no active admin at all: it starts the hub. A password sign-up with the same address gets nothing (nobody
checked that address), and Google takes such an account over when its owner arrives. Once anyone is an admin it does
nothing, so Admin taken from a listed person stays taken, even if they delete their account and sign up again. Keep it
to your own address; you can empty it once you are signed in as admin.
`set-role` sets exactly the roles you name, and writes an audit entry. Like Manage, it gives a role beyond Student
only to an account whose address Google confirmed: the person continues with Google once first.

**Daily puzzles' content.** The seed loads the Daily themes (out of the rotation) and the public guess list (into a
list under 5,000 words, so a content file loaded first doesn't leave The Word refusing everyday guesses), but no
puzzles: the answers stay out of the repository. Load the content file (on Mohamed's Mac,
`/Users/mohamed/dsba-hub/private/daily-content.json`; `private/` is git-ignored), then edit it in Manage → Daily
puzzles:

```sh
docker compose -f compose.prod.yaml run --rm -v /path/to/daily-content.json:/tmp/daily.json:ro api \
  python -m app.cli daily-content import /tmp/daily.json
```

Where there is no shell (the Railway dev site), an admin does the same in Manage → Daily puzzles → Load a content
file: Check shows what it would add and leave, Load loads it. Either way it adds what the database lacks and never
overwrites what editors changed, so loading it twice changes nothing; themes join the rotation once every game has
what it needs. `daily-content export FILE` writes the database's content back to a file (it holds every answer: keep
it private). `docs/backend/CMS.md` has the details.

**Updating:** `git pull && docker compose -f compose.prod.yaml up -d --build`. The `migrate` service applies new
migrations before the API starts. Run `seed` again after updates that change the reference content (it never
overwrites what reps changed).

**Health:** `GET /api/v1/health` (the API image's healthcheck uses it); logs with
`docker compose -f compose.prod.yaml logs -f api`. Logs carry no passwords, tokens or full email addresses.

**Emails.** Notification emails and account notices go into the `email_outbox` table with the change it is about, and the `mail` service
(`python -m app.cli mail-worker`) sends it: a failed send is retried with growing waits (30 s, 1 min, 2 min, ... up
to 6 hours) and given up after 8 tries, with a warning in its log (`docker compose -f compose.prod.yaml logs -f
mail`). Several workers may run (`docker compose -f compose.prod.yaml up -d --scale mail=2`): each email is claimed
by one. Sent, failed and cancelled emails are deleted after 30 days. An email is cancelled when its time comes if
the person turned that switch off, changed their address or deleted the account.

The same worker keeps the hub's clock: on Sunday, from the time set in Manage → Sunday summary (Bahrain time), it
queues the week's summaries, and within a minute of their time it turns the reminders on board cards and on students'
own calendar events into notifications. It also sends the pushes (section 11), tags newly published past papers and
runs the forum checks the API left (a forum picture whose check never runs stays hidden). Without a running `mail`
service, none of these happen.

**Running without email** (`DSBA_EMAIL_BACKEND=off`; the launch runs this way, COM-254). No mail provider is needed:
leave `DSBA_EMAIL_FROM` and every `DSBA_SMTP_*` unset. Then:

- nothing is queued for email: no notification emails, account notices or Sunday summaries (`email_outbox` stays
  empty). Notifications still come in the Hub, and as pushes to phones and computers (section 11);
- the web app is told (`GET /api/v1/auth/session` answers `"email": false`), so no screen offers an email: Your account
  has no Emails section, sign-up doesn't ask about emails, the newsletter has no "Tell me about new issues" box, and
  Manage → Sunday summary is only the text reps paste into their year's group;
- the `mail` worker still runs, with the same start command (`python -m app.cli mail-worker`, in compose and on
  Railway): it sends no email, only the pushes, and it turns reminders into notifications, tags past papers and runs
  the forum checks. Its log says "email is off: sending pushes, reminders and jobs only" at start. Don't run
  `push-worker` in its place: that one does no tagging and no forum checks;
- a forgotten password is reset by an admin: Manage → Access → People → the person → **Reset link**, which works once
  within an hour (or the person continues with Google, if it is set up).

To turn email on later: set up SMTP (`DSBA_EMAIL_BACKEND=smtp` and the settings above), run `python -m app.cli
cancel-queued-emails` once (nothing should be waiting, but it is cheap), and restart the workers so the mail worker
runs. People who signed up while it was off never answered the question about emails, so they get no notification
emails until they turn a switch on in Your account.

**Text of papers.** Search finds words inside published PDF and Word files. The `texts` service
(`python -m app.cli text-worker`) reads each newly published file once, in a child process limited to 60 seconds
and 1 GB, and skips files over 60 MB; scans have no text and stay findable by title only. The child process can't
see the worker's settings: its environment holds none, and the worker makes itself non-dumpable before it starts
one, so the child (the same user) can't read them from `/proc/<worker>/environ` or the worker's memory either. And
the worker holds only its own database role and bucket key (section 2). After deploying it the first time, or after
a big import, read the files already there: `docker compose -f compose.prod.yaml run --rm texts python -m app.cli
extract-texts`, which reads their words and makes their covers (`--retry` reads failed and empty files again).

## 5. Client addresses and the proxy

Per-IP limits (sign-ins and sign-ups above all), sessions and the audit log use the client's address. The API takes it from
the TCP connection, and reads `X-Forwarded-For` only when the connection comes from one of `DSBA_TRUSTED_PROXIES`
(addresses or CIDRs; none by default). It then reads the header from the right and takes the first address that
isn't a trusted proxy, so whatever a client writes in the header itself is ignored; a value that isn't an IP address
counts as no address. uvicorn runs with `--no-proxy-headers` so it doesn't rewrite the peer first.

In `compose.prod.yaml`, Caddy has a fixed address on the internal network (`DSBA_PROXY_IP`, default `172.30.0.10`,
in `DSBA_DOCKER_SUBNET`, default `172.30.0.0/24`; change both if that subnet is taken) and is the only trusted proxy.
Caddy drops any `X-Forwarded-For` a client sends and writes the client's address. The API publishes no port.

**Behind Cloudflare or another CDN**, Caddy sees the CDN's addresses: put the CDN's ranges in Caddy's
`DSBA_EDGE_PROXIES` (space-separated; the Caddyfile's `trusted_proxies`) **and** in `DSBA_TRUSTED_PROXIES`, so both
skip them when reading the header.

**On Railway** (production's host, Mohamed's call, SEC-50), Railway's edge proxy ends TLS and is the only way in:
Caddy sees the edge's address, and the API sees Caddy's address on the project's private network. Railway doesn't
publish the edge's addresses, but nothing else can reach a service without a TCP proxy, so trust the private ranges:
- the web service (Caddy): `DSBA_EDGE_PROXIES=private_ranges 100.64.0.0/10`. Caddy then keeps the edge's
  `X-Forwarded-For` and adds the edge's address, reading it from the right (`trusted_proxies_strict`).
- the API service: `DSBA_TRUSTED_PROXIES=private_ranges,100.64.0.0/10` (`private_ranges` means Caddy's list:
  10/8, 172.16/12, 192.168/16, 127/8, fd00::/8 and ::1). The API reads the header from the right, skips Caddy and the
  edge, and finds the browser; anything a browser wrote in the header itself stays to the left and is ignored.
- Never give either service a public TCP proxy or a second public domain that skips Caddy.
- Check it once after deploying: sign in, open Your account → Sessions, and confirm the address shown is your own
  (compare with any "what is my IP" page). If it shows a 100.64.x.x or fd12:… address, an edge or Caddy address is
  missing from the lists: add its range to both. If the edge's addresses are public ones, Railway has changed how it
  connects; ask Railway support for its edge ranges rather than trusting everything.

## 6. Security headers

Caddy (`web/deploy/Caddyfile`) sets on everything: `Strict-Transport-Security: max-age=31536000; includeSubDomains`,
and `X-Content-Type-Options` and `Referrer-Policy` where the answer has none. On the web app's pages:

```
Content-Security-Policy: default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'sha256-<theme script>';
  style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://i.ytimg.com <bucket>; media-src 'self' https:;
  font-src 'self' data:; connect-src 'self' <bucket>; frame-src https://www.youtube.com
  https://www.youtube-nocookie.com https://vc.bibf.com <bucket>; object-src 'none'; base-uri 'self';
  form-action 'self'; frame-ancestors 'none'; worker-src 'self'; manifest-src 'self'
```

- No inline script runs except the theme script in `index.html` (applied before first paint): its hash is computed
  from the built page when the image is built (`web/deploy/csp-hashes.mjs`), so it always matches. `javascript:`
  links can't run either, whichever renderer lets one through.
- `'wasm-unsafe-eval'`: the notebook's PDF reader (pdf.js) decodes scanned pages (JBIG2, JPEG 2000) with
  WebAssembly it fetches from the app's own `/assets/pdfjs-<version>/`. It allows compiling WebAssembly only, never
  `eval` of JavaScript; without it pdf.js falls back to slower plain-JS decoders.
- `style-src 'unsafe-inline'`: React sets inline `style` attributes; styles can't run script.
- Turning analytics on needs the PostHog host in `connect-src` (`DSBA_CSP_CONNECT_EXTRA`) and nothing else
  (section 9).
- Hashed assets (`/assets/*`) are cached for a year; everything else revalidates, so a deploy shows at once.
- The installed app: `/manifest.webmanifest` and a service worker, `/sw.js` (`web/src/sw/`), both from the app's
  own origin. The worker keeps the app shell, the built files and the public images, and never an answer from
  `/api/` or another site (the bucket's short-lived links). A new deploy installs beside the running one and the app
  offers "Reload" (`web/src/lib/pwa.ts`). To take the worker out, deploy a `sw.js` that unregisters itself.
- Request bodies to `/api/*` are capped at 1 MB (413 above that). Files never pass through the API.

The API adds its own headers to every answer (`app/core/headers.py`): `nosniff`, `Referrer-Policy: no-referrer`,
`X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; ...`, and
`Cache-Control: no-store` (always for signed-in JSON).

**Cookies.** The session cookie and the CSRF cookie are `__Host-` cookies in production (Secure, `Path=/`, no
`Domain`). The CSRF token is bound to the session (an HMAC of the session token), set at sign-in and replaced at
sign-out. The web app reads the CSRF cookie by the name it was built with: `VITE_CSRF_COOKIE` (web/Dockerfile and
compose.prod.yaml pass `__Host-dsba_csrf`) must match `DSBA_CSRF_COOKIE`.

## 7. Backups

The `backup` service runs `python -m app.cli backup` when it starts and every 24 hours after:

- `pg_dump` (plain SQL, gzipped) of the whole database except the rows of `otp_challenges` and `user_sessions`
  (a restore signs everyone out, which is what you want after a restore anyway);
- uploaded to `DSBA_BACKUP_BUCKET` under `DSBA_BACKUP_PREFIX` (`backups/db/<UTC time>.sql.gz`) with **its own
  key** (`DSBA_BACKUP_ACCESS_KEY_ID`/`DSBA_BACKUP_SECRET_ACCESS_KEY`; the API service never receives it), and the
  endpoint and region of the main store unless `DSBA_BACKUP_S3_ENDPOINT_URL`/`DSBA_BACKUP_S3_REGION` say otherwise;
- encrypted at rest by the store (`DSBA_BACKUP_SSE`: `AES256`, or `aws:kms` with `DSBA_BACKUP_KMS_KEY_ID`; `none`
  only for a store without server-side encryption);
- then all but the newest `DSBA_BACKUP_KEEP` (14) dumps are deleted.

Without `DSBA_BACKUP_*` (development), dumps go to the main bucket under `backups/db/` with the API's key.

The job holds only the database and its backup key (`DSBA_ROLE=backup`: production checks just those for it), never
the secret key, mail, texts or AI keys. **When a run fails**, it writes `BACKUP FAILED` to its log, exits with status
1, and the service tries again an hour later. Set `DSBA_BACKUP_PING_URL` to a dead man's switch (healthchecks.io, or
any monitor with a ping URL; a daily period with a few hours' grace): every good run pings it, a failed run pings
its `/fail`, and a job that stops running stops pinging, so the monitor emails you either way.

**Recommended:** give the backup key only `s3:PutObject` and `s3:AbortMultipartUpload` on
`arn:aws:s3:::<backup bucket>/backups/*`, turn on versioning or Object Lock on the backup bucket, keep dumps with a
lifecycle rule, and set `DSBA_BACKUP_KEEP=0` (a write-only key can't list or delete old dumps; with a number there
the job says it could not prune them). Nobody holding the API's key, or the backup key, can then read or delete
existing backups.

The uploaded files themselves are not in the dump: turn on versioning on the files bucket too.

### Restore

Use a key that can read the backup bucket (not the backup job's write-only key).

```sh
# 1. Pick and download a dump
aws s3 ls s3://<backup bucket>/backups/db/
aws s3 cp s3://<backup bucket>/backups/db/20261010T020000Z.sql.gz .

# 2. Stop everything that writes to the database
docker compose -f compose.prod.yaml stop web api backup sweep

# 3. Recreate the database (this deletes what is there now)
docker compose -f compose.prod.yaml exec db psql -U dsba -d postgres \
  -c "DROP DATABASE dsba WITH (FORCE)" -c "CREATE DATABASE dsba OWNER dsba"

# 4. Load the dump
gunzip -c 20261010T020000Z.sql.gz \
  | docker compose -f compose.prod.yaml exec -T db psql -U dsba -d dsba -v ON_ERROR_STOP=1 -q

# 5. Bring the schema up to date (the dump may be older than the code) and start again
docker compose -f compose.prod.yaml run --rm migrate
docker compose -f compose.prod.yaml up -d
```

Everyone signs in again afterwards. Try a restore into a scratch database now and then: a backup you have never
restored is a hope, not a backup.

## 8. The daily sweep

The `sweep` service runs `python -m app.cli sweep` when it starts and every 24 hours after. It deletes:

- uploads never attached to anything (a library item, a forum post, a note, a card, a newsletter picture, a module's
  picture, a Career Navigator logo, a bug report) a day after they were made, and board files taken off their card or
  whose card is gone: the object, then the row;
- sign-in attempts the limits count, older than two days (the longest window is a day), "Continue with Google"
  sign-ins older than a day, and reset links that ended more than a day ago;
- sessions that expired or were revoked more than 30 days ago;
- the files of library items rejected or removed more than a week ago (the item stays, without its file);
- the addresses kept on bug reports and on guests' Daily plays kept at sign-in after a day, and the screenshots of
  bug reports closed (fixed or won't fix) more than 90 days ago (the report stays, without its screenshot);
- the IP address on audit log entries older than 90 days (the entry stays). The privacy notice (`/privacy`) promises
  this.

It holds only the database and the bucket (`DSBA_ROLE=sweep`). A failed run writes `SWEEP FAILED`, pings
`DSBA_SWEEP_PING_URL/fail` and is tried again an hour later, as the backup is.

## 9. Analytics (optional)

PostHog is off unless the web image is built with a project key. Without one the SDK is not even downloaded. To turn
it on, set in `.env` (here with PostHog's EU cloud; without `VITE_POSTHOG_HOST` it is the US one,
`https://us.i.posthog.com`, and that is the host the CSP needs):

```
VITE_POSTHOG_KEY=phc_...
VITE_POSTHOG_HOST=https://eu.i.posthog.com
DSBA_CSP_CONNECT_EXTRA=https://eu.i.posthog.com
```

and rebuild the web image (`docker compose -f compose.prod.yaml up -d --build web`). The SDK then loads in a chunk of
its own after the app and sends only page views and page leaves, to that host only (`web/src/lib/analytics.ts`):

- no autocapture of clicks or inputs, no session recordings, surveys, heatmaps, exceptions or remote feature flags
  (nothing PostHog's side can turn on later), and no scripts from PostHog's CDN, so `script-src` needs no exception;
- no cookies (it keeps its random visitor id in `localStorage`), anonymous visitors only (the app never calls
  `identify`), and nothing at all from browsers that send Do Not Track or Global Privacy Control;
- URLs without their query string or hash (search terms stay in the browser), and no page titles (a thread's title
  is what a student wrote).

In the PostHog project settings, also turn on **Discard client IP data**. Use a new project: the key of an old one
is in the repository's history (security review SEC-8).

## 10. The real content: `scripts/seed-real.sh`

One command fills the install with the real content, in the compose stack:

1. the migrations (`alembic upgrade head`);
2. the reference content (`python -m app.cli seed`): modules, calendar, newsletter, career and the library's links;
3. the files in the library's Google Drive folders (`python -m app.cli import-drive`), copied into the bucket as
   library files.

It is safe to run again. The seed adds only what is missing and never overwrites what reps changed or deleted
(modules are the exception: the seed file is their source, so they are refreshed). The import skips every file an
earlier run brought in, even one a rep has removed since.

**The Google API key.** The library's Drive folders are shared with "anyone with the link", so an API key is enough:

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project.
2. APIs & Services, Library: enable the **Google Drive API**.
3. APIs & Services, Credentials: create an **API key**, then edit it: under API restrictions, restrict it to the
   Google Drive API. Under application restrictions, you can also limit it to the server's IP address.
4. Put it in `.env` next to `compose.prod.yaml`: `DSBA_GOOGLE_API_KEY=...`.

Only the import's own container gets the key: `seed-real.sh` passes it by name (`-e DSBA_GOOGLE_API_KEY`), never on
a command line, and the API, the mail worker and the daily jobs never hold it. The import sends it in a request
header, never in a URL, and never prints or logs it.

**A service account (only if a folder needs one).** A folder shared with chosen people only can be shared with a
service account instead:

1. In the same project, IAM & Admin, Service accounts: create one (it needs no role), then Keys, Add key, JSON.
2. Copy the key file to the server outside the repository, and let only the container's user (uid 10001) read it:
   `sudo chown 10001 /etc/dsba/google-importer.json && sudo chmod 400 /etc/dsba/google-importer.json`.
3. In `.env`: `DSBA_GOOGLE_SERVICE_ACCOUNT_FILE=/etc/dsba/google-importer.json`. `seed-real.sh` mounts it read-only
   into the import's container.
4. Share each such folder with the account's email address, as a viewer.

With both set, the key is tried first and the service account takes over where Drive refuses the key. A folder
limited to BIBF's Google domain can't be shared with an account outside it: the import lists it, and its files have
to be uploaded through the library by hand.

**First, a dry run:**

```sh
scripts/seed-real.sh --prod --dry-run
```

The migrations and the seed still run (both are safe to repeat, and the plan reads the links the seed loads). The
import then reads every linked folder and prints its plan without downloading anything. Per module and link it shows
each file it would import (`+`, with its size), what it skips and why (`-`), folders Drive failed to list (`!`),
folders Drive refused (`x`) and how many files are already in the library (`=`). Then it lists the links that
aren't folders (single files and Google Docs stay links) and, again, the refused folders with their module and link.
Check two things:

- **Refused folders:** share each with "anyone with the link" (or with the service account), or leave it as a link.
- **Past papers:** their exam year and zone come from their file names (`app/services/exam_names.py`). A paper whose
  name says neither gets neither; it still shows when no year is chosen.

**Then the real run:**

```sh
scripts/seed-real.sh --prod                # prints the plan, then asks before importing (--yes: doesn't ask)
scripts/seed-real.sh --prod --limit 20     # or a first batch: check the files in the library, then run it again
```

The files go to `library/drive/<module>/<Drive file id>/<name>` in the bucket and are in the library at once,
published, with their link's kind and module; students' notes keep their author. Google Docs and Slides become PDFs,
and Sheets become XLSX files (Google exports at most 10 MB of a file). The library's rules apply: only its file
types, at most `DSBA_MAX_UPLOAD_MB` per file (counted while downloading, whatever Drive says), and each file's first
bytes must match its type. The links stay. Large files go up in parts: the API's key needs nothing more than
section 3 lists, but give it `s3:AbortMultipartUpload` too, so a failed upload leaves no parts behind.

Downloads are 2 seconds apart (`--pace SECONDS` changes that). Drive's quota errors are retried with growing waits.
After many downloads in a row Google may block the network for a while with its "automated queries" page: the
import waits it out (1, 2, 4, 8 and 10 minutes), then doubles its pace; a block that outlasts the waits stops the run.
Files Drive won't hand over (downloads turned off, flagged as abuse) are listed with the reason and their Drive link.
Skipped and failed files aren't marked as imported: run the command again later and it carries on and tries them
again. Each real run is one entry in the audit log ("library import", from the server); a
dry run, or a run with nothing to import, changes nothing. `--module ID` imports one module's folders only.

Locally, `scripts/seed-real.sh` (without `--prod`) does the same in the `compose.yaml` stack, into MinIO, with the key
in the `.env` of your checkout. Without the script, the import alone is
`docker compose -f compose.prod.yaml run --rm -e DSBA_GOOGLE_API_KEY api python -m app.cli import-drive` with
`--dry-run`, `--module ID`, `--limit N`, `--pace SECONDS` or `--yes`.

## 11. Mini Noora, the Sunday summary, bug reports and notifications on devices

**Mini Noora's AI answers** come from Claude. Put `DSBA_ANTHROPIC_API_KEY` in `.env` (compose passes it to the API's
services, never to the text worker), then turn on `noora.ai` in Access; it arrives off. The model is `DSBA_NOORA_MODEL`
(`claude-haiku-5-5` by default; it thinks before it answers, at `DSBA_NOORA_EFFORT`). When Claude's safeguards decline a
question, the student is told she can't help with that one, and the log keeps the decline's category only. Admins set
her daily limit per student and the monthly budget in Manage → Numbers (an account under a week old asks at most 5
a day, and an answer the student drops is charged what Claude used, so fresh sign-ups can't spend the month); also
set a monthly spending limit on the Anthropic workspace as a backstop. Without the key, or with `noora.ai` off, she answers from her script, which admins
edit in Manage → Mini Noora, and calls nobody.

**The Sunday summary** is an email of the week ahead for each year, for students who keep its switch on. Turn on
`summary` in Access. The `mail` service queues it on Sunday from the time set in Manage → Sunday summary and sends it;
nothing else needs scheduling. `python -m app.cli weekly-summary` queues this week's at once (for whoever hasn't had
it), and `--preview YEAR` prints a year's text and sends nothing.

**Notifications on phones and computers (web push).** A student turns on "Notifications on this device" on Your
account, and the browser's push service (Google's, Apple's, Mozilla's or Microsoft's) then delivers the Hub's
notifications to that device, even with the Hub closed: free, with no account at any of them. Only replies to your
own posts come at first; each student turns on the other kinds. On an iPhone or iPad it works only in the Hub added
to the Home Screen (iOS 16.4 or later). To turn it on:

1. Make the hub's key once per environment: `python -m app.cli vapid-key` prints `DSBA_VAPID_PRIVATE_KEY=...`. Keep
   it secret, and never make a new one for a running hub: browsers subscribed with the old key's public half, so a
   new key stops every device's notifications until each student turns them on again.
2. Set `DSBA_VAPID_PRIVATE_KEY` and `DSBA_VAPID_SUBJECT` (`mailto:` an address you read, or the hub's `https://`
   address: the push services write there if the hub misbehaves) on the API and on the worker that sends them:
   - the `mail` worker (`python -m app.cli mail-worker`), which sends the emails and summaries too; or
   - where pushes should go out but emails shouldn't yet, a push worker instead (`python -m app.cli push-worker`,
     the API's image): it sends the pushes and turns the reminders that have come into notifications, as the mail
     worker does, and sends no email. Run one or the other: the mail worker sends the pushes too, and the emails.
     Both at once is safe (each push is claimed by one worker) but pointless.

   With the push worker, the emails the notifications queue wait, unsent, and are never purged. **Before a mail
   worker first runs there**, cancel them, or the whole backlog goes out at once: `python -m app.cli
   cancel-queued-emails` (`--older-than 24` keeps the last day's).

   The Railway dev environment runs the push worker as its `push-worker` service and no mail worker, so dev sends
   notifications to devices and no emails. With email off (section 4), run the mail worker instead: the push worker
   doesn't tag past papers or run the forum checks.
3. `push` in Access ("Notifications on phones and computers") arrives **on for everyone**, so it works as soon as the
   key and the worker are there. Set the key before people use a new environment: without it, Your account still
   shows "On this device", but turning it on fails (`GET /push/key` answers 404). Switched off, it is gone for admins
   too.

Each device's subscription belongs to the signed-in session that made it: signing out (or out of every device)
stops that device's notifications. A push waits in `push_outbox` and the mail worker (or the push worker) sends it with
retries, as the emails; a device its push service no longer knows (404, 410) is forgotten. Turning `push` off drops what waits and
keeps the devices.

**Bug reports.** Anyone, guests included, can send one ("Report a bug" in the account menu, the More drawer, the
command palette and About), and a signed-in reporter can add a screenshot. They are kept in `bug_reports` and admins
triage them in Manage → Bugs. A report goes when its reporter deletes their account; the sweep forgets a report's
address after a day and its screenshot 90 days after it is closed (section 8).

## 12. Every setting

The API and its workers read their settings from the environment, with the prefix `DSBA_` (`app/config.py`), and
from a `.env` in the directory they run in (`api/` without Docker). In production, `compose.prod.yaml` passes each
service only the variables it names, so a setting it doesn't list keeps its default there even when `.env` sets it:
add it to the service's `environment` first. The defaults suit development; section 2 lists what production refuses.

| Setting | Default | What it is |
|---|---|---|
| `DSBA_ENV` | `development` | `development`, `test` or `production` (the API image sets `production`) |
| `DSBA_SECRET_KEY` | development value | keys the sign-in limits' address hashes, the CSRF tokens and the private calendar and widget feeds' addresses (a new key gives every feed a new address) |
| `DSBA_DATABASE_URL` | the local `dsba` database | PostgreSQL, `postgresql+psycopg://…` |
| `DSBA_WEB_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | the app's origins, comma-separated (CORS, CSRF) |
| `DSBA_WEB_BASE_URL` | `http://127.0.0.1:5173` | the app's address: in emails, in reset links, and Google's redirect URI (`<it>/api/v1/auth/google/callback`, section 14) |
| `DSBA_SESSION_COOKIE`, `DSBA_CSRF_COOKIE`, `DSBA_BROWSER_COOKIE` | `dsba_session`, `dsba_csrf`, `dsba_browser` (`__Host-` ones in production) | cookie names; the web app's `VITE_CSRF_COOKIE` must match the second; the third marks a known browser (SEC-67) |
| `DSBA_SESSION_DAYS` | `30` | how long a session lasts at most |
| `DSBA_COOKIE_SECURE`, `DSBA_COOKIE_DOMAIN` | false (true in production), none | cookies only over HTTPS; a cookie domain (empty in production) |
| `DSBA_TRUSTED_PROXIES` | none | addresses or CIDRs whose `X-Forwarded-For` is read (section 5) |
| `DSBA_SIGN_IN_FAILURES_PER_ADDRESS_NETWORK_PER_HOUR` | `10` | wrong passwords for one address from one network (an IPv4 address, or an IPv6 /64) before that pair waits out the hour (decision D4) |
| `DSBA_SIGN_IN_FREE_FAILURES_PER_ADDRESS`, `DSBA_SIGN_IN_BACKOFF_SECONDS`, `DSBA_SIGN_IN_BACKOFF_MAX_SECONDS` | `10`, `60`, `960` | wrong passwords for one address from everywhere in a day before a browser the account doesn't know backs off; the first wait after each further one, doubling up to the max (about 100 guesses a day). A browser that signed in to the account before (the known-browser cookie) skips the back-off until its own wrong passwords reach the free ones (D4, SEC-67) |
| `DSBA_SIGN_INS_PER_NETWORK_PER_HOUR` | `60` | password sign-ins from one network, right or wrong |
| `DSBA_SIGN_UPS_PER_NETWORK_PER_HOUR`, `DSBA_SIGN_UPS_PER_NETWORK_PER_DAY` | `10`, `30` | new accounts (tries included) from one network |
| `DSBA_GOOGLE_STARTS_PER_NETWORK_PER_HOUR` | `60` | "Continue with Google" started from one network, finished or not |
| `DSBA_GOOGLE_CLIENT_ID`, `DSBA_GOOGLE_CLIENT_SECRET` | none | "Continue with Google" (section 14); off while either is empty |
| `DSBA_EMAIL_BACKEND` | `console` | `smtp`, `file` (into `DSBA_EMAIL_FILE_DIR`, default `var/mail`), `console`, or `off` (no email; section 4) |
| `DSBA_EMAIL_FROM` | `DSBA Hub <no-reply@dsba-hub.local>` | the sender |
| `DSBA_SMTP_HOST`, `_PORT`, `_USERNAME`, `_PASSWORD`, `_STARTTLS` | `127.0.0.1`, `1025`, none, none, false | the mail relay |
| `DSBA_ALLOW_RAISED_LIMITS` | false | lets production run limits above their defaults (the e2e suite raises them) |
| `DSBA_S3_ENDPOINT_URL` | `http://127.0.0.1:9000` | the store; empty for AWS S3 |
| `DSBA_S3_PUBLIC_ENDPOINT_URL` | none | the endpoint browsers use, when it differs (Docker) |
| `DSBA_S3_REGION`, `DSBA_S3_BUCKET`, `DSBA_S3_FORCE_PATH_STYLE` | `us-east-1`, `dsba-hub`, true | the bucket's region and name; path-style URLs (MinIO) or not (AWS) |
| `DSBA_S3_ACCESS_KEY_ID`, `DSBA_S3_SECRET_ACCESS_KEY` | the development emulator's | the API's key (section 3) |
| `DSBA_S3_CREATE_BUCKET` | true (false in production) | prepare the bucket at start-up (development) |
| `DSBA_UPLOAD_URL_TTL_SECONDS`, `DSBA_DOWNLOAD_URL_TTL_SECONDS` | `300`, `300` | how long presigned links last |
| `DSBA_MAX_UPLOAD_MB`, `DSBA_MAX_IMAGE_MB` | `50`, `8` | the largest file and picture; the web app states the same limits in `web/src/api/uploads.ts`, so change both |
| `DSBA_TEXTS_DB_PASSWORD` | none | the password of the text worker's database role (section 2); letters, digits, `-` and `_` |
| `DSBA_BACKUP_BUCKET`, `DSBA_BACKUP_PREFIX` | none, `backups/db/` | where dumps go (section 7) |
| `DSBA_BACKUP_S3_ENDPOINT_URL`, `DSBA_BACKUP_S3_REGION` | the main store's | the backup bucket's store, when it is another one |
| `DSBA_BACKUP_ACCESS_KEY_ID`, `DSBA_BACKUP_SECRET_ACCESS_KEY` | none | the backup key, set together or not at all |
| `DSBA_BACKUP_SSE`, `DSBA_BACKUP_KMS_KEY_ID`, `DSBA_BACKUP_KEEP` | `AES256`, none, `14` | encryption at rest, and how many dumps to keep (0: all) |
| `DSBA_PORTAL_HOSTS` | `bibf.edu.bh,bibf.com,london.ac.uk` | the hosts Site settings' links to BIBF and the University (MyClass, the UoL portal, the regulations, exam entry and results) may point at, each with its subdomains; anything else is refused (SEC-64) |
| `DSBA_ADMIN_IDENTIFIERS` | none | email addresses that get Admin when they continue with Google while the hub has no active admin |
| `DSBA_GOOGLE_API_KEY`, `DSBA_GOOGLE_SERVICE_ACCOUNT_FILE` | none | the Drive import only (section 10) |
| `DSBA_ANTHROPIC_API_KEY`, `DSBA_NOORA_MODEL` | none, `claude-haiku-5-5` | Mini Noora's AI answers (section 11) |
| `DSBA_FORUM_CHECK_MODEL`, `DSBA_FORUM_CHECK_DAILY_CENTS`, `DSBA_FORUM_CHECK_TIMEOUT_SECONDS` | `claude-haiku-5-5`, 50, 30 | The forum's automatic check (`forum.auto-check`, ARCHITECTURE D20): its model, its daily spending cap in US cents (its cost also counts toward Claude's monthly budget), and how long one request may take |
| `DSBA_NOORA_EFFORT` | `medium` | how much she thinks before she answers: `low`, `medium` or `high` |
| `DSBA_NOORA_INPUT_USD_PER_MTOK`, `DSBA_NOORA_OUTPUT_USD_PER_MTOK` | `0.10`, `0.50` | the model's prices, for the estimated cost the monthly budget is checked against |
| `DSBA_NOORA_LONG_PROMPT_TOKENS`, `DSBA_NOORA_LONG_INPUT_USD_PER_MTOK`, `DSBA_NOORA_LONG_OUTPUT_USD_PER_MTOK` | `100000`, `0.50`, `2.50` | the prices for a prompt over that many tokens |
| `DSBA_VAPID_PRIVATE_KEY`, `DSBA_VAPID_SUBJECT` | none | notifications on phones and computers (section 11): the hub's VAPID key (base64url or PEM; `python -m app.cli vapid-key`) and a `mailto:` or `https://` contact; off while either is empty |
| `DSBA_NOORA_MAX_ANSWER_TOKENS`, `DSBA_NOORA_ANSWERS_AT_ONCE` | `8000`, `8` | the longest answer (her thinking included), and answers streaming at once hub-wide |
| `DSBA_EDGE_PROXIES` (Caddy) | `127.0.0.1/32` | proxies in front of Caddy whose `X-Forwarded-For` it keeps; on Railway `private_ranges 100.64.0.0/10` (section 5) |
| `DSBA_ROLE` | `api` | what the process is: `backup` and `sweep` (compose.prod.yaml) are checked for the settings they hold only; the API refuses any role but `api` |
| `DSBA_BACKUP_PING_URL`, `DSBA_SWEEP_PING_URL` | none | dead man's switches: pinged after each good daily run, at `/fail` after a failed one (https only) |
| `DSBA_API_MEMORY`, `DSBA_TEXTS_MEMORY` (compose) | `1g`, `1g` | memory limits of the API and the text worker: a spike restarts the service, not the server |
| `DSBA_COMMIT_SHA` (or Railway's `RAILWAY_GIT_COMMIT_SHA`) | none | the commit `/api/v1/health` reports |

`compose.prod.yaml` itself reads these from `.env`, besides the ones it passes on: `DSBA_DOMAIN`, `POSTGRES_PASSWORD`,
`DSBA_PROXY_IP` and `DSBA_DOCKER_SUBNET` (section 5), `DSBA_BUCKET_ORIGIN` and `DSBA_CSP_CONNECT_EXTRA` /
`DSBA_CSP_SCRIPT_EXTRA` for Caddy (sections 3 and 9; `DSBA_API_UPSTREAM` is set by compose), and the text worker's
key, `DSBA_TEXTS_S3_ACCESS_KEY_ID` and `DSBA_TEXTS_S3_SECRET_ACCESS_KEY`, which it hands to that worker as its
`DSBA_S3_*` key.

The web app reads these when it is built (`web/Dockerfile` build arguments): `VITE_CSRF_COOKIE` (`__Host-dsba_csrf`
in the image), `VITE_POSTHOG_KEY` and `VITE_POSTHOG_HOST` (section 9), `VITE_APP_VERSION` (the version in the footer,
in `index.html` and in bug reports; Railway's `RAILWAY_GIT_COMMIT_SHA` when unset), `VITE_API_ORIGIN` (the API's
origin when it isn't the app's own; unset in every setup here) and `VITE_BASE` (the path the app is served under,
`/` by default). In development, `VITE_DEV_API_TARGET` and `VITE_DEV_HOST` point the dev server's proxy and its
address elsewhere.

Tests and the e2e suite read their own: `DSBA_TEST_ADMIN_URL` (the server where each test run makes its database)
and the `E2E_*` variables that `scripts/e2e.sh` sets (`web/e2e/support.ts`).

**The Railway dev environment.** Every push to `feature/backend` deploys the API and the web app to Railway's dev
environment, each from its Dockerfile, with the settings kept in Railway; production is not deployed there.
`.github/workflows/railway.yml` then waits until both run the pushed commit and checks the API's health and the web
app's bundle (`scripts/check-deploy.sh`). The dev site runs outside production mode, with made-up accounts only
(Mohamed's call, security review SEC-43).

**After a Railway bucket credential reset.** Redeploy every service that uses the bucket: variable references
resolve when its container starts, so a running API keeps the old credentials until restarted. Railway's
[October 22 reset notice](https://blog.railway.com/p/security-disclosure-recommendation-redeploy-buckets-and-reconnect-github-after-the-credential-reset)
explains the resulting `SignatureDoesNotMatch` and `InvalidAccessKeyId` errors. Keep the bucket variable references;
do not reset keys again or recreate the bucket. After deploying, require `storage: ok` in the deployment check
and open an actual file and cover, keeping signed URLs and credentials out of logs.

## 13. Monitoring and limits

Nothing in the hub calls you when something breaks, so set these up before students arrive (SEC-57):

- **Uptime:** an outside check on `https://<domain>/api/v1/health` every few minutes (UptimeRobot, healthchecks.io,
  Better Stack), alerting you by email or text. Use a keyword check for `"status":"ok"`: the answer stays 200 with
  `"status":"degraded"` while the database or the bucket is unreachable.
- **Daily jobs:** `DSBA_BACKUP_PING_URL` and `DSBA_SWEEP_PING_URL` (sections 7 and 8).
- **The mail worker** (also with email off): pushes, reminders, past papers' tagging, forum checks, and with email on notification emails, account notices and Sunday summaries, stop silently if it dies. `restart: unless-stopped` brings it back after a crash; check `docker compose ps` after each deploy.
- **Noora's spend:** the monthly limit on the Anthropic workspace, with its email alert at half.
- **Disk:** an alert at 80% on the server's disk (the database volume and Docker's logs share it). Docker's logs
  rotate at 10 MB × 5 files per service (`x-logging` in compose.prod.yaml).
- **Memory:** the API and the text worker are capped at 1 GB each (`DSBA_API_MEMORY`, `DSBA_TEXTS_MEMORY`).

**On Railway** compose.prod.yaml doesn't apply: set each service's memory limit in its settings, keep the default log
retention, keep the worker's start command `python -m app.cli mail-worker` with email off too (section 4), run backup and sweep as cron services with `DSBA_ROLE`, the same image and only the variables listed for
them in compose.prod.yaml, and point the uptime check at the public domain.

### The launch fortnight: one campus network (SEC-69)

The per-network limits count an IPv4 address as one network, and BIBF's Wi-Fi most likely reaches the internet
through one address. At the defaults, the 11th sign-up in an hour and the 31st in a day from campus get 429 "Too many
new accounts from this network" for everyone there, and password sign-ins stop at 60 an hour. For about 160 students
signing up on campus in one day, mostly in one class hour, set these on the API service from launch day (Mon 30 Nov)
to the end of the fortnight (Sun 13 Dec):

| Setting | Default | Launch fortnight | Why that much |
|---|---|---|---|
| `DSBA_SIGN_UPS_PER_NETWORK_PER_HOUR` | `10` | `200` | a whole cohort in one class hour, with typos and retries |
| `DSBA_SIGN_UPS_PER_NETWORK_PER_DAY` | `30` | `400` | about 160 students, more than twice over |
| `DSBA_SIGN_INS_PER_NETWORK_PER_HOUR` | `60` | `600` | each student on a phone and a laptop, wrong passwords included |
| `DSBA_GOOGLE_STARTS_PER_NETWORK_PER_HOUR` | `60` | `600` | the same for "Continue with Google" |
| `DSBA_ALLOW_RAISED_LIMITS` | false | `true` | production refuses to start with raised limits without it |

The limits on wrong passwords for one address (`DSBA_SIGN_IN_FAILURES_PER_ADDRESS_NETWORK_PER_HOUR` and the
back-off, `DSBA_SIGN_IN_FREE_FAILURES_PER_ADDRESS` and `DSBA_SIGN_IN_BACKOFF_*`) stay at their defaults: they are per
student, not per network, so the campus doesn't share them.

What it costs: someone on campus can make up to 400 accounts a day. Each one starts as a Student with an unconfirmed
address, holds no staff role, and can post in the forum under the usual moderation. Watch the 429s on
`/api/v1/auth/sign-up`, `/api/v1/auth/sign-in` and `/api/v1/auth/google` that day in Railway's HTTP logs, and the
new accounts under Access → People (`/admin/access`).

**Putting them back (Mon 14 Dec):** delete the five variables from the API service (the defaults come back) and
redeploy. Check that the API starts: with a raised limit left and `DSBA_ALLOW_RAISED_LIMITS` gone, production
refuses to start and names the setting.

Whether BIBF's Wi-Fi uses one public address is unverified. Check it from campus (any "what is my IP" page, twice,
from two devices) or ask BIBF IT. If students use mobile data instead, the defaults are enough.

## 14. Continue with Google

"Continue with Google" is OpenID Connect's authorization-code flow with PKCE, run by the API
(`app/services/google.py`): the browser goes to Google's sign-in page and comes back to
`<DSBA_WEB_BASE_URL>/api/v1/auth/google/callback`, which the web app's address passes to the API (Vite's proxy
locally, Caddy in production, the web service on Railway). The callback must be on the app's own address, never
the API's port, because the session cookie and the one-use state cookie belong to the app's address. Open the app
at exactly that address too: a sign-in started at `http://127.0.0.1:5173` can't finish at `http://localhost:5173`.

Google only vouches for an address through this flow, so it decides who may hold staff roles, who
`DSBA_ADMIN_IDENTIFIERS` makes an admin, and who keeps an address that someone typed at sign-up (the Google owner
takes that account over). Students who don't use Google sign in with a password, and an admin's reset link
(Manage → Access → People → Reset link) covers a forgotten one.

**Create the OAuth client** (Google Cloud Console, <https://console.cloud.google.com/>, signed in with the account
that should own it):

1. Choose or create a project, such as "DSBA Hub".
2. Open **Google Auth Platform** (APIs & Services → OAuth consent screen). On **Branding**: app name `DSBA Hub`, a
   user support email, the developer contact email, and once there is a production domain, its home page and
   privacy policy, and the domain under **Authorized domains**.
3. On **Audience**: user type **External**. This flow requests only `openid` and `email`, so Google's exception for
   basic sign-in scopes allows sign-in without adding each person as a Test user while in **Testing**; see
   [Google's audience rules](https://support.google.com/cloud/answer/15549945?hl=en). These scopes need no
   sensitive-scope review. Showing a custom app name or logo has separate
   [branding verification requirements](https://support.google.com/cloud/answer/15549049?hl=en).
4. On **Data Access**: add the scopes `openid` and `.../auth/userinfo.email`. The hub asks for nothing else.
5. On **Clients**: **Create client**, application type **Web application**, a name such as `DSBA Hub (dev)`. Under
   **Authorized redirect URIs** add, exactly (no trailing slash):
   - `http://localhost:5173/api/v1/auth/google/callback` (the Docker stack: compose.yaml sets
     `DSBA_WEB_BASE_URL=http://localhost:5173`)
   - `http://127.0.0.1:5173/api/v1/auth/google/callback` (the API without Docker, whose `DSBA_WEB_BASE_URL` default is
     `http://127.0.0.1:5173`; Vite on :5173 passes `/api` to the API on :8000)
   - `https://web-dev-254f.up.railway.app/api/v1/auth/google/callback` (the Railway dev site; its API service's
     `DSBA_WEB_BASE_URL` must be `https://web-dev-254f.up.railway.app`)

   **Authorized JavaScript origins** can stay empty: the browser never talks to Google from a script. Create a
   second client for production with only `https://<DSBA_DOMAIN>/api/v1/auth/google/callback`, so the development
   secret never opens production.
6. Copy the client's **Client ID** and **Client secret** (shown once; download the JSON if you want a copy, and keep
   it out of the repository).
7. Put them where the API reads its settings, never in the repository or a chat:
   - local Docker: `DSBA_GOOGLE_CLIENT_ID=…` and `DSBA_GOOGLE_CLIENT_SECRET=…` in the repository's `.env`, then
     `docker compose up -d api`;
   - without Docker: the same two lines in `api/.env`, then restart the API;
   - Railway dev: the API service's Variables, then redeploy;
   - production: the server's `.env` (compose.prod.yaml passes both to the API).
8. Check: `GET /api/v1/auth/session` answers `"googleSignIn": true`, and the sign-in dialog shows Continue with
   Google. Sign in once with the address in `DSBA_ADMIN_IDENTIFIERS` to become the first admin.

The redirect URI must pass Google's [client configuration rules](https://support.google.com/cloud/answer/15549257?hl=en).
If the console refuses the Railway callback domain, give the dev site a domain you control and update both the
registered callback and `DSBA_WEB_BASE_URL`. A secret that leaked: reset it on the client's page (**Reset secret**),
put the new one in place, restart.
