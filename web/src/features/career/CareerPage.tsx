import { useCallback, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import type { CareerDoc } from '../../api/types';
import { BREAKPOINTS, useMediaQuery, useQueryParam, useSetQueryParams } from '../../state';
import { Button, EmptyState, glyph, Icon, Page, PageHeader, Panel, QueryError, Skeleton } from '../../ui';
import { useAuth } from '../../auth';
import { AfterDsba } from './AfterDsba';
import { Postgraduates } from './Postgraduates';
import { useCareer } from './api';
import { Careers } from './Careers';
import { Certificates } from './Certificates';
import { CareerContext } from './context';
import { CareerPartPanel, CareerSections, type CareerPart } from './CareerSections';
import { CvRater } from './CvRater';
import { ElectivesLink } from './ElectivesLink';
import { SHOW_PART_EVENT, jumpTo, type ShowPart } from './lib/jump';
import { Opportunities } from './Opportunities';
import './CareerPage.css';

const TITLE = 'Career Navigator';

export function CareerBody({ data }: { data: CareerDoc }) {
  const { featureOn } = useAuth();
  const phone = useMediaQuery(BREAKPOINTS.mobile);
  // ?role= names the career on the Careers tab; without it, the page's default role (desktop) or the shelf (phone).
  const [roleParam, setRoleParam] = useQueryParam('role');
  const role =
    data.roles.find((r) => r.id === roleParam) ?? data.roles.find((r) => r.id === data.defaultRoleId) ?? data.roles[0];
  const parts: CareerPart[] = [
    ...(role ? [{ id: 'careers', label: 'Careers' }] : []),
    { id: 'vacancies', label: 'Vacancies' },
    ...(data.certs.length ? [{ id: 'certificates', label: 'Certificates' }] : []),
    ...(data.checklist.length ? [{ id: 'before', label: 'Before you apply' }] : []),
    ...(featureOn('career.cv') && data.roles.length ? [{ id: 'cv', label: 'Rate my CV' }] : []),
    ...(data.furtherStudy ? [{ id: 'postgrad', label: 'Postgraduates' }] : []),
  ];
  const home = parts[0]?.id ?? 'vacancies';
  const [partParam, setPart] = useQueryParam('part');
  const part = parts.some((p) => p.id === partParam) ? (partParam as string) : home;
  // The skills of each career are in its conversation now: an old link to ?part=skills opens Careers, keeping ?role=.
  const setParams = useSetQueryParams();
  useEffect(() => {
    if (partParam === 'skills') setParams({ part: null }, { replace: true });
  }, [partParam, setParams]);
  // A desktop swaps the career in place. A phone opens it on a screen of its own, as a new history entry, so the
  // system Back returns to the shelf; "All careers" goes back the same way when the shelf opened it.
  const navigate = useNavigate();
  const location = useLocation();
  const fromShelf = (location.state as { careerShelf?: boolean } | null)?.careerShelf === true;
  const pickRole = useCallback(
    (id: string | null) => {
      if (!phone) {
        setRoleParam(id, { replace: true });
        return;
      }
      window.scrollTo({ top: 0 });
      if (id === null && fromShelf) navigate(-1);
      else if (id === null) setRoleParam(null, { replace: true });
      else {
        const search = new URLSearchParams(location.search);
        search.set('role', id);
        navigate({ search: `?${search.toString()}` }, { state: { careerShelf: true } });
      }
    },
    [setRoleParam, phone, fromShelf, navigate, location.search],
  );
  // On a phone, a career's conversation is a screen of its own: no page title or tabs above it.
  const ownScreen = phone && part === 'careers' && roleParam !== null && role !== undefined;

  const show = useCallback(
    (id: string) => {
      setPart(id === home ? null : id, { replace: true });
      // A part starts at its top, under the tabs.
      window.scrollTo({ top: 0 });
    },
    [setPart, home],
  );
  // A button in one part that points at something in another (a certificate from a skill) asks for that part, and
  // the jump happens once the part has rendered.
  const pending = useRef<ShowPart | null>(null);
  useEffect(() => {
    const onAsk = (e: Event) => {
      const ask = (e as CustomEvent<ShowPart>).detail;
      pending.current = ask;
      setPart(ask.part === home ? null : ask.part, { replace: true });
    };
    window.addEventListener(SHOW_PART_EVENT, onAsk);
    return () => window.removeEventListener(SHOW_PART_EVENT, onAsk);
  }, [setPart, home]);
  useEffect(() => {
    const ask = pending.current;
    if (ask?.part !== part) return;
    pending.current = null;
    jumpTo(ask.id, ask);
  }, [part]);

  return (
    <CareerContext.Provider value={data}>
      {ownScreen ? null : (
        <>
          <PageHeader section="tools" title={TITLE} description={data.intro} />
          <CareerSections parts={parts} current={part} onSelect={show} />
        </>
      )}
      {role ? (
        <CareerPartPanel id="careers" current={part}>
          <Careers role={role} picked={roleParam !== null} onPick={pickRole} />
        </CareerPartPanel>
      ) : null}
      <CareerPartPanel id="vacancies" current={part}>
        <Opportunities />
      </CareerPartPanel>
      <CareerPartPanel id="certificates" current={part}>
        <Certificates />
        {Object.values(data.chosen).includes('elective') ? <ElectivesLink /> : null}
      </CareerPartPanel>
      <CareerPartPanel id="before" current={part}>
        <AfterDsba />
      </CareerPartPanel>
      {parts.some((p) => p.id === 'cv') ? (
        <CareerPartPanel id="cv" current={part}>
          <CvRater />
        </CareerPartPanel>
      ) : null}
      <CareerPartPanel id="postgrad" current={part}>
        <Postgraduates />
      </CareerPartPanel>
    </CareerContext.Provider>
  );
}

function CareerSkeleton() {
  return (
    <div aria-busy="true">
      <span className="visually-hidden">Loading Career Navigator</span>
      <div className="career-skeleton" aria-hidden="true">
        <Skeleton height={40} width="60%" />
        <div className="career-skeleton__grid">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} height={260} radius={16} />
          ))}
        </div>
      </div>
    </div>
  );
}

/**
 * Career Navigator, one part at a time under its tabs: the careers (each with a character that answers students'
 * questions), the vacancies (employers, searched and filtered), the certificates, what to have ready before applying,
 * Rate my CV, and master's courses and scholarships for postgraduates.
 * URL state: ?part= the tab (vacancies, certificates, before, cv, postgrad; Careers when absent), ?role= the career on
 * the Careers tab, ?q=, ?type=, ?track=, ?sector=, ?sort= and ?all=1 for the vacancies.
 */
export default function CareerPage() {
  const q = useCareer();
  return (
    <Page width="wide" className="career-page" data-section="tools">
      {q.isPending ? (
        <>
          <PageHeader section="tools" title={TITLE} />
          <CareerSkeleton />
        </>
      ) : q.isError ? (
        <>
          <PageHeader section="tools" title={TITLE} />
          <QueryError
            error={q.error}
            title="Career Navigator didn’t load"
            onRetry={() => void q.refetch()}
            retrying={q.isFetching}
          />
        </>
      ) : q.data ? (
        <CareerBody data={q.data} />
      ) : (
        <>
          <PageHeader section="tools" title={TITLE} />
          <Panel padding="none">
            <EmptyState
              icon={<Icon glyph={glyph.career} />}
              title="Career Navigator is being set up"
              body="Employers, certificates and the skills behind each role will show here soon."
              action={<Button to="/">Back to Home</Button>}
            />
          </Panel>
        </>
      )}
    </Page>
  );
}
