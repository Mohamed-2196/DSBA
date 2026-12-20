# Status

This is the handoff between sessions: where the work stands, what's next and what Mohamed still has to decide.
Update it whenever you finish or start something. Last updated 2026-11-01, after the Year 3 and IS2184 content and the Home feedback.

## Where things stand

`feature/backend` holds the real product: the API and the strict-TypeScript web app built on it. Every push to it
deploys to the Railway **dev** environment (https://web-dev-254f.up.railway.app, all features on except Mini Noora,
the Daily puzzles and time stamps in lessons' recordings, which an admin can switch on in Manage, Access); production
is not deployed. Unlike other features, these three are hidden from admins too while off, Manage tools included: to
fill puzzles, edit Mini Noora or review time stamps before a launch, switch it on for Some roles → Admin first.
"Plan my revision" (`board.plan`) is off too, for admins as well; migration 0060 removed the plans made so far and
their cards not done yet.
Note-taking on a lesson's page is off too, for admins as well (founder, 29 Nov, COM-366): "Take notes" under the
player, "Your notes" under the video and the notes panel beside it follow `notes.lesson`, stored off by migration 0071
(it revises 0067; PR #6's migrations came in later as 0075–0077). The notebook, the module page's notes, sharing and the
pen stay; notes keep their lesson, and a time in a note (`?t=`) still opens the video there. Manage, Access brings it
back ("Notes on a lesson's page", which needs Notes).
A library PDF's preview has a pen on devices whose main input is touch (`(pointer: coarse)`: Android tablets and
phones, iPads; COM-386): the notebook's writing surface (`notes/preview/PreviewPen.tsx`), with the ink in the
student's note over that PDF, the one "Annotate in my notebook" opens (found with `GET /notes?library_item_id=`, made by
the first line written). A mouse or trackpad keeps the frame or the drawn pages as before (`library/viewer/pdfViewer.ts`).
Not there yet: pen colours on the preview, a "Draw with finger" switch, and lines written in the second before the note
exists are only in memory.
A signed-in student who tracks their progress can tick a chapter as studied ("I've studied this chapter", at the end
of an open chapter in the Lessons tab), however they studied it: the chapter counts as done and its lessons count
towards the module's progress (their board cards go to Done, and plans skip them), while the lessons' watched marks,
and so Carry on, stay as they are (`chapters_studied`, `PUT /me/progress/chapters/{id}`).
Career Navigator was re-checked on 8 November 2026 (sources in `web/src/features/career/SOURCES.md`): migration 0062
brings a saved document up to the seed, and further study lists courses and scholarships with their dates
(`furtherStudy.options`), which need re-checking every autumn. The CFA Research Challenge card came off on 29 November
2026 (migration 0072 clears `featured` and the financial analyst's step to it where they still have the seed's words).
Career Navigator is in tabs (`?part=`): Careers (the default), Vacancies, Certificates, Before you apply, Rate my CV and
Postgraduates, one shown at a time. Careers (COM-456, founder's card 62d56628, 1 Dec) shows the nine careers on a shelf;
each career's character (cast-3 deskmates, named by role id) answers seven question chips from a fixed script, with no
text box and no AI. The script is the Researcher's careers.json (COM-379, facts checked 30 Nov 2026), stored as each
role's `guide` exactly as written; migration 0079 adds the guides to a saved document and applies the 1 Dec audit (six
employers, five certificates, the intro, `checkedOn`), each only where the seed's words are still there. Migration 0082
(COM-503) loads the Researcher's 8 Dec re-check (COM-502: Citi's 2027 Full Time Analyst posting closed, 32 closed rows
marked, time-bound lines dated) in place of a guide that is still 0079's, word for word; an edited guide stays and is
logged. The reference copy is `migrations/versions/20261208_0082_career_guides_refresh.json`, which the word-for-word
tests (`careers.spec.ts`, `test_career_guides.py`) read. The guides
can't be edited in Manage (an editor's save keeps them), and their postings date fast: re-check them every 4–6 weeks.
`?part=skills` (Build the skills, now gone with its score ring) opens Careers and keeps `?role=`. Vacancies, Certificates and Postgraduates share one search layout (`BoardFilters`: a
search, active filters and folding filter groups beside the results, with a count and a sort). Certificates have a field
(45 since migration 0077: 37 of the 41 added on 12 November, in SOURCES.md; four retired or not for students were left
out, COM-379) and postgraduate options a kind, a region and a closing day (0076). There are 58 of them since migration 0083 (20 Dec 2026: 52 added from a
student's list, each checked on its university's page, SOURCES.md), with `certificate` as a third kind for PGCerts,
PGDips and graduate diplomas; their dates and fees need re-checking every autumn. Rate my CV (`career.cv`; migration
0075 stores it off, for admins too: founder, 29 Nov, COM-359) scores a student's PDF or Word CV out of 100 by rules on
the server (`services/cv_rules.py`, no AI and no cost) and against a role's skills; the CV is kept for its owner only
(upload purpose `cv`, deleted with the account), and the tab offers a message to copy into any AI chat to write or
improve a CV. It came from the friend's PR #6 (COM-429) and was merged into `feature/backend` on 1 Dec (COM-452,
review COM-453); 0075 follows 0074 (no names in the footer), so the chain is 0073 → 0074 → 0075 … 0079, one head.
Vacancies has 31 employers since migration 0080 (7 Dec 2026, from the friend's PR #9, review COM-489): Arab Insurance
Group (Arig) and Grant Thornton Bahrain are new; Bank ABC and EY name an opening each; Citi offers its Summer Analyst
2027 internship, its card says the 2027 Full Time Analyst posting closed, and its button opens Citi's early careers
page. All from a list of Bahrain openings checked on the employers' own sites that day (SOURCES.md, "Added on 7 December
2026", with what was left off and why); 0080 follows 0079 and changes a card only where the seed's words are still
there.
The forum's automatic check (`forum.auto-check`, ARCHITECTURE D20) is built and switched off: with it on, Claude
checks each new forum picture before others see it ("Picture being checked") and each thread and reply just after it
is posted; what it flags is hidden and goes to Reports as a report from the Hub, where closing it shows or removes it.
Dev has the Anthropic key, but the first real-model evaluation failed on study posts (COM-472).
The check stays off while COM-473's rules await code review, dev deployment and three evaluation runs.
The same check reads notes shared with a module (`notes.auto-check`) and students' library uploads waiting for review
(`library.auto-check`), both stored off (COM-384, `services/check_targets.py`, ARCHITECTURE D20): a shared note's
pictures wait for it and what it flags is hidden and reported; an upload's verdict shows in the review queue only.
Since COM-423 it also flags swearing and vulgar words as `profanity` ("Swearing or vulgar words"), even mild or
between friends, in English, Arabic, Gulf Arabic and Arabizi; banter without a swear word stays up. COM-473 narrows
`exam_leak` to sittings not yet finished, allows the author's own volunteered contact details, judges look-alike words
by their meaning in the sentence, strengthens Gulf and Arabizi swearing and lecturer/classmate curses, and keeps
`temperature` omitted (`claude-haiku-5-5` rejects temperature=0 with HTTP 400).
The daily cap (50 US cents) is shared by all three. Not checked yet: requests, senior listings and display names (the
surfaces table in the Company-HQ note `2026-12-03-automatic-check.md`).

Manage, Numbers shows admins "Active, last 7 days" next to People: the students seen in the last 7 days, admins left
out (reps count). `users.last_seen_at` is written at sign-in, at most every 5 minutes while signed in, and at most every
5 minutes while an AI app calls the Hub's tools as the student; `weeklyActive` in `GET /admin/stats` is None for
everyone but admins. It keeps no history, so a weekly reading has to be noted down.

A student's first board starts from templates drawn as paper (index-card piles for Study, a stapled checklist, a sticky
note, a folded blank sheet, a ring-bound weekly planner) with each template's real columns written on it, in the
order Study, Assignment, Personal, Blank, Weekly planner; the New board dialog shows the same papers small
(`BoardStart.tsx`, `paperColumns` in `board.ts`).

