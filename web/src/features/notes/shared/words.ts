// How a shared note is named and reached, for the pages that list them (light: no editor).
import type { SharedNote, SharedNoteSummary } from '../../../api/types';

export const sharedNotePath = (id: string): string => `/notes/shared/${encodeURIComponent(id)}`;

/** "Shared by Reem Writer · Year 3", or by a student (shared without a name). */
export function sharedByLine(copy: Pick<SharedNoteSummary, 'author'>): string {
  const a = copy.author;
  if (!a) return 'Shared by a student';
  return a.year ? `Shared by ${a.displayName} · Year ${a.year}` : `Shared by ${a.displayName}`;
}

export interface CheckNotice {
  /** 'hidden': the copy is hidden from the module; 'waiting': it is up, but its pictures wait. */
  tone: 'hidden' | 'waiting';
  text: string;
}

/** What the Hub's automatic check (notes.auto-check) means for this copy, said to whoever is reading it, or null.
 *  Its writer and the reps learn why; a reader only that its pictures come later. A copy a rep hid says so
 *  elsewhere. */
export function checkNotice(
  copy: Pick<SharedNote, 'hidden' | 'mine' | 'canModerate' | 'check' | 'picturesHeld'>,
): CheckNotice | null {
  if (copy.hidden) {
    if (copy.check !== 'held') return null;
    return {
      tone: 'hidden',
      text: copy.mine
        ? 'Hidden for now: the Hub’s automatic check wants a student rep to look at it first. Only you and the reps can see it.'
        : 'The Hub’s automatic check hid this note until a rep decides in Manage, Reports.',
    };
  }
  if (copy.check === 'checking') {
    return {
      tone: 'waiting',
      text: copy.mine
        ? 'Being checked. The module’s students can read it now, and see its pictures once the check is done.'
        : 'Being checked. Students see its pictures once the check is done.',
    };
  }
  if (copy.check === 'held') {
    return {
      tone: 'waiting',
      text: copy.mine
        ? 'The Hub couldn’t check its pictures, so they wait for a student rep. Its text is up.'
        : 'The Hub couldn’t check its pictures, so they wait for a rep in Manage, Reports. Its text is up.',
    };
  }
  if (copy.picturesHeld) return { tone: 'waiting', text: 'Its pictures show once they’ve been checked.' };
  return null;
}
