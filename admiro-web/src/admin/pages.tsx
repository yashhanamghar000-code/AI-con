/** Admin pages except Users (see users.tsx) and My account (in AdminApp.tsx). */
import { useState } from 'react';
import { adminApi, type AnnouncementRow, type FeatureRow, type I18n } from './adminApi';
import { Badge, Btn, Card, DayBars, ErrorBox, fmtDate, Input, Loading, Modal, Notice, PageTitle, Pager, Select, Stat, TextArea, Toggle, useLoad } from './ui';

const LANGS: { key: keyof I18n; label: string }[] = [
  { key: 'en', label: 'English' },
  { key: 'mr', label: 'मराठी' },
  { key: 'hi', label: 'हिन्दी' },
];

const num = (n: number | undefined | null) => (n ?? 0).toLocaleString('en-IN');

function Table({ head, rows, empty = 'Nothing here yet.' }: { head: string[]; rows: React.ReactNode[][]; empty?: string }) {
  if (!rows.length) return <p className="text-body-s text-muted">{empty}</p>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[520px] text-left text-body-s">
        <thead>
          <tr className="border-b border-line text-body-xs uppercase text-muted">
            {head.map((h) => <th key={h} className="py-2 pr-3 font-semibold">{h}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line/60 align-top last:border-0">
              {r.map((c, j) => <td key={j} className="py-2 pr-3">{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* --------------------------------------------------------------- Overview */
export function OverviewPage() {
  const [days, setDays] = useState(14);
  const { data, error, loading, reload } = useLoad(() => adminApi.overview(days), [days]);
  return (
    <div>
      <PageTitle
        title="Overview"
        sub="Live numbers from the Admiro database. Nothing here is estimated."
        action={
          <div className="flex items-center gap-2">
            <Select aria-label="Days" value={String(days)} onChange={(e) => setDays(Number(e.target.value))}
              options={[7, 14, 30, 90].map((d) => ({ value: String(d), label: `Last ${d} days` }))} />
            <Btn tone="light" onClick={reload}>Refresh</Btn>
          </div>
        }
      />
      <ErrorBox msg={error} />
      {loading && !data && <Loading />}
      {data && (
        <div className="flex flex-col gap-5">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Users" value={num(data.users_total)} hint={Object.entries(data.users_by_role).map(([k, v]) => `${k} ${v}`).join(' · ')} />
            <Stat label="Active today" value={num(data.active_1d)} hint={`${num(data.active_7d)} in 7 days`} />
            <Stat label="Questions" value={num(data.questions_total)} hint="All time" />
            <Stat label="Answer feedback" value={`👍 ${num(data.feedback.up)} · 👎 ${num(data.feedback.down)}`} tone={data.feedback.down > data.feedback.up ? 'bad' : undefined} />
          </div>
          <div className="grid gap-5 md:grid-cols-2">
            <Card title="Sign-ups"><DayBars data={data.signups_per_day} days={data.days} label="New accounts" /></Card>
            <Card title="Questions asked"><DayBars data={data.questions_per_day} days={data.days} label="Questions" /></Card>
          </div>
          <div className="grid gap-5 md:grid-cols-3">
            <Card title="Account status">
              <KeyCounts data={data.users_by_status} />
            </Card>
            <Card title="Sign-in method">
              <KeyCounts data={data.users_by_provider} />
            </Card>
            <Card title={`Answers (${data.days} days)`}>
              <KeyCounts data={data.answers_by_status} />
            </Card>
          </div>
          <Card title={`Tool use (${data.days} days)`}>
            <KeyCounts data={data.tool_usage} empty="No tool use recorded yet." />
          </Card>
          <Card title={`Speed since last restart (slow = over ${data.slow_threshold_ms} ms)`}>
            <Table
              head={['Route', 'Requests', 'Median', '95%', 'Max', 'Slow']}
              rows={Object.entries(data.latency.routes || {}).sort((a, b) => b[1].samples - a[1].samples).slice(0, 20)
                .map(([route, r]) => [<code key="r" className="text-body-xs">{route}</code>, num(r.samples), `${r.p50_ms} ms`, `${r.p95_ms} ms`, `${r.max_ms} ms`,
                  r.slow ? <Badge key="s" tone="warn">{r.slow}</Badge> : '0'])}
              empty="No requests measured since the server started."
            />
          </Card>
          <Card title="System">
            <div className="grid gap-2 text-body-s sm:grid-cols-2">
              <p>Version: <b>{data.system.version}</b></p>
              <p>Environment: <b>{data.system.environment}</b></p>
              <p>Database: <b>{data.system.database}</b> (schema v{data.system.schema_version})</p>
              <p>Chat engine: {data.system.chat_engine_loaded ? <Badge tone="good">loaded</Badge> : <Badge tone="warn">loads on first question</Badge>}</p>
              {data.latency.uptime_seconds !== undefined && <p>Up for: <b>{Math.round(data.latency.uptime_seconds / 60)} min</b></p>}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

function KeyCounts({ data, empty = 'None yet.' }: { data: Record<string, number>; empty?: string }) {
  const entries = Object.entries(data || {}).sort((a, b) => b[1] - a[1]);
  if (!entries.length) return <p className="text-body-s text-muted">{empty}</p>;
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <ul className="flex flex-col gap-2">
      {entries.map(([k, v]) => (
        <li key={k} className="text-body-s">
          <div className="flex justify-between"><span>{k.replace(/_/g, ' ')}</span><b>{num(v)}</b></div>
          <div className="mt-1 h-1.5 rounded-pill bg-paper-2"><div className="h-1.5 rounded-pill bg-iris" style={{ width: `${(v / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

/* --------------------------------------------------------------- Features */
export function FeaturesPage() {
  const { data, error, loading, setData } = useLoad(() => adminApi.features());
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState('');

  async function flip(f: FeatureRow, platform: 'web' | 'app', value: boolean) {
    setErr(''); setBusy(`${f.key}.${platform}`);
    try {
      const r = await adminApi.setFeatures({ [f.key]: { [platform]: value } });
      setData((d) => (d ? { ...d, features: r.features } : d));
    } catch (x) { setErr((x as Error).message); } finally { setBusy(''); }
  }

  return (
    <div>
      <PageTitle title="Feature switches" sub="Turn a feature off on the website, the mobile app, or both. It changes within a minute for everyone: the button hides and the server refuses the request." />
      <ErrorBox msg={error || err} />
      {loading && !data && <Loading />}
      {data && (
        <Card>
          <Table
            head={['Feature', 'Website', 'Mobile app']}
            rows={data.features.map((f) => [
              <span key="l" className="font-semibold">{f.label}<span className="block text-body-xs font-normal text-muted">{f.key}</span></span>,
              <Toggle key="w" on={f.web} label={`${f.label} on website`} disabled={busy === `${f.key}.web`} onChange={(v) => flip(f, 'web', v)} />,
              <Toggle key="a" on={f.app} label={`${f.label} in app`} disabled={busy === `${f.key}.app`} onChange={(v) => flip(f, 'app', v)} />,
            ])}
          />
          {data.updated_at && <p className="mt-3 text-body-xs text-muted">Last change {fmtDate(data.updated_at)}{data.updated_by ? ` by ${data.updated_by}` : ''}</p>}
        </Card>
      )}
    </div>
  );
}

/* ------------------------------------------------------------ Maintenance */
export function MaintenancePage() {
  const { data, error, loading, reload } = useLoad(() => adminApi.maintenance());
  const [msg, setMsg] = useState<I18n | null>(null);
  const [ver, setVer] = useState<Record<string, string> | null>(null);
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');
  const [confirm, setConfirm] = useState(false);
  const message = msg ?? data?.message ?? {};
  const version = ver ?? data?.app_version ?? { min_version: '', latest_version: '', store_url_android: '', store_url_ios: '' };

  async function save(enabled: boolean) {
    setErr(''); setOk('');
    try {
      await adminApi.setMaintenance(enabled, message);
      setConfirm(false);
      setOk(enabled ? 'The app is now stopped for students. Admins can still use this panel.' : 'The app is running again.');
      reload();
    } catch (x) { setErr((x as Error).message); }
  }

  return (
    <div>
      <PageTitle title="Stop app / versions" sub="Maintenance mode stops the website and the mobile app for students and shows your message. This panel, health checks and staff accounts keep working." />
      <ErrorBox msg={error || err} />
      <Notice msg={ok} />
      {loading && !data && <Loading />}
      {data && (
        <div className="mt-3 flex flex-col gap-5">
          <Card title="Maintenance mode" action={data.enabled ? <Badge tone="bad">App stopped</Badge> : <Badge tone="good">App running</Badge>}>
            <div className="grid gap-3 md:grid-cols-3">
              {LANGS.map((l) => (
                <TextArea key={l.key} label={`Message (${l.label})`} rows={3} maxLength={300} value={message[l.key] || ''}
                  onChange={(e) => setMsg({ ...message, [l.key]: e.target.value })} />
              ))}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {data.enabled ? (
                <>
                  <Btn tone="volt" onClick={() => save(false)}>Start the app again</Btn>
                  <Btn tone="light" onClick={() => save(true)}>Save message</Btn>
                </>
              ) : (
                <Btn tone="danger" onClick={() => setConfirm(true)}>Stop the app…</Btn>
              )}
            </div>
            {data.updated_at && <p className="mt-3 text-body-xs text-muted">Last change {fmtDate(data.updated_at)}{data.updated_by ? ` by ${data.updated_by}` : ''}</p>}
          </Card>
          <Card title="Mobile app versions">
            <p className="mb-3 text-body-s text-muted">Phones running a version below the minimum see an "Update Admiro" screen. Leave empty to not force updates.</p>
            <div className="grid gap-3 md:grid-cols-2">
              <Input label="Minimum version (e.g. 1.2.0)" value={version.min_version} onChange={(e) => setVer({ ...version, min_version: e.target.value })} />
              <Input label="Latest version" value={version.latest_version} onChange={(e) => setVer({ ...version, latest_version: e.target.value })} />
              <Input label="Play Store link" value={version.store_url_android} onChange={(e) => setVer({ ...version, store_url_android: e.target.value })} />
              <Input label="App Store link" value={version.store_url_ios} onChange={(e) => setVer({ ...version, store_url_ios: e.target.value })} />
            </div>
            <Btn className="mt-4" onClick={async () => {
              setErr(''); setOk('');
              try { await adminApi.setAppVersion(version); setOk('App version settings saved.'); setVer(null); reload(); } catch (x) { setErr((x as Error).message); }
            }}>Save versions</Btn>
          </Card>
        </div>
      )}
      {confirm && (
        <Modal title="Stop Admiro for all students?" onClose={() => setConfirm(false)}>
          <p className="text-body-s">Students on the website and the app will see your message and cannot ask questions or use tools until you start the app again.</p>
          <div className="mt-4 flex gap-2">
            <Btn tone="danger" onClick={() => save(true)}>Yes, stop the app</Btn>
            <Btn tone="light" onClick={() => setConfirm(false)}>Cancel</Btn>
          </div>
        </Modal>
      )}
    </div>
  );
}

/* ---------------------------------------------------------- Announcements */
const EMPTY_ANN = { title: {} as I18n, body: {} as I18n, level: 'info', audience: 'all', starts_at: '', ends_at: '' };

export function AnnouncementsPage() {
  const { data, error, loading, reload } = useLoad(() => adminApi.announcements());
  const [form, setForm] = useState(EMPTY_ANN);
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');

  const toIso = (v: string) => (v ? new Date(v).toISOString() : undefined);

  return (
    <div>
      <PageTitle title="Announcements" sub="A banner at the top of the website and app. Write it in all three languages; students see the one that matches their language (English if empty)." />
      <ErrorBox msg={error || err} />
      <Notice msg={ok} />
      <Card title="New announcement" className="mt-3">
        <form className="flex flex-col gap-3" onSubmit={async (e) => {
          e.preventDefault(); setErr(''); setOk('');
          try {
            await adminApi.createAnnouncement({ title: form.title, body: form.body, level: form.level, audience: form.audience,
              starts_at: toIso(form.starts_at), ends_at: toIso(form.ends_at) });
            setForm(EMPTY_ANN); setOk('Announcement published.'); reload();
          } catch (x) { setErr((x as Error).message); }
        }}>
          <div className="grid gap-3 md:grid-cols-3">
            {LANGS.map((l) => (
              <div key={l.key} className="flex flex-col gap-2">
                <Input label={`Title (${l.label})`} maxLength={120} required={l.key === 'en'} value={form.title[l.key] || ''}
                  onChange={(e) => setForm({ ...form, title: { ...form.title, [l.key]: e.target.value } })} />
                <TextArea label={`Text (${l.label})`} rows={3} maxLength={500} value={form.body[l.key] || ''}
                  onChange={(e) => setForm({ ...form, body: { ...form.body, [l.key]: e.target.value } })} />
              </div>
            ))}
          </div>
          <div className="grid gap-3 md:grid-cols-4">
            <Select label="Type" value={form.level} onChange={(e) => setForm({ ...form, level: e.target.value })}
              options={[{ value: 'info', label: 'Info' }, { value: 'warning', label: 'Warning' }, { value: 'success', label: 'Good news' }]} />
            <Select label="Who sees it" value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })}
              options={[{ value: 'all', label: 'Everyone' }, { value: 'students', label: 'Students' }, { value: 'parents', label: 'Parents' },
                { value: 'web', label: 'Website only' }, { value: 'app', label: 'Mobile app only' }]} />
            <Input label="Starts (optional)" type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />
            <Input label="Ends (optional)" type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} />
          </div>
          <Btn type="submit" className="self-start">Publish</Btn>
        </form>
      </Card>
      <Card title="All announcements" className="mt-5">
        {loading && !data && <Loading />}
        {data && (
          <Table
            head={['Title', 'Type', 'Who', 'When', 'Shown', '']}
            rows={data.announcements.map((a: AnnouncementRow) => [
              <span key="t"><b>{a.title.en}</b><span className="block text-body-xs text-muted">{a.body.en}</span></span>,
              <Badge key="l" tone={a.level === 'warning' ? 'warn' : a.level === 'success' ? 'good' : 'info'}>{a.level}</Badge>,
              a.audience,
              <span key="w" className="text-body-xs">{a.starts_at ? fmtDate(a.starts_at) : 'now'} → {a.ends_at ? fmtDate(a.ends_at) : 'no end'}</span>,
              <Toggle key="s" on={a.active} label="Shown" onChange={async (v) => {
                try { await adminApi.setAnnouncementActive(a.id, v); reload(); } catch (x) { setErr((x as Error).message); }
              }} />,
              <Btn key="d" tone="light" onClick={async () => {
                if (!window.confirm('Delete this announcement?')) return;
                try { await adminApi.deleteAnnouncement(a.id); reload(); } catch (x) { setErr((x as Error).message); }
              }}>Delete</Btn>,
            ])}
            empty="No announcements yet."
          />
        )}
      </Card>
    </div>
  );
}

/* ----------------------------------------------------------------- Quality */
export function QualityPage() {
  const { data, error, loading, reload } = useLoad(() => adminApi.quality());
  const [open, setOpen] = useState<{ query: string; answer: string; comment: string } | null>(null);
  return (
    <div>
      <PageTitle title="Chat quality" sub="Answers students marked 👎, questions the bot could not answer, safety filter hits and test-set results." action={<Btn tone="light" onClick={reload}>Refresh</Btn>} />
      <ErrorBox msg={error} />
      {loading && !data && <Loading />}
      {data && (
        <div className="flex flex-col gap-5">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Helpful 👍" value={num(data.feedback_counts.up)} tone="good" />
            <Stat label="Not helpful 👎" value={num(data.feedback_counts.down)} tone={data.feedback_counts.down ? 'bad' : undefined} />
            <Stat label="Not answered" value={num(data.unanswered.length)} hint="Latest 50" />
            <Stat label="Safety filter hits" value={num(Object.values(data.guardrail_hits_since_restart).reduce((a, b) => a + b, 0))} hint="Since restart" />
          </div>
          <Card title="Answers marked not helpful">
            <Table
              head={['When', 'Question', 'Comment', 'Lang', '']}
              rows={data.bad_answers.map((b) => [
                <span key="w" className="whitespace-nowrap text-body-xs">{fmtDate(b.created_at)}</span>,
                <span key="q" className="line-clamp-2">{b.query}</span>,
                b.comment || '—', b.language,
                <Btn key="o" tone="light" onClick={() => setOpen(b)}>Open</Btn>,
              ])}
              empty="No 👎 feedback yet."
            />
          </Card>
          <Card title="Questions without a full answer">
            <Table
              head={['When', 'Question', 'Result']}
              rows={data.unanswered.map((u) => [
                <span key="w" className="whitespace-nowrap text-body-xs">{fmtDate(u.created_at)}</span>,
                u.question || '—', <Badge key="s" tone="warn">{u.status}</Badge>,
              ])}
              empty="Every recent question got an answer."
            />
          </Card>
          <div className="grid gap-5 md:grid-cols-2">
            <Card title="Safety filter hits (since restart)"><KeyCounts data={data.guardrail_hits_since_restart} empty="No hits since the server started." /></Card>
            <Card title="Test set runs">
              <Table head={['Run', 'When', 'Passed', 'Score']}
                rows={data.test_set.map((t) => [t.name, <span key="w" className="text-body-xs">{fmtDate(t.when)}</span>, `${t.passed}/${t.total}`, t.score ?? '—'])}
                empty="No test-set results found on the server." />
            </Card>
          </div>
        </div>
      )}
      {open && (
        <Modal title="Answer marked not helpful" onClose={() => setOpen(null)}>
          <p className="text-body-xs uppercase text-muted">Question</p>
          <p className="mb-3 text-body-s">{open.query}</p>
          <p className="text-body-xs uppercase text-muted">Answer</p>
          <p className="mb-3 whitespace-pre-wrap text-body-s">{open.answer}</p>
          {open.comment && <><p className="text-body-xs uppercase text-muted">Student comment</p><p className="text-body-s">{open.comment}</p></>}
        </Modal>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------- Data */
export function DataPage() {
  const { data, error, loading, reload } = useLoad(() => adminApi.data());
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  return (
    <div>
      <PageTitle title="Data status" sub="Which official CET Cell cutoff years and data files the server has, and when they last changed." action={<Btn tone="light" onClick={reload}>Refresh</Btn>} />
      <ErrorBox msg={error || err} />
      <Notice msg={msg} />
      {loading && !data && <Loading />}
      {data && (
        <div className="mt-3 flex flex-col gap-5">
          <Card title="Cutoff years">
            <Table head={['Year', 'Colleges', 'Last updated']}
              rows={data.cutoff_years.map((y) => [<b key="y">{y.year}</b>, num(y.colleges), fmtDate(y.updated_at)])}
              empty="No cutoff data found on the server." />
          </Card>
          <Card title="Data files">
            <Table head={['Name', 'File', 'Size', 'Updated']}
              rows={data.files.map((f) => [f.name, <code key="f" className="text-body-xs">{f.file}</code>,
                f.missing ? <Badge key="m" tone="bad">missing</Badge> : `${f.size_kb} KB`, fmtDate(f.updated_at)])} />
          </Card>
          <Card title="Cache" action={<Btn tone="light" onClick={async () => {
            if (!window.confirm('Clear the answer cache? The next questions will be a little slower.')) return;
            setErr(''); setMsg('');
            try { const r = await adminApi.clearCache(); setMsg(r.removed === null ? 'Cache cleared.' : `Cache cleared (${r.removed} entries).`); reload(); }
            catch (x) { setErr((x as Error).message); }
          }}>Clear cache</Btn>}>
            <pre className="overflow-x-auto rounded-12 bg-paper p-3 text-body-xs">{JSON.stringify(data.cache, null, 2)}</pre>
          </Card>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------- Audit */
export function AuditPage() {
  const [f, setF] = useState({ event: '', prefix: '', user_id: '' });
  const [applied, setApplied] = useState(f);
  const [page, setPage] = useState(1);
  const { data, error, loading } = useLoad(() => adminApi.audit({ ...applied, page }), [applied, page]);
  return (
    <div>
      <PageTitle title="Audit log" sub="Every login, admin action and account change, newest first." />
      <Card className="mb-4">
        <form className="grid gap-3 md:grid-cols-4" onSubmit={(e) => { e.preventDefault(); setPage(1); setApplied(f); }}>
          <Select label="Kind" value={f.prefix} onChange={(e) => setF({ ...f, prefix: e.target.value })}
            options={[{ value: '', label: 'All' }, { value: 'admin_', label: 'Admin actions' }, { value: 'login', label: 'Student logins' },
              { value: 'google', label: 'Google sign-in' }, { value: 'account', label: 'Account changes' }]} />
          <Input label="Exact event" placeholder="e.g. admin_user_banned" value={f.event} onChange={(e) => setF({ ...f, event: e.target.value })} />
          <Input label="User or admin id" value={f.user_id} onChange={(e) => setF({ ...f, user_id: e.target.value })} />
          <Btn type="submit" className="self-end">Filter</Btn>
        </form>
      </Card>
      <ErrorBox msg={error} />
      <Card>
        {loading && !data ? <Loading /> : data && (
          <>
            <Table head={['When', 'Event', 'Who', 'IP', 'Detail']}
              rows={data.events.map((ev) => [
                <span key="w" className="whitespace-nowrap text-body-xs">{fmtDate(ev.created_at)}</span>,
                <Badge key="e" tone={ev.event.startsWith('admin_') ? 'info' : ev.event.includes('fail') || ev.event.includes('block') ? 'warn' : 'neutral'}>{ev.event}</Badge>,
                <code key="u" className="text-body-xs">{ev.user_id || '—'}</code>, ev.ip || '—',
                <span key="d" className="break-all text-body-xs">{ev.detail || ''}</span>,
              ])}
              empty="No events match." />
            <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
          </>
        )}
      </Card>
    </div>
  );
}

/* -------------------------------------------------------------------- Team */
export function TeamPage() {
  const { data, error, loading, reload } = useLoad(() => adminApi.team());
  const [form, setForm] = useState({ username: '', name: '', role: 'support', password: '' });
  const [reset, setReset] = useState<{ id: string; username: string } | null>(null);
  const [newPass, setNewPass] = useState('');
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');

  async function update(id: string, body: Parameters<typeof adminApi.updateMember>[1], done: string) {
    setErr(''); setOk('');
    try { await adminApi.updateMember(id, body); setOk(done); reload(); } catch (x) { setErr((x as Error).message); }
  }

  return (
    <div>
      <PageTitle title="Admin team" sub="Give teammates their own login with limited rights. Only the super admin can manage the team." />
      {data && !data.team_enabled && (
        <p className="mb-3 rounded-12 bg-volt/25 p-3 text-body-s text-ink">
          Team logins are <b>off</b>: only the admin email set on the server can log in. To allow the logins below,
          set <code>ADMIN_TEAM_ENABLED=true</code> on the server and restart.
        </p>
      )}
      <ErrorBox msg={error || err} />
      <Notice msg={ok} />
      {data && (
        <Card title="What each role can do" className="mt-3">
          <div className="grid gap-3 md:grid-cols-3">
            {(['support', 'content', 'viewer'] as const).map((r) => (
              <div key={r} className="rounded-14 bg-paper p-3">
                <p className="font-semibold capitalize">{r}</p>
                <p className="text-body-xs text-muted">{(data.roles[r] || []).join(', ')}</p>
              </div>
            ))}
          </div>
        </Card>
      )}
      {data?.team_enabled && <Card title="Add a teammate" className="mt-5">
        <form className="grid gap-3 md:grid-cols-5" onSubmit={async (e) => {
          e.preventDefault(); setErr(''); setOk('');
          try { await adminApi.createMember(form); setForm({ username: '', name: '', role: 'support', password: '' }); setOk('Teammate added. Share the password with them privately; they will set up two-step login on first login.'); reload(); }
          catch (x) { setErr((x as Error).message); }
        }}>
          <Input label="Username" required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
          <Input label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Select label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}
            options={[{ value: 'support', label: 'Support' }, { value: 'content', label: 'Content' }, { value: 'viewer', label: 'Viewer' }]} />
          <Input label="First password (10+)" type="password" autoComplete="new-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <Btn type="submit" className="self-end">Add</Btn>
        </form>
      </Card>}
      <Card title="Team" className="mt-5">
        {loading && !data ? <Loading /> : data && (
          <Table head={['Admin', 'Role', 'Status', '2-step', 'Last login', '']}
            rows={data.admins.map((a) => {
              const isSuper = a.role === 'super';
              return [
                <span key="n"><b>{a.username}</b><span className="block text-body-xs text-muted">{a.name}</span></span>,
                isSuper ? <Badge key="r" tone="info">super</Badge> : (
                  <Select key="r" aria-label="Role" value={a.role} onChange={(e) => update(a.id, { role: e.target.value }, `${a.username} is now ${e.target.value}.`)}
                    options={[{ value: 'support', label: 'Support' }, { value: 'content', label: 'Content' }, { value: 'viewer', label: 'Viewer' }]} />
                ),
                <Badge key="s" tone={a.status === 'active' ? 'good' : 'bad'}>{a.status}</Badge>,
                a.two_factor ? <Badge key="t" tone="good">on</Badge> : <Badge key="t" tone="warn">off</Badge>,
                <span key="l" className="text-body-xs">{fmtDate(a.last_login_at)}</span>,
                isSuper ? <span key="x" className="text-body-xs text-muted">Use My account</span> : (
                  <div key="x" className="flex flex-wrap gap-1.5">
                    <Btn tone="light" onClick={() => update(a.id, { status: a.status === 'active' ? 'disabled' : 'active' }, a.status === 'active' ? `${a.username} disabled.` : `${a.username} enabled.`)}>
                      {a.status === 'active' ? 'Disable' : 'Enable'}
                    </Btn>
                    <Btn tone="light" onClick={() => { setReset({ id: a.id, username: a.username }); setNewPass(''); }}>New password</Btn>
                    {a.two_factor && <Btn tone="light" onClick={() => window.confirm(`Reset two-step login for ${a.username}?`) && update(a.id, { reset_2fa: true }, `Two-step login reset for ${a.username}.`)}>Reset 2-step</Btn>}
                  </div>
                ),
              ];
            })} />
        )}
      </Card>
      {reset && (
        <Modal title={`New password for ${reset.username}`} onClose={() => setReset(null)}>
          <Input label="New password (10+ characters, letters and numbers)" type="password" autoComplete="new-password" value={newPass} onChange={(e) => setNewPass(e.target.value)} />
          <div className="mt-4 flex gap-2">
            <Btn disabled={newPass.length < 10} onClick={async () => { await update(reset.id, { password: newPass }, `Password changed for ${reset.username}. Their sessions were logged out.`); setReset(null); }}>Save</Btn>
            <Btn tone="light" onClick={() => setReset(null)}>Cancel</Btn>
          </div>
        </Modal>
      )}
    </div>
  );
}
