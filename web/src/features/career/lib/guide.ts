// The Careers tab's rules, kept out of the components so they can be tested: which bubble of an answer carries the
// rows (employers, names, skills, certificates), how a posting's date reads today, the short names on rows and chips,
// and what a student has asked so far (kept per career for the session).
//
// The words in the bubbles are the Researcher's (careers.json, loaded as each role's `guide`), shown as they are. Only
// the hello and goodbye are the Designer's (docs/design/career-characters), and they make no claim.
import type { CareerDoc, CareerGuide } from '../../../api/types';

type Answer = CareerGuide['script'][number];
type Bubble = Answer['bubbles'][number];
type GuideEmployer = CareerGuide['employers'][number];
type GuideCert = CareerGuide['certs'][number];
type GuideSkill = CareerGuide['skills'][number];
type Evidence = GuideEmployer['evidence'][number];

/** What an answer is about, read from its question ('Who hires in Bahrain?'). */
export type AnswerKind = 'bahrain' | 'gcc' | 'global' | 'ai' | 'skills' | 'certs' | 'day' | 'other';

export function answerKind(q: string): AnswerKind {
  if (/bahrain/i.test(q)) return 'bahrain';
  if (/\bGCC\b|gulf/i.test(q)) return 'gcc';
  if (/global|world/i.test(q)) return 'global';
  if (/\bAI\b/.test(q)) return 'ai';
  if (/skill/i.test(q)) return 'skills';
  if (/certificate/i.test(q)) return 'certs';
  if (/day/i.test(q)) return 'day';
  return 'other';
}

/** The index of the bubble that cites the most ids matching `pick` (ties go to the later bubble), and those ids. */
export function bestBubble(bubbles: readonly Bubble[], pick: (id: string) => boolean): { at: number; ids: string[] } {
  let at = 0;
  let ids: string[] = [];
  bubbles.forEach((b, i) => {
    const hits = b.src.filter(pick);
    if (i === 0 || hits.length >= ids.length) {
      at = i;
      ids = hits;
    }
  });
  return { at, ids };
}

// ── Dates ──────────────────────────────────────────────────────────────────────────────────────────────────────────

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ISO = String.raw`(\d{4})-(\d\d)-(\d\d)`;

/** '2026-03-31' (local, as a day) -> '31 Mar 2026'. */
function day(y: string, m: string, d: string): { key: string; text: string } {
  return { key: `${y}-${m}-${d}`, text: `${Number(d)} ${MONTHS[Number(m) - 1] ?? m} ${y}` };
}

/** Today as YYYY-MM-DD in the student's own time zone. */
export function todayKey(now: Date = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
}

/**
 * How a posting's date reads today: 'Closed 31 Mar 2026', 'Open until 5 Feb 2027', 'Posted 2 Nov 2026', or null when
 * the source gave no date. `date` is the evidence's date as the Researcher wrote it ('closing 2026-03-31',
 * 'posted about 2026-10-08; closes 2027-02-05', 'released 2026-11-02 (SmartRecruiters API)').
 */
export function postingDate(date: string, today: string): string | null {
  const close = new RegExp(String.raw`(?:closing|closes|closed|expired|open to|listed to)\s+${ISO}`, 'i').exec(date);
  if (close) {
    const d = day(close[1] as string, close[2] as string, close[3] as string);
    return d.key < today ? `Closed ${d.text}` : `Open until ${d.text}`;
  }
  if (/\b(expired|closed|removed|now filled)\b/i.test(date)) {
    const posted = new RegExp(String.raw`(?:^|(?:posted|published|released?|listed)\s+(?:about\s+)?)${ISO}`, 'i').exec(
      date,
    );
    return posted
      ? `Posted ${day(posted[1] as string, posted[2] as string, posted[3] as string).text} · closed`
      : 'Closed';
  }
  const read = new RegExp(String.raw`(?:page|board) read\s+${ISO}`, 'i').exec(date);
  if (read) return `Page checked ${day(read[1] as string, read[2] as string, read[3] as string).text}`;
  const open = new RegExp(String.raw`open on\s+${ISO}`, 'i').exec(date);
  if (open) return `Open on ${day(open[1] as string, open[2] as string, open[3] as string).text}`;
  const posted = new RegExp(ISO).exec(date);
  if (posted) return `Posted ${day(posted[1] as string, posted[2] as string, posted[3] as string).text}`;
  const month =
    /\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})/.exec(date);
  if (month) return `Posted ${(month[1] as string).slice(0, 3)} ${month[2] as string}`;
  return null;
}

