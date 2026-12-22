/** Super admin panel at /admin. Separate login and session from the student app. */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { cn } from '@/lib/cn';
import { adminApi, adminSession, type Admin, type Permission } from './adminApi';
import { Btn, Card, ErrorBox, Input, Loading, Notice } from './ui';
import { AnnouncementsPage, AuditPage, DataPage, FeaturesPage, MaintenancePage, OverviewPage, QualityPage, TeamPage } from './pages';
import { UsersPage } from './users';

type Ctx = { admin: Admin; setupRequired: boolean; can: (p: Permission) => boolean; refresh: () => Promise<void>; setToken: (t: string) => Promise<void> };
const AdminContext = createContext<Ctx | null>(null);

export function useAdmin(): Ctx {
  const ctx = useContext(AdminContext);
  if (!ctx) throw new Error('useAdmin outside the admin panel');
  return ctx;
}

const NAV: { to: string; label: string; perm: Permission | null }[] = [
  { to: '/admin', label: 'Overview', perm: 'overview' },
  { to: '/admin/users', label: 'Users', perm: 'users.view' },
  { to: '/admin/features', label: 'Feature switches', perm: 'flags' },
  { to: '/admin/maintenance', label: 'Stop app / versions', perm: 'maintenance' },
  { to: '/admin/announcements', label: 'Announcements', perm: 'announcements' },
  { to: '/admin/quality', label: 'Chat quality', perm: 'quality' },
  { to: '/admin/data', label: 'Data status', perm: 'data' },
  { to: '/admin/audit', label: 'Audit log', perm: 'audit' },
  { to: '/admin/team', label: 'Admin team', perm: 'team' },
  { to: '/admin/account', label: 'My account', perm: null },
];

