import { describe, expect, it } from 'vitest';
import type { SearchResults } from '../../api/types';
import { contentOrder, lessonSubtitle, MORE_FILES, PER_TYPE, runSearch, type SearchInput } from './search';

const base: SearchInput = {
  query: '',
  year: 2,
  theme: 'light',
  expanded: new Set(),
  recent: [],
  results: undefined,
  getModule: () => null,
  getModulesForYear: () => [],
  isOn: () => true,
  offers: { threads: true, upload: true },
  now: new Date('2026-10-13T09:00:00+03:00'),
};

const ids = (r: ReturnType<typeof runSearch>) => r.groups.flatMap((g) => g.items.map((i) => i.id));

const thread = {
  type: 'thread',
  id: 't1',
  title: 'MGF help',
  snippet: null,
  url: '/forum/mgf-help',
  meta: null,
  date: null,
  page: null,
} as const;
const file = {
  type: 'library',
  id: 'f1',
  title: 'MGF notes',
  snippet: null,
  url: '/library/f1',
  meta: null,
  date: null,
  page: null,
} as const;
const results = (over: Partial<SearchResults> = {}): SearchResults => ({
  query: 'mgf',
  corrected: null,
  threads: [],
  library: [],
  issues: [],
  modules: [],
  lessons: [],
  events: [],
  ...over,
});

