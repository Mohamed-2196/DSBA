import { describe, expect, it } from 'vitest';
import { coveredBy, type TreeNode } from './coverApp';

interface Fake extends TreeNode {
  name: string;
  parentElement: Fake | null;
  children: Fake[];
}

/** A node with a class list, its children hung under it. */
function el(name: string, classes: string[] = [], children: Fake[] = []): Fake {
  const node: Fake = {
    name,
    parentElement: null,
    children,
    matches: (selector) => selector.split(',').some((s) => classes.includes(s.trim().replace(/^\./, ''))),
  };
  for (const c of children) c.parentElement = node;
  return node;
}

/** The app shell as AppShell.tsx lays it out, with a full screen (`layer`) two levels down in the page. */
function shell() {
  const layer = el('layer');
  const tree = el(
    'body',
    [],
    [
      el(
        'root',
        [],
        [
          el(
            'shell',
            ['shell'],
            [
              el('skip', ['shell-skip']),
              el('rail', ['shell-rail-col']),
              el(
                'main-col',
                ['shell-main'],
                [
                  el('topbar'),
                  el('offline'),
                  el('main', [], [el('page', [], [el('crumbs'), layer, el('related')]), el('page-foot')]),
                  el('timer-pill'),
                  el('footer'),
                ],
              ),
              el('tabbar', ['shell-tabbar']),
              el('noora', ['noora']),
              el('update-prompt'),
            ],
          ),
        ],
      ),
      el('toasts'),
    ],
  );
  return { tree, layer };
}

const names = (nodes: Fake[]) => nodes.map((n) => n.name).sort();

describe('coveredBy', () => {
  it('covers the page around the full screen, the top bar, the footer, the rail, the tab bar and the skip link', () => {
    const { layer } = shell();
    expect(names(coveredBy(layer))).toEqual(
      ['crumbs', 'related', 'page-foot', 'topbar', 'offline', 'timer-pill', 'footer', 'skip', 'rail', 'tabbar'].sort(),
    );
  });

  it('leaves the full screen itself, the overlays beside the shell and what is outside it (portals) alone', () => {
    const { layer } = shell();
    const covered = names(coveredBy(layer));
    for (const name of ['layer', 'page', 'main', 'main-col', 'shell', 'noora', 'update-prompt', 'root', 'toasts']) {
      expect(covered).not.toContain(name);
    }
  });

  it('covers nothing when the full screen is not in the app shell', () => {
    const layer = el('layer');
    el('body', [], [el('page', [], [el('other'), layer])]);
    expect(coveredBy(layer)).toEqual([]);
  });
});
