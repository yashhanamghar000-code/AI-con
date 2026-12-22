/**
 * Admin panel API client. The admin session is separate from the student session: its token lives in
 * sessionStorage (gone when the tab closes) and is only ever sent to /api/admin/panel.
 */
import { CLIENT_HEADERS } from '@/lib/api';

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || '';
const PANEL = `${API_BASE}/api/admin/panel`;
const TOKEN_KEY = 'admiro_admin_token';

export type Permission = 'overview' | 'users.view' | 'users.manage' | 'users.delete' | 'users.chats' | 'flags'
  | 'maintenance' | 'announcements' | 'quality' | 'data' | 'audit' | 'team';

export type Admin = {
  id: string; username: string; name: string; role: 'super' | 'support' | 'content' | 'viewer';
  status: string; two_factor: boolean; last_login_at?: string | null; created_at?: string; created_by?: string | null;
  permissions: Permission[];
};

export type LoginResult =
  | { two_factor_required: true; mfa_token: string }
  | { two_factor_required: false; token: string; admin: Admin; two_factor_setup_required: boolean };

export type UserRow = {
  id: string; name: string; email: string; role: string; status: string; status_reason?: string | null;
  auth_provider: string; created_at: string; last_login_at?: string | null; questions?: number; plan_active?: boolean;
};

export type UserDetail = {
  user: UserRow & { consent_at?: string | null };
  profile: Record<string, string | number>;
  subscription: { active: boolean; subscription?: { plan_id: string; expires_at: string; status: string } | null } & Record<string, unknown>;
  activity: {
    questions: number; last_question_at?: string | null; answers_by_status: Record<string, number>;
    top_colleges: { college: string; count: number }[]; allotments_checked: number; option_form_saved: boolean;
    documents: number; feedback_given: number;
  };
  recent_events: AuditEvent[];
};

export type AuditEvent = { id: number; user_id: string | null; event: string; ip: string | null; detail: string | null; created_at: string };
export type FeatureRow = { key: string; label: string; web: boolean; app: boolean };
export type I18n = { en?: string; mr?: string; hi?: string };
export type AnnouncementRow = {
  id: string; title: I18n; body: I18n; level: 'info' | 'warning' | 'success'; audience: string; active: boolean;
  starts_at?: string | null; ends_at?: string | null; created_by?: string | null; created_at: string;
};
export type Overview = {
  users_total: number; users_by_role: Record<string, number>; users_by_status: Record<string, number>;
  users_by_provider: Record<string, number>; active_1d: number; active_7d: number;
  signups_per_day: Record<string, number>; questions_per_day: Record<string, number>; questions_total: number;
  answers_by_status: Record<string, number>; days: number; tool_usage: Record<string, number>;
  feedback: { up: number; down: number }; slow_threshold_ms: number;
  latency: { routes?: Record<string, { samples: number; p50_ms: number; p95_ms: number; max_ms: number; slow: number }>; uptime_seconds?: number };
  system: { version: string; environment: string; database: string; schema_version: number; chat_engine_loaded: boolean };
};
export type Quality = {
  feedback_counts: { up: number; down: number };
  bad_answers: { id: number; user_id: string; rating: number; query: string; answer: string; comment: string; language: string; created_at: string }[];
  unanswered: { id: number; user_id: string; status: string; created_at: string; question: string | null }[];
  guardrail_hits_since_restart: Record<string, number>;
  test_set: { name: string; when: string; passed: number; total: number; score: number | null }[];
};
export type DataStatus = {
  cutoff_years: { year: string; colleges: number; updated_at: string }[];
  files: { name: string; file: string; updated_at?: string; size_kb?: number; missing?: boolean }[];
  cache: Record<string, unknown>;
};

export class AdminError extends Error {
  constructor(message: string, public status: number, public code?: string) { super(message); }
}

export const adminSession = {
  get token(): string | null {
    try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set(token: string) {
    try { sessionStorage.setItem(TOKEN_KEY, token); } catch { /* private mode */ }
  },
  clear() {
    try { sessionStorage.removeItem(TOKEN_KEY); } catch { /* private mode */ }
  },
};

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', ...CLIENT_HEADERS };
  const token = adminSession.token;
  if (token) headers.Authorization = `Bearer ${token}`;
  let res: Response;
  try {
    res = await fetch(`${PANEL}${path}`, { ...init, headers: { ...headers, ...(init.headers as Record<string, string> || {}) } });
  } catch {
    throw new AdminError('Cannot reach the Admiro server.', 0, 'network');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && token) {
      adminSession.clear();
      window.dispatchEvent(new Event('admiro:admin-logout'));
    }
    const msg = data?.detail || data?.error?.message || `Request failed (${res.status})`;
    throw new AdminError(String(msg), res.status, data?.error?.code);
  }
  return data as T;
}

const json = (body: unknown) => JSON.stringify(body);