export default function AdminApp() {
  const [admin, setAdmin] = useState<Admin | null>(null);
  const [setupRequired, setSetupRequired] = useState(false);
  const [checking, setChecking] = useState(Boolean(adminSession.token));

  const refresh = useCallback(async () => {
    if (!adminSession.token) { setAdmin(null); setChecking(false); return; }
    try {
      const me = await adminApi.me();
      setAdmin(me.admin);
      setSetupRequired(me.two_factor_setup_required);
    } catch {
      setAdmin(null);
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    document.title = 'Admiro Admin';
    refresh();
    const onLogout = () => { setAdmin(null); };
    window.addEventListener('admiro:admin-logout', onLogout);
    return () => window.removeEventListener('admiro:admin-logout', onLogout);
  }, [refresh]);

  const setToken = useCallback(async (token: string) => {
    adminSession.set(token);
    await refresh();
  }, [refresh]);

  if (checking) return <div className="min-h-screen bg-ink" />;
  if (!admin) return <AdminLogin onToken={setToken} />;

  const ctx: Ctx = { admin, setupRequired, can: (p) => admin.permissions.includes(p), refresh, setToken };
  return (
    <AdminContext.Provider value={ctx}>
      <Layout>
        {setupRequired ? (
          <TwoFactorSetup forced />
        ) : (
          <Routes>
            <Route index element={<Guard perm="overview"><OverviewPage /></Guard>} />
            <Route path="users" element={<Guard perm="users.view"><UsersPage /></Guard>} />
            <Route path="features" element={<Guard perm="flags"><FeaturesPage /></Guard>} />
            <Route path="maintenance" element={<Guard perm="maintenance"><MaintenancePage /></Guard>} />
            <Route path="announcements" element={<Guard perm="announcements"><AnnouncementsPage /></Guard>} />
            <Route path="quality" element={<Guard perm="quality"><QualityPage /></Guard>} />
            <Route path="data" element={<Guard perm="data"><DataPage /></Guard>} />
            <Route path="audit" element={<Guard perm="audit"><AuditPage /></Guard>} />
            <Route path="team" element={<Guard perm="team"><TeamPage /></Guard>} />
            <Route path="account" element={<AccountPage />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Routes>
        )}
      </Layout>
    </AdminContext.Provider>
  );
}

function Guard({ perm, children }: { perm: Permission; children: ReactNode }) {
  const { can } = useAdmin();
  if (!can(perm)) return <Card><p className="text-body-s text-muted">Your admin role cannot open this page.</p></Card>;
  return <>{children}</>;
}

function Layout({ children }: { children: ReactNode }) {
  const { admin, can, setupRequired } = useAdmin();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const items = NAV.filter((n) => !n.perm || can(n.perm));
  return (
    <div className="min-h-screen bg-paper text-ink lg:flex">
      <aside className={cn('fixed inset-y-0 left-0 z-40 w-64 flex-col bg-ink p-4 text-paper lg:static lg:flex', open ? 'flex' : 'hidden')}>
        <div className="mb-6 flex items-center gap-2 px-2">
          <Logo theme="onDark" to="/admin" />
          <span className="rounded-pill bg-volt px-2 py-0.5 text-[11px] font-bold uppercase text-ink">Admin</span>
        </div>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Admin">
          {items.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === '/admin'}
              onClick={() => setOpen(false)}
              className={({ isActive }) => cn('rounded-12 px-3 py-2 text-label-m', isActive ? 'bg-volt font-semibold text-ink' : 'text-paper/80 hover:bg-ink-2 hover:text-paper',
                setupRequired && n.to !== '/admin/account' && 'pointer-events-none opacity-40')}
            >
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-4 border-t border-ink-3 pt-4 text-body-xs text-paper/70">
          <p className="font-semibold text-paper">{admin.name}</p>
          <p>{admin.username} · {admin.role}</p>
          <button
            type="button"
            className="mt-3 rounded-pill border border-paper/30 px-3 py-1.5 text-label-s text-paper hover:bg-ink-2"
            onClick={async () => {
              await adminApi.logout().catch(() => null);
              adminSession.clear();
              window.dispatchEvent(new Event('admiro:admin-logout'));
              nav('/admin');
            }}
          >
            Log out
          </button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-line bg-white px-4 py-3 lg:hidden">
          <button type="button" aria-label="Menu" onClick={() => setOpen(!open)} className="rounded-12 border border-line px-3 py-1.5 text-label-m">☰ Menu</button>
          <span className="text-label-m font-semibold">Admiro Admin</span>
        </header>
        <main className="mx-auto max-w-[1180px] p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}

function AdminLogin({ onToken }: { onToken: (t: string) => Promise<void> }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr('');
    setBusy(true);
    try {
      const res = mfaToken ? await adminApi.secondStep(mfaToken, code.trim()) : await adminApi.login(username.trim(), password);
      if (res.two_factor_required) {
        setMfaToken(res.mfa_token);
        setPassword('');
      } else {
        await onToken(res.token);
      }
    } catch (x) {
      setErr(x instanceof Error ? x.message : 'Login failed.');
      if (mfaToken && x instanceof Error && /log in again/i.test(x.message)) setMfaToken(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-ink p-4">
      <form onSubmit={submit} className="flex w-full max-w-[400px] flex-col gap-4 rounded-20 bg-paper p-7 shadow-float">
        <div className="flex items-center gap-2">
          <Logo to="/admin" />
          <span className="rounded-pill bg-volt px-2 py-0.5 text-[11px] font-bold uppercase text-ink">Admin</span>
        </div>
        <h1 className="font-display text-[26px] font-extrabold text-ink">{mfaToken ? 'Enter your code' : 'Admin login'}</h1>
        {mfaToken ? (
          <>
            <p className="text-body-s text-muted">Open your authenticator app and type the 6-digit code for Admiro Admin.</p>
            <Input label="6-digit code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} autoFocus required />
          </>
        ) : (
          <>
            <Input label="Admin email" type="email" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} autoFocus required />
            <Input label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </>
        )}
        <ErrorBox msg={err} />
        <Btn type="submit" disabled={busy} className="h-11">{busy ? 'Checking…' : mfaToken ? 'Verify' : 'Log in'}</Btn>
        {mfaToken && <button type="button" className="text-label-s text-muted underline" onClick={() => { setMfaToken(null); setCode(''); }}>Start over</button>}
        <p className="text-body-xs text-muted">This page is for Admiro staff. Every login and action is recorded.</p>
      </form>
    </div>
  );
}

export function TwoFactorSetup({ forced = false }: { forced?: boolean }) {
  const { setToken } = useAdmin();
  const [setup, setSetup] = useState<{ secret: string; otpauth_url: string } | null>(null);
  const [code, setCode] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const grouped = setup?.secret.replace(/(.{4})/g, '$1 ').trim();

  return (
    <Card title="Two-step login">
      {forced && <p className="mb-3 rounded-12 bg-volt/25 p-3 text-body-s text-ink">This server needs two-step login for every admin. Set it up now to open the panel.</p>}
      <ol className="mb-4 list-decimal space-y-1.5 pl-5 text-body-s text-ink-2">
        <li>Install Google Authenticator (or Microsoft Authenticator, Authy) on your phone.</li>
        <li>Press <b>Start setup</b>, then in the app choose <b>Add a code → Enter a setup key</b>.</li>
        <li>Type the key below (account name: Admiro Admin, time-based), then enter the 6-digit code it shows.</li>
      </ol>
      {!setup ? (
        <Btn disabled={busy} onClick={async () => {
          setErr(''); setBusy(true);
          try { setSetup(await adminApi.startTwoFactor()); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
        }}>Start setup</Btn>
      ) : (
        <div className="flex flex-col gap-3">
          <div className="rounded-12 border border-line bg-paper p-3">
            <p className="font-mono text-mono-s uppercase text-muted">Setup key</p>
            <p className="select-all break-all font-mono text-[18px] font-bold tracking-wider text-ink" data-testid="totp-secret">{grouped}</p>
            <a href={setup.otpauth_url} className="mt-1 inline-block text-label-s text-iris underline">On this phone? Tap to add it to your authenticator app</a>
          </div>
          <Input label="6-digit code from the app" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} />
          <Btn disabled={busy || code.length !== 6} onClick={async () => {
            setErr(''); setBusy(true);
            try { const r = await adminApi.enableTwoFactor(code); await setToken(r.token); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
          }}>Turn on two-step login</Btn>
        </div>
      )}
      <div className="mt-3"><ErrorBox msg={err} /></div>
    </Card>
  );
}

function AccountPage() {
  const { admin, setToken } = useAdmin();
  const [f, setF] = useState({ current: '', next: '', again: '' });
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');
  const [busy, setBusy] = useState(false);
  return (
    <div className="flex flex-col gap-5">
      <h1 className="font-display text-[28px] font-extrabold text-ink">My account</h1>
      <Card title="Profile">
        <p className="text-body-s">{admin.name} · <b>{admin.username}</b> · role <b>{admin.role}</b></p>
        <p className="mt-1 text-body-s text-muted">Two-step login: {admin.two_factor ? 'on' : 'off'} · last login {admin.last_login_at || '—'}</p>
      </Card>
      {!admin.two_factor && <TwoFactorSetup />}
      {admin.role === 'super' ? (
        <Card title="Password">
          <p className="text-body-s text-ink-2">
            The admin email and password are set on the server (<code>ADMIN_EMAIL</code> and <code>ADMIN_PASSWORD_HASH</code>),
            never in the website. To change the password, make a new hash with
            <code className="mx-1">python scripts/manage_admins.py hash</code>, put it in the server&apos;s environment and restart.
            All admin sessions end when it changes.
          </p>
        </Card>
      ) : (
      <Card title="Change password">
        <form className="flex max-w-md flex-col gap-3" onSubmit={async (e) => {
          e.preventDefault(); setErr(''); setOk('');
          if (f.next !== f.again) { setErr('The two new passwords do not match.'); return; }
          setBusy(true);
          try {
            const r = await adminApi.changePassword(f.current, f.next);
            await setToken(r.token);
            setF({ current: '', next: '', again: '' });
            setOk('Password changed. Other sessions were logged out.');
          } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
        }}>
          <Input label="Current password" type="password" autoComplete="current-password" value={f.current} onChange={(e) => setF({ ...f, current: e.target.value })} required />
          <Input label="New password (10+ characters, letters and numbers)" type="password" autoComplete="new-password" value={f.next} onChange={(e) => setF({ ...f, next: e.target.value })} required />
          <Input label="New password again" type="password" autoComplete="new-password" value={f.again} onChange={(e) => setF({ ...f, again: e.target.value })} required />
          <ErrorBox msg={err} />
          <Notice msg={ok} />
          <Btn type="submit" disabled={busy}>Change password</Btn>
        </form>
      </Card>
      )}
      {busy && <Loading />}
    </div>
  );
}
