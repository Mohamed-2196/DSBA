// The exam session ahead, for Home's Coming up (pure).
import type { ModuleSummary } from '../../api/types';
import type { CalendarEvent } from '../calendar/public';
import { daysBetween, parseDay, today as bahrainToday } from '../../lib/dates';
import { isMine } from '../papers/public';

const EXAM_TYPES = new Set(['exam', 'mock']);

/** A calendar date as Coming up uses it: how far away, which module, which day. */
export interface SessionEvent extends CalendarEvent {
  /** days to its first day; 0 while it is on (a mock week that began earlier and hasn't ended) */
  days: number;
  module: ModuleSummary | null;
  /** its first day */
  when: Date;
  /** its last day (endDate, else its first) */
  last: Date;
  /** a date over several days that has begun (today or earlier) and is still on: Up next says "On now" */
  started: boolean;
}

export interface ExamSession {
  today: Date;
  next: SessionEvent;
  exams: SessionEvent[];
  kind: 'exams' | 'event';
}

/**
 * The next exam (or mock) for a year (and the student's `papers` in it, when picked, and the resits for them: the year
 * before's, and those of the modules in `resits`; never a module's own year's) within `horizon` days of `today` (Bahrain's, at local midnight), plus the exams that follow it with gaps ≤ `maxGap`
 * days (one "session"). Falls back to the next other date (break, deadline…) within 60 days. null when the calendar has nothing ahead.
 * Home counts down to confirmed dates only: sample dates (placeholders, `sample: true`) and programme events
 * stay on the Calendar page. A date that runs over several days (`endDate`) counts until its last day: while it is on,
 * it is 0 days away and `started`, from its first day (COM-421, COM-488).
 */
export function getExamSession(
  events: readonly CalendarEvent[],
  year: number,
  getModule: (id: string | null | undefined) => ModuleSummary | null,
  today: Date = bahrainToday(),
  {
    horizon = 120,
    maxGap = 21,
    papers = null,
    resits,
  }: {
    horizon?: number;
    maxGap?: number;
    papers?: ReadonlySet<string> | null;
    resits?: ReadonlySet<string>;
  } = {},
): ExamSession | null {
  const upcoming: SessionEvent[] = events
    .filter((e) => isMine(e, year, papers, resits) && !e.sample && e.type !== 'event' && e.type !== 'careers')
    .map((e) => {
      const when = parseDay(e.date);
      const last = e.endDate ? parseDay(e.endDate) : when;
      const days = daysBetween(today, when);
      // On now: a date over several days, from its first day to its last (a one-day date on its day is "today").
      const started = days <= 0 && daysBetween(today, last) >= 0 && daysBetween(when, last) > 0;
      return { ...e, days: started ? 0 : days, module: getModule(e.moduleId), when, last, started };
    })
    .filter((e) => e.days >= 0 && e.days <= horizon && daysBetween(today, e.last) >= 0)
    .sort((a, b) => a.days - b.days);
  const exams = upcoming.filter((e) => EXAM_TYPES.has(e.type));
  const first = exams[0];
  if (first) {
    const session = [first];
    for (const e of exams.slice(1)) {
      const last = session[session.length - 1] as SessionEvent;
      if (e.days - last.days > maxGap) break;
      session.push(e);
    }
    return { today, next: first, exams: session, kind: 'exams' };
  }
  const other = upcoming.find((e) => e.days <= 60);
  if (other) return { today, next: other, exams: [other], kind: 'event' };
  return null;
}
