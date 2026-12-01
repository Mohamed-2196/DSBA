/**
 * Whether an element the focusable selector matched is a Tab stop, from its `tabindex` attribute: not when it is
 * taken out of the Tab order (`tabindex="-1"`). Read from the attribute, not `el.tabIndex`: Chrome gives -1 for a
 * `contenteditable` editor without the attribute, which is still a Tab stop (code review COM-449 M1).
 */
export function inTabOrder(tabindex: string | null): boolean {
  return tabindex === null || Number(tabindex) >= 0;
}
