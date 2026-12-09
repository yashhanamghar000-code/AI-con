import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, hydrateSession, localStore, session, type DocStatus, type StudentProfile } from '@/lib/api';

export type DocItem = { name: string; note: string; status: DocStatus };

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

  const base: [string, string, DocStatus][] = [
    ['MHT-CET Scorecard', 'Required for CAP merit registration', 'pending'],
    ['Class 10 (SSC) Marksheet', 'Mandatory proof of date of birth', 'pending'],
    ['Class 12 (HSC) Marksheet', 'Mandatory PCM / eligibility proof', 'pending'],
    ['Maharashtra Domicile / Nationality', 'Required for Maharashtra State seats', 'pending'],
    ['School / College Leaving Certificate', 'Required at FC / ARC verification', 'pending'],
    [
      'Income Certificate (Tahsildar / SDO)',
      isTfws || isEws || isObcNt ? 'Required for TFWS / EWS / MahaDBT fee waiver' : 'Needed only if applying for TFWS or MahaDBT EBC waiver',
      isTfws || isEws ? 'pending' : 'conditional',
    ],
    [
      'Caste Certificate & Caste Validity',
      isScSt || isObcNt ? `Mandatory for ${cat} category seat & fee waiver` : 'Not needed for OPEN category',
      isScSt || isObcNt ? 'pending' : 'notNeeded',
    ],
    [
      'Non-Creamy Layer (NCL) Certificate',
      isObcNt ? `Mandatory valid NCL for ${cat} candidates` : 'Not required for OPEN / SC / ST',
      isObcNt ? 'pending' : 'notNeeded',
    ],
    [
      'EWS Eligibility Certificate',
      isEws ? 'Mandatory Maharashtra State EWS format' : 'Required only for EWS quota',
      isEws ? 'pending' : 'notNeeded',
    ],
  ];

  return base.map(([name, note, def]) => ({ name, note, status: statusOf(name, def) }));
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
      if (session.user != null || localP.is_confirmed) {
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
