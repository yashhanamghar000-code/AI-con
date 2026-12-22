import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import { getLanguage } from '@/lib/i18n';
import { Platform } from 'react-native';
import { fetch as expoFetch } from 'expo/fetch';
import type { Tier } from '@/constants/Theme';

export type DocStatus = 'done' | 'pending' | 'conditional' | 'notNeeded';

export type UserRecord = {
  id: string;
  name: string;
  email: string;
  role?: 'student' | 'parent' | 'counselor' | 'admin' | string;
  auth_provider?: 'password' | 'google' | 'both' | string;
};

export type I18nText = { en?: string; mr?: string; hi?: string };
export type Announcement = { id: string; title: I18nText; body: I18nText; level: 'info' | 'warning' | 'success'; audience: string; ends_at?: string | null };
export type AppConfig = {
  maintenance: { enabled: boolean; message: I18nText };
  features: Record<string, boolean>;
  announcements: Announcement[];
  app_version: { min_version: string; latest_version: string; store_url_android: string; store_url_ios: string; update_required: boolean };
  google: { enabled: boolean; web_client_id: string; android_client_id: string; ios_client_id: string };
};

/** Version of this app build (app.json "version"); the server compares it with the admin's minimum version. */
export const APP_VERSION: string = (Constants as unknown as { expoConfig?: { version?: string } | null }).expoConfig?.version || '';

/** Sent with every request so admin feature switches and messages can target the mobile app. */
export function clientHeaders(): Record<string, string> {
  return { 'X-Admiro-Client': 'app', ...(APP_VERSION ? { 'X-Admiro-App-Version': APP_VERSION } : {}), 'Accept-Language': getLanguage() };
}

type StaleListener = () => void;
const staleListeners = new Set<StaleListener>();
/** Called when the server says "maintenance" or "feature switched off", so the config is re-read at once. */
export function onConfigStale(fn: StaleListener): () => void {
  staleListeners.add(fn);
  return () => { staleListeners.delete(fn); };
}
function signalConfigStale() {
  staleListeners.forEach((fn) => { try { fn(); } catch { /* listener error */ } });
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
  base_annual_fee: number;
  effective_annual_fee: number;
  waiver_percentage: number;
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
  category: string;
  closing_percentile: number | null;
  closing_rank: number | null;
  predicted_cutoff?: number | null;
  prediction?: {
    status: 'ok' | 'unavailable';
    predicted_cutoff?: number | null;
    reason?: string | null;
    model_version?: string | null;
    training_period?: string | null;
    target_cycle?: string | null;
    difference?: number | null;
  } | null;
  predicted_rank?: number | null;
  academic_year?: string | null;
  round?: number | null;
  choice_code?: string | null;
  evidence_id?: string | null;
  tier: Tier;
  annual_fee?: number | null;
  concession_data?: ConcessionData | null;
  median_package?: number | null;
  naac_grade?: string | null;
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
  language?: string;
  uploaded_doc_id?: string | null;
};

const KEYS = {
  apiUrl: 'admiro_app_api_url',
  deviceId: 'admiro_app_device_id',
  token: 'admiro_app_token_v2',
  user: 'admiro_app_user_v2',
  profile: 'admiro_app_profile_v2',
  shortlist: 'admiro_app_shortlist_v2',
  bookmarks: 'admiro_app_bookmarks_v2',
  docs: 'admiro_app_docs_v2',
  refresh: 'admiro_app_refresh_token_v2',
  anon: 'admiro_app_anon_session_v2',
  subscription: 'admiro_app_subscription_v1',
};

