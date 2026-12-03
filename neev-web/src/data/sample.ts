export type Tier = 'reach' | 'match' | 'safe';

export type College = {
  id: string;
  name: string;
  city: string;
  area: string;
  branch: string;
  tier: Tier;
  lastClosing: number | null;
  userPercentile: number;
  context: string;
  reason: string;
  isSample: boolean;
};

export const CONTEXT = '2025 · CAP Round 1 · GOPENH · historical';

export const profile = {
  name: 'Aarav Kulkarni',
  firstName: 'Aarav',
  initials: 'AK',
  exam: 'MHT-CET 2026',
  percentile: 92.4,
  category: 'OPEN',
  completion: 0.8,
  tags: ['OPEN', 'Pune HU', 'Computer · IT', 'Around Pune'],
};

export const colleges: College[] = [
  { id: 'summit', name: 'Summit Institute of Technology', city: 'Pune', area: 'Hinjewadi', branch: 'Computer Engineering', tier: 'reach', lastClosing: 96.8, userPercentile: 92.4, context: CONTEXT, reason: 'Above your percentile for this branch — an ambitious option worth listing first.', isSample: true },
  { id: 'riverbend', name: 'Riverbend College of Engineering', city: 'Pune', area: 'Kothrud', branch: 'Computer Engineering', tier: 'match', lastClosing: 92.1, userPercentile: 92.4, context: CONTEXT, reason: 'Your percentile is just above last year’s closing for this branch — a realistic option.', isSample: true },
  { id: 'hillcrest', name: 'Hillcrest Institute of Engineering', city: 'Pimpri-Chinchwad', area: 'PCMC', branch: 'Computer Engineering', tier: 'match', lastClosing: 91.35, userPercentile: 92.4, context: CONTEXT, reason: 'Matches your branch and location preferences with a small buffer.', isSample: true },
  { id: 'greenway', name: 'Greenway College of Engineering', city: 'Pune', area: 'Wagholi', branch: 'Computer Engineering', tier: 'safe', lastClosing: 87.6, userPercentile: 92.4, context: CONTEXT, reason: 'Comfortably below your percentile — a dependable fallback.', isSample: true },
];

export const tierCounts = { reach: 2, match: 5, safe: 4, total: 11 };

export const branches = [
  { name: 'Computer Engineering', value: 92.1, tier: 'match' as Tier },
  { name: 'AI & Data Science', value: 93.6, tier: 'reach' as Tier },
  { name: 'Information Technology', value: 90.85, tier: 'match' as Tier },
  { name: 'Electronics & Telecom', value: 86.4, tier: 'safe' as Tier },
];

export const timeline = [
  { state: 'done', step: 'STEP 1', title: 'Registration & verification', desc: 'Application and documents verified.' },
  { state: 'done', step: 'STEP 2', title: 'Merit list', desc: 'Check your merit number; raise a grievance if needed.' },
  { state: 'current', step: 'CAP ROUND 1', title: 'Fill your option form', desc: 'Add colleges in order of preference. Order matters.' },
  { state: 'upcoming', step: 'CAP ROUND 1', title: 'Seat allotment', desc: 'See which seat you’re allotted, if any.' },
  { state: 'upcoming', step: 'DECIDE', title: 'Accept, report or wait', desc: 'Choices differ by round — Neev explains yours.' },
  { state: 'upcoming', step: 'CAP ROUNDS 2–3 · 4*', title: 'Later rounds', desc: '*Round 4 / institute level only where applicable.' },
] as const;

export type DocStatus = 'done' | 'pending' | 'conditional' | 'notNeeded';
export const documents: { name: string; note: string; status: DocStatus }[] = [
  { name: 'CET Scorecard', note: 'Required for all candidates', status: 'done' },
  { name: 'Class 10 marksheet', note: 'Required', status: 'done' },
  { name: 'Class 12 marksheet', note: 'Required', status: 'done' },
  { name: 'Domicile certificate', note: 'For Maharashtra state candidature', status: 'done' },
  { name: 'School leaving certificate', note: 'Upload a clear PDF or JPG scan', status: 'pending' },
  { name: 'EWS / income certificate', note: 'Only if you claim EWS or a fee concession', status: 'conditional' },
  { name: 'Caste & validity certificate', note: 'Not needed for OPEN category', status: 'notNeeded' },
];

export const faqs = [
  { q: 'Is Neev official?', a: 'No. Neev is a decision-support tool. Always confirm dates, rules and seats on the official Maharashtra CET Cell and CAP portals.' },
  { q: 'Does it guarantee admission?', a: 'No. Predictions are decision support, not admission guarantees.' },
  { q: 'Where do the numbers come from?', a: 'Official CAP cutoff lists published by the Maharashtra CET Cell — each number shows its year, round and category.' },
  { q: 'Is Computer Engineering the same as CSE?', a: 'Often, but not always. Neev shows the exact branch first and labels related branches clearly, so you can compare like with like.' },
];
