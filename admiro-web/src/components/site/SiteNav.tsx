import { AnimatePresence, motion, useScroll, useMotionValueEvent } from 'framer-motion';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { DownloadAppModal } from '@/components/site/DownloadAppModal';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { trackAppDownloadEvent } from '@/lib/appDownload';
import { cn } from '@/lib/cn';
import { useLanguage } from '@/lib/i18n';
import { ease } from '@/lib/motion';

const links = [
  { label: 'Product', href: '/#product' },
  { label: 'How it works', href: '/#how' },
  { label: 'Features', href: '/#features' },
  { label: 'For Parents', href: '/parents' },
  { label: 'FAQ', href: '/#faq' },
];

export function SiteNav() {
  const [open, setOpen] = useState(false);
  const [downloadOpen, setDownloadOpen] = useState(false);
  const { t } = useLanguage();
  const [scrolled, setScrolled] = useState(false);
  const { scrollY } = useScroll();
  useMotionValueEvent(scrollY, 'change', (y) => setScrolled(y > 80));

  return (
    <>
      <div className="sticky top-4 z-50 px-4 sm:top-6 sm:px-8 lg:px-16">
        <motion.nav
          initial={{ y: -30, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          transition={{ duration: 0.6, ease: ease.out }}
          className={cn(
            'mx-auto flex max-w-content items-center justify-between rounded-pill border border-ink-3 py-2.5 pl-4 pr-2.5 transition-all duration-300 sm:pl-5',
            scrolled ? 'bg-ink/80 backdrop-blur-[24px]' : 'bg-ink-2',
          )}
          aria-label="Main"
        >
          <Logo theme="onDark" className="[&_span]:text-[28px] [&_svg]:h-9 [&_svg]:w-9" />
          <ul className="hidden items-center gap-8 lg:flex">
            {links.map((l) => (
              <li key={l.label}>
                <a href={l.href} className="text-label-m text-paper transition-colors hover:text-volt">{l.label}</a>
              </li>
            ))}
          </ul>
          <div className="flex items-center gap-2 sm:gap-4">
            <button
              type="button"
              onClick={() => {
                trackAppDownloadEvent('open_modal', 'desktop_nav');
                setDownloadOpen(true);
              }}
              className="hidden rounded-pill border border-ink-3 px-3.5 py-2 text-label-m text-paper transition-colors hover:border-volt hover:text-volt sm:inline-flex"
            >
              {t('dl.button')}
            </button>
            <button
              type="button"
              aria-label={t('dl.button')}
              onClick={() => {
                trackAppDownloadEvent('open_modal', 'mobile_nav');
                setDownloadOpen(true);
              }}
              className="flex h-11 w-11 items-center justify-center rounded-pill border border-ink-3 text-paper hover:border-volt hover:text-volt sm:hidden"
            >
              <Icon name="download" />
            </button>
            <Link to="/login" className="hidden px-2 text-label-m text-paper hover:text-volt sm:block">Log in</Link>
            <Button size="M" arrow to="/signup">Get started</Button>
            <button type="button" aria-label="Open menu" onClick={() => setOpen(true)} className="flex h-11 w-11 items-center justify-center rounded-pill text-paper lg:hidden">
              <Icon name="menu" />
            </button>
          </div>
        </motion.nav>
      </div>

      <AnimatePresence>
        {open && (
          <motion.div
            className="fixed inset-0 z-[60] flex flex-col bg-ink px-6 pb-10 pt-6 text-paper lg:hidden"
            initial={{ x: '100%' }} animate={{ x: 0 }} exit={{ x: '100%' }}
            transition={{ duration: 0.4, ease: ease.out }}
            role="dialog" aria-modal="true" aria-label="Menu"
          >
            <div className="flex items-center justify-between">
              <Logo theme="onDark" />
              <button type="button" aria-label="Close menu" onClick={() => setOpen(false)} className="flex h-11 w-11 items-center justify-center rounded-pill border border-ink-3">
                <Icon name="x" />
              </button>
            </div>
            <ul className="mt-12 flex flex-col gap-6">
              {links.map((l, i) => (
                <motion.li key={l.label} initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.06, ease: ease.out }}>
                  <a href={l.href} onClick={() => setOpen(false)} className="font-display text-h2 font-bold tracking-tight">{l.label}</a>
                </motion.li>
              ))}
            </ul>
            <div className="mt-auto flex flex-col gap-3">
              <button
                type="button"
                onClick={() => {
                  trackAppDownloadEvent('open_modal', 'mobile_drawer');
                  setOpen(false);
                  setDownloadOpen(true);
                }}
                className="w-full rounded-pill border border-ink-3 py-3 text-center text-label-m text-paper transition-colors hover:border-volt hover:text-volt"
              >
                {t('dl.button')}
              </button>
              <Button variant="ghost" full to="/login">Log in</Button>
              <Button full arrow to="/signup">Get started</Button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <DownloadAppModal open={downloadOpen} onClose={() => setDownloadOpen(false)} />
    </>
  );
}