function makeAnonId(): string {
  return `anon_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

// ---------------------------------------------------------------------------
// Backend URL resolution
// ---------------------------------------------------------------------------

export type ApiUrlSource = 'env' | 'custom' | 'web' | 'expo-host' | 'emulator' | 'simulator';
export type ResolvedApiUrl = { url: string; source: ApiUrlSource; note?: string };

const DEV_WEB_PORTS = new Set(['8081', '19006', '19000', '8082']);
const LOOPBACK = new Set(['localhost', '127.0.0.1', '0.0.0.0', '::1', '[::1]']);

/** "exp://192.168.1.5:8081/--/x" | "192.168.1.5:8081" -> "192.168.1.5" */
export function hostFromUri(uri: unknown): string | null {
  if (typeof uri !== 'string' || !uri.trim()) return null;
  const noScheme = uri.trim().replace(/^[a-z][a-z0-9+.-]*:\/\//i, '');
  const hostPort = noScheme.split('/')[0] || '';
  if (!hostPort) return null;
  if (hostPort.startsWith('[')) return hostPort.slice(0, hostPort.indexOf(']') + 1) || null;
  return hostPort.split(':')[0] || null;
}

function isTunnelHost(host: string): boolean {
  return /\.exp\.direct$|ngrok|\.expo\.dev$|loca\.lt$|trycloudflare/i.test(host);
}

function expoDevHosts(): string[] {
  const c = Constants as unknown as {
    expoConfig?: { hostUri?: string } | null;
    linkingUri?: string;
    expoGoConfig?: { debuggerHost?: string } | null;
    manifest2?: { extra?: { expoGo?: { debuggerHost?: string }; expoClient?: { hostUri?: string } } } | null;
    manifest?: { debuggerHost?: string; hostUri?: string } | null;
  };
  const raw = [
    c.expoConfig?.hostUri,
    c.expoGoConfig?.debuggerHost,
    c.manifest2?.extra?.expoGo?.debuggerHost,
    c.manifest2?.extra?.expoClient?.hostUri,
    c.manifest?.debuggerHost,
    c.manifest?.hostUri,
    c.linkingUri,
  ];
  const out: string[] = [];
  for (const r of raw) {
    const h = hostFromUri(r);
    if (h && !out.includes(h)) out.push(h);
  }
  return out;
}

/**
 * Work out where the FastAPI backend lives without any cached state:
 *  1. EXPO_PUBLIC_API_URL (explicit)
 *  2. Expo Web: same host as the page (dev server port -> :8000, otherwise same origin behind nginx)
 *  3. Expo Go / dev client: the LAN IP Metro is served from (hostUri / debuggerHost / linkingUri)
 *  4. Android emulator: 10.0.2.2 (host loopback); iOS simulator: localhost
 */
export function detectApiUrl(): ResolvedApiUrl {
  const envUrl = process.env.EXPO_PUBLIC_API_URL;
  if (envUrl && envUrl.trim()) return { url: envUrl.trim().replace(/\/$/, ''), source: 'env' };

  if (Platform.OS === 'web' && typeof window !== 'undefined' && window.location?.hostname) {
    const { protocol, hostname, port, origin } = window.location;
    if (!port || !DEV_WEB_PORTS.has(port)) {
      if (!LOOPBACK.has(hostname)) return { url: origin, source: 'web', note: 'same origin' };
    }
    return { url: `${protocol === 'https:' ? 'https:' : 'http:'}//${hostname}:8000`, source: 'web' };
  }

  let tunnel = false;
  for (const host of expoDevHosts()) {
    if (isTunnelHost(host)) {
      tunnel = true;
      continue;
    }
    if (LOOPBACK.has(host)) {
      // Metro on loopback: emulator/simulator (or `adb reverse`). Reach the host machine.
      if (Platform.OS === 'android') return { url: 'http://10.0.2.2:8000', source: 'emulator' };
      return { url: 'http://localhost:8000', source: 'simulator' };
    }
    return { url: `http://${host}:8000`, source: 'expo-host' };
  }
  const note = tunnel ? 'Expo tunnel mode cannot reach your local backend; set EXPO_PUBLIC_API_URL or a custom URL.' : undefined;
  if (Platform.OS === 'android') return { url: 'http://10.0.2.2:8000', source: 'emulator', note };
  return { url: 'http://localhost:8000', source: 'simulator', note };
}

/** Backwards-compatible helper. */
export function resolveDefaultApiUrl(): string {
  return detectApiUrl().url;
}

function cleanUrl(url: string): string {
  let u = url.trim().replace(/\/+$/, '');
  if (u && !/^https?:\/\//i.test(u)) u = `http://${u}`;
  return u.replace(/\/api$/i, '');
}

let customApiUrl: string | null = null;
let cachedDeviceId: string | null = null;
let cachedToken: string | null = null;
let cachedRefresh: string | null = null;
let cachedAnon: string | null = null;
let cachedUser: UserRecord | null = null;
let cachedSub: SubscriptionStatus | null = null;
let hydrated: Promise<void> | null = null;

// ---------------------------------------------------------------------------
// Subscription types + listeners
// ---------------------------------------------------------------------------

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
  provider: 'mock' | 'razorpay' | string;
  order_id: string;
  plan_id: string;
  amount_paise: number;
  currency: string;
  description: string;
  key_id?: string;
};

type AccessListener = () => void;
const accessListeners = new Set<AccessListener>();
/** Fires whenever login state or subscription state changes (guards re-render). */
export function onAccessChange(fn: AccessListener): () => void {
  accessListeners.add(fn);
  return () => {
    accessListeners.delete(fn);
  };
}
function emitAccess() {
  accessListeners.forEach((fn) => {
    try {
      fn();
    } catch {
      // listener errors must not break networking
    }
  });
}

