import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { readSeed } from '../../testing/seed';
import { parseDay } from '../../lib/dates';
import type { CalendarEvent } from '../calendar/public';
import { NextDate } from './ComingUp';
import { getExamSession, type SessionEvent } from './session';
import { upNextLabel, upNextMate } from './upNext';

// The hub's own calendar (api/app/seed/data/calendar.json), as the API serves it.
const SEED: CalendarEvent[] = readSeed<Partial<CalendarEvent>[]>('calendar').map(
  (e): CalendarEvent =>
    ({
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
      ...e,
    }) as CalendarEvent,
);
const noModule = () => null;
const sessionOn = (day: string) => {
  const session = getExamSession(SEED, 1, noModule, parseDay(day));
  if (!session) throw new Error(`no session on ${day}`);
  return session;
};
const ev = (over: Partial<SessionEvent>): SessionEvent => ({ ...sessionOn('2026-12-08').next, ...over });

/** The card as a student sees it, and as a screen reader reads it (aria-hidden parts left out). */
function card(day: string) {
  const session = sessionOn(day);
  const html = renderToStaticMarkup(
    createElement(MemoryRouter, null, createElement(NextDate, { next: session.next, session })),
  );
  const read = html
    .replace(/<([a-z]+)[^>]*aria-hidden="true"[^>]*>[\s\S]*?<\/\1>/g, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return { html, read };
}

describe('Up next’s label and Blink while a date is on (COM-427 I1, M1)', () => {
  it('drops "Next" once a date is under way: mock weeks, exams and resits', () => {
    expect(upNextLabel(ev({ type: 'mock', started: false }))).toBe('Next mock exam');
    expect(upNextLabel(ev({ type: 'mock', started: true }))).toBe('Mock exams');
    expect(upNextLabel(ev({ type: 'exam', started: false }))).toBe('Next exam');
    expect(upNextLabel(ev({ type: 'exam', started: true }))).toBe('Exam');
    expect(upNextLabel(ev({ type: 'exam', resit: true, started: false }))).toBe('Next resit');
    expect(upNextLabel(ev({ type: 'exam', resit: true, started: true }))).toBe('Resit');
    expect(upNextLabel(ev({ type: 'break', started: true }))).toBe('Break');
  });

  it('Blink counts down before a date, and rests (idle, no number) while it is on', () => {
    expect(upNextMate(ev({ days: 5, started: false }))).toEqual({ state: 'countdown', count: 5 });
    expect(upNextMate(ev({ days: 0, started: false }))).toEqual({ state: 'countdown', count: 0 });
    expect(upNextMate(ev({ days: 0, started: true }))).toEqual({ state: 'idle' });
  });
});

describe('Up next through BIBF’s 6–10 Dec mock week (COM-488)', () => {
  it('first day (6 Dec): still the countdown, "Next mock exam", today', () => {
    const { html, read } = card('2026-12-06');
    expect(html).toContain('Next mock exam');
    expect(html).toContain('ui-mate--countdown');
    expect(read).toContain('BIBF mid-year mock exams');
    expect(read).not.toContain('On now');
  });

  it.each(['2026-12-08', '2026-12-10'])(
    'a middle day and the last day (%s): "Mock exams", on now, idle Blink',
    (day) => {
      const { html, read } = card(day);
      expect(html).toContain('>Mock exams<');
      expect(html).not.toContain('Next mock exam');
      expect(html).toContain('ui-mate--idle');
      expect(html).not.toContain('ui-mate--countdown');
      expect(html).not.toContain('ui-mate__count');
      // what a screen reader hears: the name, then "On now, Until Thursday 10 December", and no stray 0
      expect(read).toBe('Mock exams BIBF mid-year mock exams On now, Until Thursday 10 December');
    },
  );

  it('the following day (11 Dec): the final mocks lead, counting down again', () => {
    const { html, read } = card('2026-12-11');
    expect(html).toContain('Next mock exam');
    expect(html).toContain('ui-mate--countdown');
    expect(html).toContain('<span class="ui-mate__count">114</span>');
    expect(read).not.toContain('On now');
    expect(read).not.toContain('mid-year');
  });
});
