// Which viewer a library PDF gets on the file's page (Preview.tsx).

/** A device whose main input is touch: Android tablets and phones, and iPads (whose Safari says it is a Mac, so the
 *  user agent can't tell). A laptop or desktop with a mouse or trackpad is `fine`, touch screen or not. */
export const TOUCH_FIRST = '(pointer: coarse)';

/**
 * Which viewer a PDF gets: the browser's own in a frame, the pages drawn by the Hub (PdfPages), or those pages with a
 * pen (notes' PreviewPen, COM-386). The pen is only for a device whose main input is touch, and only where the student
 * may write over the file (`pen`: notes on, a published PDF, an account that isn't suspended); with a mouse or
 * trackpad the viewer is chosen as it always was.
 */
export function pdfViewer({
  touchFirst,
  pen,
  compact,
  marked,
  showsPdfs,
}: {
  touchFirst: boolean;
  pen: boolean;
  compact: boolean;
  marked: boolean;
  showsPdfs: boolean;
}): 'pen' | 'pages' | 'frame' {
  if (touchFirst && pen) return 'pen';
  return compact || marked || !showsPdfs ? 'pages' : 'frame';
}