AI apps (Claude first) can read the Hub as a signed-in student through its MCP server at `/api/mcp`: search, a
file's pages, a quoted page with its citation, a tagged question and the modules, all read-only, each linking back
to the Hub. Students connect an app on `/connect-ai` and remove it in Your account. The `mcp` switch is stored off
(migration 0063), so only admins see it until it's switched on. See the README's "AI apps (MCP)".

- **Rounds 1 to 4.** The API and the web app for accounts, the forum, the library on S3, the newsletter, the
  calendar, Career Navigator, search, notifications and Manage; roles and feature switches (R-1, R-10), notes,
  the study board, requests, editing modules in Manage, and Mini Noora on Claude. Decisions D1-D10 are at the end
  of `docs/backend/ARCHITECTURE.md`.
- **Round 5.** Fifteen approved ideas (papers by sitting, search inside papers, past questions by topic, follows,
  anonymous questions, date-change notices, revision plans, polls, the Sunday summary, seniors who answer, and
  more) and the round 4 security fixes.
- **Round 6.** Asking Mini Noora about a past paper's question, help for the year below, your papers and zone,
  exam details and application windows on the calendar, suggested videos, requests that close themselves, and RTC
  as a zone of its own beside A and B.
- **Round 7.** The daily past question, results day explained, the projected class, "You asked, we did", and the
  reps' Gaps screen. Noora's budget defaults to $25 a month.
- **Round 8.** Home is blocks a student can show, hide and reorder; lesson progress is opt in; the draggable Mini
  Noora is back with a compact chat card.
- **Round 9.** The Hub lockup and app icon, nine module icons, four empty-state illustrations; Noora's chat gained
  rich answers with formulas, stop, regenerate, recent chats and context chips.
- **Round 10.** Reviews of rounds 5 to 9: security (SEC-30 to SEC-35), code quality (CQ-30 to CQ-46) and UI/UX
  (UX-28 to UX-43), in `docs/reviews/`. No blockers. Mohamed's own test feedback is
  `docs/feedback/2026-10-14-mohamed.md` (F-1 to F-14).
