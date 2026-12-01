// A full screen (the library's PDF, the notebook) is a fixed layer over the app shell. While it is on, the parts of
// the app it covers are inert, so Tab, a screen reader and the browser's Find can't reach buttons and links the
// student can't see (COM-443). Dialogs, menus, tooltips and toasts are portalled to <body>, outside the shell, so
// they stay usable; so do the overlays that sit beside the shell's columns (Mini Noora, the update prompt).
import { useLayoutEffect, type RefObject } from 'react';

/** What the walk needs of an element (a DOM Element has it), so it can be tested without a DOM. */
export interface TreeNode {
  parentElement: TreeNode | null;
  children: ArrayLike<TreeNode>;
  matches(selector: string): boolean;
}

/** The shell's own parts beside its main column, marked where they are rendered (the skip link, the rail, the phone
 *  tab bar). Its other children are overlays that float over a full screen. */
const SHELL_PARTS = '[data-full-screen-covers]';

/**
 * What a full screen at `layer` covers: the siblings of it and of each element above it, up to the shell's main
 * column (the page around it, the top bar, the offline bar, Time me's pill, the footer), then the shell's skip link,
 * rail and tab bar. Nothing when the layer isn't in the app shell.
 */
export function coveredBy<T extends TreeNode>(layer: T): T[] {
  const out: T[] = [];
  let node = layer;
  let parent = layer.parentElement as T | null;
  while (parent) {
    const atShell = parent.matches('.shell');
    for (const sibling of Array.from(parent.children) as T[]) {
      if (sibling !== node && (!atShell || sibling.matches(SHELL_PARTS))) out.push(sibling);
    }
    if (atShell) return out;
    node = parent;
    parent = parent.parentElement as T | null;
  }
  return [];
}

/**
 * While `on`, makes what the full screen in `ref` covers inert, and keeps it so when a part appears meanwhile (the
 * offline bar, a section the page loads late). Leaves alone what was inert already, and puts back only its own.
 */
export function useCoverApp(ref: RefObject<HTMLElement | null>, on: boolean): void {
  useLayoutEffect(() => {
    const layer = ref.current;
    if (!on || !layer) return undefined;
    const made = new Set<Element>();
    const cover = () => {
      for (const el of coveredBy<Element>(layer)) {
        if (el.hasAttribute('inert')) continue;
        el.setAttribute('inert', '');
        made.add(el);
      }
    };
    cover();
    const watch = new MutationObserver(cover);
    for (let p = layer.parentElement; p; p = p.parentElement) {
      watch.observe(p, { childList: true });
      if (p.matches('.shell')) break;
    }
    return () => {
      watch.disconnect();
      for (const el of made) el.removeAttribute('inert');
    };
  }, [ref, on]);
}
