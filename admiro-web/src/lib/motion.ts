export const ease = {
  out: [0.22, 1, 0.36, 1] as const,
  inOut: [0.65, 0, 0.35, 1] as const,
};

export const bouncy = {
  type: 'spring' as const,
  stiffness: 380,
  damping: 26,
};

export const inView = {
  once: true,
  amount: 0.15,
} as const;

export const fadeUp = {
  hidden: { opacity: 0, y: 18 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] as const },
  },
};

export function stagger(delay = 0.06) {
  return {
    hidden: {},
    show: {
      transition: { staggerChildren: delay },
    },
  };
}
