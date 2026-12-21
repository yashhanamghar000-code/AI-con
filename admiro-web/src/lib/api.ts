export type Tier = 'reach' | 'match' | 'safe' | 'unavailable';

export const PREDICTION_LABEL = 'Admiro Model Prediction — Not an Official CAP Cutoff';

export type Prediction = {
  status: 'ok' | 'unavailable';
  predicted_cutoff?: number | null;
  interval?: [number, number] | null;
  reason?: string | null;
  model_version?: string | null;
  training_period?: string | null;
  target_cycle?: string | null;
  candidate_percentile?: number | null;
  difference?: number | null;
  tier_reason?: string | null;
  label?: string | null;
  chance_percent?: number | null;
};
export type DocStatus = 'done' | 'pending' | 'conditional' | 'notNeeded';

export type UserRecord = {
  id: string;
  name: string;
  email: string;
  role?: 'student' | 'parent' | 'counselor' | 'admin' | string;
  auth_provider?: 'password' | 'google' | 'both' | string;
};

/** What the server says the app should show now (admin panel: feature switches, maintenance, notices). */
export type I18nText = { en?: string; mr?: string; hi?: string };
export type Announcement = { id: string; title: I18nText; body: I18nText; level: 'info' | 'warning' | 'success'; audience: string; ends_at?: string | null };
export type AppConfig = {
  maintenance: { enabled: boolean; message: I18nText };
  features: Record<string, boolean>;
  announcements: Announcement[];
  app_version: { min_version: string; latest_version: string; store_url_android: string; store_url_ios: string; update_required: boolean };
  google: { enabled: boolean; web_client_id: string; android_client_id: string; ios_client_id: string };
};

/** Sent with every request so admin feature switches can target the website or the mobile app. */
export const CLIENT_HEADERS: Record<string, string> = { 'X-Admiro-Client': 'web' };

/** Tell the app to re-read /api/config (the server answered "maintenance" or "feature switched off"). */
function signalConfigStale() {
  try { window.dispatchEvent(new Event('admiro:config-stale')); } catch { /* not in a browser */ }
}

export type StudentProfile = {
  user_id: string;
  name: string;
  role: 'student' | 'parent';
  exam: string;
  percentile: number | null;
  category: string;
  district: string;
  branches: string[];
  locations: string[];
  is_confirmed: boolean;
};

export type ConcessionData = {
  category: string;
  scheme_name?: string;
  base_annual_fee: number;
  effective_annual_fee: number;
  waiver_percentage: number;
  annual_savings?: number;
  total_4yr_savings?: number;
};

export type CollegeItem = {
  id: string;
  institute_code: string;
  institute_name: string;
  city: string;
  district: string;
  autonomy_type: string;
  branch: string;
  branches?: string[];
  category: string;
  closing_percentile: number | null;
  closing_rank: number | null;
  predicted_cutoff?: number | null;
  predicted_rank?: number | null;
  academic_year?: string | null;
  round?: number | null;
  choice_code?: string | null;
  evidence_id?: string | null;
  tier: Tier;
  prediction?: Prediction | null;
  annual_fee?: number | null;
  concession_data?: ConcessionData | null;
  median_package?: number | null;
  highest_package?: number | null;
  naac_grade?: string | null;
  popularity_score?: number | null;
  roi_tier?: string | null;
  roi_ratio?: number | null;
  chance_percent?: number | null;
  chance_band?: ChanceBand;
};

export type ChanceBand = 'safe' | 'target' | 'dream' | 'unknown';

export type StructuredAnswer = {
  format_version: string;
  intent: string;
  status: string;
  title: string;
  summary: string;
  profile_applied: {
    percentile?: number;
    merit_rank?: number;
    category?: string;
    location?: string;
    branches?: string[];
  };
  tier_summary?: {
    reach: number;
    target: number;
    safety: number;
    total: number;
  } | null;
  sections: { heading: string; items: string[] }[];
  citations: string[];
  disclaimer: string;
  follow_ups: string[];
  language?: string;
  translation_note?: string;
  grounded_on_pdf?: boolean;
  document?: { doc_id: string; filename: string; page_count?: number; doc_type?: string } | null;
  /** Set when chat ran one of the planner tools (simulator, 4-year cost, allotment advice). */
  tool?: ChatTool | null;
};

export type ChatToolNeed = 'login' | 'subscription' | 'option_form' | 'percentile' | 'colleges' | 'income' | 'preference' | 'year' | 'input';
export type ChatTool =
  | { type: 'simulator'; needs: ChatToolNeed | null; data: SimResult | null; params?: Record<string, unknown>; link: string; lines: string[] }
  | { type: 'cost'; needs: ChatToolNeed | null; data: CostResult | null; params?: Record<string, unknown>; link: string; lines: string[] }
  | { type: 'allotment'; needs: ChatToolNeed | null; data: { allotment: AllotmentInput; advice: AllotmentAdvice } | null; params?: Record<string, unknown>; link: string; lines: string[] };

export type ChatApiResponse = {
  success: boolean;
  status: string;
  intent: string;
  query_type: string;
  matched_college?: string | null;
  total_matches: number;
  message: string;
  structured_answer?: StructuredAnswer;
  offer_pdf?: boolean;
  pdf_url?: string | null;
  shortlist?: Record<string, unknown>[];
  student_context_applied?: boolean;
  personalized_for?: string | null;
  language?: string;
  uploaded_doc_id?: string | null;
};

export type SubscriptionInfo = {
  id: string;
  plan_id: string;
  plan_name: string;
  status: string;
  started_at: string;
  expires_at: string;
  days_left: number;
};
export type SubscriptionStatus = {
  required: boolean;
  active: boolean;
  subscription: SubscriptionInfo | null;
  payment_provider: string;
};
export type Plan = {
  id: string;
  name: string;
  price_paise: number;
  price_display: string;
  currency: string;
  duration_days: number;
  recommended?: boolean;
  features: string[];
};
export type Checkout = {
  provider: string;
  order_id: string;
  plan_id: string;
  amount_paise: number;
  currency: string;
  description: string;
  key_id?: string;
};
export type UploadedDoc = {
  doc_id: string;
  filename: string;
  page_count: number;
  doc_type: string;
  doc_type_label?: string;
  summary: string;
  facts?: Record<string, unknown>;
  created_at?: string;
  read_with_ocr?: boolean;
  profile_suggestion?: ProfileSuggestion | null;
};
export type ProfileSuggestion = { percentile?: number | null; category?: string | null; name?: string | null; exam?: string | null };