export type ConnectionState = { status: 'unknown' | 'ok' | 'offline'; url: string; error?: string; checkedAt: number };
let connection: ConnectionState = { status: 'unknown', url: '', checkedAt: 0 };
const connListeners = new Set<(s: ConnectionState) => void>();
export function getConnectionState(): ConnectionState {
  return connection;
}
export function onConnectionChange(fn: (s: ConnectionState) => void): () => void {
  connListeners.add(fn);
  return () => {
    connListeners.delete(fn);
  };
}
function setConnection(next: Omit<ConnectionState, 'checkedAt'>) {
  if (next.status === connection.status && next.url === connection.url && next.error === connection.error) return;
  connection = { ...next, checkedAt: Date.now() };
  connListeners.forEach((fn) => fn(connection));
}

export class NetworkError extends Error {
  url: string;
  constructor(url: string, cause?: string) {
    super(`Cannot reach the Admiro backend at ${url}${cause ? ` (${cause})` : ''}.`);
    this.name = 'NetworkError';
    this.url = url;
  }
}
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

export async function hydrateSession(): Promise<void> {
  if (!hydrated) {
    hydrated = (async () => {
      try {
        const [u, devId, t, usr, rt, anon, sub] = await Promise.all([
          AsyncStorage.getItem(KEYS.apiUrl),
          AsyncStorage.getItem(KEYS.deviceId),
          AsyncStorage.getItem(KEYS.token),
          AsyncStorage.getItem(KEYS.user),
          AsyncStorage.getItem(KEYS.refresh),
          AsyncStorage.getItem(KEYS.anon),
          AsyncStorage.getItem(KEYS.subscription),
        ]);
        // A stored override that equals today's auto-detected URL is not an override: drop it,
        // so changing Wi-Fi networks later doesn't leave the app pinned to a stale IP.
        if (u && cleanUrl(u) !== detectApiUrl().url) customApiUrl = cleanUrl(u);
        else if (u) await AsyncStorage.removeItem(KEYS.apiUrl);
        if (devId && devId !== 'guest') {
          cachedDeviceId = devId;
        } else {
          cachedDeviceId = makeAnonId();
          await AsyncStorage.setItem(KEYS.deviceId, cachedDeviceId);
        }
        cachedToken = t;
        cachedRefresh = rt;
        cachedAnon = anon;
        cachedUser = usr ? (JSON.parse(usr) as UserRecord) : null;
        cachedSub = t && sub ? (JSON.parse(sub) as SubscriptionStatus) : null;
      } catch {
        cachedDeviceId = cachedDeviceId || makeAnonId();
      }
    })();
  }
  return hydrated;
}