// ── Names ──────────────────────────────────────────────────────────────────────────────────────────────────────────

/**
 * An employer's name for a row or a chip: 'Marsh McLennan (Marsh, Bahrain)' -> 'Marsh McLennan'. A long name that ends
 * in its own acronym goes by the acronym ('Zakat, Tax and Customs Authority (ZATCA)' -> 'ZATCA').
 */
export function employerName(name: string): string {
  const cut = name.indexOf(' (');
  if (cut < 0) return name;
  const base = name.slice(0, cut);
  const acronym = /^\(([A-Za-z]{2,6})\)$/.exec(name.slice(cut + 1).trim());
  if (acronym && base.length > 24 && /[A-Z].*[A-Z]/.test(acronym[1] as string)) return acronym[1] as string;
  return base;
}

/** Initials for a tile: 'Gulf Air' -> 'GA', 'talabat' -> 'TA'. */
export function monogram(name: string): string {
  const words = name.split(/[^A-Za-z0-9]+/).filter(Boolean);
  if (words.length > 1) return `${words[0]?.[0] ?? ''}${words[1]?.[0] ?? ''}`.toUpperCase();
  return (words[0] ?? '').slice(0, 2).toUpperCase();
}

/** A posting's title without the job board's code: 'ZAIN1783 - Data Analytics Trainee' -> 'Data Analytics Trainee'. */
export function postingTitle(ev: Evidence): string {
  return ev.title.replace(/^[A-Za-z]+\d+\s+-\s+/, '');
}

const REGION_NAMES: Record<string, string> = {
  AMER: 'Americas',
  EMEA: 'Europe, Middle East and Africa',
  APAC: 'Asia Pacific',
};

/**
 * Where a global posting is: the city in brackets at the end of its title, or a region code there or at its start
 * ('AMER Data Analyst' -> 'Americas'); '' when the title doesn't say.
 */
export function postingCity(ev: Evidence | undefined): string {
  if (!ev) return '';
  const m = /\(([^()]+)\)\s*$/.exec(ev.title);
  const where = m ? ((m[1] as string).split(',')[0]?.trim() ?? '') : '';
  if (where) return REGION_NAMES[where] ?? where;
  const lead = /^([A-Z]{4})\b/.exec(ev.title)?.[1];
  return (lead && REGION_NAMES[lead]) ?? '';
}

/** A certificate's name for a row: no 'Microsoft Certified:' and no bracketed note. */
export function certName(name: string): string {
  return name
    .replace(/\s*\([^)]*\)$/, '')
    .replace('Microsoft Certified: ', '')
    .replace('Salesforce Certified ', '')
    .replace('Databricks Certified ', 'Databricks ')
    .replace(' Professional Certificate', ' Certificate');
}

/** An issuer for a row: 'Google (on Coursera)' -> 'Google, on Coursera'. */
export function certIssuer(issuer: string): string {
  return issuer.replace(' (on Coursera)', ', on Coursera');
}

// The Designer's short names for the sources the AI answers cite most (docs/design/career-characters/tools/content.py).
const SOURCE_NAMES: Record<string, string> = {
  'wef-foj-2025': 'WEF Future of Jobs 2025',
  'pwc-aijb-2026': 'PwC AI Jobs Barometer 2026',
  'stanford-canaries': 'Stanford Digital Economy Lab 2026',
  'anthropic-labor-2026-03': 'Anthropic 2026',
};

/** A source's short name for the AI answer's Sources line: the Designer's, else the part before the first comma. */
export function sourceName(name: string, id = ''): string {
  return SOURCE_NAMES[id] ?? (name.split(',')[0]?.trim() || name);
}

// ── An answer's rows ───────────────────────────────────────────────────────────────────────────────────────────────

