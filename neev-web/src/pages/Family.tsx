import { useEffect, useState } from 'react';
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Card, ErrorNote, errText } from '@/components/app/AdmissionWidgets';
import { Button } from '@/components/ui/Button';
import { api, type StudentSummary } from '@/lib/api';
import { useAccess } from '@/lib/access';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { StudentSummaryView } from '@/pages/app/Admission';

type Child = { student_id: string; name: string; linked_at: string };

/** Parent view: needs a login, not a plan of its own (the child's plan covers it). Read-only. */
export default function Family() {
  const { t, lang } = useLanguage();
  const { signedIn } = useAccess();
  const location = useLocation();
  const [params] = useSearchParams();
  const [code, setCode] = useState((params.get('code') || '').toUpperCase());
  const [children, setChildren] = useState<Child[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [summary, setSummary] = useState<StudentSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const loadChildren = () =>
    api
      .familyChildren()
      .then((c) => {
        setChildren(c);
        if (c.length && !sel) setSel(c[0].student_id);
      })
      .catch((e) => setErr(errText(e)));

  useEffect(() => {
    if (signedIn) loadChildren();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signedIn]);
  useEffect(() => {
    if (!sel) return;
    setSummary(null);
    setErr(null);
    api.familyChild(sel).then(setSummary).catch((e) => setErr(errText(e)));
  }, [sel]);

  if (!signedIn) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;

  return (
    <div className="min-h-screen bg-paper px-4 py-6 text-ink sm:px-8">
      <header className="mx-auto flex max-w-content items-center justify-between">
        <Link to="/"><Logo /></Link>
        <LanguageSwitcher />
      </header>
      <main className="mx-auto mt-8 flex max-w-[960px] flex-col gap-4">
        <h1 className="font-display text-m-h2 text-ink-2">{t('fam.parentTitle')}</h1>
        <p className="text-body-m text-muted">{t('fam.parentSub')}</p>
        <Card>
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setErr(null);
              try {
                const r = await api.familyLink(code.trim());
                setCode('');
                setSel(r.student_id);
                await loadChildren();
              } catch (x) {
                setErr(errText(x));
              } finally {
                setBusy(false);
              }
            }}
          >
            <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-label-s text-muted">
              {t('fam.enterCode')}
              <input
                className="h-11 rounded-12 border border-line bg-white px-3 font-mono text-body-m uppercase tracking-[0.2em] outline-none focus:border-ink"
                value={code}
                maxLength={16}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
              />
            </label>
            <Button type="submit" variant="dark" size="M" loading={busy} disabled={code.trim().length < 4}>{t('fam.link')}</Button>
          </form>
        </Card>
        <ErrorNote msg={err} />
        {children && children.length === 0 && <p className="text-body-s text-muted">{t('fam.noChildren')}</p>}
        {children && children.length > 1 && (
          <div className="flex flex-wrap gap-2">
            {children.map((c) => (
              <button key={c.student_id} type="button" onClick={() => setSel(c.student_id)} className={`rounded-pill border px-4 py-2 text-label-m ${sel === c.student_id ? 'border-ink bg-ink text-paper' : 'border-line bg-white'}`}>
                {c.name}
              </button>
            ))}
          </div>
        )}
        {summary && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-h4 text-ink" data-testid="child-name">{summary.name}</h2>
              <Button variant="outline" size="M" onClick={() => api.familyReport(summary.student_id, lang).catch((e) => setErr(errText(e)))}>
                {t('fam.report')}
              </Button>
            </div>
            <StudentSummaryView s={summary} />
          </>
        )}
      </main>
    </div>
  );
}
