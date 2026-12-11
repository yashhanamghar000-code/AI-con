import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, hydrateSession, localStore, session, type DocStatus, type StudentProfile } from '@/lib/api';

export type DocItem = {
  /** Stable id; also the translation key (`doc.<id>`). */
  id: string;
  /** English name — kept as the storage key for checked state (backwards compatible). */
  name: string;
  note: string;
  /** Translation key for the note (with `{cat}` filled from `noteVars`). */
  noteKey: string;
  status: DocStatus;
};

export function computeDocumentsForCategory(category: string, checkedMap: Record<string, boolean>): DocItem[] {
  const cat = (category || 'OPEN').toUpperCase();
  const isEws = cat.includes('EWS');
  const isTfws = cat.includes('TFWS');
  const isScSt = cat.includes('SC') || cat.includes('ST');
  const isObcNt = cat.includes('OBC') || cat.includes('NT') || cat.includes('VJ') || cat.includes('SEBC');

  const statusOf = (name: string, defaultStatus: DocStatus): DocStatus => {
    if (defaultStatus === 'notNeeded') return 'notNeeded';
    return checkedMap[name] ? 'done' : defaultStatus;
  };

  const base: [string, string, string, string, DocStatus][] = [
    ['scorecard', 'MHT-CET Scorecard', 'Required for CAP merit registration', 'doc.scorecard.note', 'pending'],
    ['ssc', 'Class 10 (SSC) Marksheet', 'Mandatory proof of date of birth', 'doc.ssc.note', 'pending'],
    ['hsc', 'Class 12 (HSC) Marksheet', 'Mandatory PCM / eligibility proof', 'doc.hsc.note', 'pending'],
    ['domicile', 'Maharashtra Domicile / Nationality', 'Required for Maharashtra State seats', 'doc.domicile.note', 'pending'],
    ['leaving', 'School / College Leaving Certificate', 'Required at FC / ARC verification', 'doc.leaving.note', 'pending'],
    [
      'income',
      'Income Certificate (Tahsildar / SDO)',
      isTfws || isEws || isObcNt ? 'Required for TFWS / EWS / MahaDBT fee waiver' : 'Needed only if applying for TFWS or MahaDBT EBC waiver',
      isTfws || isEws || isObcNt ? 'doc.income.note.req' : 'doc.income.note.opt',
      isTfws || isEws ? 'pending' : 'conditional',
    ],
    [
      'caste',
      'Caste Certificate & Caste Validity',
      isScSt || isObcNt ? `Mandatory for ${cat} category seat & fee waiver` : 'Not needed for OPEN category',
      isScSt || isObcNt ? 'doc.caste.note.req' : 'doc.caste.note.no',
      isScSt || isObcNt ? 'pending' : 'notNeeded',
    ],
    [
      'ncl',
      'Non-Creamy Layer (NCL) Certificate',
      isObcNt ? `Mandatory valid NCL for ${cat} candidates` : 'Not required for OPEN / SC / ST',
      isObcNt ? 'doc.ncl.note.req' : 'doc.ncl.note.no',
      isObcNt ? 'pending' : 'notNeeded',
    ],
    [
      'ews',
      'EWS Eligibility Certificate',
      isEws ? 'Mandatory Maharashtra State EWS format' : 'Required only for EWS quota',
      isEws ? 'doc.ews.note.req' : 'doc.ews.note.no',
      isEws ? 'pending' : 'notNeeded',
    ],
  ];

  return base.map(([id, name, note, noteKey, def]) => ({ id, name, note, noteKey, status: statusOf(name, def) }));
}

export function computeCompletion(p: StudentProfile): number {
  let done = 0;
  if (p.name.trim()) done++;
  if (p.percentile != null) done++;
  if (p.category.trim()) done++;
  if (p.branches.length > 0) done++;
  if (p.locations.length > 0) done++;
  return done / 5;
}

const DEFAULT_PROFILE: StudentProfile = {
  user_id: '',
  name: '',
  role: 'student',
  exam: 'MHT-CET',
  percentile: null,
  category: 'OPEN',
  district: '',
  branches: [],
  locations: [],
  is_confirmed: false,
};

type Ctx = {
  profile: StudentProfile;
  ready: boolean;
  shortlistedCodes: string[];
  bookmarkedCodes: string[];
  documents: DocItem[];
  completion: number;
  refreshProfile: () => Promise<void>;
  updateProfile: (patch: Partial<StudentProfile>) => Promise<StudentProfile>;
  resetProfile: () => Promise<void>;
  toggleShortlist: (code: string) => Promise<void>;
  toggleBookmark: (code: string) => Promise<void>;
  toggleDoc: (name: string) => Promise<void>;
};

const StudentContext = createContext<Ctx | null>(null);

export function StudentProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<StudentProfile>(DEFAULT_PROFILE);
  const [ready, setReady] = useState(false);
  const [shortlistedCodes, setShortlistedCodes] = useState<string[]>([]);
  const [bookmarkedCodes, setBookmarkedCodes] = useState<string[]>([]);
  const [docChecks, setDocChecks] = useState<Record<string, boolean>>({});

  const refreshProfile = useCallback(async () => {
    await hydrateSession();
    const [localP, sl, bm, dc] = await Promise.all([
      localStore.getProfile(),
      localStore.getShortlist(),
      localStore.getBookmarks(),
      localStore.getDocs(),
    ]);
    setProfile(localP);
    setShortlistedCodes(sl);
    setBookmarkedCodes(bm);
    setDocChecks(dc);
    try {
      // Remote profile is a paid, authenticated feature: never call it as a guest or without a plan.
      if (session.hasAccess) {
        const remoteP = await api.getProfile(session.userId);
        setProfile(remoteP);
      }
    } catch {
      // stay on local profile if server unreachable
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const updateProfile = useCallback(async (patch: Partial<StudentProfile>) => {
    const base = await localStore.getProfile();
    const merged = { ...base, ...patch };
    setProfile(merged);
    return api.syncProfile(merged);
  }, []);

  const resetProfile = useCallback(async () => {
    await session.resetAll();
    setProfile({ ...DEFAULT_PROFILE, user_id: session.userId });
    setShortlistedCodes([]);
    setBookmarkedCodes([]);
    setDocChecks({});
  }, []);

  const toggleShortlist = useCallback(async (code: string) => {
    setShortlistedCodes(await localStore.toggleShortlist(code));
  }, []);

  const toggleBookmark = useCallback(async (code: string) => {
    setBookmarkedCodes(await localStore.toggleBookmark(code));
  }, []);

  const toggleDoc = useCallback(async (name: string) => {
    setDocChecks(await localStore.toggleDoc(name));
  }, []);

  return (
    <StudentContext.Provider
      value={{
        profile,
        ready,
        shortlistedCodes,
        bookmarkedCodes,
        documents: computeDocumentsForCategory(profile.category, docChecks),
        completion: computeCompletion(profile),
        refreshProfile,
        updateProfile,
        resetProfile,
        toggleShortlist,
        toggleBookmark,
        toggleDoc,
      }}
    >
      {children}
    </StudentContext.Provider>
  );
}

export function useStudent() {
  const ctx = useContext(StudentContext);
  if (!ctx) throw new Error('useStudent must be inside StudentProvider');
  return ctx;
}