/* ---------- Tools: aptitude, branches, practice, document check ---------- */
export type StreamEvent =
  | { event: 'status'; data: { stage: string; message: string } }
  | { event: 'meta'; data: Record<string, unknown> & { cached?: boolean; elapsed_ms?: number } }
  | { event: 'section'; data: { index: number; section: unknown } }
  | { event: 'result'; data: ChatApiResponse }
  | { event: 'error'; data: { message: string } }
  | { event: 'done'; data: Record<string, never> };
export type VoiceStatus = { available: boolean; provider?: string; reason?: string; model?: string; loaded?: boolean; languages?: string[] };
export type AptitudeQuestion = { id: string; kind: 'ability' | 'interest'; dimension?: string; family?: string; text: string; options?: string[] };
export type AptitudeQuestions = {
  questions: AptitudeQuestion[];
  likert: { value: number; label: string }[];
  dimensions: Record<string, string>;
  families: Record<string, string>;
  estimated_minutes?: number;
};
export type LabelledPercent = { id: string; label: string; percent: number };
export type AptitudeBranch = { branch_id: string; name: string; family: string; fit: number; reasons: string[] };
export type AptitudeResult = {
  attempt_id?: string;
  answered: number;
  total_questions: number;
  ability: LabelledPercent[];
  interest: LabelledPercent[];
  branches: AptitudeBranch[];
  top_strength?: { id: string; label: string };
  top_interest?: { id: string; label: string };
  disclaimer?: string;
  taken_at?: string;
};
export type Branch = {
  id: string;
  family: string;
  name: string;
  summary: string;
  core_subjects: string[];
  job_roles: string[];
  skills: string[];
  higher_study?: string[];
  government_jobs?: string[];
  salary_lpa: { min: number; typical: number; max: number };
  difficulty: number;
  maths_intensity: number;
  coding_intensity: number;
  lab_field_work: number;
  future_demand?: number;
  demand_note?: string;
};
export type PracticeSubject = { id: string; label: string; marks_per_question: number; available: number };
export type PracticePreset = { id: string; subject: string; count: number; minutes: number };
export type PracticeMeta = { subjects: PracticeSubject[]; presets: PracticePreset[]; question_language: string };
export type PracticeQuestion = { id: string; subject: string; topic: string; topic_label?: string; difficulty?: string; text: string; options: string[]; marks: number };
export type PracticeTest = { test_id: string; subject: string; minutes: number; question_language: string; questions: PracticeQuestion[] };
export type SubjectScore = { id: string; label: string; correct: number; total: number; score: number; max_score: number };
export type TopicScore = { topic: string; label: string; correct: number; total: number; accuracy: number };
export type PracticeResult = {
  test_id: string;
  score: number;
  max_score: number;
  percent: number;
  correct: number;
  wrong: number;
  skipped: number;
  time_taken_seconds?: number;
  minutes_allowed?: number;
  subjects: SubjectScore[];
  topics: TopicScore[];
  weak_topics: TopicScore[];
  review: {
    id: string;
    subject: string;
    topic_label?: string;
    text: string;
    options: string[];
    your_answer: number | null;
    correct_answer: number;
    is_correct: boolean;
    explanation?: string;
  }[];
};
export type PracticeAttempt = { id: string; score: number; max_score: number; percent: number; subject_breakdown?: SubjectScore[]; taken_at: string };
export type DocCheck = {
  doc_type: string;
  doc_type_label: string;
  overall: 'ok' | 'warn' | 'fail';
  checks: { id: string; status: 'ok' | 'warn' | 'fail'; message: string }[];
  required_for_category?: boolean | null;
  disclaimer?: string;
};

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

/** Fires when login or subscription state changes (route guards re-render). */
const accessListeners = new Set<() => void>();
export function onAccessChange(fn: () => void): () => void {
  accessListeners.add(fn);
  return () => {
    accessListeners.delete(fn);
  };
}
function emitAccess() {
  accessListeners.forEach((fn) => fn());
}

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || '';

const KEYS = {
  deviceId: 'admiro_device_id',
  token: 'admiro_token_v2',
  user: 'admiro_user_v2',
  profile: 'admiro_profile_v2',
  shortlist: 'admiro_shortlist_codes_v2',
  bookmarks: 'admiro_bookmarked_codes_v2',
  docs: 'admiro_doc_checked_v2',
  refresh: 'admiro_refresh_token_v2',
  anon: 'admiro_anon_session_v2',
  subscription: 'admiro_subscription_v1',
};