- **Round 11 (merged 2026-10-15/16).** Started by Claude builders, cut off by the usage limit, then finished and
  merged by Antigravity (Gemini): sidebar and Home dashboard grid, report a bug, newsletter pictures, no Drive in the
  UI and papers with real covers, the notebook (ink, PDF annotation), the full /noora page, the Career Navigator
  editor, each student's own calendar, boards for everyday tasks, the Daily puzzles with Sudoku (migration 0025).
  Antigravity also added module art uploads (0026), picture editing in notes, real library covers by default, the
  MyClass and UoL logos on the sidebar links (Mohamed's request), the seven missing module icons, the Railway dev
  deploy and an `enable-features` command. Mohamed is not happy with the result, the Daily games most of all.
- **Last checks (2026-10-18, 25234ed).** 1,520 API tests (39 seconds) and 882 Vitest tests green; CI and the
  Railway dev deploy green. `web/` is formatted with Prettier, and the check fails on unformatted files.

## Round 12 (review and finish round 11): merged 2026-10-18

Every builder reviewed its area against Mohamed's requests, fixed what was wrong and reported FIXED/OPEN.

| Branch | What landed |
| --- | --- |
| `round12/speed` | one FastAPI app per test run, pytest-xdist, `check.sh --fail-fast`; deploys report their commit and the Railway check waits for it |
| `round12/rev-sec` | security review of round 11: SEC-36 to SEC-48 (all fixed except SEC-43, accepted) |
| `round12/cms` | module pictures as data, Manage → Guides and Site settings, About without Drive, the newsletter section (0028) |
| `round12/secfix` | SEC-11, 19, 33, 40, 44, 47; the text worker has its own database role and S3 key in production (0031) |
| `round12/notebook` | notes no longer open empty and overwrite themselves; one scaled page layout; pictures move, resize, crop and turn; A4 export with ink; SEC-36, SEC-48 |
| `round12/daily-cms` | Daily content in the database, editable in Manage, loaded from `private/daily-content.json` (git-ignored) via Manage or `daily-content import`; days stored when first made (0029) |
| `round12/polish` | Noora keeps clear of content (phones: the tab bar, Mohamed's choice); the /noora welcome fits; real video thumbnails; clean file titles; board templates; one day of a repeat; SEC-37/38/39 (0030) |
| `round12/daily` | Daily hub redesign; every game fits phones; today's puzzles count; drag in Data Mine; SEC-41 flow and SEC-45 |
| `round12/cms2` | Manage for forum categories and guidelines, Noora's instructions and script, Home defaults, search, career, summary and newsletter copy, library links, grade rules (0033) |

Migrations chain 0026 → 0028 → 0031 → 0029 → 0030 → 0033. Mohamed's calls this round: the Railway dev site stays
open with made-up accounts only (SEC-43); guests keep playing today's Daily (the leaderboard says it's for fun); Noora
sits in the tab bar on phones; the Daily games keep their names.

## Round 13 (verify, review, polish): started 2026-10-18

The full e2e suite hasn't run since round 10, so this round tests everything rounds 11 and 12 built, reviews the
code and the look of every screen, then fixes what the reviews find.

| Branch | Agent | What |
| --- | --- | --- |
| `round13/e2e` | student-tester | the full e2e suite (stale specs updated, specs for rounds 11-12 added), and every feature by hand as each kind of student, Daily first |
| `round13/quality` | code-quality-reviewer | rounds 11-12 (CQ-47 on), CQ-30 to CQ-46 re-checked, ARCHITECTURE and DEPLOYMENT brought up to date |
| `round13/uiux` | ui-ux-reviewer | every screen at every size and in dark mode (UX-44 on), UX-28 to UX-43 re-checked |
| `round13/squash` | api-builder | the migrations squashed into a baseline with id 0033 (existing databases need nothing), then 0034: zone and sitting CHECKs, the `/requests/done` index, `modules.video-suggestions`; two races from round 12 |
| `round13/dailyfix` | api-builder | Daily: "fix today's puzzle" in Manage, Correlations groups of four to eight words (four a day), then the reviews' Daily findings |
| `round13/pictures` | web-builder | the notebook: pictures in line or free anywhere on the page (moved, resized, cropped, turned, layered, under the ink, in the export), then the reviews' notebook findings |

Mohamed's calls (2026-10-18), D14 and D15 in ARCHITECTURE: storage, the library and the Daily puzzles on the
Railway dev site (done by the lead); a "fix today's puzzle" button; Correlations groups of four to eight words; no
4-second rule in Daily; notebook pictures that float anywhere on the page; fortnightly and monthly repeats; sign-up
asks about notification emails; practice scores saved to the account; To-do shows dated cards only; Site settings and
the grade rules need no fresh code.

Merged, round 13 (all on `feature/backend`):
- `round13/quality`: CQ-47 to CQ-82; ARCHITECTURE, DEPLOYMENT and README current.
- `round13/squash`: baseline 0033 plus 0034; CQ-50/51/52/54/58/63/74, board templates (0039), the index drift
  check, guarded module deletion.
- `round13/repeats`: fortnightly and monthly repeats (0036), feeds in Bahrain time, sign-up's email question.
- `round13/uiux`: UX-44 to UX-65; UX-28 to UX-43 re-checked.
- `round13/pictures`: free pictures anywhere on a page (0037), formulas from a paste, CQ-47/48/59/61/71.
- `round13/dailyfix`, `round13/dailyart`: fix today's puzzle (0035), one hub of six tiles with the game art, a
  guest's win kept on sign-in with guards (0041, D17), contrast, ST-24/25/26/29/30.
- `round13/fixweb`: Manage's leave guard, practice scores in the account (0038), a smaller first download.
- `round13/errors`, `round13/fields`: validation errors in plain sentences, shown on their fields.
- `round13/uxfix`, `round13/measure`: the paper toolbar on phones (UX-44), "New" until first opened, prose
  held to the measure.
- `round13/limits`: the notebook upload limit an admin setting, 60 an hour, with numbers in Manage (0040, D16); a
  released file must fit the room again (security).
- `round13/pdfscan`: scanned papers draw in the notebook (`'wasm-unsafe-eval'` in the CSP), Career keeps focus.
- `round13/e2e`: the suite follows rounds 11-13; last full run 103 passed, 0 failed (before round 14).

Artwork decision (2026-10-19): Mohamed cancelled the older Mini Noora refresh and confirmed the existing character
assets are good. Keep the current Noora artwork. Daily's six game pictures are integrated; the AI-generated
originals and prompts are in `docs/design/generated/2026-10-19/` (not committed yet).

## Round 14 (the study core first): merged 2026-10-19

Mohamed (2026-10-19): too much went into Daily; the work now goes to the sections students live in. Reviews:
`docs/reviews/ui-ux.md` UX-66 to UX-79 and `docs/reviews/student-test.md` ST-40 to ST-57, round 14 sections.
His calls: notes reflow on phones; ink moves with its text; IDEA-40 to IDEA-43 approved.

Merged (checks green: 1,776 API and 1,141 web tests):
- `round14/library`: papers named by sitting and sorted newest first, a compact sittings table, Filters as a
  sheet on phones, who shared a note, "Ask about this paper", one rule for a module's counts (ST-34).
- `round14/modulehome`: the module page is the module's home (UX-69); Home's Up next is future-only (UX-76).
- `round14/offline`: the last lists a student saw stay readable offline for a week, per account (IDEA-43).
- `round14/forum`: a Yours tab (IDEA-42), search by your year with spelling help (0044, pg_trgm), thread titles on
  phones, posting opens the thread, modules by year, formulas as text in notifications, threads that link a paper.
- `round14/carryon`: Carry on (IDEA-40), Back keeps your place, the paper timer everywhere and papers in the Hub on
  phones, a score when the timer stops, a revision plan that fits the days left, Home leads with study (0043).
- `round14/notebook`: notes reflow on phones (UX-70), ink moves with its text (ST-38), notes know their module
  (IDEA-41, 0042), notes beside the playing video with time stamps (ST-44).
- Lead: a file copied into two modules shows in both (ST-46); offline account switch fix.

Migration chain: 0033 → 0034 → 0035 → 0036 → 0039 → 0037 → 0038 → 0040 → 0041 → 0044 → 0043 → 0042 (one head).
Art handoff for the core: `docs/design/asset-prompts-round4.md` (C1 no lessons, C2 sign in, C3 not found, F1 forum).

Round 14 finished: the module page shows the student's notes and the sittings table; the e2e recheck passed 113 of
113 (ST-58 to ST-61 found, ST-59 to ST-61 fixed with ST-56); ST-46 (a file in two modules shows in both).

## Round 15 (the Deskmates look; Questions by topic filled): merged 2026-10-20

Mohamed picked direction B, "Deskmates", from three (comparison and v2 are Artifacts), asked for the existing DSBA Hub
logo, new colours and better sidebar icons, and approved v2. The package is `docs/design/deskmates/` (README has the
build order and open items; `brand/BRAND.md` maps the tokens); the Design System Artifact holds the same.

Merged:
- `round15/skin` (phase 1): v2 tokens with the renames, Bricolage Grotesque and Figtree, the `Icon` family (82),
  the sidebar and tab bar, shared components re-skinned.
- `round15/deskmates` (phase 2): the `Deskmate` component, section headers, sleepy empty states, happy toasts;
  "Notebook" and "Boards" in the copy (routes unchanged).
- `round15/noora`: Mini Noora on `claude-haiku-5-5` (adaptive thinking, medium effort, `noora_declined`), both
  price tiers in the budget; the reservation is conservative near the long-prompt line (security review).
- `round15/tagging`, `round15/sections`: Claude tags past-paper questions by chapter (0045), with sections such as
  B1 (0046); `paper_questions.json` is seed data (1,446 questions on 229 papers, tagged by Haiku agents), and the
  seed replaces a paper's stale machine tags. The broken MN1178 chapter is removed by the seed; `exam-meta` files
  MT1186 papers found in ST1215's folder under MT1186 (run on local and Railway dev).
- `round14/bugs`: several query params in one update (ST-61), the score toast (ST-60), ST-56, ST-59.

Data cleared (Mohamed's calls): local `[e2e …]` rows (201 files, 130 threads, 5 events); the import's "In <folder>."
descriptions, local and Railway dev (694 each).

Migration chain ends … → 0042 → 0045 → 0046.

Also merged: `round15/screens1` (3a: library, module page, Home), `round15/screens2` (3b: notebook, forum,
calendar, search, Noora's frame), `round15/screens3` (3c: Boards, Grades, Career, account, sign-in, onboarding),
`round15/uxreview` (UX-80 to UX-91), `round15/e2e` (117 passed, 0 failed; ST-62 to ST-66) and `round15/polish`
(all of those fixed but the notebook in dark, which stays white by Mohamed's call, and UX-90's last pages).

Mohamed's calls (2026-10-20): Mini Noora keeps her standing figure as the launcher; a note's page stays white in dark.

`round15/screens4` (3d) brought Manage, Access, Newsletter, Daily, Requests, Start here and the 404 pages into the
look (UX-90): every screen is now Deskmates. Phosphor remains only where the brand set has no glyph (Daily's flame,
snowflake, trophy and backspace; the newsletter's block icons; two Manage empty states; Career's sector and role icons;
account device icons).

## Round 16 (study core features, launch readiness, speed): merged 2026-10-20

- Reviews: student test (ST-67 to ST-82), ideas (IDEA-44 to IDEA-56; Mohamed approved 13, declined 25/28/34),
  pre-launch security audit (SEC-49 to SEC-65), icon family finished (Phosphor gone).
- Built: worked answer per question, practise a chapter, "worked answers in the report", ask about Q3 (IDEA-44 to
  47); exam week leads Home on phones as an admin setting, Asked before, chapter words in search, your notes in
  search (48 to 51); timetable in one paste, plan on the calendar, print a module's notes (53 to 55); share a note
  with your module (shown at once, reportable) and recording time stamps (29, 52); all the student-test fixes.
- Security: every finding fixed but SEC-64 (a choice for Mohamed) and part of SEC-65; Railway proxy trust, sign-in
  email budgets without an enumeration oracle, upload budgets in Manage (20 GB hub, 1 GB account a day), hidden
  modules hide their files, admin bootstrap only, posting box on every student write.
- Speed (Mohamed: "really slow"): measured locally (the Mac at load 116, out of RAM) and deployed (Bahrain to the
  sin1 edge to Amsterdam, ~0.5 s a round trip). Dev moved to Singapore; icons and deskmates bundled (Home 102 to
  38 scripts); `GET /home` gives Home's first screen in one request; Noora's sprites WebP. Deployed LCP now
  0.5-1.0 s on Library, Modules, Forum, Calendar, warm Home 0.3-0.5 s.
- Migrations: ... 0046 -> 0049 -> 0050 -> 0048 -> 0047 -> 0053 -> 0051 -> 0052 (one head). The seed also reads the
  examiners' reports for worked answers on every deploy.
- Then: SEC-64 (portal links only to BIBF and University of London hosts), the by-eye UI review and fixes (UX-92
  to UX-101: long words and names never break a layout; `web/scripts/layout-check.mjs` checks it with long content),
  and the seed reads examiners' reports for worked answers on every deploy (dev now shows them).
- Open: production waits (Mohamed, 2026-10-20: not yet; no domain yet). The go-live checklist in
  docs/reviews/security.md lists what he does (secrets, domain, mail with SPF/DKIM/DMARC, Twilio and Anthropic caps,
  monitoring) and what the lead does once he says go. The bucket is still in Amsterdam.

## Round 17 (Mohamed's dev review): merged 2026-10-21

- Resits (Mohamed: "Main sitting, resits apart"): every exam is Main or Resit (0054; Sep-Dec dates default to
  resit, reps can switch). A module's year counts down to its main sitting only; a resit counts down for the next
  year and for students who tick "I'm resitting this"; final-year resits only for those who tick. All Oct/Nov 2026
  exams, Year 2's too, are resits.
- Tagging grounded in the study guides: chapter outlines with topics (0055, 0057; `chapter_outlines.json`, 94 of 99
  chapters; MN1178 from the BMGC notes as it has no guide). Haiku subagents retagged every paper from the outlines:
  1,545 questions on 227 papers, 1,535 with topics, 1,536 with an anchor the viewer highlights. Questions group,
  filter and practise by topic. New past papers are tagged by Claude (`claude-haiku-5-5`) on publish
  (`library.autotag`; Manage → Uploads → Tagging new past papers).
- Sign-in (Mohamed: Google, plus email and password with no check; no texts): one-time codes, texts, Twilio and
  phones removed (0056 deletes phone-only accounts). Staff roles and the admin bootstrap need a Google-confirmed
  address; Google takes over an unconfirmed account with its address; notification emails wait for a confirmed
  address; admins issue one-time reset links. Google stays off until `DSBA_GOOGLE_CLIENT_ID`/`_SECRET` are set
  (DEPLOYMENT.md section 14 has the console steps).
- UI: Start here removed; /modules rows and module-page icons aligned (one class styled in two sheets; a test now
  refuses that); Quick Look on Space; real first-page covers on every file card; the 32 MT1186 workbooks retired;
  a duplicate ST2187 paper removed, the ST2195 2023 prelim with solutions refiled. Solutions and examiners' reports
  are different documents (kept).
- Migrations: ... 0052 -> 0055 -> 0054 -> 0057 -> 0056 (one head).
- Outline gaps the retag found (questions went to the nearest chapter): MN1178 organisation structure; ST1215
  descriptive statistics and sampling (guide chapter 1), chi-squared and two-proportion tests; EC2020 binary
  response (probit/logit/LPM), maximum likelihood, panel data; EC1002 exchange economies.

### Follow-up, 2026-10-21

The password and cover release passed both GitHub CI jobs. Railway's
[platform incident](https://status.railway.com/incident/QH8L8B3E) paused new builds, leaving the dev site on
`72532d7b` until the October 24 recovery below. The owner-account role assignment below is saved in the dev database.

- Passwords need eight characters throughout sign-up, changes and resets; the form hints, generated API contract
  and tests agree. Eight- and nine-character passwords work; seven is refused. API checks: 2,114 passed, one skipped.
- Real first-page covers now appear in Home's grouped New files rows and Carry on (including timed papers), module
  library notes, sitting links, the file-viewer heading and practice previews. Missing/broken images and the styled
  cover preference keep their fallback. Web checks: 1,305 passed; browser checks covered light/dark Home across
  nine sizes, plus module, viewer and practice screens.
- The requested owner account has Admin and Student on Railway dev, created through the development bootstrap
  and audited role CLI. It has neither a password nor a Google link yet; Google can sign in to it once configured.
  The maintenance database proxy was removed after the role was verified.
- Google sign-in is implemented but off: both `DSBA_GOOGLE_CLIENT_ID` and `DSBA_GOOGLE_CLIENT_SECRET` are absent
  locally and on Railway's API service. `DSBA_WEB_BASE_URL` already matches the dev site. The OAuth Web client must
  register `https://web-dev-254f.up.railway.app/api/v1/auth/google/callback`. DEPLOYMENT section 14 now follows
  Google's basic-scope Testing exception and separate branding requirements.

### Railway recovery, 2026-10-24

- Railway's October 22 bucket credential reset left the running API with old credentials. Fresh file links and
  covers returned `SignatureDoesNotMatch`. Redeploying the API loaded its existing bucket variable references
  again and restored access; no objects or keys needed replacing in the app.
- Both services deployed `4a1a38c5`, making the eight-character passwords and cover changes live. The deployment
  check passed for both commit versions, database, storage and web bundles. Three actual library PDFs returned
  PDF bytes (206 range responses), and all three corresponding covers returned WebP images (200).
- Mohamed requested no Noora API key for now. `DSBA_ANTHROPIC_API_KEY` was removed from the dev API service;
  Noora's script mode and the rest of the app work without it. Google credentials remain absent.
- The deployment check now fails when storage is unhealthy, so broken file access cannot pass the health check
  as a warning. Recovery instructions are in DEPLOYMENT section 12.

### No sign-in lockout: known browsers and a back-off, 2026-12-07 (COM-490, SEC-67, branch `com-490-signin-backoff`)

- Mohamed (7 Dec, on COM-249): "Do the standard please, I dont think locking make sense". Recorded under D4.
- Every sign-in, step-up and password change makes the browser *known* to the account: an HttpOnly cookie
  (`dsba_browser`, `__Host-` in production) holding a keyed tag for the account, a nonce and an HMAC with
  `users.browser_salt` (migration 0081), up to five accounts per browser, for a year (`services/known_browsers.py`). A
  known browser skips the address's back-off and keeps its per-network limits until its own wrong passwords (counted by
  a nonce of its own, `sign_in_attempts.browser`) reach the ten free ones: a copied cookie adds at most ten guesses a
  day per copy, and expires a year after it was made (the time is signed). Signing out takes that account out of the
  cookie.
- Every other browser backs off (`passwords.backoff_wait`): 10 wrong passwords a day for the address are free, then a
  wait after each further one, 1 minute doubling to 16 minutes (about 100 guesses a day). Settings
  `DSBA_SIGN_IN_FREE_FAILURES_PER_ADDRESS`, `DSBA_SIGN_IN_BACKOFF_SECONDS`, `DSBA_SIGN_IN_BACKOFF_MAX_SECONDS`; the
  old `DSBA_SIGN_IN_FAILURES_PER_ADDRESS_PER_HOUR` is gone (ignored if still set).
- A takeover, a reset link and a password change (`signin.end_other_access`) clear the salt: old cookies count for
  nothing. The privacy notice now names three cookies; its "Last updated" date changes when this reaches production.
- Tests: `api/tests/accounts/test_known_browser.py`.

### Full screen for the library's PDF preview, 2026-12-01 (COM-431)

The founder asked for full screen on COM-371's retest: on a 1280×800 tablet the PDF had about 37% of the screen.
- **The button.** The drawn PDF previews have a Full screen button (`data-hub="pdf-full"`) in their bar: the touch pen
  preview (`notes/preview/PreviewPen`) and the Hub's drawn pages (`library/viewer/PdfPages`). The frame of the
  browser's own viewer (laptops) is unchanged and has none.
- **What it does.** `FileViewerPage` keeps the state (`fullFor`, per file) and sets `.lib-viewer--full`. The viewer is
  then fixed over the rail, the bars and the details. Only the PDF bar (and Time me) stays, and the pages scroll in
  their frame.
- **Leaving.** Esc leaves full screen first, before going back to the list.
- **Keeping the place.** Only classes change, so the ink, undo and zoom stay. `viewer/place.ts` notes the page at the
  top of the view (under the sticky toolbar) and brings it back. On leaving, the window goes back to where it was.
- **Tooltips everywhere.** They open on a mouse's hover or keyboard focus only, never after a tap (`ui/Tooltip`).
- **Tests.** `preview-pen.spec.ts` has the full-screen and place checks on a six-page PDF (`support.ts` `pdf(lines,
  pages)`).
- **Reviews.** Code COM-436 and COM-445, design COM-437 and COM-446.
- **Keyboard (COM-443).** In full screen the covered app is `inert`: Tab, screen readers and Find stay in the PDF bar
  or the notebook (both full screens). `shell/coverApp.ts` `useCoverApp` marks everything around the full screen up to
  `.shell-main`, and the shell parts with `data-full-screen-covers` (skip link, rail, tab bar); dialogs, menus and
  toasts are portalled, so they still work. Dialogs' Tab trap no longer counts `tabindex="-1"` buttons as stops
  (`ui/tabOrder.ts`), so Tab stays in the search palette. Test: `e2e/fullscreen-focus.spec.ts`. Review COM-449.

### The checked 2026-27 dates in the seed, 2026-11-30 (COM-406)

The seed's calendar has 58 dates: COM-374's 46 and 12 checked for 2026-27 (research COM-375, checked 29 Nov 2026), each
with its `source` link and `checkedOn`. BIBF's calendar: mid-year mocks 6-10 Dec 2026 and final mocks 4-8 Apr 2027
(`event`), the break 11 Dec-2 Jan (`break`), classes resume 3 Jan (`term`). UoL: results 2 Feb 2027 (`event`, its
results page) and the MCQ last day for EC1002, MN1178, MT1186, ST1215, EC2020, EC2066 and FN2203 (`deadline` on 14 Feb
2027, regulations 5.20 "before 15 February"). The mocks are not `exam`, so Home's next exam stays empty until UoL
publishes the May 2027 timetable. "Classes resume (BIBF)" reuses the made-up date's id `2027-01-03-term`, which stays
in RETIRED_EVENTS: the retired-events step now runs before the calendar step, so an install seeded before COM-374
(production) loses all 19 made-up dates and loads the 12 in the same start, and a fresh install or dev just loads them.
The step also takes each id it deletes out of students' hidden dates, so hiding the made-up date doesn't hide the
checked one (review COM-408). A seed date from Dec 2026 on must carry an https `source` and `checkedOn`
(test_the_seed_files_hold_together).

### BIBF's mock weeks as `mock`, 2026-11-30 (COM-416)

The two BIBF mock weeks (`2026-12-06-event`, `2027-04-04-event`; ids, titles, dates and sources unchanged) are type
`mock` in the seed, so Home's Up next counts down to them (it leaves `event` to the calendar page). They have no module
and are for all years, so nothing treats them as a module's exam: Home's next exam, exam week, Modules' "Next exam",
the Calendar's next exam and the timetable paste read `exam` only. An install that loaded them as `event` (dev,
production) gets `mock` once from the `retyped-events` step (RETYPED_EVENTS, batch `2026-11-bibf-mocks`, marker
`calendar.seed_retype`), which runs after the calendar step, writes a `calendar.update` row by the Hub for each, tells
nobody, and leaves a date a moderator retyped or deleted. As mocks they also lead the phone widget's next exam, join the
weekly summary's dates (`NOTICE_TYPES`) and can go on a study board.

Review COM-421: a date with an `endDate` now counts until its last day on Home (`getExamSession`: `started`, `last`),
in `home.next_exam` and in the widget. While a mock week is on, Up next says "On now, until Thursday 10 December"
(the widget: "… on now, until 10 Dec"), not 118 days to the next mocks. The seed's calendar rows (retire and retype)
carry `via: cli`, so the Activity log names the Hub. The 20 retire rows dev got from COM-406's code before this have no
`via` and still read "A deleted user". **Open, before the May 2027 UoL exams go in the seed:** while a mock leads Up
next, Home has no next exam (`HomePage` `nextExam`, `home.next_exam`). From mid-January to 4 Apr that would hide the
May exams' countdown and the daily question's module (COM-421 finding 3; COM-426).

COM-488 (design check COM-427; reviews COM-493/494/498/499): a date over several days is on from its **first** day
(`session.ts` `started`). While it is on, Up next's label drops "Next" ("Mock exams", "Exam", "Resit") and Blink
rests (idle, no number); exam week's phone card does the same through the shared `DayCount`/`DayWhen` and says
"<code> on now". Blink's number is `aria-hidden` unless the deskmate is labelled, so screen readers hear the days
once. Rules and the four-date render test: `web/src/features/home/upNext.ts`, `upNext.test.ts`. **Open:** the phone
widget (`api/app/services/widget.py` `_next_exam`) still says "… today" on a mock week's first day and "on now" from
its second; Home now says "on now" from the first.

### The calendar's made-up dates gone, 2026-11-29 (COM-374)

The seed's calendar holds checked dates only: v1's (Dec 2024 to 6 Nov 2026) and BIBF's Speech Day, 46 in all. The
18 placeholders the prototype made up for 2026-27 (`sample: true`) and the Hub's launch day are out of the file, and an
install that still has them loses them once, through the seed's retired-events step (RETIRED_EVENTS, batch
2026-11-placeholders, audit calendar.delete per date and calendar.seed_retire for the batch). A rep's real date that
later takes one of those ids stays. "Not confirmed" stays a rep's choice on a real date. Until the checked 2026-27
list arrives, the calendar has no date after 29 Nov 2026, so Home's next exam, the feed and the widgets are empty.
The e2e specs that opened a seeded date (board, calendar) make their own.

### MT3095 analysis lessons in the guide's order, 2026-11-13 (COM-299)

MT3095's "Mathematical analysis" (`mssrt47e`) had its four `2026-11b` lessons (guide 8.4 triangle inequality, 8.7.5
algebra of limits, 8.7.6 sandwich theorem, 8.8.1 functional limits) and the 8.8.3-8.8.4 lessons after them at the
chapter's end, after compactness. The seed file now has them in the guide's chapter 8 order, and a catalogue loaded
before moves them once, by the seed's new lesson-order step (LESSON_ORDERS batch 2026-11i, audit chapter.seed_order;
it works like CHAPTER_ORDERS, and a lesson a content manager added keeps its place).

