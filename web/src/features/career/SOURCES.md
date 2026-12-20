# Career Navigator: research log

Everything on the Career Navigator page that names a real organisation, programme or URL is listed here with
where it was confirmed. **Every entry was first checked on 2 October 2026 and re-checked on 8 November 2026.** What
the re-check changed, added or removed is in "Re-check of 8 November 2026" below, with its source; the tables after it
describe the page as it is now. The data now lives in the API's Career
Navigator document (`api/app/seed/data/career.json`, served by `GET /api/v1/career` and edited by admins with
`PUT /api/v1/career`): its `employers`, `featured`, `certs`, `furtherStudy` and the notes. Update this log whenever an entry changes.

## How the checking was done

- **Loaded** means the page itself was opened and read on the day (title, headings and the relevant text). It was
  read through an automated fetch tool, not in a person's browser, and the quotes below are as that tool returned
  them. A human click-through of each link is still worth doing once.
- **Index only** means the page refused an automated visit (a bot block or a robots rule), so the URL and its
  title come from the search index. These are the ones to click through by hand before the film is captured.
- Programme names come from the employer's own site wherever possible. Where the name comes from a news report,
  the report is named.
- The employers' cards state no deadline, intake month or salary. The note under them says many programmes are for
  Bahraini nationals only, which eight of the employers' own pages state (8 Nov 2026), and tells students to read
  each page's rules. The further-study list is the one place with dates: each is copied from the course's or
  scholarship's own page, and they need re-checking every autumn.