function getOrCreateDeviceId(): string {
  const existing = localStorage.getItem(KEYS.deviceId);
  if (existing && existing !== 'guest') return existing;
  const fresh = `anon_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
  localStorage.setItem(KEYS.deviceId, fresh);
  return fresh;
}

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export const session = {
  get token(): string | null {
    return localStorage.getItem(KEYS.token);
  },
  get user(): UserRecord | null {
    return readJson<UserRecord | null>(KEYS.user, null);
  },
  get userId(): string {
    return this.user?.id || getOrCreateDeviceId();
  },
  get refreshToken(): string | null {
    return localStorage.getItem(KEYS.refresh);
  },
  /** Anonymous id so guests keep follow-up context; never tied to personal data. */
  get anonSessionId(): string {
    let id = localStorage.getItem(KEYS.anon);
    if (!id) {
      id = (crypto.randomUUID?.() || `${Date.now()}${Math.random()}`).replace(/[^A-Za-z0-9]/g, '').slice(0, 32);
      localStorage.setItem(KEYS.anon, id);
    }
    return id;
  },
  get subscription(): SubscriptionStatus | null {
    return this.token ? readJson<SubscriptionStatus | null>(KEYS.subscription, null) : null;
  },
  /** Signed in with an active plan. The backend enforces this too (401/402); this only picks the screen. */
  get hasAccess(): boolean {
    return Boolean(this.token && this.subscription?.active);
  },
  set(token: string, user: UserRecord, refreshToken?: string | null, subscription?: SubscriptionStatus | null) {
    localStorage.setItem(KEYS.token, token);
    localStorage.setItem(KEYS.user, JSON.stringify(user));
    if (refreshToken) localStorage.setItem(KEYS.refresh, refreshToken);
    if (subscription !== undefined) this.setSubscription(subscription);
    emitAccess();
  },
  setSubscription(sub: SubscriptionStatus | null) {
    if (sub) localStorage.setItem(KEYS.subscription, JSON.stringify(sub));
    else localStorage.removeItem(KEYS.subscription);
    emitAccess();
  },
  setTokens(token: string, refreshToken?: string | null) {
    localStorage.setItem(KEYS.token, token);
    if (refreshToken) localStorage.setItem(KEYS.refresh, refreshToken);
  },
  clear() {
    localStorage.removeItem(KEYS.token);
    localStorage.removeItem(KEYS.refresh);
    localStorage.removeItem(KEYS.user);
    localStorage.removeItem(KEYS.profile);
    localStorage.removeItem(KEYS.subscription);
    const fresh = `anon_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
    localStorage.setItem(KEYS.deviceId, fresh);
    emitAccess();
  },
  resetAll() {
    this.clear();
    localStorage.removeItem(KEYS.shortlist);
    localStorage.removeItem(KEYS.bookmarks);
    localStorage.removeItem(KEYS.docs);
    localStorage.removeItem('admiro_profile');
    localStorage.removeItem('admiro_shortlist_codes');
    localStorage.removeItem('admiro_bookmarked_codes');
    localStorage.removeItem('admiro_doc_checked');
  },
};

export const localStore = {
  getProfile(): StudentProfile {
    const user = session.user;
    const saved = readJson<Partial<StudentProfile> | null>(KEYS.profile, null);
    return {
      user_id: user?.id || saved?.user_id || session.userId,
      name: saved?.name || user?.name || '',
      role: saved?.role || 'student',
      exam: saved?.exam || 'MHT-CET',
      percentile: typeof saved?.percentile === 'number' ? saved.percentile : null,
      category: saved?.category || 'OPEN',
      district: saved?.district || '',
      branches: Array.isArray(saved?.branches) ? saved.branches : [],
      locations: Array.isArray(saved?.locations) ? saved.locations : [],
      is_confirmed: Boolean(saved?.is_confirmed),
    };
  },
  saveProfile(p: Partial<StudentProfile>): StudentProfile {
    const merged = { ...this.getProfile(), ...p };
    localStorage.setItem(KEYS.profile, JSON.stringify(merged));
    return merged;
  },
  getShortlistedCodes(): string[] {
    return readJson<string[]>(KEYS.shortlist, []);
  },
  toggleShortlist(code: string): string[] {
    const cur = this.getShortlistedCodes();
    const next = cur.includes(code) ? cur.filter((x) => x !== code) : [...cur, code];
    localStorage.setItem(KEYS.shortlist, JSON.stringify(next));
    return next;
  },
  getBookmarks(): string[] {
    return readJson<string[]>(KEYS.bookmarks, []);
  },
  toggleBookmark(code: string): string[] {
    const cur = this.getBookmarks();
    const next = cur.includes(code) ? cur.filter((x) => x !== code) : [...cur, code];
    localStorage.setItem(KEYS.bookmarks, JSON.stringify(next));
    return next;
  },
  getDocChecks(): Record<string, boolean> {
    return readJson<Record<string, boolean>>(KEYS.docs, {});
  },
  toggleDocCheck(docName: string): Record<string, boolean> {
    const cur = this.getDocChecks();
    const next = { ...cur, [docName]: !cur[docName] };
    localStorage.setItem(KEYS.docs, JSON.stringify(next));
    return next;
  },
};

export function mapRawTier(rawTier: unknown, cutoff: number | null, userPct: number | null): Tier {
  const t = String(rawTier || '').toLowerCase();
  if (t === 'unavailable') return 'unavailable';
  if (t === 'reach') return 'reach';
  if (t === 'safe' || t === 'safety' || t.includes('attainable')) return 'safe';
  if (t === 'match' || t === 'target' || t.includes('competitive')) return 'match';
  // No client-side guess from historical cutoffs: the backend model decides, otherwise unavailable.
  void cutoff; void userPct;
  return 'unavailable';
}

export function normalizeCollegeItem(r: Record<string, unknown>, userPct: number | null, idx = 0): CollegeItem {
  const s = (keys: string[], fallback = '') => {
    for (const k of keys) if (r[k] != null && String(r[k]).trim() !== '') return String(r[k]);
    return fallback;
  };
  const n = (keys: string[]): number | null => {
    for (const k of keys) {
      const v = r[k];
      if (typeof v === 'number' && !Number.isNaN(v)) return v;
    }
    return null;
  };

  const feeData = (r.fee_data && typeof r.fee_data === 'object' ? (r.fee_data as Record<string, unknown>) : {}) || {};
  const plcData = (r.placement_data && typeof r.placement_data === 'object' ? (r.placement_data as Record<string, unknown>) : {}) || {};
  const code = s(['institute_code', 'college_code', 'id'], `inst-${idx}`);
  const cutoff = n(['closing_percentile', 'cutoff_percentile', 'cutoff', 'percentile', 'last_cutoff']);

  return {
    id: code,
    institute_code: code,
    institute_name: s(['institute_name', 'college_name', 'name'], 'Engineering Institute'),
    city: s(['city', 'district', 'location'], 'Maharashtra'),
    district: s(['district', 'city', 'location'], 'Maharashtra'),
    autonomy_type: s(['autonomy_type', 'institution_type'], 'Affiliated'),
    branch: s(['branch', 'course_name', 'course'], 'Computer Engineering'),
    branches: Array.isArray(r.branches) ? r.branches.map(String) : undefined,
    category: s(['category'], 'GOPENS'),
    closing_percentile: cutoff,
    closing_rank: n(['closing_rank', 'rank']),
    predicted_cutoff: n(['predicted_cutoff']),
    predicted_rank: n(['predicted_rank']),
    academic_year: s(['academic_year', 'year']) || null,
    round: n(['round']),
    choice_code: s(['choice_code']) || null,
    evidence_id: s(['evidence_id']) || null,
    tier: mapRawTier(r.tier, cutoff, userPct),
    prediction: (r.prediction as Prediction | undefined) ?? null,
    annual_fee: n(['annual_fee', 'effective_annual_fee']) ?? (typeof feeData.total_annual_fee === 'number' ? feeData.total_annual_fee : null),
    concession_data: (r.concession_data as ConcessionData | undefined) ?? null,
    median_package: n(['median_package']) ?? (typeof plcData.median_package === 'number' ? plcData.median_package : null),
    highest_package: n(['highest_package']) ?? (typeof plcData.highest_package === 'number' ? plcData.highest_package : null),
    naac_grade: s(['naac_grade']) || (typeof feeData.naac_grade === 'string' ? feeData.naac_grade : null),
    popularity_score: n(['popularity_score']),
    roi_tier: s(['roi_tier']) || null,
    roi_ratio: n(['roi_ratio']),
    chance_percent: n(['chance_percent']),
    chance_band: (['safe', 'target', 'dream'].includes(String(r.chance_band)) ? r.chance_band : 'unknown') as ChanceBand,
  };
}