export const session = {
  get token(): string | null {
    return cachedToken;
  },
  get user(): UserRecord | null {
    return cachedUser;
  },
  get refreshToken(): string | null {
    return cachedRefresh;
  },
  get subscription(): SubscriptionStatus | null {
    return cachedSub;
  },
  /** True when the signed-in user may use the workspace. */
  get hasAccess(): boolean {
    return Boolean(cachedToken && cachedSub?.active);
  },
  /** Anonymous id so guests keep follow-up context; never tied to personal data. */
  get anonSessionId(): string {
    if (!cachedAnon) {
      cachedAnon = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 12)}`;
      AsyncStorage.setItem(KEYS.anon, cachedAnon).catch(() => {});
    }
    return cachedAnon;
  },
  get userId(): string {
    if (cachedUser?.id) return cachedUser.id;
    if (!cachedDeviceId) cachedDeviceId = makeAnonId();
    return cachedDeviceId;
  },
  get apiUrl(): string {
    return (customApiUrl || detectApiUrl().url).replace(/\/$/, '');
  },
  get apiUrlSource(): ApiUrlSource {
    return customApiUrl ? 'custom' : detectApiUrl().source;
  },
  get customApiUrl(): string | null {
    return customApiUrl;
  },
  /** Pin a custom backend URL. Empty string, or the auto-detected URL, removes the override. */
  async setApiUrl(url: string) {
    const clean = url.trim() ? cleanUrl(url) : '';
    if (!clean || clean === detectApiUrl().url) {
      customApiUrl = null;
      await AsyncStorage.removeItem(KEYS.apiUrl);
    } else {
      customApiUrl = clean;
      await AsyncStorage.setItem(KEYS.apiUrl, clean);
    }
    setConnection({ status: 'unknown', url: session.apiUrl });
  },
  async set(token: string, user: UserRecord, refreshToken?: string | null, subscription?: SubscriptionStatus | null) {
    cachedToken = token;
    cachedUser = user;
    await AsyncStorage.setItem(KEYS.token, token);
    await AsyncStorage.setItem(KEYS.user, JSON.stringify(user));
    if (refreshToken) {
      cachedRefresh = refreshToken;
      await AsyncStorage.setItem(KEYS.refresh, refreshToken);
    }
    if (subscription !== undefined) await session.setSubscription(subscription);
    emitAccess();
  },
  async setSubscription(sub: SubscriptionStatus | null) {
    cachedSub = sub;
    if (sub) await AsyncStorage.setItem(KEYS.subscription, JSON.stringify(sub));
    else await AsyncStorage.removeItem(KEYS.subscription);
    emitAccess();
  },
  async setTokens(token: string, refreshToken?: string | null) {
    cachedToken = token;
    await AsyncStorage.setItem(KEYS.token, token);
    if (refreshToken) {
      cachedRefresh = refreshToken;
      await AsyncStorage.setItem(KEYS.refresh, refreshToken);
    }
  },
  async clear() {
    cachedToken = null;
    cachedRefresh = null;
    cachedUser = null;
    cachedSub = null;
    customApiUrl = null;
    cachedDeviceId = makeAnonId();
    await AsyncStorage.setItem(KEYS.deviceId, cachedDeviceId);
    await AsyncStorage.multiRemove([KEYS.token, KEYS.refresh, KEYS.user, KEYS.profile, KEYS.subscription, KEYS.apiUrl]);
    emitAccess();
  },
  async resetAll() {
    cachedToken = null;
    cachedRefresh = null;
    cachedUser = null;
    cachedSub = null;
    customApiUrl = null;
    cachedDeviceId = makeAnonId();
    await AsyncStorage.setItem(KEYS.deviceId, cachedDeviceId);
    await AsyncStorage.multiRemove([
      KEYS.token,
      KEYS.refresh,
      KEYS.user,
      KEYS.profile,
      KEYS.shortlist,
      KEYS.bookmarks,
      KEYS.docs,
      KEYS.subscription,
      KEYS.apiUrl,
      'admiro_app_profile',
      'admiro_app_shortlist',
      'admiro_app_bookmarks',
      'admiro_app_docs',
    ]);
    emitAccess();
  },
};

export const localStore = {
  async getProfile(): Promise<StudentProfile> {
    try {
      const raw = await AsyncStorage.getItem(KEYS.profile);
      const saved = raw ? (JSON.parse(raw) as Partial<StudentProfile>) : null;
      return {
        user_id: cachedUser?.id || saved?.user_id || session.userId,
        name: saved?.name || cachedUser?.name || '',
        role: saved?.role || 'student',
        exam: saved?.exam || 'MHT-CET',
        percentile: typeof saved?.percentile === 'number' ? saved.percentile : null,
        category: saved?.category || 'OPEN',
        district: saved?.district || '',
        branches: Array.isArray(saved?.branches) ? saved.branches : [],
        locations: Array.isArray(saved?.locations) ? saved.locations : [],
        is_confirmed: Boolean(saved?.is_confirmed),
      };
    } catch {
      return {
        user_id: session.userId,
        name: cachedUser?.name || '',
        role: 'student',
        exam: 'MHT-CET',
        percentile: null,
        category: 'OPEN',
        district: '',
        branches: [],
        locations: [],
        is_confirmed: false,
      };
    }
  },
  async saveProfile(patch: Partial<StudentProfile>): Promise<StudentProfile> {
    const cur = await this.getProfile();
    const next = { ...cur, ...patch };
    await AsyncStorage.setItem(KEYS.profile, JSON.stringify(next));
    return next;
  },
  async getList(key: string): Promise<string[]> {
    try {
      const raw = await AsyncStorage.getItem(key);
      return raw ? (JSON.parse(raw) as string[]) : [];
    } catch {
      return [];
    }
  },
  async toggleList(key: string, code: string): Promise<string[]> {
    const cur = await this.getList(key);
    const next = cur.includes(code) ? cur.filter((c) => c !== code) : [...cur, code];
    await AsyncStorage.setItem(key, JSON.stringify(next));
    return next;
  },
  getShortlist: () => localStore.getList(KEYS.shortlist),
  toggleShortlist: (code: string) => localStore.toggleList(KEYS.shortlist, code),
  getBookmarks: () => localStore.getList(KEYS.bookmarks),
  toggleBookmark: (code: string) => localStore.toggleList(KEYS.bookmarks, code),
  async getDocs(): Promise<Record<string, boolean>> {
    try {
      const raw = await AsyncStorage.getItem(KEYS.docs);
      return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
    } catch {
      return {};
    }
  },
  async toggleDoc(name: string): Promise<Record<string, boolean>> {
    const cur = await this.getDocs();
    const next = { ...cur, [name]: !cur[name] };
    await AsyncStorage.setItem(KEYS.docs, JSON.stringify(next));
    return next;
  },
};

export function normalizeCategoryCode(cat: string): string {
  const c = (cat || 'OPEN').trim().toUpperCase();
  if (c === 'OPEN' || c === 'GENERAL') return 'GOPENS';
  if (c === 'OBC') return 'GOBCS';
  if (c === 'SC') return 'GSCS';
  if (c === 'ST') return 'GSTS';
  return c;
}

export function mapRawTier(rawTier: unknown, cutoff: number | null, userPct: number | null): Tier {
  const t = String(rawTier || '').toLowerCase();
  if (t === 'unavailable') return 'unavailable';
  if (t === 'reach') return 'reach';
  if (t === 'safe' || t === 'safety' || t.includes('attainable')) return 'safe';
  if (t === 'match' || t === 'target' || t.includes('competitive')) return 'match';
  // No client-side guess from historical cutoffs: the backend model decides, otherwise unavailable.
  void cutoff;
  void userPct;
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
    prediction: (r.prediction as CollegeItem['prediction']) ?? null,
    annual_fee: n(['annual_fee', 'effective_annual_fee']) ?? (typeof feeData.total_annual_fee === 'number' ? feeData.total_annual_fee : null),
    concession_data: (r.concession_data as ConcessionData | undefined) ?? null,
    median_package: n(['median_package']) ?? (typeof plcData.median_package === 'number' ? plcData.median_package : null),
    naac_grade: s(['naac_grade']) || (typeof feeData.naac_grade === 'string' ? feeData.naac_grade : null),
    chance_percent: typeof r.chance_percent === 'number' ? r.chance_percent : null,
    chance_band: (['safe', 'target', 'dream'].includes(String(r.chance_band)) ? r.chance_band : 'unknown') as ChanceBand,
  };
}

type AuthResult = {
  success: boolean;
  token: string;
  refresh_token?: string;
  user: UserRecord;
  subscription?: SubscriptionStatus | null;
};

let refreshInFlight: Promise<boolean> | null = null;

const DEFAULT_TIMEOUT_MS = 15000;

/** fetch with a hard timeout; network failures become NetworkError naming the URL that was tried. */
async function fetchWithTimeout(url: string, init: RequestInit = {}, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<Response> {
  const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => ctrl.abort(), timeoutMs) : null;
  const base = url.replace(/(https?:\/\/[^/]+).*/, '$1');
  try {
    const headers = { ...clientHeaders(), ...((init.headers as Record<string, string>) || {}) };
    const res = await fetch(url, { ...init, headers, signal: ctrl?.signal });
    setConnection({ status: 'ok', url: base });
    return res;
  } catch (e) {
    const aborted = e instanceof Error && e.name === 'AbortError';
    const err = new NetworkError(base, aborted ? `no response in ${Math.round(timeoutMs / 1000)}s` : undefined);
    setConnection({ status: 'offline', url: base, error: err.message });
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }
}

/** Exchange the refresh token for a new pair. Concurrent 401s share one refresh call. */
async function refreshSession(): Promise<boolean> {
  const rt = session.refreshToken;
  if (!rt) return false;
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetchWithTimeout(`${session.apiUrl}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: rt }),
        });
        if (!res.ok) return false;
        const data = (await res.json()) as AuthResult;
        await session.setTokens(data.token, data.refresh_token);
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

