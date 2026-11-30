// What of a shared copy waits for the Hub's automatic check (SharedNote.picturesHeld): its pictures, and the files it
// shows as pages (PDF, Word, PowerPoint), as the API holds them (api/app/services/check_targets.py held_file). A
// reader is shown a stand-in for each, never a broken picture or a link that fails.
import type { RichDoc } from '../draft';
import { picturesOfDoc } from '../pictures/document';

const HELD_FILES = ['pdf', 'docx', 'pptx'];

/** The uploads the copy shows that wait: its pictures (in the text and free on the pages) and its PDF, Word and
 *  PowerPoint files. */
export function heldUploads(doc: RichDoc): Set<string> {
  const ids = new Set(picturesOfDoc(doc).map((p) => p.upload));
  const walk = (node: unknown): void => {
    if (!node || typeof node !== 'object') return;
    const n = node as { type?: unknown; attrs?: { upload?: unknown; name?: unknown }; content?: unknown };
    const upload = n.attrs?.upload;
    if (typeof upload === 'string') {
      if (n.type === 'image') ids.add(upload);
      const ext = typeof n.attrs?.name === 'string' ? n.attrs.name.split('.').pop()?.toLowerCase() : undefined;
      if (n.type === 'attachment' && ext && HELD_FILES.includes(ext)) ids.add(upload);
    }
    if (Array.isArray(n.content)) n.content.forEach(walk);
  };
  walk(doc);
  return ids;
}
