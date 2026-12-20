/** Users: search, account detail and actions (suspend, ban, log out, plan, role, export, delete, chats). */
import { useState } from 'react';
import { useAdmin } from './AdminApp';
import { adminApi, type UserDetail, type UserRow } from './adminApi';
import { Badge, Btn, Card, ErrorBox, fmtDate, Input, Loading, Modal, Notice, PageTitle, Pager, Select, TextArea, useLoad } from './ui';

const statusTone = (s: string) => (s === 'active' ? 'good' : s === 'suspended' ? 'warn' : 'bad') as 'good' | 'warn' | 'bad';

export function UsersPage() {
  const [f, setF] = useState({ q: '', role: '', status: '', provider: '' });
  const [applied, setApplied] = useState(f);
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);
  const { data, error, loading, reload } = useLoad(() => adminApi.users({ ...applied, page }), [applied, page]);

  return (
    <div>
      <PageTitle title="Users" sub="Every student, parent and counsellor account. Open one to see activity and take action." />
      <Card className="mb-4">
        <form className="grid gap-3 md:grid-cols-5" onSubmit={(e) => { e.preventDefault(); setPage(1); setApplied(f); }}>
          <Input label="Search name, email or id" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
          <Select label="Role" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}
            options={[{ value: '', label: 'All' }, ...['student', 'parent', 'counselor', 'admin'].map((r) => ({ value: r, label: r }))]} />
          <Select label="Status" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}
            options={[{ value: '', label: 'All' }, ...['active', 'suspended', 'banned'].map((r) => ({ value: r, label: r }))]} />
          <Select label="Sign-in" value={f.provider} onChange={(e) => setF({ ...f, provider: e.target.value })}
            options={[{ value: '', label: 'All' }, { value: 'password', label: 'Password' }, { value: 'google', label: 'Google' }, { value: 'both', label: 'Both' }]} />
          <Btn type="submit" className="self-end">Search</Btn>
        </form>
      </Card>
      <ErrorBox msg={error} />
      <Card>
        {loading && !data ? <Loading /> : data && (
          <>
            {data.users.length === 0 ? <p className="text-body-s text-muted">No users match.</p> : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-body-s">
                  <thead>
                    <tr className="border-b border-line text-body-xs uppercase text-muted">
                      <th className="py-2 pr-3">User</th><th className="py-2 pr-3">Role</th><th className="py-2 pr-3">Status</th>
                      <th className="py-2 pr-3">Sign-in</th><th className="py-2 pr-3">Questions</th><th className="py-2 pr-3">Plan</th>
                      <th className="py-2 pr-3">Joined</th><th className="py-2 pr-3">Last login</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.users.map((u: UserRow) => (
                      <tr key={u.id} className="cursor-pointer border-b border-line/60 hover:bg-paper" onClick={() => setOpenId(u.id)}>
                        <td className="py-2 pr-3"><b>{u.name}</b><span className="block text-body-xs text-muted">{u.email}</span></td>
                        <td className="py-2 pr-3">{u.role}</td>
                        <td className="py-2 pr-3"><Badge tone={statusTone(u.status)}>{u.status}</Badge></td>
                        <td className="py-2 pr-3">{u.auth_provider}</td>
                        <td className="py-2 pr-3">{u.questions ?? 0}</td>
                        <td className="py-2 pr-3">{u.plan_active ? <Badge tone="good">active</Badge> : '—'}</td>
                        <td className="py-2 pr-3 text-body-xs">{fmtDate(u.created_at)}</td>
                        <td className="py-2 pr-3 text-body-xs">{fmtDate(u.last_login_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
          </>
        )}
      </Card>
      {openId && <UserModal id={openId} onClose={() => setOpenId(null)} onChanged={reload} />}
    </div>
  );
}

type Action = null | 'suspend' | 'ban' | 'delete' | 'chats' | 'plan';

function UserModal({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => void }) {
  const { can, admin } = useAdmin();
  const { data, error, loading, reload } = useLoad(() => adminApi.user(id), [id]);
  const [action, setAction] = useState<Action>(null);
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');

  async function run(fn: () => Promise<unknown>, done: string) {
    setErr(''); setOk('');
    try { await fn(); setOk(done); setAction(null); reload(); onChanged(); } catch (x) { setErr((x as Error).message); }
  }

  const u = data?.user;
  return (
    <Modal title={u ? u.name : 'User'} onClose={onClose}>
      <ErrorBox msg={error || err} />
      <Notice msg={ok} />
      {loading && !data && <Loading />}
      {data && u && (
        <div className="flex flex-col gap-4">
          <div className="text-body-s">
            <p>{u.email} · <code className="text-body-xs">{u.id}</code></p>
            <p className="mt-1 flex flex-wrap items-center gap-1.5">
              <Badge tone={statusTone(u.status)}>{u.status}</Badge>
              <Badge>{u.role}</Badge>
              <Badge tone="info">{u.auth_provider}</Badge>
              {data.subscription.active && <Badge tone="good">plan active</Badge>}
            </p>
            {u.status_reason && <p className="mt-1 text-body-xs text-muted">Reason: {u.status_reason}</p>}
            <p className="mt-1 text-body-xs text-muted">Joined {fmtDate(u.created_at)} · last login {fmtDate(u.last_login_at)}</p>
          </div>

          <Activity d={data} />

          {can('users.manage') && (
            <div className="flex flex-wrap gap-2 border-t border-line pt-3">
              {u.status === 'active' ? (
                <>
                  <Btn tone="light" onClick={() => setAction('suspend')}>Suspend</Btn>
                  <Btn tone="danger" onClick={() => setAction('ban')}>Ban</Btn>
                </>
              ) : (
                <Btn tone="volt" onClick={() => run(() => adminApi.setUserStatus(id, 'active', ''), 'Account is active again.')}>Make active again</Btn>
              )}
              <Btn tone="light" onClick={() => run(() => adminApi.logoutUser(id), 'Logged out on every device.')}>Log out everywhere</Btn>
              {data.subscription.active ? (
                <Btn tone="light" onClick={() => window.confirm('Cancel this plan now?') && run(() => adminApi.cancelPlan(id), 'Plan cancelled.')}>Cancel plan</Btn>
              ) : (
                <Btn tone="light" onClick={() => setAction('plan')}>Give a plan</Btn>
              )}
              <Btn tone="light" onClick={async () => {
                setErr('');
                try {
                  const r = await adminApi.exportUser(id);
                  const url = URL.createObjectURL(new Blob([JSON.stringify(r.data, null, 2)], { type: 'application/json' }));
                  const a = document.createElement('a');
                  a.href = url; a.download = `admiro-user-${id}.json`; a.click();
                  URL.revokeObjectURL(url);
                } catch (x) { setErr((x as Error).message); }
              }}>Export data</Btn>
              {can('users.chats') && <Btn tone="light" onClick={() => setAction('chats')}>View chats…</Btn>}
              {can('users.delete') && <Btn tone="danger" onClick={() => setAction('delete')}>Delete account…</Btn>}
              <Select aria-label="Role" value={u.role} onChange={(e) => run(() => adminApi.setUserRole(id, e.target.value), `Role changed to ${e.target.value}.`)}
                options={['student', 'parent', 'counselor', ...(admin.role === 'super' || u.role === 'admin' ? ['admin'] : [])].map((r) => ({ value: r, label: `Role: ${r}` }))} />
            </div>
          )}

          {(action === 'suspend' || action === 'ban') && (
            <ReasonForm
              title={action === 'ban' ? 'Ban this account' : 'Suspend this account'}
              hint="The student is logged out at once and cannot log in until you make the account active again. The reason is kept for the team (the student does not see it)."
              button={action === 'ban' ? 'Ban' : 'Suspend'}
              min={3}
              onCancel={() => setAction(null)}
              onSubmit={(reason) => run(() => adminApi.setUserStatus(id, action === 'ban' ? 'banned' : 'suspended', reason), action === 'ban' ? 'Account banned.' : 'Account suspended.')}
            />
          )}
          {action === 'plan' && <PlanForm onCancel={() => setAction(null)} onSubmit={(plan, days) => run(() => adminApi.grantPlan(id, plan, days), 'Plan given.')} />}
          {action === 'delete' && <DeleteForm email={u.email} onCancel={() => setAction(null)}
            onSubmit={(email) => run(async () => { await adminApi.deleteUser(id, email); onClose(); }, 'Account deleted.')} />}
          {action === 'chats' && <ChatsView id={id} onCancel={() => setAction(null)} />}

          {data.recent_events.length > 0 && (
            <div className="border-t border-line pt-3">
              <p className="mb-1 text-body-xs uppercase text-muted">Recent events</p>
              <ul className="max-h-40 overflow-y-auto text-body-xs">
                {data.recent_events.map((e) => <li key={e.id} className="py-0.5">{fmtDate(e.created_at)} · <b>{e.event}</b>{e.detail ? ` · ${e.detail}` : ''}</li>)}
              </ul>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}

function Activity({ d }: { d: UserDetail }) {
  const a = d.activity;
  const profile = Object.entries(d.profile || {});
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="rounded-14 bg-paper p-3 text-body-s">
        <p className="mb-1 text-body-xs uppercase text-muted">Activity</p>
        <p>Questions: <b>{a.questions}</b> (last {fmtDate(a.last_question_at)})</p>
        <p>Allotments checked: <b>{a.allotments_checked}</b></p>
        <p>Option form saved: <b>{a.option_form_saved ? 'yes' : 'no'}</b></p>
        <p>Documents: <b>{a.documents}</b> · feedback given: <b>{a.feedback_given}</b></p>
        {a.top_colleges.length > 0 && <p className="mt-1 text-body-xs">Asked most about: {a.top_colleges.map((c) => `${c.college} (${c.count})`).join(', ')}</p>}
      </div>
      <div className="rounded-14 bg-paper p-3 text-body-s">
        <p className="mb-1 text-body-xs uppercase text-muted">Profile</p>
        {profile.length === 0 ? <p className="text-muted">No profile filled yet.</p> :
          profile.map(([k, v]) => <p key={k}>{k.replace(/_/g, ' ')}: <b>{String(v)}</b></p>)}
      </div>
    </div>
  );
}

function ReasonForm({ title, hint, button, min, onCancel, onSubmit }: { title: string; hint: string; button: string; min: number; onCancel: () => void; onSubmit: (r: string) => void }) {
  const [reason, setReason] = useState('');
  return (
    <Card title={title}>
      <p className="mb-2 text-body-xs text-muted">{hint}</p>
      <TextArea label="Reason" rows={2} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
      <div className="mt-3 flex gap-2">
        <Btn tone="danger" disabled={reason.trim().length < min} onClick={() => onSubmit(reason.trim())}>{button}</Btn>
        <Btn tone="light" onClick={onCancel}>Cancel</Btn>
      </div>
    </Card>
  );
}

function PlanForm({ onCancel, onSubmit }: { onCancel: () => void; onSubmit: (plan: string, days?: number) => void }) {
  const { data } = useLoad(() => adminApi.plans());
  const [plan, setPlan] = useState('');
  const [days, setDays] = useState('');
  const plans = data?.plans || [];
  const chosen = plan || plans[0]?.id || '';
  return (
    <Card title="Give a plan for free">
      <div className="grid gap-3 sm:grid-cols-2">
        <Select label="Plan" value={chosen} onChange={(e) => setPlan(e.target.value)}
          options={plans.map((p) => ({ value: p.id, label: `${p.name} (${p.duration_days} days, ${p.price_display})` }))} />
        <Input label="Days (optional, default: plan length)" inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ''))} />
      </div>
      <div className="mt-3 flex gap-2">
        <Btn disabled={!chosen} onClick={() => onSubmit(chosen, days ? Number(days) : undefined)}>Give plan</Btn>
        <Btn tone="light" onClick={onCancel}>Cancel</Btn>
      </div>
    </Card>
  );
}

function DeleteForm({ email, onCancel, onSubmit }: { email: string; onCancel: () => void; onSubmit: (email: string) => void }) {
  const [typed, setTyped] = useState('');
  return (
    <Card title="Delete this account for ever">
      <p className="mb-2 text-body-s">This removes the account, profile, chats, documents and feedback. It cannot be undone. Type <b>{email}</b> to confirm.</p>
      <Input aria-label="Confirm email" value={typed} onChange={(e) => setTyped(e.target.value)} />
      <div className="mt-3 flex gap-2">
        <Btn tone="danger" disabled={typed.trim().toLowerCase() !== email.toLowerCase()} onClick={() => onSubmit(typed.trim())}>Delete for ever</Btn>
        <Btn tone="light" onClick={onCancel}>Cancel</Btn>
      </div>
    </Card>
  );
}

function ChatsView({ id, onCancel }: { id: string; onCancel: () => void }) {
  const [reason, setReason] = useState('');
  const [msgs, setMsgs] = useState<{ role: string; content: string; status: string | null; created_at: string }[] | null>(null);
  const [err, setErr] = useState('');
  if (!msgs) {
    return (
      <Card title="View this student's chats">
        <p className="mb-2 text-body-xs text-muted">Chats are private. Write why you need to read them (for example a complaint number). Your name, the time and this reason are saved in the audit log.</p>
        <TextArea label="Reason (10+ characters)" rows={2} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
        <ErrorBox msg={err} />
        <div className="mt-3 flex gap-2">
          <Btn disabled={reason.trim().length < 10} onClick={async () => {
            setErr('');
            try { setMsgs((await adminApi.userChats(id, reason.trim())).messages); } catch (x) { setErr((x as Error).message); }
          }}>Open chats</Btn>
          <Btn tone="light" onClick={onCancel}>Cancel</Btn>
        </div>
      </Card>
    );
  }
  return (
    <Card title={`Chats (${msgs.length} messages)`} action={<Btn tone="light" onClick={onCancel}>Close</Btn>}>
      {msgs.length === 0 ? <p className="text-body-s text-muted">No chats.</p> : (
        <ul className="flex max-h-96 flex-col gap-2 overflow-y-auto">
          {msgs.map((m, i) => (
            <li key={i} className={m.role === 'user' ? 'self-end rounded-14 bg-ink px-3 py-2 text-body-s text-paper' : 'rounded-14 bg-paper px-3 py-2 text-body-s'}>
              <p className="whitespace-pre-wrap">{m.content}</p>
              <p className="mt-1 text-[11px] opacity-70">{fmtDate(m.created_at)}{m.status ? ` · ${m.status}` : ''}</p>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
