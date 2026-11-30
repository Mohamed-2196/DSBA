import { describe, expect, it } from 'vitest';
import { readSeed } from '../../testing/seed';
import { parseDay } from '../../lib/dates';
import type { CalendarEvent } from '../calendar/public';
import { nextExamFor } from '../calendar/queries';
import { examWeekExam, upNextDate } from './examWeek';
import { getExamSession } from './session';

// The hub's own calendar (api/app/seed/data/calendar.json), as the API serves it.
const SEED: CalendarEvent[] = readSeed<Partial<CalendarEvent>[]>('calendar').map((e) => ({
  endDate: null,
  time: null,
  place: null,
  year: null,
  moduleId: null,
  unitCode: null,
  duration: null,
  rules: null,
  source: null,
  checkedOn: null,
  employerId: null,
  sample: false,
  resit: false,
  ...(e as CalendarEvent),
}));
const LAUNCH = parseDay('2026-11-30');
const noModule = () => null;

describe('Up next on the hub’s own calendar, in launch week (COM-416)', () => {
  it.each([1, 2, 3])('Year %i counts down to BIBF’s mid-year mocks, 6 days away, not the break after them', (year) => {
    const session = getExamSession(SEED, year, noModule, LAUNCH);
    expect(session?.kind).toBe('exams');
    expect(session?.next).toMatchObject({ id: '2026-12-06-event', type: 'mock', title: 'BIBF mid-year mock exams' });
    expect(session?.next.days).toBe(6);
    expect(upNextDate(session, null)?.id).toBe('2026-12-06-event');
  });

  it('a student who picked their papers counts down to them too: they are for every year and no module', () => {
    const session = getExamSession(SEED, 2, noModule, LAUNCH, { papers: new Set(['econometrics']) });
    expect(session?.next.id).toBe('2026-12-06-event');
  });

  it('the mocks are no module’s exam: Home’s next exam, exam week and the calendar’s next exam stay empty', () => {
    const session = getExamSession(SEED, 1, noModule, LAUNCH);
    // HomePage: the next exam (the greeting, the shelf, the daily question) is the session's next date when an exam
    const nextExam = session?.kind === 'exams' && session.next.type === 'exam' ? session.next : null;
    expect(nextExam).toBeNull();
    expect(examWeekExam(session, { on: true, daysBefore: 7, lead: ['countdown'] })).toBeNull();
    expect(nextExamFor(SEED, { year: 1, today: '2026-11-30' })).toBeNull();
  });

  it('once the mid-year mocks have begun, the final mocks lead (118 days, within the 120 Up next looks ahead)', () => {
    // A date counts by its first day: from 7 Dec the 6-10 Dec week is behind, and the 11 Dec break is listed under
    // the April mocks rather than leading.
    const session = getExamSession(SEED, 1, noModule, parseDay('2026-12-07'));
    expect(session?.next).toMatchObject({ id: '2027-04-04-event', type: 'mock' });
    expect(session?.next.days).toBe(118);
    expect(session?.exams.map((e) => e.id)).toEqual(['2027-04-04-event']);
  });
});