### EC2020 in its guide's chapters, 2026-11-02

EC2020 now has the 2023 guide's chapters 2-15 as its own chapters, in the guide's order (once, by CHAPTER_ORDERS batch
2026-11f): Instrumental variables keeps ch 9; new Measurement error (10), Simultaneous equation models (11),
Autocorrelation in time series regression (14) and Trends, seasonality and highly persistent time series (15); Time
series becomes ch 13 with its own lessons, and its serial-correlation lecture retires to its copy in Autocorrelation
(RETIRED_LESSONS). The 195 questions that were under Instrumental variables or Time series were re-filed with a second
look; Mohamed's calls: "answer three of the following" questions and one-model questions spread over several chapters
go under their two largest chapters, like grab-bags.

### More chapters and the MN1178 guide, 2026-11-02

MN1178 got its guide chapter 11 as "Organisation of International Business" (batch 2026-11d), its outlines were
re-written from the official subject guide (Willcocks 2021, in the module's materials folder; the October ones came
from student notes) and its chapters follow the guide's order: international HRM (ch 14) before project management (ch
15), once, by the seed's chapter-order step (CHAPTER_ORDERS, audit module.seed_order). The HRM chapter's video was
broken; six working ones replace it (batch 2026-11e) and the seed's retired-lessons step (RETIRED_LESSONS) removes the
old lesson, moving notes and cards to the first new one. EC2020 got guide chapter 6 as "Multiple Regression Analysis:
Further Issues and Dummy Variables"; panel data has no chapter in the 2023 guide, so its 4 questions are untagged
(Mohamed's off-syllabus rule). EC1002's exchange economies are Block 10 sections: two topics and four lessons in
Welfare Economics. 54 questions moved into the new chapters and topics (30 EC2020, 18 MN1178, 8 EC1002 tags) after a
second look; Mohamed decided the close calls. The ST3189 Complete Study Guide (Python) by Hussain Ebrahim and Mohamed
Alnooh is in ST3189's notes (pushed from Mohamed's Mac session).