describe('runSearch', () => {
  it('offers what Site settings suggest searching for, until there are recent searches', () => {
    const suggestions = ['Regression', 'ST2133'];
    expect(ids(runSearch({ ...base, suggestions }))).toEqual(
      expect.arrayContaining(['suggest:Regression', 'suggest:ST2133']),
    );
    expect(ids(runSearch({ ...base, suggestions, recent: ['mgf'] }))).not.toContain('suggest:Regression');
    expect(runSearch(base).groups.map((g) => g.id)).not.toContain('suggested');
  });

  it('shows every page and quick action while every feature is on', () => {
    const r = ids(runSearch(base));
    expect(r).toContain('page:/calendar');
    expect(r).toContain('action:new-thread');
    expect(r).toContain('action:upload');
  });

  it('finds the Notebook, Daily puzzles and Grades by name, ahead of files that mention the word (UX-84)', () => {
    const papers = (n: number) =>
      results({ library: Array.from({ length: n }, (_, i) => ({ ...file, id: `f${i}`, title: `Paper ${i}` })) });
    const first = (query: string) => runSearch({ ...base, query, results: papers(3) }).groups[0]?.items[0]?.id;
    expect(first('notebook')).toBe('page:/notes');
    expect(first('daily')).toBe('page:/daily');
    expect(first('grades')).toBe('page:/grades');
    expect(first('sudoku')).not.toBe('page:/daily'); // a keyword alone doesn't jump the files
  });

  it('finds About by "credits" but not "contributors": it lists no contributors (COM-372)', () => {
    expect(ids(runSearch({ ...base, query: 'credits' }))).toContain('page:/about');
    expect(ids(runSearch({ ...base, query: 'contributors' }))).not.toContain('page:/about');
  });

  it('names pages as the nav does', () => {
    const titles = runSearch(base).groups.flatMap((g) => g.items.map((i) => i.title));
    expect(titles).toEqual(expect.arrayContaining(['Grades', 'Newsletter', 'Notebook', 'Daily puzzles']));
    expect(titles).not.toContain('Grade calculator');
  });

  it('leaves out pages and actions of switched-off features', () => {
    const r = ids(runSearch({ ...base, isOn: (f) => f !== 'calendar' && f !== 'forum' }));
    expect(r).not.toContain('page:/calendar');
    expect(r).not.toContain('page:/forum');
    expect(r).not.toContain('action:new-thread');
    expect(r).not.toContain('page:/library'); // each module's files are on its page
  });

  it('offers Start a thread and Upload a file only when the person may do them', () => {
    const r = ids(runSearch({ ...base, offers: { threads: false, upload: false } }));
    expect(r).not.toContain('action:new-thread');
    expect(r).not.toContain('action:upload');
    expect(r).toContain('page:/forum');
    expect(r).toContain('page:/modules');
    const asks = ids(
      runSearch({ ...base, query: 'zzzz', offers: { threads: false, upload: true }, results: results() }),
    );
    expect(asks).toEqual(['fallback:forum']);
  });

  it('leaves out matching actions of switched-off features', () => {
    const r = ids(runSearch({ ...base, query: 'noora', isOn: (f) => f !== 'noora' }));
    expect(r).not.toContain('action:noora');
    expect(r).not.toContain('action:ask-noora');
  });

  it('offers to ask Mini Noora, and to hide or show her', () => {
    expect(ids(runSearch({ ...base, query: 'ask noora' }))).toContain('action:ask-noora');
    expect(ids(runSearch({ ...base, query: 'noora' }))).toContain('action:noora');
  });

  it('opens the sites Site settings name, by their labels', () => {
    const portals = [
      { id: 'myclass', label: 'BIBF MyClass', href: 'https://myclass.bibf.com/' },
      { id: 'uol', label: 'UoL student portal', href: 'https://my.london.ac.uk/' },
    ] as const;
    const found = runSearch({ ...base, query: 'myclass', portals }).groups.flatMap((g) => g.items);
    expect(found.find((i) => i.id === 'action:myclass')).toMatchObject({
      title: 'Open BIBF MyClass',
      href: 'https://myclass.bibf.com/',
    });
    expect(ids(runSearch({ ...base, query: 'university of london', portals }))).toContain('action:uol');
    expect(ids(runSearch({ ...base, query: 'myclass' }))).not.toContain('action:myclass');
  });

  it('leaves out search hits of switched-off features', () => {
    const r = runSearch({
      ...base,
      query: 'mgf',
      isOn: (f) => f !== 'forum',
      results: results({ threads: [thread], library: [file] }),
    });
    expect(r.groups.find((g) => g.id === 'threads')).toBeUndefined();
    expect(r.groups.find((g) => g.id === 'files')?.items.map((i) => i.id)).toEqual(['library:f1']);
  });

  it('lists chapters and videos under Lessons, after modules', () => {
    const chapter = {
      type: 'lesson',
      id: 'c1',
      title: 'Supply and Demand',
      snippet: null,
      url: '/modules/economics/lessons/l1',
      meta: 'EC1002 · Chapter',
      date: null,
      page: null,
    } as const;
    const video = {
      type: 'lesson',
      id: 'l9',
      title: 'Law of Comparative Advantage',
      snippet: 'The Economic Problem',
      url: '/modules/economics/lessons/l9',
      meta: 'EC1002 · Video',
      date: null,
      page: null,
    } as const;
    const r = runSearch({ ...base, query: 'supply', results: results({ lessons: [chapter, video] }) });
    const lessons = r.groups.find((g) => g.id === 'lessons');
    expect(lessons?.label).toBe('Lessons');
    expect(lessons?.items.map((i) => [i.id, i.subtitle, 'to' in i ? i.to : null])).toEqual([
      ['lesson:c1', 'EC1002 chapter', '/modules/economics/lessons/l1'],
      ['lesson:l9', 'EC1002 video, in The Economic Problem', '/modules/economics/lessons/l9'],
    ]);
  });

  it('shows the page a file matched on', () => {
    const inside = {
      ...file,
      snippet: 'Derive the Cramér–Rao bound',
      meta: 'ST2133 · Past paper · Page 3',
      url: '/library/f1?page=3',
      page: 3,
    };
    const r = runSearch({ ...base, query: 'cramer', results: results({ library: [inside] }) });
    const hit = r.groups.find((g) => g.id === 'files')?.items[0];
    expect(hit?.subtitle).toBe('ST2133, Past paper, Page 3: Derive the Cramér–Rao bound');
    expect(hit && 'to' in hit ? hit.to : null).toBe('/library/f1?page=3');
  });

  it('offers only the fallbacks of features that are on', () => {
    expect(ids(runSearch({ ...base, query: 'zzzz', results: results() }))).toEqual(['fallback:forum', 'fallback:ask']);
    const r = ids(runSearch({ ...base, query: 'zzzz', isOn: (f) => f !== 'forum', results: results() }));
    expect(r).toEqual([]);
  });

  it('puts the calendar first when the query asks "when"', () => {
    const event = {
      type: 'event',
      id: 'e1',
      title: 'ST2133 exam',
      snippet: null,
      url: '/calendar?date=2026-10-30&event=e1',
      meta: 'Exam · Year 2',
      date: '2026-10-30T00:00:00+03:00',
      page: null,
    } as const;
    const both = results({ library: [file], events: [event] });
    const groupsOf = (query: string) => runSearch({ ...base, query, results: both }).groups.map((g) => g.id);
    expect(groupsOf('exam st2133')).toEqual(['events', 'files']);
    // ST-73: a date word anywhere leads with the calendar
    expect(groupsOf('st2133 exam')).toEqual(['events', 'files']);
    expect(groupsOf('when is my exam')).toEqual(['events', 'files']);
    expect(groupsOf('st2133 notes')).toEqual(['files', 'events']);
    expect(contentOrder(['Deadline'])[0]).toBe('events');
  });

  it('says what it searched for when the words typed were corrected', () => {
    const r = runSearch({
      ...base,
      query: 'hypothisis',
      results: results({ query: 'hypothisis', corrected: 'hypothesis', library: [file] }),
    });
    expect(r.corrected).toBe('hypothesis');
    expect(runSearch({ ...base, query: 'mgf', results: results({ library: [file] }) }).corrected).toBeNull();
  });
});

