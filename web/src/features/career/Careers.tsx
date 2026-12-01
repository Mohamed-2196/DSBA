// Career Navigator's Careers tab (docs/design/career-characters): the nine careers on a shelf, and a conversation with
// the picked career's character. The student taps question chips; there is no text box and no AI, so every word the
// character says is the Researcher's checked script (the role's `guide`), shown as it is.
import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type CSSProperties,
  type ReactNode,
  type Ref,
} from 'react';
import { Link, useLocation } from 'react-router-dom';
import { careerScreen } from './lib/screen';
import type { CareerGuide, CareerRole } from '../../api/types';
import { BREAKPOINTS, useMediaQuery } from '../../state';
import { useModulesOptional } from '../../state/modules';
import { Badge, Button, Deskmate, Icon, cx, glyph } from '../../ui';
import { careerMate, mateName, type CareerMateName } from '../../ui/deskmates/mates';
import { scrollMotion } from '../../lib/motion';
import { useCareerData } from './context';
import {
  GOODBYE,
  answerBlock,
  checkedLine,
  helloLines,
  nextChip,
  readAsked,
  writeAsked,
  type AnswerBlock,
  type ModuleCode,
} from './lib/guide';
import { jumpTo, jumpToCert } from './lib/jump';
import './Careers.css';

const STEP_MS = 350; // between two bubbles of an answer
const TALK_MS = 600; // the mouth keeps going this long after the last bubble

const reducedMotion = () =>
  typeof window !== 'undefined' && Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);

/** 'Data analyst' -> 'data analyst'; 'BI developer' stays. */
const lowerFirst = (s: string) => (/^[A-Z][A-Z]/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1));

function CareerMate({
  roleId,
  pose = 'idle',
  size,
  className,
}: {
  roleId: string;
  pose?: 'idle' | 'talking' | 'happy';
  size: number;
  className?: string;
}) {
  const mate = careerMate(roleId);
  if (!mate)
    return (
      <span className={cx('career-mate-blank', className)} style={{ '--mate-px': `${size}px` } as CSSProperties} />
    );
  return <Deskmate<CareerMateName> mate={mate} state={pose} size={size} className={className} />;
}

// ── The shelf ──────────────────────────────────────────────────────────────────────────────────────────────────────