- Something the re-check couldn't confirm on the organisation's own site (a programme named only in the news, a
  year the page doesn't give) stays off the page until it can be.
- "Tracks" (Data science & analytics, Business analysis, Consulting, Quantitative & risk, Treasury & markets,
  Technology) are an editorial guide to the kind of work each employer is known for, at most two per employer.
  They are not claims about vacancies, and the footnote on the page says so.

## Removed on 29 November 2026

| Entry | Change | Why |
| ----- | ------ | --- |
| CFA Research Challenge (`featured`) | Off the page: `featured` is null, so nothing shows beside the page title | The founder, 29 Nov 2026 (COM-369): out of date for students reading it now |
| Financial analyst, Presenting step | The role's own step, which pointed at that card, is gone; the row shows the skill's usual step (present a project to a study group) | As above |

A saved document loses both in migration `0072` (`api/migrations/versions/20261130_0072_career_cfa_off.py`), each
only while it still has the seed's words; an editor's own version stays and is logged. Admins can still feature a
competition in Manage, Career Navigator, Featured.

## Re-check of 8 November 2026

Every link on the page was opened again on 8 November 2026 (in a browser where a site refuses automated visits).
What changed:

| Entry | Change | Source (8 Nov 2026) |
| --- | --- | --- |
| `checkedOn` | "2 October 2026" → "8 November 2026" | This re-check |
| Bahrain EDB (`bahrain-edb`) | Removed | Every careers link redirects to the home page; see "Looked at and left off" |
| Central Bank of Bahrain (`cbb`) | Text: BIBF no longer named | CBB release, 11 June 2026 |
| stc Bahrain (`stc-bahrain`) | Button: "Apply" → "See the programme" | careers.stc.com.bh/jeelICT: "No vacancies were found" |
| Bapco Energies (`bapco-energies`) | Adds the Empower Internship Program | bapcoenergies.com/empower-program |
| SICO (`sico`) | New link; button → "See the programme" | Old link 404; sicobank.com/internship has no form |
| Bahrain Bourse (`bahrain-bourse`) | Button → "See the programme" | Its application form returns 404 |
| Gulf International Bank (`gib`) | New link; Careers page instead of a programme; text | Old link 404; no Bahrain internship posted |
| EY (`ey`) | Names the Consulting Graduate Program; text | EY early careers board, Bahrain |
| Al Salam Bank (`al-salam-bank`) | New link | /en/careers/ redirects to /about/careers/ |
| Gulf Air (`gulf-air`) | New employer | gulfair.com/careers; Gulf Air media centre, 22 Sept 2026 |
| Information & eGovernment Authority (`iga`) | New employer | iga.gov.bh programme page |
| Singapore Gulf Bank (`sgb`) | New employer | sgb.com, 3 Sept 2026 |
| Bahrain Commercial Facilities Company (`bcfc`) | New employer | bcfc.bh news, 14 July 2026 |
| CFA Research Challenge (`featured`) | Badge and note: this season's teams are set | Competition rules; kickoff 8 Oct 2026 |
| Financial analyst, Presenting step | "next season" | As above |
| Google Data Analytics (`google-da`) | Link → its Coursera page | grow.google redirects from Bahrain |
| `certNote` | Adds Tamkeen's Tamakkan funding | Tamakkan Certificates Catalogue, July 2026 |
| `employersNote` | Adds the nationality rule and Tamkeen's National Employment Program | Eight employers' pages; tamkeen.bh |
| `furtherStudy` | A dated list of six courses and scholarships, and a line on Chevening | See "Further study" |

The other entries were found as described below. Programme names and facts known only from news reports, and
anything the re-check couldn't confirm (Bapco's window year, BIBF's CFA team, Mazad), were left off the page.

## Added on 7 December 2026

From a list of Bahrain graduate and internship openings compiled on 7 December 2026 (postings since 7 November).
Each link was opened that day with an automated fetch; only what the employer's own site showed went on the page
(migration 0080). The cards still state no deadline.

| Change | What was confirmed, and where |
| --- | --- |
| Bank ABC (`bank-abc`): "Fresh Graduate Opportunities", button now applies | bankabc.applytojob.com/apply/3ugc0JGuug/Fresh-Graduate-Opportunities (loaded): "Fresh Graduate Opportunities, Bahrain, Full Time, Student (College)"; "we are constantly looking to recruit young talent in various roles throughout the year ... we will be in touch when an opportunity arises". A standing pool, not a cohort, so the card says there is no closing date. |
| EY (`ey`): "Audit Graduate Opportunity" named | eyglobal.yello.co/external/requisitions/0a4hhjkNI7IW4N2PRVdAjA/apply (loaded): "EY Bahrain Assurance Manama - Audit Graduate opportunity". Bahraini nationals, accounting degree, GPA 3.0 or more, graduated in the last 18 months: the list's copy of the posting (also on ACCA Careers, jobs.accaglobal.com 14298253, closes 30 Dec 2026). The card's button still opens EY's careers page. |
| Citi (`citi`): "Summer Analyst, Bahrain 2027" added | Citi's Workday posting "Technology - Application Development, Summer Analyst, Bahrain 2027", Seef, posted 30 Nov 2026 (loaded through its JSON feed): the "Summer Technology Analyst Program". Ten weeks from June 2027, for a bachelor's or master's in CS, CE, IT, MIS "or other tech related degrees" (posting, loaded again in the Workday JSON feed on 7 Dec 2026; applications close 14 Dec 2026). The Full Time Analyst 2027 posting the button used to open shows "The page you are looking for doesn't exist" (Chrome, 7 Dec 2026) and is gone from Citi's Bahrain search, so the card no longer offers it and says it closed. The button opens Citi's early careers page (jobs.citi.com/early-career-programs), not the Summer Analyst posting, which closes on 14 Dec 2026. |
| Arab Insurance Group (`arig`), new | arig.net/careers/internship/ (loaded): "internship opportunities for university students and young professionals in a variety of fields including, insurance, business/finance, accounting, marketing, management, information technology, and engineering", by email to HR. arig.net/careers/graduate-development-program/ (loaded): "This 18-month program ... since 1981". No application form, so the button says "See the programme". |
| Grant Thornton Bahrain (`grant-thornton`), new | careers-page.com/grant-thornton-bahrain (loaded: Grant Thornton Bahrain's career page, 7 open positions, CVs to its careers address) and its posting "Trainee - Audit and Assurance", Seef (loaded): "Grant Thornton Abdulaal (Bahrain)"; "Bachelor's degree in Accounting, Finance, or a related field", GPA 3.0 or more, Excel. |

Left off on 7 December 2026:

| Opening | Why |
| --- | --- |
| Deloitte "Associate, Audit & Assurance, Bahrain FY27" (closes 13 Dec 2026) and EY "Audit Work Experience Program" (closes 13 Dec 2026) | Only on ACCA Careers (loaded), not on the firms' own sites, and both close within a week. |
| Deloitte "Intern, Audit & Assurance, Bahrain FY27" | Its page on middleeastjobs.deloitte.com returned an error page. |
| Grant Thornton fresh-graduate internship, junior accountant and second trainee posting | All three pages returned 404; the card links to the firm's whole board instead. |
| EY FAAS Internship Program | Seen only on a job-board mirror, which didn't load. |
| CBRE Bahrain Advisory Internship Program | Only on GulfTalent, which refuses automated visits (403). Add once someone opens it by hand. |
| Al Zayani Investments accountant intern | Only on an aggregator, whose page returned 404. |
| Hilton finance intern | A hotel role, on ACCA Careers only. |
| Marsh, Solidarity Takaful, Diyar Al Muharraq | No current opening on their own sites; Diyar's "Tumouh" was last confirmed in 2024. |
| CBB, SICO, NBB, Al Salam Bank, Bahrain Islamic Bank, BENEFIT, Bahrain Bourse, KPMG | Already on the page; the list found no new opening for them, only next year's expected windows. |

## Employers on the page (31)

| #   | Employer (id)                                | URL the button opens                                                                              | How checked                                                                                          | What was confirmed, and where                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| --- | -------------------------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | National Bank of Bahrain (`nbb`) | https://nbbonline.com/about/careers/ | **Index only** (page returns 403 to automated visits; listed in the search index as "Careers - NBB") | EVOLVE is "the Bank's flagship summer internship programme" and THRIVE is "six-month training that offers participating students full-time work experience": Gulf Daily News, 29 June 2026 (gdnonline.com/Details/1399017). News of Bahrain, 9 July 2026 (loaded): "the 2026 edition of EVOLVE, its flagship summer internship programme". NBB's own site has "Thrive Application - NBB" (nbbonline.com/thrive-application/) and EVOLVE news pages in the search index (index only). The GDN article loaded once and showed a CAPTCHA on a second visit. |
| 2 | Citi (`citi`) | https://jobs.citi.com/early-career-programs | Loaded in Chrome (8 Dec 2026: "Early Career Overview", "What is an Early Career Program at Citi?") | On 7 Dec 2026 Citi's Workday JSON feed listed "Technology - Application Development, Summer Analyst, Bahrain 2027" in Seef (posted 30 Nov 2026, applications close 14 Dec 2026): a 10-week programme from June 2027 for a bachelor's or master's in CS, CE, IT, MIS "or other tech related degrees". The 2027 Full Time Analyst posting (posted 9 Nov 2026, open to 5 Dec 2026) showed "The page you are looking for doesn't exist" that day. Analysts build software with exposure to cloud and data analytics (the 2026 and 2027 postings). Citi's Bahrain technology hub: The National, 27 Sept 2021, and Bahrain EDB news. The button opens the early careers page rather than a posting, because Citi's postings disappear when they close. |
| 3 | Investcorp (`investcorp`) | https://www.investcorp.com/culture-and-development/ | Loaded | "In 2022, we launched a global internship program honoring our founder's legacy, the Nemir Kirdar Global Internship Program. The 10-week journey immerses talented young minds from the US, Europe, GCC, and Asia in the heart of Investcorp's diverse businesses." Careers email on the same page (no application form, so the button says "See the programme"). Manama office (Investcorp House) listed on investcorp.com. 2024 edition page also loaded. |
| 4 | Central Bank of Bahrain (`cbb`) | https://www.cbb.gov.bh/careers/ | Loaded (lists current openings; says the CBB recruits graduates) | "GP15 Graduate Development Program": six months across CBB directorates: CBB press release on Zawya, 31 March 2026. Second cohort (1 Oct 2026 to 31 Mar 2027, Bahraini graduates of 2024–26, GPA 3.25 or more; applications 15 Jun to 31 Jul 2026): CBB release, 11 June 2026 (cbb.gov.bh/?p=112003, loaded 8 Nov 2026). That release doesn't mention BIBF, so the card no longer says BIBF delivers the training (8 Nov 2026). |
| 5 | PwC Middle East (`pwc`) | https://www.pwc.com/m1/en/careers/graduates-and-undergraduates-careers.html | Loaded ("Graduates and undergraduates careers") | Lines of service on the page: Assurance, Consulting, Deals, Internal Firm Services, Tax and Legal Services. "Graduate Programme" is PwC's own name (pwc.com job titles such as "Assurance, Graduate Programme 2026 - Middle East"). Bahrain is one of the 12 countries PwC Middle East lists. |
| 6 | stc Bahrain (`stc-bahrain`) | https://careers.stc.com.bh/jeelICT | Loaded (8 Nov 2026: "No vacancies were found") | "jeel ICT", "stc's flagship Graduate Development Program": 12 months, job rotations, areas "Core Services, Emerging Services, FinTech, Technology, Support Functions". On 8 Nov 2026 the page had no open vacancy and its rules covered Bahraini graduates of 2023–2025, so the button says "See the programme" until a new edition opens. |
| 7 | Mumtalakat (`mumtalakat`) | https://www.mumtalakat.bh/careers | Loaded | Sections "Graduates" and "Interns" ("ideal for those seeking to explore or embark on a career in the field of investments"). No named programme, so the card says Careers page. |
| 8 | Bapco Energies (`bapco-energies`) | https://www.bapcoenergies.com/information-technology-digital-graduate-trainee-program | Loaded (8 Nov 2026; the site blocks some automated visits) | "Information and Digital Technology Graduate Trainee Program": "a one-year program ... on-the job learning experience and development"; for Bahraini nationals aged 20–25 who graduated in the past three years with a GPA of 3.0 or more, for a January 2027 start (8 Nov 2026). The page gives an application window without a year, so no date is on our card. "Empower Internship Program": an eight-week summer internship matched to the student's major, on bapcoenergies.com/empower-program (its 2026 window was 29 Apr to 7 May 2026; read through a search tool's copy of the page dated 16 Oct 2026, as the site blocks automated visits). |
| 9 | SICO (`sico`) | https://sicobank.com/internship | Loaded (8 Nov 2026; linked from sicobank.com/careers) | The old link (sicobank.com/en/internships) returned 404 on 8 Nov 2026. The new page has the same two programmes: "SICO's two-month summer internship program ... asset management, investment banking, brokerage, market making, treasury and research" and "six-month executive training program ... new graduates", for Bahraini nationals with a GPA of 2.8 or more. It has no application form ("Contact us"), so the button says "See the programme". |
| 10 | KPMG in Bahrain (`kpmg`) | https://kpmg.com/bh/en/careers/hussain-kasim-internship.html | Loaded | "Hussain Kasim Internship program", across "Audit, Tax and Advisory functions". Also linked from kpmg.com/bh/en/careers.html (loaded). |
| 11 | Bahrain Bourse (`bahrain-bourse`) | https://bahrainbourse.com/en/Investors/InvestorAwareness/capital-market | Loaded | "The intensive six-months Capital Markets Apprenticeship Program" gives "hands-on experience by gaining a comprehensive understanding of Bahrain Bourse and Bahrain Clear operations". "Emerging Talents", a two-month graduate training programme: Bahrain Bourse news, 2 Sept 2026 (loaded). The programme's application form returned 404 on 8 Nov 2026, so the button says "See the programme". General careers page: bahrainbourse.com/en/careers (loaded, CV by email). |
| 12 | BENEFIT (`benefit`) | https://benefit.bh/Application-Forms/Careers | Loaded (open positions and CV submission) | "Masar" FinTech Internship Program: benefit.bh news (fourth edition, loaded); "on-the-job training in data services, payment services, and corporate support": BENEFIT press release on Zawya (second edition). Fifth edition reported by Bahrain This Week and Biz Bahrain. |
| 13 | Gulf International Bank (`gib`) | https://www.gib.com/en/careers-home-page.html | Loaded in a browser (8 Nov 2026) | The old link (without .html) returned 404 on 8 Nov 2026. The careers page links to a job search, which showed one job, in Khobar, and no Bahrain internship. GIB ran a Bahrain internship in 2022 (gib.com news), 2024 and 2025 (postings "Internship Program 2024 - GIB Bahrain" and "Internship Program 2025 - GIB Bahrain" on careers.gib.com), so the card now says it has run one in past years and shows Careers page, not a programme. |
| 14 | Deloitte Middle East (`deloitte`) | https://www.deloitte.com/middle-east/en/careers/explore-your-fit/students/internship-program.html | Loaded | "Tadarab, the Deloitte Middle East internship program ... for graduate and undergraduate students", with client work and learning programmes. Manama office (United Tower, Bahrain Bay): deloitte.com office locator (loaded). |
| 15 | Batelco (`batelco`) | https://careers.batelco.com/ | Loaded ("Careers at Bahrain Telecommunication Company") | Section "Batelco Graduate Trainee Program": a "long established Graduate Trainee program"; posting says blended telecom and employability training. Beyon is the parent group (beyon.com/careers, loaded, points to this site). |
| 16 | EY (`ey`) | https://www.ey.com/en_bh/careers | Loaded (8 Nov 2026); the early careers board (eyglobal.yello.co) read in a browser | EY's early careers board, filtered to Bahrain, lists "EY Bahrain Consulting Graduate Program" (nationals, degree within the last 18 months), an audit graduate opening (Bahraini, accounting, GPA 3 or more) and an audit work-experience programme (8 Nov 2026). The postings show a day and month but no year. The audit opening is named "Audit Graduate Opportunity" since 7 Dec 2026. |
| 17 | McKinsey & Company (`mckinsey`) | https://www.mckinsey.com/middle-east/careers | Loaded | Lists Manama among its Middle East locations, "Career paths for students" and roles including Business Analyst. Manama office address on mckinsey.com/middle-east/manama (loaded). No named programme, so the card says Careers page. |
| 18 | Amazon Web Services (`aws`) | https://www.amazon.jobs/content/en/teams/amazon-web-services/early-career | Loaded ("AWS Early Career") | "Internships for students" and "Jobs for recent graduates". AWS Middle East (Bahrain) Region: AWS News Blog "Now Open - AWS Middle East (Bahrain)". No named programme, so the card says Careers page. |
| 19 | Zain Bahrain (`zain-bahrain`) | https://careers.zain.com/ | Loaded ("Zain Careers", has a Zain Bahrain filter and intern roles) | "Zain Career Connect" summer internship for university students in "marketing, customer experience, network operations, human resources, and digital innovation": StartUp Bahrain, 28 July 2025; News of Bahrain. Zain's own page on the internship is in the search index but renders only with JavaScript. |
| 20 | Al Salam Bank (`al-salam-bank`) | https://www.alsalambank.com/about/careers/ | Loaded (8 Nov 2026; the old /en/careers/ link redirects here) | Annual summer internship programme: alsalambank.com news, 18 Sept 2024 (18th edition, loaded); 20th edition, 1 Jul to 31 Aug 2026 with 50 students, an induction week and departmental placements: the bank's release of 21 July 2026 and News of Bahrain, 20 July 2026. |
| 21 | Kuwait Finance House Bahrain (`kfh-bahrain`) | https://www.bh.kfh.com/about/careers/ | Loaded | "2025 Summer Internship Programme": "hands-on professional training across a wide range of departments", with induction and mentorship: bh.kfh.com news, 3 Aug 2025 (loaded). |
| 22 | Bahrain Islamic Bank (`bisb`) | https://www.bisb.com/en/careers | Loaded (application form) | "Athr" Summer Internship Programme: two months across departments for university students, real projects "under the guidance of experienced professionals": The24x7News, 9 July 2026; Bahrain This Week. BisB's own news pages on its summer training are in the search index. |
| 23 | Bank ABC (`bank-abc`) | https://bankabc.applytojob.com/apply/3ugc0JGuug/Fresh-Graduate-Opportunities | Loaded (7 Dec 2026) | "Fresh Graduate Opportunities", a standing pool for fresh graduates (see "Added on 7 December 2026"). Until then the card linked to bank-abc.com's "Culture & Careers" page as a Careers page. |
| 24 | BBK (`bbk`) | https://www.bbkonline.com/careers/ | Loaded (general application form) | No current named programme confirmed, so the card says Careers page. |
| 25 | Alba (`alba`) | https://www.albasmelter.com/en/category/careers | Loaded (links to careers.albasmelter.com, also loaded) | "On-the-Job Training (OJT) Programmes" giving "hands-on experience across operational and support functions", mostly to trainees from Bahrain-based universities: albasmelter.com news, 25 Aug 2025 (loaded). |
| 26 | Gulf Air (`gulf-air`) | https://www.gulfair.com/careers | Loaded (8 Nov 2026: "Begin your career with Gulf Air") | The careers page names the Trainee Engineers programme for Bahraini nationals. The two-month summer internship, run with Bahrain Airport Company, with 135 university students in 2026 and counted towards graduation: Gulf Air media centre, 22 Sept 2026 ("Over 230 Participants Complete Gulf Air and Bahrain Airport Company Talent Development Programmes"); TradeArabia, 23 Sept 2026. The internship has no name on the card: Gulf Air's pages describe it but the careers page doesn't name it. |
| 27 | Information & eGovernment Authority (`iga`) | https://www.iga.gov.bh/en/category/the-technical-development-program | Loaded (8 Nov 2026) | "Technical Development Program": a year of paid on-the-job training in iGA's technical departments for Bahraini graduates aged 21–30 in IT, computer science "or a related field", registered as job seekers. Batch 3 registration: iga.gov.bh, 14 April 2025 (closed 30 May 2025); no batch 4 announced by 8 Nov 2026, so the button says "See the programme". iGA's AI Talent Program is for partner universities only (iga.gov.bh, 17 Feb 2026) and BIBF isn't one, so it isn't on the card. |
| 28 | Singapore Gulf Bank (`sgb`) | https://www.sgb.com/insights/2026-internship-programme | Loaded (8 Nov 2026) | "SGB welcomes Bahraini University graduates to its 2026 graduate internship programme" (3 Sept 2026): three months across banking and finance, digital finance, operations, business development and risk management. No apply route on the page, so the button says "See the programme". |
| 29 | Bahrain Commercial Facilities Company (`bcfc`) | https://www.bcfc.bh/en/about-bcfc/careers/ | Loaded (8 Nov 2026: "Careers at BCFC", links to its vacancies portal) | "Bidaya", its summer training programme for 2026, "hosts university students and recent graduates from a number of local and international universities", two months from 1 July 2026, with rotation across departments: bcfc.bh news, 14 July 2026 (bcfc.bh/en/news/bedya-2026/, loaded 8 Nov 2026). |
| 30 | Arab Insurance Group (`arig`) | https://www.arig.net/careers/internship/ | Loaded (7 Dec 2026) | Year-round internships by email to HR, and the 18-month Graduate Development Program (see "Added on 7 December 2026"). |
| 31 | Grant Thornton Bahrain (`grant-thornton`) | https://careers-page.com/grant-thornton-bahrain | Loaded (7 Dec 2026) | "Trainee - Audit and Assurance" in Seef (see "Added on 7 December 2026"). |

## The competition (off the page since 29 November 2026)

Kept as the record of what the card said and where it was checked.

| Item                                  | URL                                                             | How checked | What was confirmed                                                                                                                                                                                                                                                                                                                    |
| ------------------------------------- | --------------------------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CFA Institute Research Challenge 2027 | https://www.cfainstitute.org/insights/events/research-challenge | Loaded      | "This annual global equity research competition provides university students with hands-on mentoring and intensive training in financial analysis"; teams of three to five students produce a written report and a presentation; local rounds are judged by CFA society members. The official rules PDF is titled "2026-2027 season". |

The badge and note were re-checked on 8 November 2026. The 2026–27 Bahrain round is run by CFA Society Bahrain and
must finish by 1 March 2027 (the competition's 2026–27 rules). Its kickoff was on 8 October 2026 at Bahrain Bourse
(University College of Bahrain news, 8 Oct 2026), and members register within two weeks of the kickoff (rules 2.1c,
2.2a, 2.3a). So a student reading "BIBF is taking participants" in November couldn't join: the badge now says "This
season's teams are set" and the note points to next season. Whether BIBF has a team this season was seen only in a
search snippet of a CFA Society Bahrain post, so the card doesn't say. No deadline is shown. Financial analyst's
"Presenting" step was changed to match ("next season").

## Certificates and courses (7 with an official page)

| Certificate (id)                                | Official URL                                                                                  | How checked | What was confirmed                                                                                                                                                                                                       |
| ----------------------------------------------- | --------------------------------------------------------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| CFA Program (`cfa`)                             | https://www.cfainstitute.org/programs/cfa-program                                             | Loaded      | Three levels; the charter also needs relevant work experience.                                                                                                                                                           |
| FRM (`frm`)                                     | https://www.garp.org/frm                                                                      | Loaded      | Two exam parts (Part I and Part II); certification also needs relevant work experience.                                                                                                                                  |
| Power BI Data Analyst, PL-300 (`pl300`)         | https://learn.microsoft.com/en-us/credentials/certifications/data-analyst-associate/          | Loaded      | "Microsoft Certified: Power BI Data Analyst Associate", exam PL-300; skills: prepare the data, model the data, visualize and analyze the data, manage and secure Power BI.                                               |
| AWS Certified Cloud Practitioner (`aws-ccp`)    | https://aws.amazon.com/certification/certified-cloud-practitioner/                            | Loaded      | Foundational level; "validates foundational, high-level understanding of AWS Cloud, services, and terminology".                                                                                                          |
| Google Data Analytics Certificate (`google-da`) | https://www.coursera.org/professional-certificates/google-data-analytics | Loaded (8 Nov 2026) | No experience required; covers spreadsheets, SQL, Python and Tableau, now in nine courses with some AI tools. **Link changed on 8 Nov 2026:** from Bahrain, grow.google/certificates/data-analytics/ redirects to the Arabic Grow with Google home page (grow.google/intl/mena/), not the certificate, so the button opens the certificate's Coursera page. |
| Tableau certification (`tableau`)               | https://www.tableau.com/learn/certification                                                   | Loaded      | The exams are now "Salesforce Certified Tableau Desktop Foundations" (foundational), "Tableau Data Analyst" (advanced) and others; "Tableau certifications are now part of the new Salesforce certification experience". |
| Bloomberg Market Concepts (`bmc`)               | https://professional.bloomberg.com/products/bloomberg-terminal/education/certificate-courses/ | Loaded      | "A self-paced, e-learning course that provides an interactive introduction to the financial markets using the power of the Terminal." New on the page (the brief suggested it).                                          |

"SQL practice" is self-study with no issuer; it opens the library, filtered to the module with the SQL notes.

The note above the certificates says Bahraini job seekers can get some of them paid for by Tamkeen's Tamakkan
programme, and names CFA, FRM and AWS Cloud Practitioner as on its approved list. Source: Tamkeen's Tamakkan
Certificates Catalogue, July 2026 (tamkeen.bh/wp-content/uploads/2026/07/TAMKEEN-CERTIFICATES-CATALOGUE_JUL.pdf, read
in full on 8 Nov 2026), which lists CFA Levels I to III, FRM and AWS Certified Cloud Practitioner (and not PL-300,
Tableau, Google or Bloomberg), and Tamkeen's page on Tamakkan (15 July 2026): 100% of training costs for job seekers
within the programme's caps, 70% for employed people, Bahraini nationals only. Whether a full-time student counts as a
job seeker was not confirmed, so the note says "job seekers".

No prices, pass marks or exam dates appear on the page. "Already in DSBA" on each card comes from the module
catalogue (`GET /api/v1/modules`), as before.

## Certificates and courses added on 12 November 2026 (41; 37 on the page)

A list of 45 courses for data science students, given by a student, was checked on 12 November 2026. Three were on
the page already (Google Data Analytics, Power BI PL-300, Tableau) and stay as they are. Every other link was opened
by an automated fetch: the page had to answer and, where it could be read, its title had to name the course. One was
left off: the “Cybersecurity Analytics and Operations Specialization (Georgia Tech)” link was gone (404) and no such
course could be found on Coursera. Each certificate also got a field for the page's filter. Effort levels and the
time each takes are an editorial guide from the format (a short course, a specialization, an exam), not the
providers' figures, and the modules and roles each one names are our guide too.

| Name | Field | Link | Checked | Note |
|---|---|---|---|---|
| IBM Data Science Professional Certificate | Core data science | https://www.coursera.org/professional-certificates/ibm-data-science | Loaded |  |
| HarvardX Professional Certificate in Data Science | Core data science | https://www.edx.org/certificates/professional-certificate/harvardx-data-science | Loaded |  |
| MITx MicroMasters in Statistics and Data Science | Maths & statistics | https://micromasters.mit.edu/ds/ | Loaded | The list's edX link opened a general listing, so the programme's own MIT page is used. |
| Google AI Essentials | Machine learning & AI | https://www.coursera.org/specializations/ai-essentials-google | Loaded | Its link now opens this page. |
| Machine Learning Specialization | Machine learning & AI | https://www.coursera.org/specializations/machine-learning-introduction | Loaded |  |
| Deep Learning Specialization | Machine learning & AI | https://www.coursera.org/specializations/deep-learning | Loaded |  |
| Natural Language Processing Specialization | Machine learning & AI | https://www.coursera.org/specializations/natural-language-processing | Loaded |  |
| Machine Learning in Production | Machine learning & AI | https://www.coursera.org/learn/introduction-to-machine-learning-in-production | Loaded | Asked for as the MLOps specialization: its link now opens this course, which replaces it. |
| Associate AI Engineer for Data Scientists | Machine learning & AI | https://www.datacamp.com/tracks/associate-ai-engineer-for-data-scientists | Index only (the site refuses automated visits) |  |
| AWS Certified Machine Learning – Specialty | Cloud & big data | https://aws.amazon.com/certification/certified-machine-learning-specialty/ | Loaded | Left out on 1 December 2026: retired, the last exam day was 31 March 2026 (COM-379). |
| Google Cloud Professional Data Engineer | Cloud & big data | https://cloud.google.com/learn/certification/data-engineer | Loaded |  |
| Microsoft Certified: Azure Data Scientist Associate (DP-100) | Cloud & big data | https://learn.microsoft.com/en-us/credentials/certifications/azure-data-scientist/ | Loaded | Left out on 1 December 2026: the certification is retired (COM-379). |
| Databricks Certified Associate Developer for Apache Spark | Cloud & big data | https://www.databricks.com/learn/certification/apache-spark-developer-associate | Loaded | The list's link was gone (404); the current page has the same certification. |
| Cloudera Data Platform Generalist Certification | Cloud & big data | https://www.cloudera.com/services-and-support/training/certification.html | Loaded |  |
| Programming for Data Science with Python Nanodegree | Tools, BI & databases | https://www.udacity.com/course/programming-for-data-science-nanodegree--nd104 | Loaded |  |
| SQL Fundamentals | Tools, BI & databases | https://www.datacamp.com/tracks/sql-fundamentals | Index only (the site refuses automated visits) |  |
| Google IT Automation with Python Professional Certificate | Tools, BI & databases | https://www.coursera.org/professional-certificates/google-it-automation | Loaded | The list's link was gone (404); the certificate moved to this page. |
| Mathematics for Machine Learning and Data Science Specialization | Maths & statistics | https://www.coursera.org/specializations/mathematics-for-machine-learning-and-data-science | Loaded |  |
| A/B Testing | Maths & statistics | https://www.udacity.com/course/ab-testing--ud257 | Loaded |  |
| Financial Engineering and Risk Management Specialization | Finance | https://www.coursera.org/specializations/financialengineering | Loaded | The list's link was gone (404); the specialization's page is this one. |
| DASCA Senior Data Scientist (SDS) | Professional credentials | https://www.dasca.org/data-science-certifications/senior-data-scientist | Loaded | The list's link opened an error page; this is the credential's page. Left out on 1 December 2026: it asks for five years' experience, so it isn't for students (COM-379). |
| INFORMS Certified Analytics Professional (CAP) | Professional credentials | https://www.informs.org/Certified-Analytics-Professional | Index only (the site refuses automated visits) |  |
| SAS Certified Specialist: Base Programming Using SAS 9.4 | Professional credentials | https://www.sas.com/en_us/certification/credentials/foundation-tools/base-programming-specialist.html | Loaded | The list's link was gone (404); the credential's page is this one. |
| IIBA Certification in Business Data Analytics (CBDA) | Professional credentials | https://www.iiba.org/business-analysis-certifications/iiba-certifications/ | Loaded | Asked for as “Certified Analytics Practitioner”, which IIBA doesn't offer; its data analytics certification is CBDA, on this page. |
| Agile with Jira: Plan and Track Sprint Work | Professional credentials | https://www.coursera.org/learn/agile-atlassian-jira | Loaded |  |
| Health Informatics Specialization | Healthcare | https://www.coursera.org/specializations/health-informatics | Loaded | Asked for as “Healthcare Data Specialization”: that page was gone (404). Johns Hopkins’ Health Informatics specialization covers the same ground. |
| AI for Medicine Specialization | Healthcare | https://www.coursera.org/specializations/ai-for-medicine | Loaded |  |
| AI in Healthcare Specialization | Healthcare | https://www.coursera.org/specializations/ai-healthcare | Loaded |  |
| Data Science in Stratified Healthcare and Precision Medicine | Healthcare | https://www.coursera.org/learn/datascimed | Loaded |  |
| Data Science for Healthcare Specialization | Healthcare | https://www.coursera.org/specializations/data-science-for-healthcare | Loaded |  |
| AI for Healthcare Nanodegree | Healthcare | https://www.udacity.com/course/ai-for-healthcare-nanodegree--nd320 | Loaded |  |
| Data Engineering Professional Certificate | Engineering | https://www.coursera.org/professional-certificates/data-engineering | Loaded |  |
| Machine Learning for Engineering and Science Applications | Engineering | https://nptel.ac.in/courses/106106198 | Loaded | Answered, but the page is drawn by script, so its title couldn't be read: click through by hand. |
| IBM Data Engineering Professional Certificate | Engineering | https://www.coursera.org/professional-certificates/ibm-data-engineer | Loaded |  |
| Data Engineering Zoomcamp | Engineering | https://github.com/DataTalksClub/data-engineering-zoomcamp | Loaded |  |
| Snowflake Data Engineering Professional Certificate | Engineering | https://www.coursera.org/professional-certificates/snowflake-data-engineering | Loaded |  |
| Sports Performance Analytics Specialization | Sports | https://www.coursera.org/specializations/sports-analytics | Loaded |  |
| Sports Analytics | Sports | https://learn.mit.edu/courses/course-v1:MITxT+2.980x | Loaded | Left out on 1 December 2026: no session open for enrolment, and graduate-level (COM-379). |
| Foundations of Sports Analytics | Sports | https://www.coursera.org/learn/foundations-sports-analytics | Loaded |  |
| Wearable Technologies and Sports Analytics | Sports | https://www.coursera.org/learn/wearable-technologies | Loaded | The list's link was gone (404); the course is at this page. |
| Introduction to Machine Learning in Sports Analytics | Sports | https://www.coursera.org/learn/machine-learning-sports-analytics | Loaded |  |

## The note under the employers

- "Many are for Bahraini nationals only": the pages of Bapco Energies, SICO, stc Bahrain, Bahrain Bourse, KPMG, EY,
  NBB (THRIVE) and the CBB (GP15) each say their programme is for Bahrainis (8 Nov 2026). None of the pages on the
  board says it is open to other nationalities.
- Tamkeen's National Employment Program: Tamkeen pays part of a newly hired Bahraini graduate's salary for up to five
  years; graduates with 24 months' experience or less; the employer applies, within six months of the start date.
  Source: tamkeen.bh/en/programs/national-employment-program-3-0, read through a search tool's copy of the page dated
  7 Nov 2026 (tamkeen.bh blocks automated visits). Added on 8 Nov 2026.

## Further study (added 8 November 2026)

The further-study line lists courses and scholarships with their dates, each linking to its own page. All dates are
for entry in 2027 and were read on 8 November 2026. Re-check them every autumn.

| Entry | URL | How checked | What was confirmed |
| --- | --- | --- | --- |
| Gates Cambridge Scholarship | https://www.gatescambridge.org/apply/timeline/ | Loaded | Deadline for most international applicants "dependent on your course – either Tuesday 8th December 2026 or Wednesday 6th January 2027". Full-cost scholarships for applicants from outside the UK to a Cambridge postgraduate course. |
| MBZUAI master's, Abu Dhabi | https://mbzuai.ac.ae/study/graduate-admission-process/ | **Index only** (the site blocks automated visits) | The admissions page, as the search index shows it: final deadline 15 December 2026, 5 pm GST, decisions by 31 March 2027; admission doesn't guarantee a scholarship. Programmes include Statistics and Data Science. Some programmes (Computational Biology, Applied AI) close later. |
| KAUST MS, Saudi Arabia | https://admissions.kaust.edu.sa/how-to-apply/admission-timelines | Loaded | "Round 2 application deadline 3 January 2027"; "These dates are tentative". KAUST Fellowship: tuition up to USD 35,000 a year, a USD 20,000 stipend for MS students and housing (admissions.kaust.edu.sa/fees-funding, loaded). |
| Erasmus Mundus: CoDaS | https://codas.dice.aalto.fi/admission.html | Loaded | "The application period for studies starting in Autumn 2027 runs from 1 December 2026 to 5 January 2027"; scholarship decisions for selected students. Communications Engineering and Data Science, led by Aalto. |
| HBKU MSc Data Science and Engineering, Qatar | https://www.hbku.edu.qa/en/graduate-admissions | Loaded | "Admission application deadline for international graduate applicants 01 Feb 2027". Entry: a bachelor's in "computer science, information systems, engineering, mathematics and related fields", GPA 3.0 (hbku.edu.qa/en/cse/admission-requirements). Funding for international students wasn't confirmed, so the line doesn't mention any. |
| AlMabarrah AlKhalifia Foundation postgraduate scholarship | https://mkfbh.org/ | Loaded | "A distinguished postgraduate scholarship awarded to outstanding Bahraini students, enabling them to pursue Master's and PhD degrees at prestigious international universities" (the "Employees 23 and above" pathway). The site shows no date. Its name (Tamayaz) and an April window appear only in news reports, so neither is on the page. |
| Chevening (the line in the text) | https://www.chevening.org/scholarships/who-can-apply/ | Loaded | Bahrain isn't on the list of eligible countries (the list goes "Bahamas, Bangladesh, Barbados"; Oman is listed). |

## Logo files of the four employers added on 8 November 2026

The other 32 files are described in `public/logos/README.md`. These four were fetched on 8 November 2026, flattened
onto white, trimmed and fitted to 380 px wide at most (never enlarged). Nothing in a mark was redrawn or recoloured,
except SGB's as noted.

| File | Source | Notes |
| --- | --- | --- |
| `employers/gulf-air.png` | Wikipedia, `File:Gulf_Air_Logo_2018.svg` (https://en.wikipedia.org/wiki/File:Gulf_Air_Logo_2018.svg), the logo in Gulf Air's article | Rendered from the SVG. Wikipedia lists it as a non-free logo used under fair use, like the other Wikipedia logos here. |
| `employers/iga.png` | iGA's own site, the English header logo: https://www.iga.gov.bh/en/images/logo-IGA.png | The largest the site offers is 268 × 66 px, so the file is 261 px wide after trimming: sharp at tile size, a little soft on a projector. No larger official copy was found (Wikipedia and Wikimedia Commons have none). |
| `employers/sgb.png` | SGB's own site, the header logo of https://www.sgb.com/ (an inline SVG drawn in the text colour) | The site shows it in white on dark and lilac on its own pages. On the white tile it is drawn in black, which is one of SGB's brand colours on the site (`--color--brand-color--true-black`). |
| `employers/bcfc.png` | BCFC's own site, the header logo of https://www.bcfc.bh/en/ (`bcfc-logo-3.png`, 6000 × 1590 px) | The light-background version (Arabic and English name with the mark). |

## Postgraduate options added on 20 December 2026

From a list of master's degrees and University of London awards compiled by a student (migration 0083). Each page was
opened that day with an automated fetch. "Index only" means the site refuses automated visits (london.ac.uk, open.ac.uk
and ep.jhu.edu answer 403, the DAAD was down for maintenance, and UCD's pages load their text by script), so its facts
come from what a search index showed of the same official page: open these by hand. The fees and dates on a card are
the ones its page gave; the list's own rough tuition figures weren't used. Re-check them every autumn.

| Entry | URL | How checked | Date on the card |
| --- | --- | --- | --- |
| MSc Financial Technology, University of Bahrain | https://cob.uob.edu.bh/graduate/master-in-financial-technology/ | Loaded | No date published |
| MSc Big Data Science and Analytics, University of Bahrain | https://science.uob.edu.bh/graduate/master-in-big-data-science-and-analytics/ | Loaded | No date published |
| MSc Financial Technology, Ahlia University | https://www.ahlia.edu.bh/programs/masters-of-science-in-financial-technology/ | Loaded | No date published |
| MBA, Ahlia University | https://www.ahlia.edu.bh/programs/masters-degree-in-business-administration-mba/ | Loaded | No date published |
| MSc Engineering Management, George Washington University at Ahlia | https://www.ahlia.edu.bh/programs/the-george-washington-university-master-of-science-degree-in-engineering-management/ | Loaded | No date published |
| MSc Strategic FinTech, University of Strathclyde at BIBF | https://www.bibf.com/academics/strathclyde/msc-in-financial-technology/ | Loaded | Closes 31 Mar 2027 for April |
| MSc Finance, University of Strathclyde, Bahrain | https://www.strath.ac.uk/courses/postgraduatetaught/finance-bahrain/ | Loaded | Starts Oct 2027 |
| Master in Business Analytics, UAE University | https://www.uaeu.ac.ae/en/cgs/programs.shtml | Loaded | No date published |
| KFUPM MSc in AI, Data Science or Quantitative Finance, Saudi Arabia | https://ms.kfupm.edu.sa/ | Loaded | 3 Jan to 7 Feb 2027 |
| MSc Finance, American University of Sharjah | https://www.aus.edu/sba/programs/graduate-programs | Loaded | Closes 22 Jul 2027 for autumn |
| Master of Business Data Analytics, American University of Sharjah | https://www.aus.edu/sba/department-of-accounting-and-information-systems/master-of-business-data-analytics-mbda | Loaded | Closes 22 Jul 2027 for autumn |
| MSc Data Science, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-data-science | Index only | Closes 17 Mar 2027 for April |
| PGCert and PGDip Data Science, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-data-science | Index only | Closes 17 Mar 2027 for April |
| PGCert and PGDip AI and Data Analytics, Goldsmiths | https://online.gold.ac.uk/degrees/ai-data-analytics/pgdip/ | Loaded | Closes 5 Feb 2027 |
| PGCert and PGDip Cyber Security, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-cyber-security | Index only | Closes 17 Mar 2027 for April |
| PGCert and PGDip Computer Science, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-computer-science | Index only | Closes 17 Mar 2027 for April |
| PGCert Project Management, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-project-management | Index only | Closes 17 Mar 2027 for April |
| PGCert Supply Chain Management and Global Logistics, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-supply-chain-management-global-logistics | Index only | Closes 17 Mar 2027 for April |
| PGCert Professional Accountancy, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-professional-accountancy | Index only | Closes 17 Mar 2027 for April |
| PGCert Marketing, University of London | https://www.london.ac.uk/study/courses/postgraduate/msc-marketing | Index only | Closes 17 Mar 2027 for April |
| Graduate Certificate in Data Science, University of London | https://www.london.ac.uk/study/courses/undergraduate/gradcerts-computer-science | Index only | Closes 17 Mar 2027 for April |
| Graduate Diploma in Data Science, University of London | https://www.london.ac.uk/study/courses/undergraduate/graddip-data-science | Index only | Closes 5 Apr 2027 for May |
| Graduate Diploma in Finance, University of London | https://www.london.ac.uk/study/courses/undergraduate/graddip-finance | Index only | Closes 5 Apr 2027 for May |
| Graduate Diploma in Business Analytics, University of London | https://www.london.ac.uk/study/courses/undergraduate/graddip-business-analytics | Index only | Closes 5 Apr 2027 for May |
| MSc Computer Science with Data Analytics, University of York | https://online.york.ac.uk/msc-computer-science-with-data-analytics/ | Loaded | Six start dates a year |
| MSc Health Data Science, University of Exeter | https://www.exeter.ac.uk/online-courses/msc-health-data-science/ | Loaded | Starts Jan and May 2027 |
| MSc Big Data Analytics, University of Liverpool | https://online.liverpool.ac.uk/programmes/msc-big-data-analytics/ | Loaded | Several start dates a year |
| MSc Genomic Medicine with Data Science, University of Leeds | https://courses.leeds.ac.uk/d065/genomic-medicine-with-data-science-online-msc | Loaded | Starts Mar and Sept 2027 |
| MSc Mathematics, The Open University | https://www.open.ac.uk/postgraduate/qualifications/f04/ | Index only | Starts Oct 2027 |
| MSc Computer Science with Data Science, IU International University, Germany | https://www.iu.org/master/data-science/ | Loaded | No date published |
| English-taught master’s degrees at German universities (DAAD search) | https://www2.daad.de/deutschland/studienangebote/international-programmes/en/ | Index only | Each university sets its own |
| MSc Data Science and Business Analytics, University of Amsterdam | https://www.uva.nl/en/masters/masters-programmes/data-science-and-business-analytics | Loaded | Closes 1 Apr 2027 if you need a visa |
| MSc Data Science for Decision Making, Maastricht University | https://www.maastrichtuniversity.nl/education/master/programmes/data-science-decision-making | Loaded | No date published |
| MSc Data Science (online), University College Dublin | https://www.ucd.ie/courses/msc-data-science | Index only | Starts each September |
| MSc Data and Computational Science, University College Dublin | https://www.ucd.ie/courses/msc-data-computational | Index only | Closes 31 July 2027 |
| MSc Data Science, ETH Zurich | https://ethz.ch/en/studies/master/degree-programmes/engineering-sciences/data-science.html | Loaded | 2027 entry closed on 30 Nov 2026 |
| MSc Quantitative Finance, University of Zurich and ETH Zurich | https://www.msfinance.uzh.ch/en/admission/applicationinformation.html | Loaded | 15 Nov to 15 Jan each year |
| MSc Data Science, EPFL, Lausanne | https://www.epfl.ch/education/master/programs/data-science/ | Loaded | Closes 31 Mar 2027 |
| MSc Financial Engineering, EPFL, Lausanne | https://www.epfl.ch/education/master/programs/financial-engineering/ | Loaded | Closes 31 Mar 2027 |
| MSc Business Analytics and AI, Robert Kennedy College | https://www.rkc.swiss/online-msc-business-analytics-and-artificial-intelligence-from-manama-bahrain | Loaded | No date published |
| MBA in Data Science or Global MBA, SSBM Geneva | https://www.ssbm.ch/online-mba-programs-ssbm/ | Loaded | No date published |
| Online MS in Analytics, Georgia Tech | https://pe.gatech.edu/degrees/analytics | Loaded | Closes 15 Mar 2027 for autumn |
| Online MS in Data Science, University of Texas at Austin | https://cdso.utexas.edu/msds | Loaded | Closes 15 Apr 2027 for autumn |
| Online MS in Data Science, University of Colorado Boulder | https://www.coursera.org/degrees/master-of-science-data-science-boulder | Loaded | Spring enrolment opens 4 Jan 2027 |
| Online Master of Computer Science, University of Illinois | https://siebelschool.illinois.edu/academics/graduate/professional-mcs/online-master-computer-science | Loaded | Closes 15 June for autumn |
| Online Master of Applied Data Science, University of Michigan | https://www.si.umich.edu/programs/degree-programs/master-applied-data-science | Loaded | Closes 15 Mar 2027 for May |
| Master’s in Data Science and AI, Harvard Extension School | https://extension.harvard.edu/academics/programs/data-science-artificial-intelligence-graduate-program/ | Loaded | Courses start each term |
| Online MS in Data Science, Johns Hopkins University | https://ep.jhu.edu/programs/data-science/ | Index only | Open all year |
| Online MS in Applied and Computational Mathematics, Johns Hopkins University | https://ep.jhu.edu/programs/applied-and-computational-mathematics/ | Index only | Open all year |
| Online MS in Mathematical Sciences, University of West Florida | https://uwf.edu/programs/online/mathematical-sciences-ms/ | Loaded | Closes 1 July for autumn |
| Online MS in Mathematics, Texas A&M University | https://artsci.tamu.edu/mathematics/academics/graduate/distance/index.html | Loaded | Closes 1 July for autumn |
| Online MS in Applied and Computational Mathematics, University of Washington | https://amath.washington.edu/master-science-applied-and-computational-mathematics-online | Loaded | Closes 1 July 2027 for autumn |

Where an entry differs from the list:

| The list said | What its page showed |
| --- | --- |
| Separate PGCert, PGDip and fintech or AI awards for one programme | One page covers them, so one card names the PGCert and PGDip. AI and fintech are routes inside Data Science. |
| PGCert and PGDip Computer Science and PGCert Marketing with Goldsmiths and Royal Holloway | Academic direction is from Birkbeck for both. |
| PGDip Professional Accountancy | An exit award only (2025–26 regulations), so the card has the PGCert. |
| Graduate Certificate in Data Science with LSE | LSE directs only the Graduate Diploma. The certificate with a Data Science title is Goldsmiths'. |
| Graduate Diploma dates | The course pages say 7 April 2027 and the admissions page 5 April 2027: the cards use the earlier one. |
| BIBF MSc in Data Science with Bangor | No such degree was found. BIBF teaches Strathclyde's MSc Strategic FinTech, and Strathclyde lists an MSc Finance in Bahrain: both are on the page. |
| UAE University MSc Data Science, MSc Finance | Neither is on its list of graduate programmes. Its Master in Business Analytics is. |
| American University of Sharjah MS Data Science | Not found. Its MS Finance and Master of Business Data Analytics are on the page. |
| IU online MSc Data Science | The link opens an on-campus degree in Germany. |
| UCD online MSc Data and Computational Science | On campus. UCD's online degree is the MSc Data Science: both are on the page. |
| Maastricht and Amsterdam as one entry; EPFL as one entry | Two entries each, as they are different degrees. |
| SSBM online MSc Data Science | Its online list has an MBA in Data Science and a Global MBA. SSBM's accreditation page names private bodies, so the card says it isn't a state university. |
| Michigan, $32,000 to $43,000 | $1,548 a credit for 38 credits (out of state, 2025–26). |
| ETH Zurich, about $1,600 a year | Tripled for foreign students since autumn 2025: CHF 2,190 a semester. |
| West Florida dates | Its programme page says 31 July and the admissions table 1 July: the card uses the earlier one. |

Left off: the British University of Bahrain (its course list has only bachelor's degrees and a foundation year). HBKU
and MBZUAI were on the list but are already on the page.

## Looked at and left off the page

| Organisation or programme                                 | Why it was left off                                                                                                                                                                                                                                                                                                                                                        |
| --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GIB "Jammaz Al-Suhaimi Graduate Programme"                | It is on GIB's careers home page, but the programme page does not say which country it runs in. GIB's card names only the Bahrain internship.                                                                                                                                                                                                                              |
| Bank ABC "Global Internship Programme"                    | Announced on bank-abc.com in July 2023 for recent graduates. No later edition was found, so the name is not on the card.                                                                                                                                                                                                                                                   |
| KFH Bahrain "Wa'ed" Graduate Trainee Program              | Older news on kfh.bh; no current edition was found.                                                                                                                                                                                                                                                                                                                        |
| Zain Bahrain graduate schemes                             | Only the summer internship was confirmed.                                                                                                                                                                                                                                                                                                                                  |
| Kearney, BCG and other strategy firms                     | No Bahrain office or Bahrain programme was confirmed in this pass.                                                                                                                                                                                                                                                                                                         |
| Bloomberg for Education portal                            | Blocked to automated visits; the Bloomberg Professional page above is used for BMC instead.                                                                                                                                                                                                                                                                                |
| Bahrain EDB (`bahrain-edb`), on the page until 8 Nov 2026 | Removed on 8 Nov 2026. The card's link (bahrainedb.com/about-us/career-opportunities/graduate-trainee-programme), /career-opportunities and /edb-internship-programme all redirect to the home page, and the rebuilt site has no careers pages. Its Graduate Trainee Programme and EDB Internship Programme were seen only in a cached copy (30 Oct 2026). Add it back if EDB publishes careers pages again. |
| BBK "NextGen by BBK" and "Grow" | Named in news reports (GDN, 11 July 2026; Al Bayan, 5 July 2026; News of Bahrain, 9 July 2025) but not on bbkonline.com, so the BBK card keeps "Careers page" (8 Nov 2026). |
| stc Bahrain "emerge" Summer Internship | Named only in news reports (third edition in 2026), not on stc's own site (8 Nov 2026). |
| Mazad "Elevate" Summer Internship | A paid eight-week internship, 2026 window closed 15 June 2026: TradeArabia, 3 June 2026, and Mazad's release on Zawya. mazad.app refuses automated visits (403, 8 Nov 2026), so it wasn't seen on Mazad's own site. Add once someone opens its careers page by hand. |
| Bahrain Bourse TradeQuest | A stronger local competition (a BIBF team won the university category in 2025–26), but the 28th edition hadn't been announced on 8 Nov 2026. Add it as a second card once Bahrain Bourse announces it. |
| Ithmaar Bank, Solidarity, BNET, talabat Bahrain, Bahrain Development Bank, Khaleeji Bank internships | 2026 or 2025 editions found mostly in news reports, some with no careers page. Left off until a 2027 edition shows on their own sites (8 Nov 2026). |
| Bapco Energies NBH Future Energy Leaders (postgraduate track) | Its deadline (30 Nov 2026) appears only in a search summary of a news report; Bapco's page blocks automated visits (8 Nov 2026). |
| Gulf programmes outside Bahrain (BlackRock, Goldman Sachs, GCC Interconnection Authority and others) | The page covers Bahrain. Most Gulf programmes checked are for their own nationals, and the open-looking ones don't state work-permit rules (8 Nov 2026). |

## Things to re-check by hand before the film

1. Open the NBB careers link once (index only, see row 1).
2. Programme pages change through the year. A quick click through the first twelve cards (the ones on the first
   screen) on the morning of the capture is cheap insurance.
3. Mazad's careers page (mazad.app, 403 to automated visits) and the year of Bapco Energies' graduate trainee
   window: open each in a normal browser before adding them.
4. If a logo is supplied for the CFA slot (`public/logos/certs/cfa.png`), it shows on the CFA Program card (and on a
   featured card that uses the CFA logo, if an admin adds one).

## Checked by hand on 2 Oct 2026 (evening)

- **NBB**: https://nbbonline.com/about/careers/ opened in a real browser ("Careers - NBB"). The page describes the
  Thrive Programme as a paid internship of 6 to 12 months in a full-time role and has a general application; EVOLVE
  is not named on that page (press sources only). The card text was corrected to match.