type ReqInit = RequestInit & { timeoutMs?: number };

async function req<T>(path: string, init: ReqInit = {}, retried = false): Promise<T> {
  const { timeoutMs, ...rest } = init;
  const isForm = typeof FormData !== 'undefined' && rest.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...((rest.headers as Record<string, string>) || {}),
  };
  if (session.token && !headers.Authorization) {
    headers.Authorization = `Bearer ${session.token}`;
  }
  const res = await fetchWithTimeout(`${session.apiUrl}${path}`, { ...rest, headers }, timeoutMs);
  if (res.status === 401 && !retried && session.token && !path.startsWith('/api/auth/')) {
    if (await refreshSession()) {
      const { Authorization: _drop, ...others } = headers;
      return req<T>(path, { ...init, headers: others }, true);
    }
    await session.clear();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const code: string | undefined = data?.error?.code;
    const msg = (data && (data.detail || data.error?.message || data.message)) || `Request failed (${res.status})`;
    if (res.status === 402 || code === 'SUBSCRIPTION_REQUIRED') {
      // Server is the source of truth: drop the cached "active" flag so the guard sends the user to the paywall.
      if (session.subscription?.active !== false) {
        await session.setSubscription({
          required: true,
          active: false,
          subscription: null,
          payment_provider: session.subscription?.payment_provider || 'mock',
        });
      }
      throw new ApiError(String(msg), 402, 'SUBSCRIPTION_REQUIRED');
    }
    if (res.status === 429) throw new ApiError('You are sending requests too quickly. Please wait a moment.', 429, code);
    if (code === 'maintenance' || code === 'feature_disabled') signalConfigStale();
    throw new ApiError(String(msg), res.status, code);
  }
  return data as T;
}