export interface EmployerRow {
  key: string;
  name: string;
  mono: string;
  title: string;
  when: string | null;
  url: string;
}
export interface NameChip {
  key: string;
  name: string;
  where: string;
}
export interface SourceLink {
  id: string;
  name: string;
  url: string;
}
export type SkillTone = 'covered' | 'partly' | 'gap';
export interface SkillRowData {
  key: string;
  name: string;
  badge: string;
  tone: SkillTone;
}
export interface CertRow {
  key: string;
  name: string;
  code: string | null;
  issuer: string;
  /** the page's own certificate card, when it has one; else the issuer's page */
  cardId: string | null;
  url: string;
}

/** What an answer shows besides its bubbles, and under which bubble (`at`). */
export type AnswerBlock =
  | { kind: 'employers'; at: number; rows: EmployerRow[] }
  | { kind: 'names'; at: number; chips: NameChip[] }
  | { kind: 'sources'; at: number; links: SourceLink[] }
  | { kind: 'skills'; at: number; rows: SkillRowData[] }
  | { kind: 'certs'; at: number; rows: CertRow[] }
  | null;

/** What the skill rows need from the module catalogue. */
export type ModuleCode = (id: string) => { unitCode: string | null; year: number } | null;

function moduleBadge(moduleId: string, depth: number, code: ModuleCode): { badge: string; tone: SkillTone } | null {
  const m = code(moduleId);
  if (!m?.unitCode || depth <= 0) return null;
  if (depth >= 3) return { badge: `${m.unitCode} · Year ${m.year}`, tone: 'covered' };
  if (depth === 1) return { badge: `Only an intro in ${m.unitCode}`, tone: 'gap' };
  return { badge: `Partly in ${m.unitCode}`, tone: 'partly' };
}

/** The Designer's short names for skills whose Researcher name is too long for a row (COM-464 I3, COM-467). */
const SHORT_SKILL_NAMES: Record<string, string> = {
  'Using an AI assistant to draft SQL, DAX or Python, then checking every line against the data':
    'Using AI to draft code, then checking it',
  'Using AI to draft requirements and minutes, then checking them with the people involved':
    'Drafting requirements with AI, then checking them with stakeholders',
  'Checking AI-drafted summaries and models against the source documents':
    'Checking AI-drafted summaries and models against sources',
  'Measuring AI features and checking AI-generated answers about metrics':
    'Measuring AI features and checking AI answers on metrics',
};

/**
 * The career's skills, once each: the page's own name and the deepest module that teaches it (skills[].taught). A
 * skill the page doesn't list yet uses the Researcher's name (or the Designer's short one) and modules; for
 * ai-assist, the programming module covers checking the code only (depth 2).
 */
