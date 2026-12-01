// The note's save state as one: its text and its handwriting save apart, and the header shows the one that needs the
// student most. "Saving" shows only once a save has been on its way a moment (COM-434): most take less, and the
// student writing between saves sees the changes waiting, not a spinner.
import { useEffect, useState } from 'react';
import { isApiError } from '../../api/errors';
import type { SaveState } from './useNoteEditor';

/** How long a save is on its way before it shows. */
export const SHOW_SAVING_AFTER = 400;

const ORDER: readonly SaveState[] = ['conflict', 'error', 'offline', 'saving', 'unsaved', 'saved'];

export function combinedState(text: SaveState, ink: SaveState): SaveState {
  return ORDER.find((s) => s === text || s === ink) ?? 'saved';
}

/** How long the pen rests before its lines are sent (900 ms sent a save after nearly every line, COM-434). */
export const INK_SAVE_AFTER = 2_000;
/** The longest a line waits while the pen keeps writing without that rest. */
export const INK_SAVE_AT_MOST_AFTER = 10_000;

/** When to send the ink, in ms from `now`: INK_SAVE_AFTER after the last line, but no later than INK_SAVE_AT_MOST_AFTER
 *  after the first line still waiting (`waitingSince`). */
export function inkSendIn(now: number, waitingSince: number): number {
  return Math.max(0, Math.min(INK_SAVE_AFTER, waitingSince + INK_SAVE_AT_MOST_AFTER - now));
}

/** The state to show: a save on its way for less than SHOW_SAVING_AFTER (`slow` false) reads as changes waiting. */
export const shownState = (state: SaveState, slow: boolean): SaveState =>
  state === 'saving' && !slow ? 'unsaved' : state;

/** Whether `on` has been true for `ms` without a break. */
export function useLasted(on: boolean, ms: number): boolean {
  const [lasted, setLasted] = useState(false);
  useEffect(() => {
    if (!on) return;
    const timer = setTimeout(() => setLasted(true), ms);
    return () => {
      clearTimeout(timer);
      setLasted(false);
    };
  }, [on, ms]);
  return on && lasted;
}

/** Whether sending the same again can help after a failed save: not when the server refused what was sent (a 413 or
 *  422) or the note is gone (404). */
export const canRetry = (e: unknown): boolean => !(isApiError(e) && [404, 413, 422].includes(e.status));