export type ConnectionDiagnosis = {
  ok: boolean;
  url: string;
  source: ApiUrlSource;
  latencyMs?: number;
  version?: string;
  error?: string;
  healed?: boolean;
  note?: string;
};

async function probe(url: string): Promise<{ ok: boolean; ms: number; version?: string; error?: string }> {
  const t0 = Date.now();
  try {
    const res = await fetchWithTimeout(`${url}/api/health`, {}, 5000);
    const body = (await res.json().catch(() => ({}))) as { version?: string };
    return res.ok ? { ok: true, ms: Date.now() - t0, version: body.version } : { ok: false, ms: Date.now() - t0, error: `HTTP ${res.status}` };
  } catch (e) {
    return { ok: false, ms: Date.now() - t0, error: e instanceof Error ? e.message : String(e) };
  }
}

export type JourneyEvent = {
  event_id: string;
  event_type: string;
  title: string;
  source_url: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  status: string;
  revision: number;
  last_verified_at: string;
  date_known: boolean;
};
export type JourneyFeed = {
  events: JourneyEvent[];
  verification: { state: 'verified' | 'stale' | 'no_events'; message: string; last_verified_at: string | null };
};

export type UploadedDoc = {
  doc_id: string;
  filename: string;
  page_count: number;
  doc_type: string;
  summary: string;
  doc_type_label?: string;
  facts?: Record<string, unknown>;
  created_at?: string;
  read_with_ocr?: boolean;
  profile_suggestion?: ProfileSuggestion | null;
};
export type ProfileSuggestion = { percentile?: number | null; category?: string | null; name?: string | null; exam?: string | null };

/* ---------- Tools: aptitude, branches, practice, document check ---------- */
/** Which colleges the chat may suggest (same choices as the website's chat). */
export type FeasibilityFilter = 'all' | 'match_safe' | 'match_only' | 'safe_only';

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


/** A local file picked on device (expo-document-picker / expo-audio) or a browser File/Blob on web. */
export type LocalFile = { uri: string; name: string; mimeType: string; file?: Blob | null };