export function skillRows(skills: readonly GuideSkill[], doc: CareerDoc, code: ModuleCode): SkillRowData[] {
  const rows: SkillRowData[] = [];
  const seen = new Set<string>();
  for (const s of skills) {
    const key = s.skillId ?? `new:${s.proposedSkillId ?? s.name}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const page = s.skillId ? doc.skills[s.skillId] : undefined;
    const taught = page
      ? page.taught.map((t) => ({ module: t.module, depth: t.depth as number }))
      : s.modules.flatMap((m) => {
          const hit = /^([a-z0-9-]+)\s*\(depth (\d)\)/.exec(m);
          if (hit) return [{ module: hit[1] as string, depth: Number(hit[2]) }];
          if (s.proposedSkillId === 'ai-assist' && /^programming-data-science(?: \(the checking part\))?$/.test(m))
            return [{ module: 'programming-data-science', depth: 2 }];
          return [];
        });
    const deepest = [...taught].sort((a, b) => b.depth - a.depth)[0];
    const badge = deepest ? moduleBadge(deepest.module, deepest.depth, code) : null;
    const name = page?.name ?? SHORT_SKILL_NAMES[s.name] ?? s.name;
    rows.push({ key, name, ...(badge ?? { badge: 'Not in a module', tone: 'gap' }) });
  }
  return rows;
}

/** The rows an answer carries, and the bubble they sit under (the rules in docs/design/career-characters). */
export function answerBlock(guide: CareerGuide, answer: Answer, doc: CareerDoc, code: ModuleCode): AnswerBlock {
  const employers = new Map(guide.employers.map((e) => [e.key, e]));
  const region = (prefix: string) => (id: string) => id.startsWith(prefix) && employers.has(id);
  const kind = answerKind(answer.q);
  switch (kind) {
    case 'bahrain': {
      const { at, ids } = bestBubble(answer.bubbles, region('bh-'));
      const rows = ids.flatMap((id) => {
        const e = employers.get(id);
        const ev = e?.evidence[0];
        if (!e || !ev) return [];
        const name = employerName(e.name);
        return [
          {
            key: id,
            name,
            mono: monogram(name),
            title: postingTitle(ev),
            when: postingDate(ev.date, todayKey()),
            url: ev.url,
          },
        ];
      });
      return rows.length ? { kind: 'employers', at, rows } : null;
    }
    case 'gcc':
    case 'global': {
      const { at, ids } = bestBubble(answer.bubbles, region(kind === 'gcc' ? 'gcc-' : 'gl-'));
      const chips = ids.flatMap((id) => {
        const e = employers.get(id);
        if (!e) return [];
        const where = kind === 'gcc' ? (e.country ?? '') : postingCity(e.evidence[0]);
        return [{ key: id, name: employerName(e.name), where }];
      });
      return chips.length ? { kind: 'names', at, chips } : null;
    }
    case 'ai': {
      const points = new Map(guide.ai.map((a) => [a.key, a]));
      const links: SourceLink[] = [];
      for (const b of answer.bubbles)
        for (const id of b.src)
          for (const s of points.get(id)?.sources ?? [])
            if (!links.some((l) => l.id === s.id)) links.push({ id: s.id, name: sourceName(s.name, s.id), url: s.url });
      return links.length ? { kind: 'sources', at: answer.bubbles.length - 1, links } : null;
    }
    case 'skills': {
      const rows = skillRows(guide.skills, doc, code);
      return rows.length ? { kind: 'skills', at: bestBubble(answer.bubbles, () => true).at, rows } : null;
    }
    case 'certs': {
      const certs = new Map(guide.certs.map((c) => [c.key, c]));
      const cards = new Set(doc.certs.map((c) => c.id));
      const { at } = bestBubble(answer.bubbles, (id) => certs.has(id));
      const rows = guide.certs.map((c: GuideCert) => ({
        key: c.key,
        name: certName(c.name),
        code: c.code,
        issuer: certIssuer(c.issuer),
        cardId: c.existingId && cards.has(c.existingId) ? c.existingId : null,
        url: c.url,
      }));
      return rows.length ? { kind: 'certs', at, rows } : null;
    }
    default:
      return null;
  }
}

// ── The Designer's lines ───────────────────────────────────────────────────────────────────────────────────────────

/** The character's hello: two bubbles. */
export function helloLines(mate: string): [string, string] {
  return [`Hi, I'm ${mate}.`, "Tap a question and I'll tell you what the job is really like here."];
}

export const GOODBYE = "That's everything I know. Want to meet another career?";

/** '2026-11-30' -> 'Facts checked 30 Nov 2026'. */
export function checkedLine(checkedOn: string): string {
  const m = new RegExp(`^${ISO}$`).exec(checkedOn);
  return `Facts checked ${m ? day(m[1] as string, m[2] as string, m[3] as string).text : checkedOn}`;
}

// ── What a student asked (per career, for this browser session) ────────────────────────────────────────────────────

const KEY = (roleId: string) => `hub:career-chat:${roleId}`;

/** The questions asked so far, by index into the script, in the order they were tapped. */
export function readAsked(roleId: string, count: number): number[] {
  try {
    const raw: unknown = JSON.parse(window.sessionStorage.getItem(KEY(roleId)) ?? '[]');
    if (!Array.isArray(raw)) return [];
    const out: number[] = [];
    for (const x of raw) if (Number.isInteger(x) && x >= 0 && x < count && !out.includes(x)) out.push(x as number);
    return out;
  } catch {
    return [];
  }
}

export function writeAsked(roleId: string, asked: readonly number[]): void {
  try {
    if (asked.length) window.sessionStorage.setItem(KEY(roleId), JSON.stringify(asked));
    else window.sessionStorage.removeItem(KEY(roleId));
  } catch {
    /* storage off (private mode): the conversation lasts as long as the page */
  }
}

/** Where focus goes after asking `asked` from `before` (the chips in order): the chip after it, else the first left. */
export function nextChip(before: readonly number[], asked: number): number | null {
  const left = before.filter((i) => i !== asked);
  if (!left.length) return null;
  const after = before.indexOf(asked);
  return left[after] ?? left[0] ?? null;
}
