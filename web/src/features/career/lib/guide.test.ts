import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { CareerDoc, CareerGuide } from '../../../api/types';
import { readSeed } from '../../../testing/seed';
import {
  answerBlock,
  answerKind,
  bestBubble,
  certIssuer,
  certName,
  checkedLine,
  employerName,
  helloLines,
  monogram,
  nextChip,
  postingCity,
  postingDate,
  postingTitle,
  readAsked,
  skillRows,
  sourceName,
  todayKey,
  writeAsked,
} from './guide';

const TODAY = '2026-12-01';

describe('postingDate', () => {
  it('says closed or open until from a closing day, worked out from today', () => {
    expect(postingDate('closing 2026-03-31', TODAY)).toBe('Closed 31 Mar 2026');
    expect(postingDate('posted about 2026-10-08; closes 2027-02-05', TODAY)).toBe('Open until 5 Feb 2027');
    expect(postingDate('posted 2026-11-09; open to 2026-12-05', TODAY)).toBe('Open until 5 Dec 2026');
    expect(postingDate('posted 2026-11-09; open to 2026-12-05', '2026-12-06')).toBe('Closed 5 Dec 2026');
    expect(postingDate('closing 2026-12-01', TODAY)).toBe('Open until 1 Dec 2026'); // its last day is today
    expect(postingDate('posted 2025-10-03; expired 2025-11-02', TODAY)).toBe('Closed 2 Nov 2025');
    expect(postingDate('release 2026-06-11; applications closed 2026-07-31', TODAY)).toBe('Closed 31 Jul 2026');
  });
  it('keeps the posting day when closed without a closing day', () => {
    expect(postingDate('posted 2025-10-03; expired', TODAY)).toBe('Posted 3 Oct 2025 · closed');
    expect(postingDate('posted 2026-02-24; expired', TODAY)).toBe('Posted 24 Feb 2026 · closed');
    expect(postingDate('2025-11-17 (now filled)', TODAY)).toBe('Posted 17 Nov 2025 · closed');
    expect(postingDate('2026 (removed; date not shown)', TODAY)).toBe('Closed');
    expect(postingDate('2026 (listing expired by 2026-11-30; no date shown)', TODAY)).toBe('Closed');
  });
  it('says posted, or when a page was read, and nothing when there is no date', () => {
    expect(postingDate('released 2026-11-02 (SmartRecruiters API)', TODAY)).toBe('Posted 2 Nov 2026');
    expect(postingDate('2026-02-17', TODAY)).toBe('Posted 17 Feb 2026');
    expect(postingDate('listed November 2026 (search copy)', TODAY)).toBe('Posted Nov 2026');
    expect(postingDate('page read 2026-11-08', TODAY)).toBe('Page checked 8 Nov 2026');
    expect(postingDate('board read 2026-11-08 (no year shown)', TODAY)).toBe('Page checked 8 Nov 2026');
    expect(postingDate('open on 2026-11-29', TODAY)).toBe('Open on 29 Nov 2026');
    expect(postingDate('date not shown', TODAY)).toBeNull();
    expect(postingDate('programme page', TODAY)).toBeNull();
  });
  it('reads today in local time', () => {
    expect(todayKey(new Date(2026, 0, 5))).toBe('2026-01-05');
  });
});