### Backlog and missing chapters, 2026-11-02

The 27 untagged papers on dev were tagged (22 scans from 2003-2006 that October's retag skipped, MN1178 2014-2015,
MN3141 RTC Oct 2025): 189 questions. Mohamed's calls: grab-bag questions spread over many taught chapters go under
their two chapters with the most marks (FN2190 2022 Q2 too); material the current guides don't teach stays untagged
(ST104A chi-squared association and survey sampling, EC2020 index numbers and GDP); and two of the outline gaps got
their chapters: ST1215 "Data Visualisation and Descriptive Statistics" (guide ch 1, first) and EC2020 "Binary response
models and maximum likelihood" (guide ch 12), with lessons (batch 2026-11c) and outlines. 96 already tagged questions
moved into them (47 and 55 in all). The seed now places a new chapter where the seed file has it, not at the end, and
puts a paper's tags on the copy the library lists when the same file came in twice.

### Home and navigation, 2026-11-01 (Mohamed's feedback)

Details in `docs/feedback/2026-11-01-home-and-navigation.md` (H-1 to H-7). Home's default is Results day, Carry on, Up
next and A past question a day; the desk shelf (Modules, Notebook, Forum, Calendar) is Home's one way into the modules
beside the main navigation. My modules and New files are gone; the other blocks stay in Customise Home. A past
question a day works by module: each module's Overview has one from the chapters a student ticks, and Home asks the
module put there, else the next exam's module in the six weeks before it (`preferences.dailyQuestion`, no migration;
guests in the browser). `GET /library/daily-question` replaces `GET /home`'s `dailyQuestion`; `GET /library/facets`
and `HomeShelf.newFiles` are gone. There is no Library page: `/library` opens Modules; "Upload a file" opens over any
page; module Files tabs list every file with Add a link and Ask for it; uploads and starred files are under Account →
Your files. "Powered by BIBF Innovation Hub" is in the sidebar's foot, More, the footer and About. On Railway dev, if
Site settings were ever saved, set Home's blocks in Manage → Site settings → Home and the tour (the seed only drops
removed blocks). The e2e specs were updated but not run (they need Docker).