export function normalizeCategoryCode(cat: string): string {
  const c = (cat || 'OPEN').trim().toUpperCase();
  if (c === 'OPEN' || c === 'GENERAL') return 'GOPENS';
  if (c === 'OBC') return 'GOBCS';
  if (c === 'SC') return 'GSCS';
  if (c === 'ST') return 'GSTS';
  return c;
}

type AuthResult = { success: boolean; token: string; refresh_token?: string; user: UserRecord; subscription?: SubscriptionStatus | null };

let refreshInFlight: Promise<boolean> | null = null;

/** Exchange the refresh token for a new pair. Concurrent 401s share one refresh call. */
async function refreshSession(): Promise<boolean> {
  const rt = session.refreshToken;
  if (!rt) return false;
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', ...CLIENT_HEADERS },
          body: JSON.stringify({ refresh_token: rt }),
        });
        if (!res.ok) return false;
        const data = (await res.json()) as AuthResult;
        session.setTokens(data.token, data.refresh_token);
        return true;
      } catch {
        return false;
      } finally {
        setTimeout(() => {
          refreshInFlight = null;
        }, 0);
      }
    })();
  }
  return refreshInFlight;
}

async function req<T>(path: string, init: RequestInit & { timeoutMs?: number } = {}, retried = false): Promise<T> {
  const { timeoutMs = 20000, ...rest } = init;
  const isForm = rest.body instanceof FormData;
  const headers: Record<string, string> = {
    ...CLIENT_HEADERS,
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...((rest.headers as Record<string, string>) || {}),
  };
  if (session.token && !headers.Authorization) {
    headers.Authorization = `Bearer ${session.token}`;
  }

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...rest, headers, signal: ctrl.signal });
  } catch (e) {
    const where = API_BASE || window.location.origin;
    const why = e instanceof DOMException && e.name === 'AbortError' ? ` (no response in ${Math.round(timeoutMs / 1000)}s)` : '';
    throw new ApiError(`Cannot reach the Admiro backend at ${where}${why}.`, 0, 'network');
  } finally {
    clearTimeout(timer);
  }
  if (res.status === 401 && !retried && session.token && !path.startsWith('/api/auth/')) {
    if (await refreshSession()) {
      const { Authorization: _drop, ...others } = headers;
      return req<T>(path, { ...init, headers: others }, true);
    }
    session.clear(); // refresh failed: session is over
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const code: string | undefined = data?.error?.code;
    const msg = (data && (data.detail || data.error?.message || data.message)) || `Request failed (${res.status})`;
    if (res.status === 402 || code === 'SUBSCRIPTION_REQUIRED') {
      // The server is the source of truth: flip the cached flag so guards send the user to /pricing.
      if (session.subscription?.active !== false) {
        session.setSubscription({ required: true, active: false, subscription: null, payment_provider: session.subscription?.payment_provider || 'mock' });
      }
      throw new ApiError(String(msg), 402, 'SUBSCRIPTION_REQUIRED');
    }
    if (res.status === 429) throw new ApiError('You are sending requests too quickly. Please wait a moment.', 429, code);
    if (code === 'maintenance' || code === 'feature_disabled') signalConfigStale();
    throw new ApiError(String(msg), res.status, code);
  }
  return data as T;
}

export type JourneyEvent = {
  event_id: string;
  cycle_year: string;
  event_type: string;
  title: string;
  description?: string | null;
  source_url: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  actual_date: string | null;
  status: 'scheduled' | 'ongoing' | 'completed' | 'revised' | 'cancelled';
  revision: number;
  last_verified_at: string;
  last_changed_at: string;
  date_known: boolean;
  timing: 'upcoming' | 'ongoing' | 'past' | 'unknown';
};
export type JourneyFeed = {
  events: JourneyEvent[];
  verification: { state: 'verified' | 'stale' | 'no_events'; message: string; last_verified_at: string | null };
  source_policy: string;
};

