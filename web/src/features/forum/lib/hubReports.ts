// Reports from the Hub's automatic check (fromHub): closing one decides on the picture, post or shared note
// (api/app/services/forum/checks.py decide(), check_targets.py decide() for shared notes). Dismissed shows the picture, or the post the check hid (a post a rep
// hid stays hidden); resolved removes the picture, or keeps the post hidden (hiding it when it is up). Either way the
// author is told how it ended.
import type { ReportOut } from '../../../api/types';

export interface HubDecision {
  /** the button and dialog wording for each way of closing it */
  resolve: { label: string; hint: string };
  dismiss: { label: string; hint: string };
  /** which button is the filled one: the way the check's finding points (dismiss when it found nothing to act on) */
  primary?: 'resolve' | 'dismiss';
}

export function hubDecision(report: ReportOut): HubDecision | null {
  if (!report.fromHub) return null;
  if (report.targetType === 'shared_note') return noteDecision(report);
  if (report.targetType === 'image') {
    return {
      resolve: {
        label: 'Remove picture',
        hint: 'The picture goes from the post for everyone, its uploader too, and they’re told. The rest of the post stays.',
      },
      dismiss: { label: 'Show to everyone', hint: 'Everyone who can read the post sees the picture.' },
    };
  }
  if (report.targetStatus === 'hidden' && report.reason === 'hub_flagged') {
    return {
      resolve: {
        label: 'Keep hidden',
        hint: 'The post stays hidden, and its author is told, with your note as the reason. They can still read it.',
      },
      dismiss: { label: 'Show to everyone', hint: 'The post is visible to everyone again, and its author is told.' },
    };
  }
  if (report.targetStatus === 'hidden') {
    return {
      resolve: { label: 'Keep hidden', hint: 'The post stays hidden. Its author can still read it.' },
      dismiss: {
        label: 'Close report',
        hint: 'A student rep hid this post, so it stays hidden. Unhide it from the thread if it should be up.',
      },
    };
  }
  return {
    resolve: { label: 'Hide it', hint: 'The post is hidden, and its author is told, with your note as the reason.' },
    dismiss: { label: 'Leave it up', hint: 'Nothing changes on the post.' },
  };
}

/** A note shared with a module: the check hid it (flagged), or couldn't read it, so its pictures wait. */
function noteDecision(report: ReportOut): HubDecision {
  if (report.targetStatus === 'hidden' && report.reason === 'hub_flagged') {
    return {
      resolve: {
        label: 'Keep hidden',
        hint: 'The note stays hidden from the module, and its writer is told, with your note as the reason.',
      },
      dismiss: { label: 'Show to the module', hint: 'The module’s students see it again, and its writer is told.' },
    };
  }
  if (report.targetStatus === 'hidden') {
    return {
      resolve: { label: 'Keep hidden', hint: 'The note stays hidden. Its writer can still read it.' },
      dismiss: {
        label: 'Close report',
        hint: 'A student rep hid this note, so it stays hidden. Show it from the note’s page if it should be up.',
      },
    };
  }
  return {
    resolve: {
      label: 'Hide it',
      hint: 'The note is hidden from the module, and its writer is told, with your note as the reason.',
    },
    dismiss: {
      label: 'Show its pictures',
      hint: 'Its text is up already. Its pictures and files show to the module’s students too, and its writer is told.',
    },
    primary: 'dismiss',
  };
}

/** Shown for a report from the Hub about what the check is still holding: "Waiting for a rep", not a rep's red
 *  "Hidden" (as the forum's HiddenBadge). */
export function heldByCheck(report: ReportOut): boolean {
  return (
    report.fromHub && report.status === 'open' && report.targetStatus === 'hidden' && report.reason === 'hub_flagged'
  );
}
