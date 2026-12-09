import AsyncStorage from '@react-native-async-storage/async-storage';
import Constants from 'expo-constants';
import { Platform } from 'react-native';
import type { Tier } from '@/constants/Theme';

export type DocStatus = 'done' | 'pending' | 'conditional' | 'notNeeded';

export type UserRecord = {
  id: string;
  name: string;
  email: string;
};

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
};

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
};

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
};

const KEYS = {
  apiUrl: 'neev_app_api_url',
  deviceId: 'neev_app_device_id',
  token: 'neev_app_token_v2',
  user: 'neev_app_user_v2',
  profile: 'neev_app_profile_v2',
  shortlist: 'neev_app_shortlist_v2',
  bookmarks: 'neev_app_bookmarks_v2',
  docs: 'neev_app_docs_v2',
  refresh: 'neev_app_refresh_token_v2',
  anon: 'neev_app_anon_session_v2',
};

function makeAnonId(): string {
  return `anon_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

export function resolveDefaultApiUrl(): string {
  const envUrl = process.env.EXPO_PUBLIC_API_URL;
  if (envUrl && envUrl.trim()) return envUrl.trim().replace(/\/$/, '');

  const hostUri = Constants.expoConfig?.hostUri;
  if (hostUri && typeof hostUri === 'string') {
    const host = hostUri.split(':')[0];
    if (host && host !== 'localhost' && host !== '127.0.0.1') {
      return `http://${host}:8000`;
    }
  }
  if (Platform.OS === 'android') {
    return 'http://10.0.2.2:8000';
  }
  return 'http://localhost:8000';
}

let customApiUrl: string | null = null;
let cachedDeviceId: string | null = null;
let cachedToken: string | null = null;
let cachedRefresh: string | null = null;
let cachedAnon: string | null = null;
let cachedUser: UserRecord | null = null;

export async function hydrateSession() {
  try {
    const [u, devId, t, usr, rt, anon] = await Promise.all([
      AsyncStorage.getItem(KEYS.apiUrl),
      AsyncStorage.getItem(KEYS.deviceId),
      AsyncStorage.getItem(KEYS.token),
      AsyncStorage.getItem(KEYS.user),
      AsyncStorage.getItem(KEYS.refresh),
      AsyncStorage.getItem(KEYS.anon),
    ]);
    if (u) customApiUrl = u;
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
  } catch {
    cachedDeviceId = cachedDeviceId || makeAnonId();
  }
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
    return (customApiUrl || resolveDefaultApiUrl()).replace(/\/$/, '');
  },
  async setApiUrl(url: string) {
    const clean = url.trim().replace(/\/$/, '');
    customApiUrl = clean || null;
    if (clean) await AsyncStorage.setItem(KEYS.apiUrl, clean);
    else await AsyncStorage.removeItem(KEYS.apiUrl);
  },
  async set(token: string, user: UserRecord, refreshToken?: string | null) {
    cachedToken = token;
    cachedUser = user;
    await AsyncStorage.setItem(KEYS.token, token);
    await AsyncStorage.setItem(KEYS.user, JSON.stringify(user));
    if (refreshToken) {
      cachedRefresh = refreshToken;
      await AsyncStorage.setItem(KEYS.refresh, refreshToken);
    }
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
    cachedDeviceId = makeAnonId();
    await AsyncStorage.setItem(KEYS.deviceId, cachedDeviceId);
    await AsyncStorage.multiRemove([KEYS.token, KEYS.refresh, KEYS.user, KEYS.profile]);
  },
  async resetAll() {
    cachedToken = null;
    cachedRefresh = null;
    cachedUser = null;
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
      'neev_app_profile',
      'neev_app_shortlist',
      'neev_app_bookmarks',
      'neev_app_docs',
    ]);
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
  };
}

type AuthResult = { success: boolean; token: string; refresh_token?: string; user: UserRecord };

let refreshInFlight: Promise<boolean> | null = null;

/** Exchange the refresh token for a new pair. Concurrent 401s share one refresh call. */
async function refreshSession(): Promise<boolean> {
  const rt = session.refreshToken;
  if (!rt) return false;
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(`${session.apiUrl}/api/auth/refresh`, {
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

async function req<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  };
  if (session.token && !headers.Authorization) {
    headers.Authorization = `Bearer ${session.token}`;
  }
  const res = await fetch(`${session.apiUrl}${path}`, { ...init, headers });
  if (res.status === 401 && !retried && session.token && !path.startsWith('/api/auth/')) {
    if (await refreshSession()) {
      const { Authorization: _drop, ...rest } = headers;
      return req<T>(path, { ...init, headers: rest }, true);
    }
    await session.clear();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = (data && (data.detail || data.error?.message || data.message)) || `Request failed (${res.status})`;
    if (res.status === 429) throw new Error('You are sending requests too quickly. Please wait a moment.');
    throw new Error(String(msg));
  }
  return data as T;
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

export const api = {
  async journeyEvents() {
    return req<JourneyFeed>('/api/journey/events');
  },
  async health() {
    return req<{ status: string; version: string }>('/api/health');
  },
  async register(body: { name: string; email: string; password: string; consent?: boolean }) {
    return req<AuthResult>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ consent: true, ...body }),
    });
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
    try {
      await req('/api/onboarding/save', {
        method: 'POST',
        body: JSON.stringify({
          user_id: profile.user_id || session.userId,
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
  async chat(query: string) {
    return req<ChatApiResponse>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ query, user_id: session.userId, session_id: session.token ? undefined : session.anonSessionId }),
    });
  },
  async getChatHistory(userId = session.userId) {
    return req<{ success: boolean; history: { role: string; content: string }[] }>(
      `/api/chat/history/${encodeURIComponent(userId)}`,
    );
  },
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
};
