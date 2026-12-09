import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { api, localStore, session, type StudentProfile, type DocStatus } from '@/lib/api';

export type DocItem = { name: string; note: string; status: DocStatus };

export function computeDocumentsForCategory(category: string, checkedMap: Record<string, boolean>): DocItem[] {
  const cat = (category || 'OPEN').toUpperCase();
  const isOpen = cat.includes('OPEN');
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

type CtxValue = {
  profile: StudentProfile;
  loading: boolean;
  shortlistedCodes: string[];
  bookmarkedCodes: string[];
  docChecks: Record<string, boolean>;
  documents: DocItem[];
  completion: number;
  refreshProfile: () => Promise<void>;
  updateProfile: (patch: Partial<StudentProfile>) => Promise<StudentProfile>;
  toggleShortlist: (code: string) => void;
  toggleBookmark: (code: string) => void;
  toggleDoc: (name: string) => void;
};

const StudentContext = createContext<CtxValue | null>(null);

export function StudentProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<StudentProfile>(() => localStore.getProfile());
  const [loading, setLoading] = useState<boolean>(true);
  const [shortlistedCodes, setShortlistedCodes] = useState<string[]>(() => localStore.getShortlistedCodes());
  const [bookmarkedCodes, setBookmarkedCodes] = useState<string[]>(() => localStore.getBookmarks());
  const [docChecks, setDocChecks] = useState<Record<string, boolean>>(() => localStore.getDocChecks());

  const refreshProfile = useCallback(async () => {
    setLoading(true);
    try {
      const localP = localStore.getProfile();
      if (session.user != null || localP.is_confirmed) {
        const p = await api.getProfile(session.userId);
        setProfile(p);
      } else {
        setProfile(localP);
      }
    } catch {
      setProfile(localStore.getProfile());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const updateProfile = useCallback(async (patch: Partial<StudentProfile>) => {
    const next = { ...localStore.getProfile(), ...patch };
    setProfile(next);
    const synced = await api.syncProfile(next);
    setProfile(synced);
    return synced;
  }, []);

  const toggleShortlist = useCallback((code: string) => {
    setShortlistedCodes(localStore.toggleShortlist(code));
  }, []);

  const toggleBookmark = useCallback((code: string) => {
    setBookmarkedCodes(localStore.toggleBookmark(code));
  }, []);

  const toggleDoc = useCallback((name: string) => {
    setDocChecks(localStore.toggleDocCheck(name));
  }, []);

  const documents = computeDocumentsForCategory(profile.category, docChecks);
  const completion = computeCompletion(profile);

  return (
    <StudentContext.Provider
      value={{
        profile,
        loading,
        shortlistedCodes,
        bookmarkedCodes,
        docChecks,
        documents,
        completion,
        refreshProfile,
        updateProfile,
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
  if (!ctx) throw new Error('useStudent must be used inside StudentProvider');
  return ctx;
}
