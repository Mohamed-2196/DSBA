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
  /** Always the calm 'waiting' look: only a rep's decision is shown in red (the page's own hidden notice). */
  tone: 'waiting';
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
      tone: 'waiting',
      text: copy.mine
        ? 'Waiting for a student rep. The Hub’s automatic check hid this note until a rep looks at it. Only you and the reps can see it. You’ll get a notification when they decide.'
        : 'Waiting for a rep. The Hub’s automatic check hid this note until a rep decides in Manage, Reports.',
    };
  }
  if (copy.check === 'checking') {
    return {
      tone: 'waiting',
      text: copy.mine
        ? 'Being checked. The module’s students can read it now, and see its pictures and files once the check is done.'
        : 'Being checked. Students see its pictures and files once the check is done.',
    };
  }
  if (copy.check === 'held') {
    return {
      tone: 'waiting',
      text: copy.mine
        ? 'Its pictures and files wait for a student rep. Its text is up. You’ll get a notification when a rep decides.'
        : 'Its pictures and files wait for a rep in Manage, Reports. Its text is up.',
    };
  }
  if (copy.picturesHeld) return { tone: 'waiting', text: 'Its pictures and files show once they’ve been checked.' };
  return null;
}