describe('names', () => {
  it('shortens employers, keeping a long name’s own acronym', () => {
    expect(employerName('Marsh McLennan (Marsh, Bahrain)')).toBe('Marsh McLennan');
    expect(employerName('Zain Bahrain (Bede app)')).toBe('Zain Bahrain');
    expect(employerName('Zakat, Tax and Customs Authority (ZATCA)')).toBe('ZATCA');
    expect(employerName('Information & eGovernment Authority (iGA)')).toBe('iGA');
    expect(employerName('Strategy& Middle East (PwC)')).toBe('Strategy& Middle East');
    expect(employerName('International Turnkey Systems (ITS), for an Islamic bank in Bahrain')).toBe(
      'International Turnkey Systems',
    );
    expect(employerName('Gulf Air')).toBe('Gulf Air');
  });
  it('makes initials, titles and cities', () => {
    expect(monogram('Gulf Air')).toBe('GA');
    expect(monogram('talabat')).toBe('TA');
    const ev = {
      title: 'ZAIN1783 - Generation Z, Data Analytics Trainee',
      url: 'https://x',
      date: '',
      kind: '',
      how: '',
    };
    expect(postingTitle(ev)).toBe('Generation Z, Data Analytics Trainee');
    expect(postingTitle({ ...ev, title: 'stc1668 - Head of Risk Management' })).toBe('Head of Risk Management');
    expect(postingCity({ ...ev, title: 'Data Analyst (Bangalore)' })).toBe('Bangalore');
    expect(postingCity({ ...ev, title: 'Product Analyst (London, September 2027 start)' })).toBe('London');
    expect(postingCity({ ...ev, title: 'AMER Data Analyst - Sales Strategy and Operations' })).toBe('Americas');
    expect(postingCity({ ...ev, title: 'EMEA Product Analyst' })).toBe('Europe, Middle East and Africa');
    expect(postingCity({ ...ev, title: 'DATA Analyst' })).toBe(''); // only a known region code
    expect(postingCity({ ...ev, title: 'Data Analyst (AMER)' })).toBe('Americas');
    expect(postingCity({ ...ev, title: 'Data Analyst (EMEA)' })).toBe('Europe, Middle East and Africa');
    expect(postingCity({ ...ev, title: 'Data Analyst (APAC)' })).toBe('Asia Pacific');
  });
  it('shortens certificates, issuers and sources', () => {
    expect(certName('Microsoft Certified: Power BI Data Analyst Associate')).toBe('Power BI Data Analyst Associate');
    expect(certName('Google Data Analytics Professional Certificate')).toBe('Google Data Analytics Certificate');
    expect(certName('Salesforce Certified Tableau Desktop Foundations')).toBe('Tableau Desktop Foundations');
    expect(certIssuer('Google (on Coursera)')).toBe('Google, on Coursera');
    expect(sourceName('Microsoft Learn, Copilot for Power BI overview')).toBe('Microsoft Learn');
    expect(sourceName('Brynjolfsson, Chandar and Chen, Canaries', 'stanford-canaries')).toBe(
      'Stanford Digital Economy Lab 2026',
    );
    expect(checkedLine('2026-11-30')).toBe('Facts checked 30 Nov 2026');
  });
});