describe('your notes in the palette (IDEA-51)', () => {
  const notes = [
    { id: 'n1', label: 'MGF trick', excerpt: 'Differentiate the MGF\n at zero' },
    { id: 'n2', label: 'Untitled note', excerpt: '' },
  ];

  it('goes past the first page of files: "Show more" loads the longer list (COM-334)', () => {
    const page = (n: number) => Array.from({ length: n }, (_, i) => ({ ...file, id: `f${i}`, title: `Paper ${i}` }));
    const filesOf = (r: ReturnType<typeof runSearch>) => r.groups.find((g) => g.id === 'files')?.items ?? [];
    const full = results({ library: page(PER_TYPE) });
    // a full page may not be all: the row doesn't promise a number
    const closed = filesOf(runSearch({ ...base, query: 'jacobian', results: full }));
    expect(closed.map((i) => i.id)).toEqual(['library:f0', 'library:f1', 'library:f2', 'more:files']);
    expect(closed[3]?.title).toBe('Show more files');
    expect(closed[3]).not.toHaveProperty('state');
    // a short page is all there is: the row says how many
    const short = filesOf(runSearch({ ...base, query: 'jacobian', results: results({ library: page(5) }) }));
    expect(short[3]?.title).toBe('Show 2 more files');
    // opened: the first page while the longer list loads, then every file in it, past the 10th
    const files = new Set(['files'] as const);
    const loading = filesOf(runSearch({ ...base, query: 'jacobian', expanded: files, results: full }));
    expect(loading).toHaveLength(PER_TYPE + 1); // and the row that says the rest is loading
    const more = page(MORE_FILES);
    const all = filesOf(runSearch({ ...base, query: 'jacobian', expanded: files, results: full, moreFiles: more }));
    expect(all.map((i) => i.id)).toEqual(more.map((h) => `library:${h.id}`));
    expect(all.length).toBeGreaterThan(PER_TYPE);
    // while files are off, the longer list stays out too
    const off = runSearch({
      ...base,
      query: 'jacobian',
      expanded: files,
      results: full,
      moreFiles: more,
      isOn: (f) => f !== 'library',
    });
    expect(filesOf(off)).toEqual([]);
  });

  it('says when a count of files is only the first of them, and when the longer list is loading or failed', () => {
    const page = (n: number) => Array.from({ length: n }, (_, i) => ({ ...file, id: `f${i}`, title: `Paper ${i}` }));
    const files = (r: ReturnType<typeof runSearch>) => r.groups.find((g) => g.id === 'files');
    const full = results({ library: page(PER_TYPE), threads: [thread] });
    const closed = runSearch({ ...base, query: 'jacobian', results: full });
    expect(files(closed)?.open).toBe(true); // "10+"
    expect(closed.open).toBe(true); // "11+ results"
    expect(closed.groups.find((g) => g.id === 'threads')?.open).toBeFalsy();
    const few = runSearch({ ...base, query: 'jacobian', results: results({ library: page(4) }) });
    expect([files(few)?.open, few.open]).toEqual([false, false]);

    const opened = new Set(['files'] as const);
    const loading = files(runSearch({ ...base, query: 'jacobian', expanded: opened, results: full }));
    expect(loading?.items.at(-1)).toMatchObject({
      kind: 'more',
      target: 'files',
      title: 'Loading more files…',
      state: 'loading',
    });
    const failed = files(
      runSearch({ ...base, query: 'jacobian', expanded: opened, results: full, moreFilesFailed: true }),
    );
    expect(failed?.items).toHaveLength(PER_TYPE + 1);
    expect(failed?.items.at(-1)).toMatchObject({
      kind: 'more',
      target: 'files',
      title: 'Couldn’t load more files. Try again',
      state: 'failed',
    });
    expect(failed?.open).toBe(true);

    const all = (n: number) =>
      runSearch({ ...base, query: 'jacobian', expanded: opened, results: full, moreFiles: page(n) });
    expect([files(all(MORE_FILES))?.open, all(MORE_FILES).open]).toEqual([true, true]); // "50+"
    expect([files(all(23))?.open, all(23).open]).toEqual([false, false]); // all 23 there are
    expect(files(all(23))?.items.map((i) => i.kind)).not.toContain('more');
  });

  it('lists the student’s own notes after the library, each opening the note', () => {
    const r = runSearch({ ...base, query: 'mgf', results: results({ library: [file], threads: [thread] }), notes });
    expect(r.groups.map((g) => g.id)).toEqual(['files', 'notes', 'threads']);
    const group = r.groups.find((g) => g.id === 'notes');
    expect(group?.label).toBe('Your notes');
    expect(group?.items[0]).toMatchObject({
      kind: 'note',
      title: 'MGF trick',
      subtitle: 'Differentiate the MGF at zero',
      to: '/notes/n1',
    });
    expect(group?.items[1]?.subtitle).toBeNull();
  });

  it('has no notes group for a guest, or while notes are off', () => {
    const guest = runSearch({ ...base, query: 'mgf', results: results({ library: [file] }) });
    expect(guest.groups.map((g) => g.id)).not.toContain('notes');
    const off = runSearch({ ...base, query: 'mgf', notes, isOn: (f) => f !== 'notes' });
    expect(off.groups.map((g) => g.id)).not.toContain('notes');
  });

  it('finds a note even when nothing else matched', () => {
    const r = runSearch({ ...base, query: 'mgf', results: results(), notes });
    expect(r.empty).toBe(false);
    expect(r.groups[0]?.id).toBe('notes');
  });
});

describe('lessonSubtitle (IDEA-50)', () => {
  it('says why a chapter was found and how many past questions it has', () => {
    expect(lessonSubtitle({ meta: 'ST2134 · Chapter · 55 past questions', snippet: 'Also: mle' })).toBe(
      'ST2134 chapter, 55 past questions. Also: mle',
    );
    expect(lessonSubtitle({ meta: 'ST2134 · Chapter', snippet: null })).toBe('ST2134 chapter');
    expect(lessonSubtitle({ meta: 'EC1002 · Video', snippet: 'Elasticity' })).toBe('EC1002 video, in Elasticity');
  });
});