function appendFile(form: FormData, field: string, f: LocalFile) {
  if (f.file) {
    form.append(field, f.file, f.name);
  } else {
    // React Native's FormData accepts { uri, name, type } descriptors.
    form.append(field, { uri: f.uri, name: f.name, type: f.mimeType } as unknown as Blob);
  }
}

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
  async journeyEvents() {
    return req<JourneyFeed>('/api/journey/events');
  },
  async health() {
    return req<{ status: string; version: string }>('/api/health', { timeoutMs: 5000 });
  },
  /**
   * Test the configured URL; if a pinned custom URL is dead but auto-detection works,
   * drop the stale override (auto-heal) and report the URL that works.
   */
  async diagnose(): Promise<ConnectionDiagnosis> {
    const auto = detectApiUrl();
    const current = session.apiUrl;
    const first = await probe(current);
    if (first.ok) {
      return { ok: true, url: current, source: session.apiUrlSource, latencyMs: first.ms, version: first.version, note: auto.note };
    }
    if (session.customApiUrl && auto.url !== current) {
      const second = await probe(auto.url);
      if (second.ok) {
        await session.setApiUrl('');
        setConnection({ status: 'ok', url: auto.url });
        return { ok: true, url: auto.url, source: auto.source, latencyMs: second.ms, version: second.version, healed: true };
      }
    }
    return { ok: false, url: current, source: session.apiUrlSource, error: first.error, note: auto.note };
  },
  async register(body: { name: string; email: string; password: string; consent?: boolean; referral_code?: string }) {
    return req<AuthResult>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ consent: true, ...body }),
    });
  },
  /** Public app settings set by the Admiro team: maintenance, feature switches, announcements, versions, Google. */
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
  /** Revoke tokens server-side (best effort), then clear the local session. */
  async logout() {
    try {
      if (session.token) {
        await req('/api/auth/logout', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: session.refreshToken }),
        });
      }
    } catch {
      // already expired/revoked
    } finally {
      await session.clear();
    }
  },

  // ---- subscription -------------------------------------------------------
  async plans() {
    return req<{ success: boolean; plans: Plan[]; payment_provider: string }>('/api/subscription/plans');
  },
  /** Refresh subscription state from the server (no-op when signed out). */
  async subscriptionStatus(): Promise<SubscriptionStatus | null> {
    if (!session.token) {
      await session.setSubscription(null);
      return null;
    }
    const res = await req<{ success: boolean } & SubscriptionStatus>('/api/subscription/status');
    const status: SubscriptionStatus = {
      required: res.required,
      active: res.active,
      subscription: res.subscription,
      payment_provider: res.payment_provider,
    };
    await session.setSubscription(status);
    return status;
  },
  async checkout(planId: string) {
    return req<{ success: boolean; checkout: Checkout }>('/api/subscription/checkout', {
      method: 'POST',
      body: JSON.stringify({ plan_id: planId }),
    });
  },
  async activate(body: { order_id: string; payment_id?: string; signature?: string }) {
    const res = await req<{ success: boolean } & SubscriptionStatus>('/api/subscription/activate', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    const status: SubscriptionStatus = {
      required: res.required,
      active: res.active,
      subscription: res.subscription,
      payment_provider: res.payment_provider,
    };
    await session.setSubscription(status);
    return status;
  },

  async getProfile(userId = session.userId): Promise<StudentProfile> {
    const raw = await req<Record<string, unknown>>(`/api/onboarding/profile/${encodeURIComponent(userId)}`);
    if (raw.is_new_profile) return localStore.getProfile();

    const pInfo = (raw.personal_info as Record<string, unknown>) || {};
    const aInfo = (raw.academic_info as Record<string, unknown>) || {};
    const mInfo = (raw.marks_info as Record<string, unknown>) || {};
    const iInfo = (raw.interests_info as Record<string, unknown>) || {};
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
  },
  async syncProfile(profile: StudentProfile): Promise<StudentProfile> {
    await localStore.saveProfile(profile);
    if (!session.hasAccess) return profile;
    try {
      await req('/api/onboarding/save', {
        method: 'POST',
        body: JSON.stringify({
          user_id: session.userId,
          current_step: 5,
          is_confirmed: true,
          personal_info: { fullName: profile.name || 'Student', role: profile.role, district: profile.district, category: profile.category },
          academic_info: { exam: profile.exam, category: profile.category },
          marks_info: profile.percentile != null ? { mht_cet_percentile: profile.percentile, percentage: profile.percentile } : {},
          interests_info: { branches: profile.branches, locations: profile.locations },
        }),
      });
    } catch {
      // keep local copy if offline
    }
    return profile;
  },

  // ---- chat ---------------------------------------------------------------
  async chat(query: string, opts: { language?: string; uploadedDocId?: string | null; feasibilityFilter?: FeasibilityFilter } = {}) {
    return req<ChatApiResponse>('/api/chat', {
      method: 'POST',
      timeoutMs: 90000,
      body: JSON.stringify({
        query,
        user_id: session.userId,
        session_id: session.token ? undefined : session.anonSessionId,
        language: opts.language || 'en',
        uploaded_doc_id: opts.uploadedDocId || undefined,
        feasibility_filter: opts.feasibilityFilter || undefined,
      }),
    });
  },
  /** Streams /api/chat/stream (SSE over fetch). Falls back to the plain endpoint if streaming is unavailable. */
  async chatStream(query: string, opts: { language?: string; uploadedDocId?: string | null; feasibilityFilter?: FeasibilityFilter }, onEvent: (e: StreamEvent) => void): Promise<ChatApiResponse> {
    const body = JSON.stringify({
      query,
      user_id: session.userId,
      session_id: session.token ? undefined : session.anonSessionId,
      language: opts.language || 'en',
      uploaded_doc_id: opts.uploadedDocId || undefined,
      feasibility_filter: opts.feasibilityFilter || undefined,
    });
    if (typeof TextDecoder === 'undefined') return api.chat(query, opts);
    let res: Response;
    try {
      // expo/fetch streams response bodies on iOS/Android; the browser fetch already does on web.
      const f = (Platform.OS === 'web' ? fetch : expoFetch) as unknown as typeof fetch;
      res = await f(`${session.apiUrl}/api/chat/stream`, {
        method: 'POST',
        headers: { ...clientHeaders(), 'Content-Type': 'application/json', Accept: 'text/event-stream', ...(session.token ? { Authorization: `Bearer ${session.token}` } : {}) },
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
  checkDocument(file: LocalFile, language: string) {
    const form = new FormData();
    appendFile(form, 'file', file);
    form.append('language', language);
    return req<{ success: boolean; document: UploadedDoc; check: DocCheck }>('/api/documents/check', { method: 'POST', body: form, timeoutMs: 120000 });
  },
  /** URL of the student's college report PDF (token in the query: Linking can't send headers). */
  reportUrl(language: string): string {
    return api.pdfDownloadUrl(`/api/reports/college-list?language=${encodeURIComponent(language)}`);
  },
  async getChatHistory(userId = session.userId) {
    if (!session.token) return { success: true, history: [] as { role: string; content: string }[] };
    return req<{ success: boolean; history: { role: string; content: string }[] }>(
      `/api/chat/history/${encodeURIComponent(userId)}`,
    );
  },
  async uploadPdf(file: LocalFile) {
    const form = new FormData();
    appendFile(form, 'file', file);
    return req<{ success: boolean; document: UploadedDoc }>('/api/chat/upload-pdf', {
      method: 'POST',
      body: form,
      timeoutMs: 120000,
    });
  },
  async deleteDocument(docId: string) {
    return req<{ success: boolean }>(`/api/chat/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' });
  },
  async transcribe(file: LocalFile, language: string) {
    const form = new FormData();
    appendFile(form, 'file', file);
    form.append('language', language);
    return req<{ success: boolean; text: string; language: string }>('/api/chat/transcribe', {
      method: 'POST',
      body: form,
      timeoutMs: 120000,
    });
  },
  /** Absolute URL for a shortlist PDF; the access token rides in the query because Linking can't send headers. */
  pdfDownloadUrl(pdfUrl: string): string {
    const abs = /^https?:\/\//.test(pdfUrl) ? pdfUrl : `${session.apiUrl}${pdfUrl.startsWith('/') ? '' : '/'}${pdfUrl}`;
    if (!session.token) return abs;
    return `${abs}${abs.includes('?') ? '&' : '?'}token=${encodeURIComponent(session.token)}`;
  },

  // ---- colleges -----------------------------------------------------------
  async searchColleges(params: {
    branch?: string;
    category?: string;
    location?: string;
    percentile?: number | null;
    limit?: number;
  }) {
    const qs = new URLSearchParams();
    if (params.branch) qs.set('branch', params.branch);
    if (params.category) qs.set('category', normalizeCategoryCode(params.category));
    if (params.location && params.location !== 'Anywhere in Maharashtra') qs.set('location', params.location);
    if (params.percentile != null) qs.set('percentile', String(params.percentile));
    if (params.limit != null) qs.set('limit', String(params.limit));
    return req<{ success: boolean; mode: string; total: number; results: Record<string, unknown>[] }>(
      `/api/colleges/search?${qs.toString()}`,
    );
  },
  async getCollegeDetail(code: string, category?: string, percentile?: number | null) {
    const qs = new URLSearchParams();
    if (category) qs.set('category', normalizeCategoryCode(category));
    if (percentile != null) qs.set('percentile', String(percentile));
    const q = qs.toString();
    return req<{ success: boolean; college: Record<string, unknown> }>(
      `/api/colleges/${encodeURIComponent(code)}${q ? `?${q}` : ''}`,
    );
  },
  async compareColleges(codes: string[], category?: string, branch?: string, percentile?: number | null) {
    const qs = new URLSearchParams({ codes: codes.join(',') });
    if (category) qs.set('category', normalizeCategoryCode(category));
    if (branch) qs.set('branch', branch);
    if (percentile != null) qs.set('percentile', String(percentile));
    return req<{ success: boolean; total: number; results: Record<string, unknown>[] }>(
      `/api/colleges/compare?${qs.toString()}`,
    );
  },
  /* ---- admission tools ---------------------------------------------------- */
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
  optionFormCsvUrl() {
    return api.pdfDownloadUrl('/api/admission/option-form/export.csv');
  },
  recordAllotment(body: AllotmentInput) {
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
  registerPushToken(token: string, platform: string, language: string) {
    return req<{ push_enabled: boolean }>('/api/admission/push-tokens', { method: 'POST', body: JSON.stringify({ token, platform, language }) });
  },

  /* ---- family, referrals, WhatsApp ---------------------------------------- */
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
  familyReportUrl(id: string, language: string) {
    return api.pdfDownloadUrl(`/api/family/children/${encodeURIComponent(id)}/report?language=${encodeURIComponent(language)}`);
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
};