/** Radios select in place; on phones, links open each career on its own screen. */
export function CareerShelf({
  roles,
  current,
  start = current,
  onPick,
  shelfRef,
  phone = false,
}: {
  roles: readonly CareerRole[];
  current: string | null;
  /** the career the keyboard starts on (the picked one, or on a phone the one just left) */
  start?: string | null;
  onPick: (id: string) => void;
  shelfRef?: Ref<HTMLDivElement>;
  phone?: boolean;
}) {
  const location = useLocation();
  const at = Math.max(
    0,
    roles.findIndex((r) => r.id === start),
  );
  const [focus, setFocus] = useState(at);
  useEffect(() => setFocus(at), [at]);
  const items = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent, i: number) => {
    const last = roles.length - 1;
    const keys: Record<string, number> = {
      ArrowRight: i === last ? 0 : i + 1,
      ArrowDown: i === last ? 0 : i + 1,
      ArrowLeft: i === 0 ? last : i - 1,
      ArrowUp: i === 0 ? last : i - 1,
      Home: 0,
      End: last,
    };
    const to = keys[e.key];
    if (to === undefined) return;
    e.preventDefault();
    setFocus(to);
    items.current[to]?.focus();
    onPick(roles[to].id);
  };

  return (
    <div
      className="career-shelf"
      role={phone ? 'list' : 'radiogroup'}
      aria-label="Careers"
      ref={shelfRef}
      data-hub="career-shelf"
    >
      {roles.map((r, i) => {
        const on = r.id === current;
        const body = (
          <>
            <span className="career-shelf__mate" aria-hidden="true">
              <CareerMate roleId={r.id} size={96} />
            </span>
            <span className="career-shelf__label">{r.label}</span>
          </>
        );
        if (phone) {
          const screen = careerScreen(location.search, r.id);
          return (
            <div key={r.id} role="listitem" className="career-shelf__linkwrap">
              <Link
                to={screen.to}
                state={screen.state}
                className="career-shelf__item"
                data-tone={r.id}
                data-role-id={r.id}
                onClick={(event) => {
                  if (event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
                    window.scrollTo({ top: 0 });
                  }
                }}
              >
                {body}
              </Link>
            </div>
          );
        }
        return (
          <button
            key={r.id}
            ref={(el) => {
              items.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={on}
            tabIndex={i === focus ? 0 : -1}
            className={cx('career-shelf__item', on && 'is-picked')}
            data-tone={r.id}
            data-role-id={r.id}
            onClick={() => onPick(r.id)}
            onKeyDown={(e) => onKeyDown(e, i)}
            onFocus={() => setFocus(i)}
          >
            {body}
          </button>
        );
      })}
    </div>
  );
}

// ── An answer's rows ───────────────────────────────────────────────────────────────────────────────────────────────

function GoLink({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button type="button" className="career-go" onClick={onClick}>
      {children} <span aria-hidden="true">→</span>
    </button>
  );
}

function Block({ block, tools = [] }: { block: NonNullable<AnswerBlock>; tools?: readonly string[] }) {
  switch (block.kind) {
    case 'employers':
      return (
        <div className="career-rows">
          <ul role="list" className="career-rows__list">
            {block.rows.map((e) => (
              <li key={e.key} className="career-emprow" data-hub="career-employer-row">
                <span className="career-emprow__mono" aria-hidden="true">
                  {e.mono}
                </span>
                <span className="career-emprow__text">
                  <span className="career-emprow__name">{e.name}</span>
                  {e.when ? <span className="career-emprow__when">{e.when}</span> : null}
                  <a className="career-emprow__title" href={e.url} target="_blank" rel="noopener noreferrer">
                    {e.title}
                    <span className="visually-hidden"> (opens the posting in a new tab)</span>
                  </a>
                </span>
              </li>
            ))}
          </ul>
          <GoLink onClick={() => jumpTo('career-opportunities')}>See their openings in Vacancies</GoLink>
        </div>
      );
    case 'names':
      return (
        <ul role="list" className="career-names">
          {block.chips.map((c) => (
            <li key={c.key} className="career-names__chip">
              <strong>{c.name}</strong>
              {c.where ? <span> · {c.where}</span> : null}
            </li>
          ))}
        </ul>
      );
    case 'skills':
      return (
        <>
          <ul role="list" className="career-rows__list career-skillrows">
            {block.rows.map((s) => (
              <li key={s.key} className="career-skillrow" data-hub="career-skill-row">
                <span className="career-skillrow__name">{s.name}</span>
                <span className={cx('career-skillrow__badge', `is-${s.tone}`)}>
                  {s.tone === 'covered' ? <Icon glyph={glyph.check} size={14} /> : null}
                  {s.badge}
                </span>
              </li>
            ))}
          </ul>
          {/* the role's tools (edited in Manage), so the page still names them (COM-468) */}
          {tools.length ? (
            <div className="career-tools" data-hub="career-tools">
              <p className="career-tools__label">Tools you will use</p>
              <ul role="list" className="career-tools__list">
                {tools.map((t) => (
                  <li key={t}>
                    <Badge tone="outline">{t}</Badge>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      );
    case 'certs':
      return (
        <div className="career-rows">
          <ul role="list" className="career-rows__list">
            {block.rows.map((c) => {
              const body = (
                <>
                  <span className="career-certrow__name">{c.name}</span>
                  <span className="career-certrow__meta">{[c.code, c.issuer].filter(Boolean).join(' · ')}</span>
                </>
              );
              return (
                <li key={c.key} className="career-certrow" data-hub="career-cert-row" data-card={c.cardId ?? undefined}>
                  <span className="career-certrow__icon" aria-hidden="true">
                    <Icon glyph={glyph.star} size={16} />
                  </span>
                  {c.cardId ? (
                    <button type="button" className="career-certrow__go" onClick={() => jumpToCert(c.cardId as string)}>
                      {body}
                    </button>
                  ) : (
                    <a className="career-certrow__go" href={c.url} target="_blank" rel="noopener noreferrer">
                      {body}
                      <span className="visually-hidden"> (the issuer’s page, opens in a new tab)</span>
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
          <GoLink onClick={() => jumpTo('career-certificates')}>Compare them in Certificates</GoLink>
        </div>
      );
    case 'sources':
      return (
        <p className="career-sources">
          Sources:{' '}
          {block.links.map((l, i) => (
            <span key={l.id}>
              {i ? ' · ' : null}
              <a href={l.url} target="_blank" rel="noopener noreferrer">
                {l.name}
              </a>
            </span>
          ))}
        </p>
      );
  }
}

// ── The conversation ───────────────────────────────────────────────────────────────────────────────────────────────

/** The bubbles of one turn: the character beside the first. */
function MateTurn({
  roleId,
  phone,
  bubbles,
  shown,
  block,
  tools,
  pose = 'idle',
}: {
  roleId: string;
  phone: boolean;
  bubbles: readonly string[];
  shown: number;
  block?: AnswerBlock;
  tools?: readonly string[];
  pose?: 'idle' | 'happy';
}) {
  return (
    <div className="career-turn">
      <CareerMate roleId={roleId} pose={pose} size={phone ? 32 : 40} className="career-turn__mate" />
      <div className="career-turn__bubbles">
        {bubbles.slice(0, shown).map((text, i) => (
          <div key={i} className={cx('career-bubble', block && block.at === i && 'has-rows')} data-hub="career-bubble">
            <p className="career-bubble__text">{text}</p>
            {block && block.at === i && block.kind !== 'sources' ? <Block block={block} tools={tools} /> : null}
          </div>
        ))}
        {block?.kind === 'sources' && shown >= bubbles.length ? <Block block={block} /> : null}
      </div>
    </div>
  );
}

/** A turn being revealed: which (the hello is -1, an answer its index) and how many of its bubbles show. */
interface Reveal {
  turn: number;
  count: number;
}

export function CareerChat({
  role,
  phone,
  onBack,
  onMeetAnother,
}: {
  role: CareerRole;
  phone: boolean;
  onBack: () => void;
  onMeetAnother: () => void;
}) {
  const data = useCareerData();
  const compact = !useMediaQuery(BREAKPOINTS.desktop);
  const modules = useModulesOptional();
  const guide = role.guide ?? null;
  const script = useMemo(() => guide?.script ?? [], [guide]);
  const mate = careerMate(role.id);
  const { name: mateCalled, what } = mate ? mateName(mate) : { name: role.label, what: '' };

  const [asked, setAsked] = useState<number[]>(() => readAsked(role.id, script.length));
  const [reveal, setReveal] = useState<Reveal | null>(() =>
    asked.length || reducedMotion() ? null : { turn: -1, count: 1 },
  );
  const [talking, setTalking] = useState(() => !asked.length && !reducedMotion());
  const [focusTo, setFocusTo] = useState<number | 'meet' | 'first' | null>(null);
  const chips = useRef(new Map<number, HTMLButtonElement>());
  const meetRef = useRef<HTMLButtonElement>(null);
  const threadRef = useRef<HTMLDivElement>(null);

  useEffect(() => writeAsked(role.id, asked), [role.id, asked]);

  // Each bubble of the turn in reveal appears STEP_MS after the one before; the mouth stops TALK_MS after the last.
  useEffect(() => {
    if (!reveal) return undefined;
    const total = reveal.turn < 0 ? 2 : (script[reveal.turn]?.bubbles.length ?? 0);
    if (reveal.count < total) {
      const t = window.setTimeout(() => setReveal({ ...reveal, count: reveal.count + 1 }), STEP_MS);
      return () => window.clearTimeout(t);
    }
    const t = window.setTimeout(() => {
      setReveal(null);
      setTalking(false);
    }, TALK_MS);
    return () => window.clearTimeout(t);
  }, [reveal, script]);

  // A new bubble scrolls into view only if the one before it was in view (the student hasn't scrolled away).
  const lastSeen = useRef(true);
  useLayoutEffect(() => {
    const bubbles = threadRef.current?.querySelectorAll<HTMLElement>('.career-bubble, .career-you');
    const newest = bubbles?.[bubbles.length - 1];
    if (newest && lastSeen.current && reveal) newest.scrollIntoView({ behavior: scrollMotion(), block: 'nearest' });
  }, [reveal, asked]);
  const noteSeen = () => {
    const bubbles = threadRef.current?.querySelectorAll<HTMLElement>('.career-bubble, .career-you');
    const newest = bubbles?.[bubbles.length - 1];
    if (!newest) return;
    const r = newest.getBoundingClientRect();
    lastSeen.current = r.top < window.innerHeight && r.bottom > 0;
  };

  useEffect(() => {
    if (focusTo === null) return;
    if (focusTo === 'meet') meetRef.current?.focus();
    else if (focusTo === 'first') chips.current.get(Math.min(...chips.current.keys()))?.focus();
    else chips.current.get(focusTo)?.focus();
    setFocusTo(null);
  }, [focusTo]);

  const left = script.map((_, i) => i).filter((i) => !asked.includes(i));
  const done = script.length > 0 && left.length === 0;

  const ask = (i: number) => {
    noteSeen();
    const next = nextChip(left, i);
    setAsked((a) => [...a, i]);
    if (reducedMotion()) setReveal(null);
    else {
      setReveal({ turn: i, count: 1 });
      setTalking(true);
    }
    setFocusTo(next ?? 'meet');
  };
  const startOver = () => {
    setAsked([]);
    setReveal(reducedMotion() ? null : { turn: -1, count: 1 });
    setTalking(!reducedMotion());
    setFocusTo('first');
  };

  const code = useMemo<ModuleCode>(
    () => (id) => {
      const m = modules?.getModule(id);
      return m ? { unitCode: m.unitCode, year: m.year } : null;
    },
    [modules],
  );
  const blocks = useMemo(
    () => (guide ? script.map((a) => answerBlock(guide as CareerGuide, a, data, code)) : []),
    [guide, script, data, code],
  );

  const pose = talking ? 'talking' : done ? 'happy' : 'idle';
  const hello = helloLines(mateCalled);
  const shownOf = (turn: number, total: number) => (reveal?.turn === turn ? reveal.count : total);
  const closing = done && !reveal;

  const head = (
    <>
      <h2 className="career-chat__title" id="career-chat-title">
        {role.title}
      </h2>
      {mate ? (
        <p className="career-chat__with" data-tone={role.id}>
          with {mateCalled}, {what}
        </p>
      ) : null}
    </>
  );
  const checked = guide ? <p className="career-chat__checked">{checkedLine(guide.checkedOn)}</p> : null;

  return (
    <section
      className={cx('career-chat', phone && 'is-phone')}
      aria-labelledby="career-chat-title"
      data-hub="career-chat"
      data-role-id={role.id}
      data-pose={pose}
    >
      {compact ? (
        <>
          {phone ? (
            <button type="button" className="career-chat__back" onClick={onBack} data-hub="career-back">
              <Icon glyph={glyph.chevronLeft} size={18} />
              All careers
            </button>
          ) : null}
          <div className="career-chat__phonehead">
            <CareerMate roleId={role.id} pose={pose} size={112} />
            <div>
              {head}
              {checked}
            </div>
          </div>
          <p className="career-chat__about">{role.about}</p>
        </>
      ) : (
        <aside className="career-chat__side" data-hub="career-chat-side">
          <div className="career-chat__sticky" data-hub="career-chat-sticky">
            <CareerMate roleId={role.id} pose={pose} size={200} className="career-chat__bigmate" />
            {head}
            <p className="career-chat__about">{role.about}</p>
            {checked}
            {asked.length ? (
              <nav className="career-chat__asked" aria-label="In this conversation">
                <p className="career-chat__label">In this conversation</p>
                <ul role="list">
                  {asked.map((i) => (
                    <li key={i}>
                      <a
                        href={`#career-q-${role.id}-${i}`}
                        onClick={(e) => {
                          e.preventDefault();
                          document
                            .getElementById(`career-q-${role.id}-${i}`)
                            ?.scrollIntoView({ behavior: scrollMotion(), block: 'center' });
                        }}
                      >
                        <Icon glyph={glyph.check} size={14} />
                        {script[i]?.q}
                      </a>
                    </li>
                  ))}
                </ul>
              </nav>
            ) : null}
          </div>
        </aside>
      )}

      <div className="career-chat__main">
        {guide && script.length ? (
          <>
            <div
              className="career-thread"
              role="log"
              aria-live="polite"
              aria-label={`Conversation with ${mateCalled}, the ${lowerFirst(role.label)}`}
              ref={threadRef}
              data-hub="career-thread"
            >
              <MateTurn roleId={role.id} phone={phone} bubbles={hello} shown={shownOf(-1, 2)} />
              {asked.map((i) => {
                const a = script[i];
                if (!a) return null;
                return (
                  <div key={i} className="career-exchange" data-q={i}>
                    <p className="career-you" id={`career-q-${role.id}-${i}`} data-hub="career-you">
                      <span className="visually-hidden">You asked: </span>
                      {a.q}
                    </p>
                    <MateTurn
                      roleId={role.id}
                      phone={phone}
                      bubbles={a.bubbles.map((b) => b.text)}
                      shown={shownOf(i, a.bubbles.length)}
                      block={blocks[i] ?? null}
                      tools={role.tools}
                    />
                  </div>
                );
              })}
              {closing ? <MateTurn roleId={role.id} phone={phone} bubbles={[GOODBYE]} shown={1} pose="happy" /> : null}
            </div>

            {done ? (
              <div className="career-chat__end" data-hub="career-end">
                <Button variant="primary" ref={meetRef} onClick={onMeetAnother} data-hub="career-meet">
                  Meet another career
                </Button>
                <Button variant="secondary" onClick={startOver} data-hub="career-start-over">
                  Start over
                </Button>
              </div>
            ) : (
              <div className="career-chips" role="group" aria-labelledby="career-ask" data-hub="career-chips">
                <p className="career-chat__label" id="career-ask">
                  Ask {mateCalled}
                </p>
                <div className="career-chips__row">
                  {left.map((i) => (
                    <button
                      key={i}
                      ref={(el) => {
                        if (el) chips.current.set(i, el);
                        else chips.current.delete(i);
                      }}
                      type="button"
                      className="career-chip"
                      onClick={() => ask(i)}
                      data-hub="career-chip"
                      data-q={i}
                    >
                      {script[i]?.q}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="career-chat__noscript" data-hub="career-noscript">
            <p className="career-chat__about">{role.about}</p>
            <GoLink onClick={() => jumpTo('career-opportunities')}>See who hires in Vacancies</GoLink>
          </div>
        )}
      </div>
    </section>
  );
}

// ── The tab ────────────────────────────────────────────────────────────────────────────────────────────────────────

/**
 * The Careers tab. Desktop: the shelf over the conversation with the picked career (the default role until one is
 * picked). Phone: the shelf, and a picked career opens its own screen with "All careers" to go back.
 */
export function Careers({
  role,
  picked,
  onPick,
}: {
  /** the career the conversation is with */
  role: CareerRole;
  /** a career was named in the URL (?role=): on a phone, its conversation shows instead of the shelf */
  picked: boolean;
  onPick: (id: string | null) => void;
}) {
  const data = useCareerData();
  const phone = useMediaQuery(BREAKPOINTS.mobile);
  const shelfRef = useRef<HTMLDivElement>(null);
  const focusShelf = () => {
    const el = shelfRef.current?.querySelector<HTMLElement>('[tabindex="0"]');
    el?.focus({ preventScroll: true });
    shelfRef.current?.scrollIntoView({ behavior: scrollMotion(), block: 'start' });
  };
  // Back on the shelf from a career's own screen (phone), by "All careers" or the system Back, the keyboard lands on
  // the career just left.
  const shown = useRef<string | null>(null);
  if (picked) shown.current = role.id;
  const wasPicked = useRef(picked);
  const back = () => onPick(null);
  useEffect(() => {
    const left = wasPicked.current && !picked;
    wasPicked.current = picked;
    if (left && phone) {
      const links = shelfRef.current?.querySelectorAll<HTMLAnchorElement>('a[data-role-id]');
      Array.from(links ?? [])
        .find((link) => link.dataset.roleId === shown.current)
        ?.focus();
    }
  }, [picked, phone]);

  if (phone && picked) {
    return (
      <div className="career-careers" data-hub="career-careers">
        <CareerChat key={role.id} role={role} phone onBack={back} onMeetAnother={back} />
      </div>
    );
  }
  return (
    <div className="career-careers" data-hub="career-careers">
      <CareerShelf
        roles={data.roles}
        current={phone ? null : role.id}
        start={picked ? role.id : (shown.current ?? role.id)}
        onPick={onPick}
        shelfRef={shelfRef}
        phone={phone}
      />
      {phone ? null : <CareerChat key={role.id} role={role} phone={false} onBack={back} onMeetAnother={focusShelf} />}
    </div>
  );
}