/* ---------------------------------------------------------- admission + growth */
export type Check = { id: string; status: 'ok' | 'warn' | 'fail'; message: string };
export type OptionChoice = {
  institute_code: string;
  institute_name?: string;
  branch: string;
  choice_code?: string | null;
  district?: string | null;
  category?: string | null;
  preference_no?: number;
  predicted_cutoff?: number | null;
  closing_percentile?: number | null;
  chance?: number | null;
  band?: ChanceBand;
};
export type OptionAudit = {
  overall: 'ok' | 'warn' | 'fail';
  checks: Check[];
  bands: Record<ChanceBand, number>;
  choices: OptionChoice[];
  disclaimer: string;
};
export type OptionForm = { choices: OptionChoice[]; updated_at?: string | null; audit: OptionAudit | null; saved?: boolean };
export type AllotmentInput = {
  cap_round: number;
  allotted: boolean;
  institute_name?: string;
  institute_code?: string;
  branch?: string;
  choice_code?: string;
  preference_no?: number | null;
  last_round?: boolean;
  language?: string;
};
export type AllotmentAdvice = {
  decision: 'AUTO_FREEZE' | 'FREEZE' | 'FLOAT' | 'SLIDE' | 'NOT_ALLOTTED';
  title: string;
  explanation: string;
  steps: string[];
  preference_no?: number | null;
  higher_choices: { preference_no: number; institute_name?: string; branch: string; chance?: number | null }[];
  disclaimer: string;
};
export type SimRound = {
  round: number; preference_no: number | null; upgraded: boolean; institute_code?: string; institute_name?: string;
  branch?: string; choice_code?: string; closing_percentile?: number; margin?: number; seat_category?: string; evidence_id?: string;
};
export type SimResult = {
  percentile: number; category: string; female: boolean; year: string; years: string[]; choices_count: number;
  simulation: { year: string; rounds: SimRound[]; final: SimRound | null; first_seat_round: number | null; auto_freeze_round: number | null; choices_without_data: number };
  tougher: { year: string; final: SimRound | null } | null; other_year: { year: string; final: SimRound | null } | null;
  lines: { kind: 'round' | 'final' | 'warn' | 'info'; text: string }[]; disclaimer: string;
};
export type IncomeBand = 'upto_2_5' | 'upto_8' | 'above_8';
export type CostRow = {
  institute_code: string; institute_name?: string; fee_available: boolean; fee_year?: string; fee_source?: string;
  fra_fee_per_year?: number; tuition_per_year?: number; development_per_year?: number; other_fees_per_year?: number;
  scheme?: { id: string; name: string; saving_per_year: number } | null; fees_you_pay_per_year?: number; living_per_year: number;
  total_per_year?: number; total_4_years?: number; saving_4_years?: number; full_fee_4_years?: number;
  hostel_docs: { title: string; url: string }[]; note?: string; cheapest: boolean;
};
export type CostInput = { income_band?: IncomeBand | null; female?: boolean; tfws_seat?: boolean; hostel_mess?: number; travel?: number; books_other?: number; institute_codes?: string[] };
export type CostResult = {
  category: string; income_band: IncomeBand | null; years: number; colleges: CostRow[]; headline: string;
  schemes: { id: string; name: string; rule: string; source: string }[]; portal: string; rules_reviewed: string; disclaimer: string;
};
export type AllotmentRecord = { id: string; cap_round: number; allotment: AllotmentInput; decision?: string; created_at: string };
export type CollegeExtras = {
  institute_code: string;
  website: string | null;
  phone: string | null;
  email: string | null;
  taluka: string | null;
  district: string | null;
  hostel_documents: { title: string; url: string }[];
  home_district: string | null;
  distance_km: number | null;
};
export type AppNotification = { id: number; event_id: string; kind: string; message: string; created_at: string; read_at: string | null };
export type StudentSummary = {
  student_id: string;
  name: string;
  email?: string;
  joined_at?: string;
  last_login_at?: string | null;
  plan: { active: boolean; expires_at?: string | null; plan_name?: string | null };
  profile: { percentile: number | null; category: string | null; branches: string[]; locations: string[]; district?: string | null };
  option_form: { count: number; updated_at: string | null; top: { institute_name?: string; branch?: string }[] };
  aptitude: { taken_at: string | null; top_branches: { name: string; fit?: number }[] };
  practice: { score: number; max_score: number; taken_at: string; percent?: number }[];
  allotments: { cap_round: number; institute_name?: string; branch?: string; decision?: string; created_at: string }[];
  checklist: { done: number; total: number };
  documents: { filename: string; doc_type?: string; created_at: string }[];
  notes?: CounsellorNote[];
  counsellor_notes?: CounsellorNote[];
  recent_chat?: { role: string; content: string; created_at?: string }[];
};
export type CounsellorNote = { id: string; note: string; shared: boolean; created_at: string; author?: string | null };
export type StaffStudent = {
  student_id: string;
  name: string;
  email: string;
  joined_at: string;
  last_login_at?: string | null;
  percentile?: number | null;
  category?: string | null;
  plan_active: boolean;
};
export type Insights = {
  days: number;
  popular_questions: { question: string; count: number }[];
  questions_asked: number;
  signups_by_day: { date: string; count: number }[];
  signups: number;
  active_subscriptions: number;
  total_users: number;
  payments?: { orders: number; amount_paise: number; by_plan: Record<string, { orders: number; amount_paise: number }>; includes_test_payments: boolean };
};
export type ReferralSummary = { code: string; link: string; invited: number; rewarded: number; reward_days: number };
export type WhatsAppStatus = { enabled: boolean; linked: boolean; phone: string | null; linked_at: string | null; display_number: string | null };

