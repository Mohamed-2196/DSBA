// Public API of the notes feature: each student's private notes. Other features import from here only.
//   <LessonNotes moduleId lessonId onWriteBeside? />
//                                            a lesson page's "Your notes": its notes and a quick add (signed-in
//                                            students while notes are on; nothing otherwise). With onWriteBeside,
//                                            "Write beside the video" calls it (the page opens the panel)
//   <LessonNotePanel moduleId lessonId video onClose />
//                                            the lesson's notes and the editor beside its video (ST-44): `video` is
//                                            the player's clock ({ ready, now(), seek(seconds) }); a panel on wide
//                                            screens, a sheet over the bottom of a phone's (LessonNotes.css)
//   lessonVideoStart(search)                 the second a lesson's video starts at (?t=, a time tapped in a note)
//   useOpenNote()                            the note open in the editor right now ({ id, title, body, moduleId,
//                                            lessonId }), or null: what Mini Noora may send when the student
//                                            ticks "Include my note"
//   useNoteSearch(q, { limit, enabled })    the student's own notes matching q (⌘K's "Your notes"; GET /notes?q=,
//                                            never anyone else's): enable it for signed-in students while notes are on
//   noteLabel(note)                          a note's name as plain text: its title, else its first line
//   useNotes(filters), useNote(id)           the student's notes, a page at a time, and one note with its body
//                                            (Noora's full page adds a note to a question)
//   useModuleNotes(moduleId, { limit, enabled })
//                                            a module's notes from every notebook, last edited first ({ items,
//                                            total }): a module page's "Your notes" (enable it for signed-in students
//                                            while notes are on; each links to /notes/:id, "All" to
//                                            /notes?module=<id>)
//   <PreviewPen libraryItemId src href title page layer? full? onFull? />
//                                            a library PDF's pages with a pen, for devices whose main input is
//                                            touch (the library's preview, COM-386): the ink goes into the student's
//                                            note over that PDF, the one useAnnotate opens. Loaded when first shown
//                                            (wrap it in Suspense); `layer(n, doc)` lies on page n under the ink
//   usePdfAt(src)                            { state, retry }: the PDF at `src` opened with pdf.js as the notebook
//                                            opens its own (the decoders, fonts and options live in pdf.ts); the
//                                            library's phone viewer draws its pages
//   <NoteName note />                        a note's name in a list ({ title, excerpt }): its title, else its first
//                                            line with formulas set, else "Untitled note"
//   useStartNote()                           { start({ moduleId, lessonId }), starting }: a new note about a module
//                                            (or lesson), opened in the editor
//   useModuleSharedNotes(moduleId, { limit, enabled })
//                                            the notes students shared with a module, the newest first ({ items,
//                                            total }): a module page's "Students' notes" (anyone, while notes.share is
//                                            on); each opens at sharedNotePath(id), and sharedByLine(note) says whose
//
// Pages: /notes (the list; ?notebook=, ?module= for a module's notes, ?module=&lesson= for one lesson's),
// /notes/:id (the editor) and /notes/shared/:id (a note shared with a module, read only).
import { lazy } from 'react';

export { LessonNotes } from './LessonNotes';
export { LessonNotePanel } from './LessonNotePanel';
export { lessonVideoStart } from './text/videoTimes';
export type { LessonVideo } from './LessonNotePanel';
export { useOpenNote } from './current';
export { useAnnotate, useModuleNotes, useNote, useNoteSearch, useNotes } from './api';
export { noteLabel } from './draft';
export { useStartNote } from './useStartNote';
export { NoteName } from './NoteName';
export type { OpenNote } from './current';
export { usePdfAt } from './pdf';
export const PreviewPen = lazy(() => import('./preview/PreviewPen'));
export type { PreviewPenProps } from './preview/PreviewPen';
export { useModuleSharedNotes } from './shared/api';
export { sharedByLine, sharedNotePath } from './shared/words';
