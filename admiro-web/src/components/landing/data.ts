/** Landing-page content is DEMO content. No real cutoffs, fees, rankings or admission odds. */

export interface College {
  id: string;
  name: string;
  area: string;
  /** sample closing-percentile level, only used to animate the demo slider */
  thr: number;
  tilt: number;
}

export const colleges: College[] = [
  { id: 'a', name: 'Sample College A', area: 'Pune', thr: 97, tilt: -2.2 },
  { id: 'b', name: 'Sample College B', area: 'Pune', thr: 92, tilt: 1.6 },
  { id: 'c', name: 'Sample College C', area: 'Pune', thr: 84, tilt: -1.2 },
];

export const worries = [
  'Is my percentile enough?',
  'Which branch is right for me?',
  'What is CAP round 2?',
  'Too many tabs open',
  'Which city should I pick?',
  'Are these cutoffs even current?',
];

export type Block = { k: 'list'; pts: string[] };

export interface Script {
  label: string;
  user: string;
  paras: string[];
  blocks?: Block[];
}

export const chatScripts: Record<string, Script> = {
  find: {
    label: 'Find my colleges',
    user: 'Can I get Computer Engineering in Pune?',
    paras: ["Let's explore your options.", "Tell me your percentile and I'll help you get started."],
  },
  branch: {
    label: 'Help me choose a branch',
    user: "I can't decide on a branch. Help?",
    paras: [
      'Happy to. Start with what you enjoy: building software, working with hardware, or digging into data?',
      "Tell me, and we'll look at branches and colleges that fit.",
    ],
  },
  cutoffs: {
    label: 'Explain cutoffs',
    user: "What's a cutoff, actually?",
    paras: [
      'A cutoff is the closing percentile of a past CAP round, for one college, one branch and one category.',
      "It's a guide, not a promise. Admiro always shows its year and round.",
    ],
  },
};

export const steps = [
  { t: 'Tell us about you.', d: 'Your scores, interests, and preferences.' },
  { t: 'Explore your options.', d: 'Discover colleges based on your profile and preferences.' },
  { t: 'Make your move.', d: 'Shortlist, compare, and make informed decisions.' },
];

export const mess = [
  { b: 'Too many tabs', a: 'Organized college options' },
  { b: 'Confusing cutoff PDFs', a: 'Personalized guidance' },
  { b: 'Advice from everywhere', a: 'Easier college discovery' },
  { b: 'No clear starting point', a: 'A clearer next step' },
];