describe('answers', () => {
  it('reads what a question is about', () => {
    const kinds = [
      'Who hires in Bahrain?',
      'And in the GCC?',
      'Globally?',
      'What will AI change?',
      'Which skills?',
      'Which certificates?',
      "What's a normal day?",
    ].map(answerKind);
    expect(kinds).toEqual(['bahrain', 'gcc', 'global', 'ai', 'skills', 'certs', 'day']);
  });
  it('puts rows under the bubble citing the most, ties to the later one', () => {
    const b = (src: string[]) => ({ text: 'x', src });
    expect(bestBubble([b(['bh-a', 'bh-b']), b(['bh-c'])], (s) => s.startsWith('bh-'))).toEqual({
      at: 0,
      ids: ['bh-a', 'bh-b'],
    });
    expect(bestBubble([b(['bh-a']), b(['bh-c'])], (s) => s.startsWith('bh-')).at).toBe(1);
  });

  const guide = {
    id: 'data-analyst',
    label: 'Data analyst',
    checkedOn: '2026-11-30',
    summary: 's',
    notes: {},
    employers: [
      {
        key: 'bh-gulf-air',
        name: 'Gulf Air',
        region: 'bahrain',
        country: 'Bahrain',
        careersUrl: 'https://g',
        note: null,
        source: 'https://g',
        checkedOn: '2026-11-30',
        evidence: [
          { title: 'Senior Analyst', url: 'https://g/1', date: 'closing 2026-11-17', kind: 'posting', how: 'x' },
        ],
      },
      {
        key: 'gcc-zatca',
        name: 'Zakat, Tax and Customs Authority (ZATCA)',
        region: 'gcc',
        country: 'Saudi Arabia',
        careersUrl: 'https://z',
        note: null,
        source: 'https://z',
        checkedOn: '2026-11-30',
        evidence: [{ title: 'Specialist', url: 'https://z/1', date: '2026-09-07', kind: 'posting', how: 'x' }],
      },
    ],
    ai: [
      {
        key: 'ai-1',
        label: 'fact',
        text: 't',
        source: 'https://m',
        checkedOn: '2026-11-30',
        sources: [{ id: 'ms', name: 'Microsoft Learn, Copilot', url: 'https://m', date: 'd', checkedOn: 'c' }],
      },
    ],
    skills: [
      { name: 'SQL: joins', skillId: 'sql', modules: [], kind: 'core' },
      { name: 'SQL again', skillId: 'sql', modules: [], kind: 'ai-era' },
      { name: 'Excel', skillId: 'excel', modules: [], kind: 'core' },
      {
        name: 'Using an AI assistant',
        skillId: null,
        proposedSkillId: 'ai-assist',
        modules: ['pds (depth 2)'],
        kind: 'ai-era',
      },
      { name: 'Presenting', skillId: 'presenting', modules: [], kind: 'core' },
    ],
    certs: [
      {
        key: 'cert-pl300',
        existingId: 'pl300',
        name: 'Microsoft Certified: Power BI Data Analyst Associate',
        code: 'PL-300',
        issuer: 'Microsoft',
        url: 'https://ms',
        status: 'current',
        fee: 'f',
        tamkeen: false,
        checkedOn: 'c',
        source: 'https://ms',
        tamkeenSource: null,
      },
      {
        key: 'cert-dbx',
        existingId: null,
        name: 'Databricks Certified Data Analyst Associate',
        code: null,
        issuer: 'Databricks',
        url: 'https://dbx',
        status: 'current',
        fee: 'f',
        tamkeen: false,
        checkedOn: 'c',
        source: 'https://dbx',
        tamkeenSource: null,
      },
    ],
    script: [
      {
        q: 'Who hires in Bahrain?',
        bubbles: [
          { text: 'Gulf Air hires.', src: ['bh-gulf-air'] },
          { text: 'More.', src: [] },
        ],
      },
      { q: 'And in the GCC?', bubbles: [{ text: 'ZATCA.', src: ['gcc-zatca'] }] },
      {
        q: 'What will AI change?',
        bubbles: [
          { text: 'A.', src: ['ai-1'] },
          { text: 'B.', src: ['ai-1'] },
        ],
      },
      {
        q: 'Which skills?',
        bubbles: [
          { text: 'S.', src: ['sql', 'excel'] },
          { text: 'T.', src: ['presenting'] },
        ],
      },
      {
        q: 'Which certificates?',
        bubbles: [
          { text: 'C.', src: ['cert-pl300'] },
          { text: 'D.', src: ['cert-dbx', 'cert-pl300'] },
        ],
      },
      { q: "What's a normal day?", bubbles: [{ text: 'Day.', src: [] }] },
    ],
  } as unknown as CareerGuide;
  const doc = {
    certs: [{ id: 'pl300' }],
    skills: {
      sql: {
        name: 'SQL and databases',
        taught: [
          { module: 'pds', depth: 3, what: '' },
          { module: 'is', depth: 1, what: '' },
        ],
      },
      excel: { name: 'Excel modelling', taught: [{ module: 'is', depth: 1, what: '' }] },
      presenting: { name: 'Presenting your findings', taught: [] },
    },
  } as unknown as CareerDoc;
  const code = (id: string) =>
    ({ pds: { unitCode: 'ST2195', year: 2 }, is: { unitCode: 'ST2187', year: 2 } })[id] ?? null;
  const block = (i: number) => answerBlock(guide, guide.script[i]!, doc, code);

  it('lists Bahrain employers with their posting and its date', () => {
    expect(block(0)).toEqual({
      kind: 'employers',
      at: 0,
      rows: [expect.objectContaining({ name: 'Gulf Air', mono: 'GA', title: 'Senior Analyst', url: 'https://g/1' })],
    });
    expect(block(1)).toEqual({
      kind: 'names',
      at: 0,
      chips: [{ key: 'gcc-zatca', name: 'ZATCA', where: 'Saudi Arabia' }],
    });
  });
  it('lists every AI source once, under the last bubble', () => {
    expect(block(2)).toEqual({
      kind: 'sources',
      at: 1,
      links: [{ id: 'ms', name: 'Microsoft Learn', url: 'https://m' }],
    });
  });
  it('lists each skill once with the deepest module, in the page’s words', () => {
    expect(skillRows(guide.skills, doc, code)).toEqual([
      { key: 'sql', name: 'SQL and databases', badge: 'ST2195 · Year 2', tone: 'covered' },
      { key: 'excel', name: 'Excel modelling', badge: 'Only an intro in ST2187', tone: 'gap' },
      {
        key: 'new:ai-assist',
        name: 'Using an AI assistant',
        badge: 'Partly in ST2195',
        tone: 'partly',
      },
      { key: 'presenting', name: 'Presenting your findings', badge: 'Not in a module', tone: 'gap' },
    ]);
    expect(block(3)?.at).toBe(0);
  });

  it('uses the sourced AI module coverage for all nine careers', () => {
    const doc = readSeed<CareerDoc>('career');
    const modules = readSeed<{ id: string; unitCode: string | null; year: number }[]>('modules');
    const code = (id: string) => modules.find((m) => m.id === id) ?? null;
    const rows = doc.roles.map((role) => {
      const ai = skillRows(role.guide!.skills, doc, code).find((row) => row.key === 'new:ai-assist');
      return [role.id, ai?.name ?? null, ai?.badge ?? null];
    });
    // the Designer shortens four names that don't fit a row; the others keep the Researcher's own words
    expect(rows).toEqual([
      ['data-analyst', 'Using AI to draft code, then checking it', 'Partly in ST2195'],
      ['data-scientist', 'Using an AI assistant to write code, then testing it', 'Partly in ST2195'],
      ['business-analyst', 'Drafting requirements with AI, then checking them with stakeholders', 'Not in a module'],
      ['bi-developer', 'Checking AI-written DAX and SQL', 'Partly in ST2195'],
      ['risk-analyst', null, null],
      ['financial-analyst', 'Checking AI-drafted summaries and models against sources', 'Not in a module'],
      ['ml-engineer', 'Reviewing code an AI assistant wrote', 'Partly in ST2195'],
      ['product-analyst', 'Measuring AI features and checking AI answers on metrics', 'Not in a module'],
      ['consultant', 'Researching and drafting with AI, then checking every source', 'Not in a module'],
    ]);
  });

  it('lists every certificate; one with a card jumps to it, the others link to the issuer', () => {
    const b = block(4);
    expect(b?.kind).toBe('certs');
    expect(b?.at).toBe(1);
    expect(b?.kind === 'certs' ? b.rows.map((r) => [r.name, r.cardId]) : null).toEqual([
      ['Power BI Data Analyst Associate', 'pl300'],
      ['Databricks Data Analyst Associate', null],
    ]);
    expect(block(5)).toBeNull();
  });
  it('says hello in the Designer’s words', () => {
    expect(helloLines('Tally')).toEqual([
      "Hi, I'm Tally.",
      "Tap a question and I'll tell you what the job is really like here.",
    ]);
    expect(helloLines('Flip')).toEqual([
      "Hi, I'm Flip.",
      "Tap a question and I'll tell you what the job is really like here.",
    ]);
  });
});

describe('what was asked', () => {
  beforeEach(() => {
    const store = new Map<string, string>();
    vi.stubGlobal('window', {
      sessionStorage: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => void store.set(k, v),
        removeItem: (k: string) => void store.delete(k),
      },
    });
  });
  afterEach(() => vi.unstubAllGlobals());
  it('keeps each career’s questions for the session, in the order tapped', () => {
    writeAsked('data-analyst', [3, 0]);
    expect(readAsked('data-analyst', 7)).toEqual([3, 0]);
    expect(readAsked('consultant', 7)).toEqual([]);
    window.sessionStorage.setItem('hub:career-chat:x', '[1, 1, 9, "a", 2]');
    expect(readAsked('x', 7)).toEqual([1, 2]);
    writeAsked('data-analyst', []);
    expect(window.sessionStorage.getItem('hub:career-chat:data-analyst')).toBeNull();
  });
  it('moves focus to the chip after the one asked, else the first one left', () => {
    expect(nextChip([0, 1, 2], 1)).toBe(2);
    expect(nextChip([0, 1, 2], 2)).toBe(0);
    expect(nextChip([4], 4)).toBeNull();
  });
});