export const api = {
  baseUrl: API_BASE,

  async journeyEvents(): Promise<JourneyFeed> {
    return req<JourneyFeed>('/api/journey/events');
  },
  async journeyChecklist(): Promise<Record<string, boolean>> {
    const r = await req<{ items: Record<string, boolean> }>('/api/journey/checklist');
    return r.items || {};
  },
  async setJourneyChecklist(key: string, done: boolean) {
    return req(`/api/journey/checklist/${encodeURIComponent(key)}`, { method: 'PUT', body: JSON.stringify({ done }) });
  },

  async register(body: { name: string; email: string; password: string; consent?: boolean; referral_code?: string }) {
    return req<AuthResult>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ consent: true, ...body }),
    });
  },

  async config(): Promise<AppConfig> {
    return req<AppConfig>('/api/config', { timeoutMs: 8000 });
  },

  /** Google sign-in / sign-up. 409 code `google_link_required`: send the existing account's password once. */
  async googleLogin(body: { id_token: string; consent?: boolean; password?: string; referral_code?: string }) {
    return req<AuthResult & { created?: boolean }>('/api/auth/google', { method: 'POST', body: JSON.stringify(body) });
  },

  async chatFeedback(body: { rating: 1 | -1; query: string; answer: string; language: string; comment?: string }) {
    return req<{ success: boolean }>('/api/feedback', { method: 'POST', body: JSON.stringify(body) });
  },

  async login(body: { email: string; password: string }) {
    return req<AuthResult>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(body),
    });
  },

  /** Revoke tokens server-side (best effort), then clear local session. */
  async logout() {
    try {
      if (session.token) {
        await req('/api/auth/logout', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: session.refreshToken }),
        });
      }
    } catch {
      // already expired/revoked — nothing to do
    } finally {
      session.clear();
    }
  },

  // ---- subscription -------------------------------------------------------
  async plans() {
    return req<{ success: boolean; plans: Plan[]; payment_provider: string }>('/api/subscription/plans');
  },
  async subscriptionStatus(): Promise<SubscriptionStatus | null> {
    if (!session.token) {
      session.setSubscription(null);
      return null;
    }
    const r = await req<{ success: boolean } & SubscriptionStatus>('/api/subscription/status');
    const status = { required: r.required, active: r.active, subscription: r.subscription, payment_provider: r.payment_provider };
    session.setSubscription(status);
    return status;
  },
  async checkout(planId: string) {
    return req<{ success: boolean; checkout: Checkout }>('/api/subscription/checkout', { method: 'POST', body: JSON.stringify({ plan_id: planId }) });
  },
  async activate(body: { order_id: string; payment_id?: string; signature?: string }) {
    const r = await req<{ success: boolean } & SubscriptionStatus>('/api/subscription/activate', { method: 'POST', body: JSON.stringify(body) });
    const status = { required: r.required, active: r.active, subscription: r.subscription, payment_provider: r.payment_provider };
    session.setSubscription(status);
    return status;
  },

  async getProfile(userId = session.userId) {
    const raw = await req<Record<string, unknown>>(`/api/onboarding/profile/${encodeURIComponent(userId)}`);
    const pInfo = (raw.personal_info as Record<string, unknown>) || {};
    const aInfo = (raw.academic_info as Record<string, unknown>) || {};
    const mInfo = (raw.marks_info as Record<string, unknown>) || {};
    const iInfo = (raw.interests_info as Record<string, unknown>) || {};

    if (!raw.is_new_profile) {
      const pctRaw = mInfo.mht_cet_percentile ?? mInfo.percentile ?? mInfo.overall_percentage ?? mInfo.percentage;
      const pctNum = typeof pctRaw === 'number' ? pctRaw : pctRaw != null ? Number(pctRaw) : null;
      return localStore.saveProfile({
        user_id: String(raw.user_id || userId),
        name: String(pInfo.fullName || session.user?.name || ''),
        role: pInfo.role === 'parent' ? 'parent' : 'student',
        exam: String(aInfo.exam || 'MHT-CET'),
        percentile: pctNum != null && !Number.isNaN(pctNum) ? pctNum : null,
        category: String(aInfo.category || pInfo.category || 'OPEN'),
        district: String(pInfo.district || ((iInfo.locations as string[] | undefined)?.[0]) || ''),
        branches: Array.isArray(iInfo.branches) ? (iInfo.branches as string[]) : [],
        locations: Array.isArray(iInfo.locations) ? (iInfo.locations as string[]) : [],
        is_confirmed: Boolean(raw.is_confirmed),
      });
    }
    return localStore.getProfile();
  },

  async saveOnboarding(payload: {
    user_id: string;
    current_step: number;
    is_confirmed: boolean;
    personal_info?: Record<string, unknown>;
    academic_info?: Record<string, unknown>;
    marks_info?: Record<string, unknown>;
    interests_info?: Record<string, unknown>;
  }) {
    return req<{ success: boolean; user_id: string; saved_step: number }>('/api/onboarding/save', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async syncProfile(profile: StudentProfile) {
    localStore.saveProfile(profile);
    if (!session.hasAccess) return profile;
    try {
      await this.saveOnboarding({
        user_id: session.userId,
        current_step: 5,
        is_confirmed: true,
        personal_info: { fullName: profile.name || session.user?.name || 'Student', role: profile.role, district: profile.district, category: profile.category },
        academic_info: { exam: profile.exam, category: profile.category },
        marks_info: profile.percentile != null ? { mht_cet_percentile: profile.percentile, percentage: profile.percentile } : {},
        interests_info: { branches: profile.branches, locations: profile.locations },
      });
    } catch {
      // Keep local update if backend is temporarily unreachable
    }
    return profile;
  },

  async chat(query: string, opts: { language?: string; uploadedDocId?: string | null } = {}) {
    return req<ChatApiResponse>('/api/chat', {
      method: 'POST',
      timeoutMs: 90000,
      body: JSON.stringify({
        query,
        user_id: session.userId,
        session_id: session.token ? undefined : session.anonSessionId,
        language: opts.language || 'en',
        uploaded_doc_id: opts.uploadedDocId || undefined,
      }),
    });
  },

  async uploadPdf(file: File) {
    const form = new FormData();
    form.append('file', file, file.name);
    return req<{ success: boolean; document: UploadedDoc }>('/api/chat/upload-pdf', { method: 'POST', body: form, timeoutMs: 120000 });
  },
  async deleteDocument(docId: string) {
    return req<{ success: boolean }>(`/api/chat/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' });
  },
  async transcribe(audio: Blob, language: string) {
    const form = new FormData();
    const ext = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'm4a' : 'webm';
    form.append('file', audio, `voice.${ext}`);
    form.append('language', language);
    return req<{ success: boolean; text: string; language: string }>('/api/chat/transcribe', { method: 'POST', body: form, timeoutMs: 120000 });
  },
  /** Download an owner-bound shortlist PDF with the bearer token (no token in the URL). */
  async downloadPdf(pdfUrl: string, filename = 'Admiro_College_Shortlist.pdf') {
    const url = /^https?:\/\//.test(pdfUrl) ? pdfUrl : `${API_BASE}${pdfUrl}`;
    const res = await fetch(url, { headers: { ...CLIENT_HEADERS, ...(session.token ? { Authorization: `Bearer ${session.token}` } : {}) } });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      const msg = data?.detail || data?.error?.message || `Download failed (${res.status})`;
      throw new ApiError(String(msg), res.status, data?.error?.code);
    }
    const blob = await res.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  },

  async getChatHistory(userId = session.userId) {
    // History is per account: never request it without a token.
    if (!session.token) return { success: true, history: [] as { role: string; content: string; matched_college?: string; created_at?: string }[] };
    return req<{ success: boolean; history: { role: string; content: string; matched_college?: string; created_at?: string }[] }>(
      `/api/chat/history/${encodeURIComponent(userId)}`,
    );
  },

  async searchColleges(params: {
    branch?: string;
    category?: string;
    location?: string;
    percentile?: number | null;
    min_percentile?: number;
    max_percentile?: number;
    query?: string;
    limit?: number;
  }) {
    const qs = new URLSearchParams();
    if (params.branch) qs.set('branch', params.branch);
    if (params.category) qs.set('category', normalizeCategoryCode(params.category));
    if (params.location && params.location !== 'Anywhere in Maharashtra') qs.set('location', params.location);
    if (params.percentile != null) qs.set('percentile', String(params.percentile));
    if (params.min_percentile != null) qs.set('min_percentile', String(params.min_percentile));
    if (params.max_percentile != null) qs.set('max_percentile', String(params.max_percentile));
    if (params.query) qs.set('query', params.query);
    if (params.limit != null) qs.set('limit', String(params.limit));
    return req<{ success: boolean; mode: string; total: number; results: Record<string, unknown>[] }>(`/api/colleges/search?${qs.toString()}`);
  },

  async getCollegeDetail(code: string, category?: string, percentile?: number | null) {
    const qs = new URLSearchParams();
    if (category) qs.set('category', normalizeCategoryCode(category));
    if (percentile != null) qs.set('percentile', String(percentile));
    const q = qs.toString();
    return req<{ success: boolean; college: Record<string, unknown> }>(`/api/colleges/${encodeURIComponent(code)}${q ? `?${q}` : ''}`);
  },

  async compareColleges(codes: string[], category?: string, branch?: string, percentile?: number | null) {
    const qs = new URLSearchParams({ codes: codes.join(',') });
    if (category) qs.set('category', normalizeCategoryCode(category));
    if (branch) qs.set('branch', branch);
    if (percentile != null) qs.set('percentile', String(percentile));
    return req<{ success: boolean; total: number; results: Record<string, unknown>[] }>(`/api/colleges/compare?${qs.toString()}`);
  },

  /** Streams /api/chat/stream (SSE over fetch). Falls back to the plain endpoint if streaming is unavailable. */
  async chatStream(query: string, opts: { language?: string; uploadedDocId?: string | null; feasibilityFilter?: 'all' | 'match_safe' | 'match_only' | 'safe_only' }, onEvent: (e: StreamEvent) => void): Promise<ChatApiResponse> {
    const body = JSON.stringify({
      query,
      user_id: session.userId,
      session_id: session.token ? undefined : session.anonSessionId,
      language: opts.language || 'en',
      uploaded_doc_id: opts.uploadedDocId || undefined,
      feasibility_filter: opts.feasibilityFilter || undefined,
    });
    let res: Response;
    try {
      res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream', ...CLIENT_HEADERS, ...(session.token ? { Authorization: `Bearer ${session.token}` } : {}) },
        body,
      });
    } catch {
      return api.chat(query, opts);
    }
    if (!res.ok || !res.body) {
      // Non-stream errors (401 refresh, 402 paywall, 429) are handled by the regular path.
      return api.chat(query, opts);
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    let final: ChatApiResponse | null = null;
    let failure: string | null = null;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let cut: number;
      while ((cut = buf.indexOf('\n\n')) >= 0) {
        const chunk = buf.slice(0, cut);
        buf = buf.slice(cut + 2);
        let ev = 'message';
        const dataLines: string[] = [];
        for (const line of chunk.split('\n')) {
          if (line.startsWith('event:')) ev = line.slice(6).trim();
          else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
        }
        let data: unknown = {};
        try { data = JSON.parse(dataLines.join('\n') || '{}'); } catch { continue; }
        const e = { event: ev, data } as StreamEvent;
        if (e.event === 'result') final = e.data;
        if (e.event === 'error') failure = e.data.message;
        onEvent(e);
      }
    }
    if (final) return final;
    throw new ApiError(failure || 'The answer stream ended early. Please try again.', 0, 'stream');
  },
  async suggestions(language: string) {
    if (!session.token) return { success: true, suggestions: [] as string[] };
    return req<{ success: boolean; suggestions: string[] }>(`/api/chat/suggestions?language=${encodeURIComponent(language)}`);
  },
  async voiceStatus() {
    return req<VoiceStatus & { success?: boolean }>('/api/chat/voice/status');
  },

  aptitudeQuestions(language: string) {
    return req<{ success: boolean } & AptitudeQuestions>(`/api/career/aptitude/questions?language=${encodeURIComponent(language)}`);
  },
  submitAptitude(answers: Record<string, number>, language: string) {
    return req<{ success: boolean; result: AptitudeResult }>('/api/career/aptitude/submit', { method: 'POST', body: JSON.stringify({ answers, language }) });
  },
  latestAptitude(language: string) {
    return req<{ success: boolean; result: AptitudeResult | null }>(`/api/career/aptitude/latest?language=${encodeURIComponent(language)}`);
  },
  branches(language: string) {
    return req<{ success: boolean; branches: Branch[]; note?: string }>(`/api/career/branches?language=${encodeURIComponent(language)}`);
  },
  practiceMeta(language: string) {
    return req<{ success: boolean } & PracticeMeta>(`/api/career/practice/meta?language=${encodeURIComponent(language)}`);
  },
  startPractice(subject: string, count: number, weakTopicsFirst: boolean) {
    return req<{ success: boolean } & PracticeTest>('/api/career/practice/start', { method: 'POST', body: JSON.stringify({ subject, count, weak_topics_first: weakTopicsFirst }) });
  },
  submitPractice(testId: string, answers: Record<string, number>, timeTakenSeconds: number, language: string) {
    return req<{ success: boolean; result: PracticeResult }>('/api/career/practice/submit', {
      method: 'POST',
      body: JSON.stringify({ test_id: testId, answers, time_taken_seconds: timeTakenSeconds, language }),
    });
  },
  practiceHistory() {
    return req<{ success: boolean; attempts: PracticeAttempt[]; weak_topics?: string[] }>('/api/career/practice/history');
  },
  checkDocument(file: File, language: string) {
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('language', language);
    return req<{ success: boolean; document: UploadedDoc; check: DocCheck }>('/api/documents/check', { method: 'POST', body: form, timeoutMs: 120000 });
  },
  /** The student's own college-list report, in their language. */
  async downloadReport(language: string) {
    return api.downloadPdf(`/api/reports/college-list?language=${encodeURIComponent(language)}`, 'Admiro_College_Report.pdf');
  },
  /* admission tools */
  optionForm(language: string) {
    return req<OptionForm>(`/api/admission/option-form?language=${encodeURIComponent(language)}`);
  },
  saveOptionForm(choices: OptionChoice[], language: string) {
    return req<OptionForm>('/api/admission/option-form', { method: 'PUT', body: JSON.stringify({ choices, language }) });
  },
  buildOptionForm(language: string) {
    return req<OptionForm>(`/api/admission/option-form/build?language=${encodeURIComponent(language)}`, { method: 'POST', timeoutMs: 60000 });
  },
  async checkOptionForm(choices: OptionChoice[], language: string) {
    return (await req<{ audit: OptionAudit }>('/api/admission/option-form/check', { method: 'POST', body: JSON.stringify({ choices, language }), timeoutMs: 45000 })).audit;
  },
  async addToOptionForm(c: OptionChoice, language: string): Promise<'added' | 'already'> {
    const form = await api.optionForm(language);
    const same = (x: OptionChoice) => x.institute_code === c.institute_code && x.branch.toLowerCase() === c.branch.toLowerCase();
    if (form.choices.some(same)) return 'already';
    await api.saveOptionForm([...form.choices, c], language);
    return 'added';
  },
  downloadOptionFormCsv() {
    return api.downloadPdf('/api/admission/option-form/export.csv', 'Admiro_Option_Form.csv');
  },
  async recordAllotment(body: AllotmentInput) {
    return req<{ id: string; allotment: AllotmentInput; advice: AllotmentAdvice }>('/api/admission/allotment', { method: 'POST', body: JSON.stringify(body) });
  },
  simulate(body: { percentile?: number | null; year?: string | null; female?: boolean }, language: string) {
    return req<SimResult>('/api/admission/simulate', { method: 'POST', body: JSON.stringify({ ...body, language }), timeoutMs: 45000 });
  },
  costs(body: CostInput, language: string) {
    return req<CostResult>('/api/admission/costs', { method: 'POST', body: JSON.stringify({ ...body, language }), timeoutMs: 45000 });
  },
  allotments() {
    return req<{ history: AllotmentRecord[]; prefill: Partial<AllotmentInput> | null }>('/api/admission/allotment');
  },
  async collegeExtras(code: string, district?: string) {
    const q = district ? `?district=${encodeURIComponent(district)}` : '';
    return (await req<{ extras: CollegeExtras }>(`/api/admission/colleges/${encodeURIComponent(code)}/extras${q}`)).extras;
  },
  async notifications() {
    return (await req<{ notifications: AppNotification[] }>('/api/journey/notifications')).notifications || [];
  },
  markNotificationRead(id: number) {
    return req(`/api/journey/notifications/${id}/read`, { method: 'POST' });
  },

  /* family, referrals, WhatsApp */
  familyInvite() {
    return req<{ code: string; expires_at: string; link: string }>('/api/family/invite', { method: 'POST' });
  },
  async familyParents() {
    return (await req<{ parents: { parent_id: string; name: string; email: string; linked_at: string }[] }>('/api/family/parents')).parents;
  },
  familyUnlink(parentId: string) {
    return req(`/api/family/parents/${encodeURIComponent(parentId)}`, { method: 'DELETE' });
  },
  familyLink(code: string) {
    return req<{ student_id: string; name?: string }>('/api/family/link', { method: 'POST', body: JSON.stringify({ code }) });
  },
  async familyChildren() {
    return (await req<{ children: { student_id: string; name: string; linked_at: string }[] }>('/api/family/children')).children;
  },
  async familyChild(id: string) {
    return (await req<{ student: StudentSummary }>(`/api/family/children/${encodeURIComponent(id)}`)).student;
  },
  familyReport(id: string, language: string) {
    return api.downloadPdf(`/api/family/children/${encodeURIComponent(id)}/report?language=${encodeURIComponent(language)}`, 'Admiro_College_Report.pdf');
  },
  referrals() {
    return req<ReferralSummary>('/api/referrals/me');
  },
  whatsappStatus() {
    return req<WhatsAppStatus>('/api/whatsapp/status');
  },
  whatsappLinkCode() {
    return req<{ code: string; expires_at: string; message: string; display_number: string | null }>('/api/whatsapp/link-code', { method: 'POST' });
  },
  whatsappUnlink() {
    return req('/api/whatsapp/link', { method: 'DELETE' });
  },

  /* counsellor / admin */
  staffStudents(q: string, offset = 0) {
    return req<{ students: StaffStudent[]; total: number }>(`/api/counsellor/students?q=${encodeURIComponent(q)}&offset=${offset}`);
  },
  async staffStudent(id: string) {
    return (await req<{ student: StudentSummary }>(`/api/counsellor/students/${encodeURIComponent(id)}`)).student;
  },
  staffAddNote(id: string, note: string, shared: boolean) {
    return req(`/api/counsellor/students/${encodeURIComponent(id)}/notes`, { method: 'POST', body: JSON.stringify({ note, shared }) });
  },
  staffInsights(days = 30) {
    return req<Insights>(`/api/counsellor/insights?days=${days}`);
  },
};