export const adminApi = {
  login: (username: string, password: string) =>
    call<LoginResult>('/auth/login', { method: 'POST', body: json({ username, password }) }),
  secondStep: (mfa_token: string, code: string) =>
    call<LoginResult>('/auth/2fa', { method: 'POST', body: json({ mfa_token, code }) }),
  logout: () => call('/auth/logout', { method: 'POST' }),
  me: () => call<{ admin: Admin; two_factor_setup_required: boolean }>('/me'),
  changePassword: (current_password: string, new_password: string) =>
    call<{ token: string; admin: Admin }>('/me/password', { method: 'POST', body: json({ current_password, new_password }) }),
  startTwoFactor: () => call<{ secret: string; otpauth_url: string }>('/me/2fa/setup', { method: 'POST' }),
  enableTwoFactor: (code: string) => call<{ token: string; admin: Admin }>('/me/2fa/enable', { method: 'POST', body: json({ code }) }),

  overview: (days = 14) => call<Overview>(`/overview?days=${days}`),

  users: (p: { q?: string; role?: string; status?: string; provider?: string; page?: number }) => {
    const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)]));
    return call<{ users: UserRow[]; total: number; page: number; page_size: number }>(`/users?${qs}`);
  },
  user: (id: string) => call<UserDetail>(`/users/${encodeURIComponent(id)}`),
  setUserStatus: (id: string, status: string, reason: string) =>
    call<{ user: UserRow }>(`/users/${encodeURIComponent(id)}/status`, { method: 'POST', body: json({ status, reason }) }),
  logoutUser: (id: string) => call(`/users/${encodeURIComponent(id)}/logout`, { method: 'POST' }),
  setUserRole: (id: string, role: string) => call(`/users/${encodeURIComponent(id)}/role`, { method: 'POST', body: json({ role }) }),
  plans: () => call<{ plans: { id: string; name: string; duration_days: number; price_display: string }[] }>('/plans'),
  grantPlan: (id: string, plan_id: string, days?: number) =>
    call(`/users/${encodeURIComponent(id)}/subscription`, { method: 'POST', body: json({ plan_id, ...(days ? { days } : {}) }) }),
  cancelPlan: (id: string) => call(`/users/${encodeURIComponent(id)}/subscription`, { method: 'DELETE' }),
  exportUser: (id: string) => call<{ data: unknown }>(`/users/${encodeURIComponent(id)}/export`),
  deleteUser: (id: string, confirm_email: string) =>
    call(`/users/${encodeURIComponent(id)}/delete`, { method: 'POST', body: json({ confirm_email }) }),
  userChats: (id: string, reason: string) =>
    call<{ messages: { role: string; content: string; status: string | null; created_at: string }[] }>(
      `/users/${encodeURIComponent(id)}/chats`, { method: 'POST', body: json({ reason }) }),

  features: () => call<{ features: FeatureRow[]; updated_at?: string; updated_by?: string }>('/features'),
  setFeatures: (changes: Record<string, Partial<Record<'web' | 'app', boolean>>>) =>
    call<{ features: FeatureRow[] }>('/features', { method: 'PUT', body: json({ changes }) }),
  maintenance: () => call<{ enabled: boolean; message: I18n; updated_at?: string; updated_by?: string;
    app_version: { min_version: string; latest_version: string; store_url_android: string; store_url_ios: string } }>('/maintenance'),
  setMaintenance: (enabled: boolean, message?: I18n) =>
    call<{ enabled: boolean; message: I18n }>('/maintenance', { method: 'PUT', body: json({ enabled, message }) }),
  setAppVersion: (v: Record<string, string>) => call('/app-version', { method: 'PUT', body: json(v) }),

  announcements: () => call<{ announcements: AnnouncementRow[] }>('/announcements'),
  createAnnouncement: (a: { title: I18n; body: I18n; level: string; audience: string; starts_at?: string; ends_at?: string }) =>
    call('/announcements', { method: 'POST', body: json(a) }),
  setAnnouncementActive: (id: string, active: boolean) =>
    call(`/announcements/${encodeURIComponent(id)}/active`, { method: 'POST', body: json({ active }) }),
  deleteAnnouncement: (id: string) => call(`/announcements/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  quality: () => call<Quality>('/quality'),
  data: () => call<DataStatus>('/data'),
  clearCache: (prefix?: string) => call<{ removed: number | null }>('/data/cache/clear', { method: 'POST', body: json({ prefix: prefix || null }) }),

  audit: (p: { event?: string; prefix?: string; user_id?: string; page?: number }) => {
    const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)]));
    return call<{ events: AuditEvent[]; total: number; page: number; page_size: number }>(`/audit?${qs}`);
  },

  team: () => call<{ admins: Admin[]; roles: Record<string, Permission[]>; team_enabled: boolean }>('/team'),
  createMember: (m: { username: string; name: string; role: string; password: string }) =>
    call<{ admin: Admin }>('/team', { method: 'POST', body: json(m) }),
  updateMember: (id: string, m: { role?: string; status?: string; password?: string; reset_2fa?: boolean }) =>
    call<{ admin: Admin }>(`/team/${encodeURIComponent(id)}`, { method: 'PATCH', body: json(m) }),
};
