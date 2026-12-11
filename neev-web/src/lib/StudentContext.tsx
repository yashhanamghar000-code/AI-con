import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { api, localStore, session, type StudentProfile, type DocStatus } from '@/lib/api';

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
      // Remote profile is an authenticated, paid feature: never fetch it as a guest or without a plan.
      if (session.hasAccess) {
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
