// Which of the notice's conditional sections show. Each names an outside service only while it handles students'
// data: GET /privacy says so for Anthropic and AI apps, and the build for analytics (VITE_POSTHOG_KEY).
import type { FetchStatus } from '@tanstack/react-query';
import type { PrivacyOut } from '../../api/types';

export interface Shown {
  nooraAnswers: boolean;
  forumCheck: boolean;
  notesCheck: boolean;
  libraryCheck: boolean;
  aiApps: boolean;
  analytics: boolean;
}

export interface ServicesQuery {
  data: PrivacyOut | undefined;
  isError: boolean;
  fetchStatus: FetchStatus;
}

/** The notice may name a service the Hub isn't using, never leave out one it is. So all the API's sections show
 *  whenever the current answer can't be read: an error (even with an older answer kept from before, COM-280 I5) or
 *  a request held while offline. While the first answer is on its way, none of them do. */
export function shownSections(query: ServicesQuery, analytics: boolean): Shown {
  const unknown = query.isError || query.fetchStatus === 'paused';
  if (unknown)
    return { nooraAnswers: true, forumCheck: true, notesCheck: true, libraryCheck: true, aiApps: true, analytics };
  if (query.data) return { ...query.data, analytics };
  return { nooraAnswers: false, forumCheck: false, notesCheck: false, libraryCheck: false, aiApps: false, analytics };
}

/** What the automatic check sends to Anthropic right now, one phrase per surface whose switch is on: one line on the
 *  page names them all. */
export function checkedSurfaces(shown: Pick<Shown, 'forumCheck' | 'notesCheck' | 'libraryCheck'>): string[] {
  return [
    shown.forumCheck ? 'forum posts and pictures' : null,
    shown.notesCheck ? 'notes shared with a module (their text, handwriting, pictures and files)' : null,
    shown.libraryCheck
      ? 'files uploaded to the library while they wait for a student rep (the file, and the title, description, file name and the author it names)'
      : null,
  ].filter((x): x is string => x !== null);
}

/** "a", "a and b", "a, b and c". */
export function listed(items: string[]): string {
  return items.length < 2 ? (items[0] ?? '') : `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
}
