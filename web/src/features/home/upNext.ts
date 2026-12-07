// Up next's date (ComingUp.tsx): its label and how Blink holds it. Pure, so the rules are tested (upNext.test.ts).
// Before a date, the card looks ahead: "Next mock exam", Blink holding up the days left. While it is on (a mock week
// under way), it says what is happening now: "Mock exams", Blink resting with no number (COM-427).
import { RESIT_LABEL, typeLabel } from '../calendar/public';
import type { SessionEvent } from './session';

const NEXT: Record<string, string> = { exam: 'Next exam', mock: 'Next mock exam' };
const ON: Record<string, string> = { mock: 'Mock exams' };

/** "Next mock exam", "Next exam", "Next resit" ahead; "Mock exams", "Exam", "Resit" while on; else the type's label. */
export function upNextLabel(next: SessionEvent): string {
  if (next.started) return next.resit ? RESIT_LABEL : (ON[next.type] ?? typeLabel(next.type));
  return next.resit ? 'Next resit' : (NEXT[next.type] ?? typeLabel(next.type));
}

/** Blink's pose: the countdown with the days left, or idle (no number) while the date is on. */
export function upNextMate(next: SessionEvent): { state: 'countdown'; count: number } | { state: 'idle' } {
  return next.started ? { state: 'idle' } : { state: 'countdown', count: Math.max(0, next.days) };
}