### Year 3 and IS2184 content, 2026-11-01

- **Lessons.** YouTube chapters from the GitHub Pages site, checked embeddable: ST2133 +37 lessons, ST2134 +35,
  chapters for the six Year 3 modules (ML 13, market research 22, micro 11, asset pricing 11, marketing 16, further
  maths 10; MT3095's linear algebra is Professor Dave Explains) and IS2184 (11 chapters, 79 lessons, the 2017 guide).
  They are marked `"addedIn": "2026-11"` in `modules.json`; the seed's `new-lessons` step adds a batch's missing
  chapters and lessons to a catalogue loaded before them, once per module (audit `module.seed_lessons`), so every
  deploy brings them to dev without reloading modules (hidden lessons stay hidden).
- **Unit codes** for the Year 3 modules (ST3189, ST3188, EC2066, FN2203, MN3141, MT3095): the seed's `unit-codes`
  step fills an empty code only.
- **Drive folders.** Each Year 3 module's older past papers folder (`resources.olderExams`) and FN2203's formula
  sheets (`cheatSheet`, one per chapter), from the shared library Mohamed linked.
- **Outlines.** `chapter_outlines.json` now covers Year 3 and IS2184 from their subject guides (MN3141's guide
  isn't public: its course information sheets and examiners' commentaries instead). Topic titles are chip-sized.
- **Tags.** `paper_questions.json` gains 1,595 questions on 190 papers (176 Year 3, 14 IS2184): Haiku agents given the
  tagger's own request (the 30 scanned papers read as images), every reply through `parse_reply`. The 55 Year 3
  questions below 0.6 had a second look: 29 are tagged (one by Mohamed's call). Mohamed's call: questions on material
  the current guides don't teach stay untagged (26 from 2003-2011 papers, international marketing, game theory,
  voting, Laffer curve, rent seeking, monopsony, unions, Hotelling; and 6 more on the same material). Anchors can't be
  kept on scans (no text), so those questions open at their page.
- **Dev Drive import, 2026-11-02 (done from Mohamed's Mac):** 283 files imported, none failed; the Brealey-Myers
  textbook that came in as an FN2203 past paper was removed (its import key stays recorded, so it won't come back);
  `MN3141_Marketing management.PDF` is empty in Drive and is retried on the next import. exam-meta changed nothing;
  extract-texts read 282 files (31 scans). Every seeded tag is on dev (per module, the counts match the file).

### Stylus: the eraser button and hover, 2026-11-08 (COM-191, branch `stylus-eraser-hover`)

- A pen's eraser end, or its eraser button held (`button` 5 on down, `buttons & 32` while it moves; Windows pens and
  Wacom), erases whatever tool is picked. The tool stays as it was, so it is back when the pen lifts. Pressed in the
  middle of a line, the line so far stays (that erase spares it, even where the pen is) and the pen erases from there.
- A pen only starts something when it touches: a button pressed while it hovers (Chrome on Windows sends a
  `pointerdown` with no contact and no pressure for that) does nothing (`inAir` in `pen.ts`).
- A pen hovering above the page (Apple Pencil on M2 and later iPads and on the iPad mini with A17 Pro, the S Pen) shows
  a dot of the tool's size and colour where it will land (a ring for the eraser). It is at least 6 screen pixels
  across at any zoom, and the pen's dot has a white edge and a soft dark halo so it reads as a pointer, not as ink or a
  full stop over a PDF's text. It hides when the pen touches down or leaves, or a finger touches down; a mouse or finger
  never shows it. The rules are pure functions in `web/src/features/notes/surface/pen.ts`.
- The overlay's edges (lasso, eraser ring, hover dot) are divided by the zoom (`--z`) in CSS, so they stay 1.5 screen
  pixels wide at every zoom; `vector-effect: non-scaling-stroke` doesn't undo the stack's CSS `scale()` in Chrome.
- Not tested on a real tablet yet: whether the S Pen's side button reports as the eraser in Chrome on Android, and
  whether iPadOS Safari sends `pointerleave` when the Pencil leaves hover range (if not, the dot stays until the next
  touch). Apple Pencil double-tap and squeeze don't reach web pages. The e2e test (`notebook.spec.ts`, "stylus")
  dispatches synthetic pen events.

### Privacy notice, 2026-11-10 (COM-258, branch `com-258-privacy`)

- `/privacy` (`web/src/features/privacy/`) holds the privacy notice, open to signed-out visitors. The footer
  ("Privacy"), the sign-in and sign-up dialog (opens in a new tab, so a half-filled form stays) and Your account's
  "Your data" link to it. Google's consent screen links to `https://<domain>/privacy`.
- Its words are the researcher's draft, pasted as written; a wording change goes back to the researcher.
- The contact block is "DSBA Hub" (founder, 30 Nov, COM-372) and no email or postal address (founder, 15 Nov and
  1 Dec): the Hub stays on the free `dsbahub.up.railway.app`, so there's no `privacy@dsbahub.com`. With
  `contactEmail` null, the page sends people to the "Report a bug" form (it works signed out) for requests about
  their data. The date and the bucket region (Singapore) were filled on 1 Dec in
  `web/src/features/privacy/details.ts`; a later change to the page moves `updated` to the day it reaches production.
- Conditional sections: Anthropic for Mini Noora's answers and for the forum's automatic check, and AI apps, show
  only while their switches are on (for anyone) and, for Anthropic, a key is set: `GET /privacy`
  (`app/services/privacy.py`). PostHog shows only in a build with `VITE_POSTHOG_KEY`. If `/privacy` can't be read,
  all of them show. BIBF's recordings always show (lessons hold them). There is no email section: the Hub sends no
  email at launch. When email goes on, add it with the provider's name.
- The daily sweep now clears the IP address on audit log entries older than 90 days (the entry stays), as the
  notice says (`audit.clear_old_ips`).
- Not done: no e2e test (Docker wasn't available for the run); the page needs JavaScript, like every page.

## Operating notes

- **Railway dev region (2026-10-20):** Postgres, api and web run in `southeast-asia` (moved from Amsterdam with
  Mohamed's OK), because Railway routes Bahrain through its Singapore edge. The `dsba-files` bucket is still in
  Amsterdam (ams). Measured after the move and round16/perf, cold browser: Library/Modules/Forum/Calendar LCP
  0.5-1.0 s (was 1.3-1.7 s); warm Home 0.3-0.5 s; the first load in a fresh browser adds ~1-1.5 s of connection setup.
- **After merging a branch with migrations,** run `docker compose exec api alembic upgrade head` locally: the API
  container reloads code on change but does not migrate, and pages 500 until it does.

- **Hidden on Railway dev (2026-10-28, Mohamed: "temporarily"):** every BigBlueButton recording (`lessons.kind =
  'bbb'`) of ST2133 and ST2134, 47 lessons (20 and 27), set `hidden = true`. ST2134 now shows no lessons. The seed
  never reloads modules, so they stay hidden across deploys. To bring them back, on the dev API shell:
  `UPDATE lessons SET hidden = false WHERE kind = 'bbb' AND module_id IN ('advanced-stats-distribution',
  'advanced-stats-inferential')` (no other bbb lesson in those modules was hidden before).
- **New features arrive switched off.** Turn them on in Manage → Access.
- **The Docker stack** runs from the main checkout (compose project `dsba-hub`). `scripts/e2e.sh` switches it to
  e2e mode and `--restore` switches it back. Nobody runs `docker compose down`: the API's pytest uses its Postgres.
- **Drive import:** done locally: 747 files served from MinIO, 3 links left. Google blocks the network for
  "automated queries" after bursts; the importer paces itself and waits the block out. Skipped: 8 IS2184 videos and
  one 60 MB PDF.
- **Local database:** keep it (it holds the import). When a migration was edited in place, apply the change by
  hand instead of rebuilding.
- **Test accounts (local):** mohamed.admin@example.com (admin), rami.rep@example.com (rep),
  sara.student@example.com (Year 2); codes in Mailpit, or `python -m app.cli dev-login <email>` for a session token.
  `python -m app.cli enable-features` switches everything on (development only).
- **Local data:** the database holds leftovers from e2e runs (titles with `[e2e …]`); harmless.
- **Daily content** is loaded on each new environment from `private/daily-content.json` (git-ignored): Manage →
  Daily puzzles → Load a content file, or `daily-content import` (`docs/backend/CMS.md`). Done locally.
- **Railway dev storage:** a Railway bucket, `dsba-files` (EU West), in the dev environment only. The api service's
  `DSBA_S3_*` are variable references (`${{dsba-files.ENDPOINT}}` and so on) with `DSBA_S3_FORCE_PATH_STYLE=false`,
  and web's `DSBA_BUCKET_ORIGIN` is the bucket's own host. Never print the bucket's credentials. Nobody changes
  Railway's settings without asking Mohamed.
- **Railway dev content (2026-10-18):** the library copied from the local hub (694 items, their search text and
  1,386 files and covers; same ids, Drive folders matched by address) and the Daily puzzles loaded from
  `private/daily-content.json`. A shell on the dev API: `railway ssh -i ~/.ssh/railway_dsba -s api -e dev` (the key
  "dsba-hub mac" on Mohamed's Railway account); for piped input use plain `ssh` with the host and user that
  `railway ssh config -s api -e dev --dry-run` prints.
- **Local MinIO** allows uploads from any localhost port (each builder's Vite has its own).
- **Formatting:** `cd web && npm run format` (Prettier); `.git-blame-ignore-revs` keeps the formatting commit out
  of `git blame`.
- **Module icons:** all 16 are in (the last seven generated by Antigravity, reviewed 2026-10-17: same flat style,
  compressed to 10-21 KB).
- **Python 3.12** is pinned in `api/.python-version`, matching the image and CI.
- **Email off (COM-254, 2026-11-10):** `DSBA_EMAIL_BACKEND=off` runs the hub with no mail provider, as the launch
  will (Mohamed: "notifications, not emails, for now"). Nothing is queued for email, `/auth/session` says
  `"email": false` so no screen offers one (Your account's Emails, sign-up's question, the newsletter's subscribe box,
  Manage → Sunday summary's email lines), and the mail worker sends only pushes, reminders, past papers' tagging and
  forum checks (the push worker does neither of the last two, so don't swap it in). Forgotten passwords: an admin's Reset link.
  DEPLOYMENT.md section 4, "Running without email".
- **Workers:** in production, the `mail` worker sends queued notifications and Sunday summaries (with email off it still
  runs and sends only pushes); the `texts` worker (`python -m app.cli text-worker`) extracts text from published PDFs and Word files for search.
- **Noora AI env:** `DSBA_ANTHROPIC_API_KEY` and `DSBA_NOORA_MODEL` power AI answers; without the key Noora runs in script mode.
- **PWA:** installs via `/manifest.webmanifest` and `/sw.js`; the service worker caches the app shell and static assets.
- **Bug reports:** anyone can report a bug with an optional screenshot; admins triage them in Manage → Bugs.

## Next

1. The chapters the retag found missing are in (2026-11-02), and EC2020 follows its guide. Still worth a look: any
   other module whose outlines came from notes rather than its guide, or folds guide chapters together.
2. Then, when Mohamed says go: a student test of round 17 (resits, topics, Quick Look, the new sign-in), Quick Look in
   the sittings table and Cmd-K. The security review of the new sign-in is done (`docs/reviews/security.md`, round 17):
   SEC-66 and SEC-68 are fixed on `com-265-signin-fixes`; SEC-69's launch-fortnight limits are in DEPLOYMENT.md section
   13 (set them on Railway for 30 Nov, put them back on 14 Dec); SEC-70 is go-live check B9; SEC-67 is fixed (COM-490,
   below) and SEC-71 kept (Mohamed, 7 Dec). Follow-up: after a takeover, the squatter's display name and posts stay on
   the account.
3. Still open from earlier reviews: CQ-20; SEC-14; the standards review's S-1, S-3, S-4 and S-5 to S-7.

## Waiting on Mohamed

- **Anthropic key:** intentionally absent on Railway dev (Mohamed, 2026-10-24); Noora stays in script mode until
  he asks to enable AI again, and the forum's automatic check stays off (without a key it would hold every new
  forum picture for a rep).
- **Google sign-in:** an OAuth client in Google Cloud Console and `DSBA_GOOGLE_CLIENT_ID`/`_SECRET` on Railway dev
  (DEPLOYMENT.md section 14). Until then dev signs in with email and password.
- **Chapters for the outline gaps** listed in round 17, and ST2195 2022 PrelimExam comm (a commentary filed as a
  past paper).
- **Content gaps** (round 14 test, ST-45/48/49): tagged past questions exist only for EC1002 and EC2020; solutions
  for 0-2 sittings per module; an exam's "What to bring" opens an empty forum tag; none of the 10 October
  exams has a time or place; each VLE MCQ window is two one-day events.
- **`exam_meta_from_name()`:** the real past-paper name patterns, in `api/app/services/exam_names.py`.
- **Roadmap questions:** each feature in `docs/ROADMAP.md` lists what he needs to decide. R-1 (roles) comes first.
- **Ideas to approve:** 24 proposals in `docs/ideas.md` (IDEA-1 to IDEA-24), merged 2026-10-13.
- **Product calls:**
  - Noora's programme facts start with one: add more in Manage → Mini Noora (her starter cards come in fours).
  - The notebook: is 25 MB of text and handwriting per student enough?
  - Boards: no hourly cap on card saves yet.
  - Bug reports (defaults chosen 2026-10-18): deleted with the reporter's account rather than kept anonymised;
    screenshots kept 90 days after a report closes. Names that spell a staff word across spaces or dots ("A. D.
    Minhas") are refused.
  - Should there be a site-wide daily upload budget (SEC-14)?
  - Should a rep confirm seniors, beyond the 30-day rule?
  - A "shared computer" sign-in with a shorter session, and sessions that end after some days without use (S-2)?
  - Should an "I'm not a student" mode show all years?
  - Students' notes now show "Shared by <display name> · Year N" (UX-71, as the forum shows names). The other option
    was "Shared by a Year 3 student" without the name.
- **To deploy:** a server, a domain, an S3 bucket with its keys (plus a second key for the text worker), an SMTP account, a Google OAuth client, and an Anthropic
  API key for Noora. `docs/backend/DEPLOYMENT.md` has the full list.

## How the team works

- Agents live in `.claude/agents/`: `security-reviewer`, `code-quality-reviewer`, `ui-ux-reviewer`,
  `student-tester`, `student-user`, `api-builder` and `web-builder`.
- `student-user` proposes features in `docs/ideas.md`. Nothing is built until Mohamed approves it.
- Builders work on their own branch in their own worktree; the lead merges. A merged or finished branch loses its
  worktree and its branch, locally and on GitHub.
- Reviewers write numbered findings to `docs/reviews/` (SEC-, CQ-, UX- and ST-) and re-check them later. Code
  comments describe the code, never those numbers.
- Product decisions go at the end of `docs/backend/ARCHITECTURE.md` (D1, D2, …).

## Other branches

- `master` and `gh-pages` run the live v1 site. Never touch them.
- `feature/dsba-pulse` holds the v2 prototype the app grew from, and the launch film. The film is never published.
  It must not say how many tutors there are or use the word "tutors", name individual teachers, or draw or imitate
  third-party logos.
