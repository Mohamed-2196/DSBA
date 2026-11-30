// A shared note's picture that waits for the Hub's automatic check, as a reader sees it: the picture's own frame on
// the paper's tint, with the forum's clock and words (HeldPlaceholder), so the page doesn't move when it shows.
import type { CSSProperties } from 'react';
import { Icon, cx, glyph } from '../../../ui';

export function HeldPicture({ className, style }: { className?: string; style?: CSSProperties }) {
  return (
    <span className={cx('nb-held', className)} style={style} role="img" aria-label="Picture being checked">
      <Icon glyph={glyph.clock} aria-hidden="true" />
      <span aria-hidden="true">Picture being checked</span>
    </span>
  );
}
