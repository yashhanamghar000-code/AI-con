import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { LogoMark } from '@/components/brand/Logo';
import { useAccess } from '@/lib/access';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { worries } from './data';
import { DownloadAppModal } from '@/components/site/DownloadAppModal';
import { trackAppDownloadEvent } from '@/lib/appDownload';

const links = [
  ['Discover', '#discover'],
  ['How it works', '#how'],
  ['Ask Admiro', '#consultant'],
  ['Why Admiro', '#why'],
] as const;

export function Brand() {
  return (
    <a className="lg" href="#home" aria-label="Admiro home">
      <LogoMark size={36} />
      Admiro
    </a>
  );
}

export function Nav() {
  const [open, setOpen] = useState(false);
  const [downloadOpen, setDownloadOpen] = useState(false);
  const { t } = useLanguage();
  const { signedIn, subscribed } = useAccess();
  return (
    <>
    <nav className="glass" aria-label="Main">
      <Brand />
      <ul className={open ? 'open' : ''}>
        {links.map(([l, h]) => (
          <li key={h}>
            <a href={h} onClick={() => setOpen(false)}>
              {l}
            </a>
          </li>
        ))}
      </ul>
      <div className="nr">
        <LanguageSwitcher className="nl-lang" />
        <button
          type="button"
          className="nl-dl"
          aria-label={t('dl.button')}
          onClick={() => {
            trackAppDownloadEvent('open_modal', 'landing_nav');
            setDownloadOpen(true);
          }}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <path d="M12 4V16M7 11L12 16L17 11M4 20H20" />
          </svg>
          <b>{t('dl.button')}</b>
        </button>
        {!signedIn && (
          <Link className="nl-signin" to="/login">
            {t('common.signIn')}
          </Link>
        )}
        <Link className="btn p sm" to={signedIn ? (subscribed ? '/app' : '/pricing') : '/signup'}>
          {signedIn && subscribed ? t('landing.resume') : t('common.getStarted')} <span>↗</span>
        </Link>
        <button className="burger" aria-label="Menu" aria-expanded={open} onClick={() => setOpen(!open)}>
          <i />
          <i />
        </button>
      </div>
    </nav>
    <DownloadAppModal open={downloadOpen} onClose={() => setDownloadOpen(false)} />
    </>
  );
}

const Heart = ({ on }: { on: boolean }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill={on ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 21s-7-4.6-9.3-9A5.4 5.4 0 0 1 12 6a5.4 5.4 0 0 1 9.3 6c-2.3 4.4-9.3 9-9.3 9Z" />
  </svg>
);
export { Heart };


/** Hero chat card: a looping, scripted preview (not a live AI). */
function HeroChat() {
  const [u, setU] = useState('');
  const [a, setA] = useState('');
  const [u2, setU2] = useState('');
  const [lanes, setLanes] = useState([0, 0, 0]);

  useEffect(() => {
    let dead = false;
    const sl = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
    const ty = async (set: (s: string) => void, text: string) => {
      for (let i = 1; i <= text.length && !dead; i++) {
        set(text.slice(0, i));
        await sl(26);
      }
    };
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setU('93.0 · GOPENS · Computer Engineering · All Maharashtra');
      setA('Got it. Here is your shortlist of 20 colleges across Maharashtra.');
      setLanes([6, 8, 6]);
      return;
    }
    (async () => {
      while (!dead) {
        setLanes([0, 0, 0]); setU(''); setA(''); setU2('');
        await sl(1300);
        await ty(setU, '93.0 · GOPENS · Computer Engineering · All Maharashtra');
        await sl(500);
        await ty(setA, 'Got it. Here is your shortlist of 20 colleges across Maharashtra.');
        setLanes([6, 8, 6]);
        await sl(2600);
        await ty(setU2, 'Nashik only');
        if (dead) return;
        setA('Kept your score, category and branch. Only the city changed.');
        setLanes([2, 3, 1]);
        await sl(4200);
      }
    })();
    return () => { dead = true; };
  }, []);

  const rows: [string, string][] = [['Safety', '#C9DDB4'], ['Target', '#F2C94C'], ['Reach', '#F0A98A']];
  return (
    <div className="chat glass" aria-label="Animated sample of the Admiro counsellor">
      <div className="hd"><LogoMark size={30} />Admiro counsellor</div>
      <div className={`bu u ${u ? 'on' : ''}`}>{u}</div>
      <div className={`bu a ${a ? 'on' : ''}`}>{a}</div>
      {rows.map(([label, bg], i) => (
        <div key={label} className="lane" style={{ background: bg }}>
          <b>{label}</b>
          <div className="bar"><i style={{ width: `${(lanes[i] / 9) * 100}%` }} /></div>
          <span>{lanes[i]}</span>
        </div>
      ))}
      <div className={`bu u ${u2 ? 'on' : ''}`}>{u2}</div>
      <div className="cap">Sample preview. Real results use official CAP data.</div>
    </div>
  );
}

export function Hero() {
  const { t } = useLanguage();
  const headline = t('landing.headline').split(' ');
  return (
    <header className="hero" id="home">
      <div className="blob" style={{ width: 700, height: 640, right: -120, top: -60 }} />
      <div className="blob" style={{ width: 260, height: 260, left: -90, bottom: 60, background: '#DCE6CB', animationDelay: '-5s' }} />
      <div className="w">
        <div>
          <span className="stk bob" style={{ ['--r' as string]: '-2deg' }}>{t('landing.eyebrow')}</span>
          <h1 style={{ marginTop: 26 }}>
            {headline.map((w, i) => (
              <span key={`${w}-${i}`}>
                <span className="wd" style={{ ['--i' as string]: i }}>{i === 2 ? <em>{w}</em> : w}</span>{' '}
              </span>
            ))}
          </h1>
          <p className="lead">{t('landing.value')}</p>
          <div className="row">
            <Link className="btn p" to="/signup">{t('common.getStarted')} <span>↗</span></Link>
            <Link className="btn g" to="/pricing">{t('common.viewPlans')}</Link>
          </div>
          <div className="tr"><i />Official CAP cutoff data · every number shows its year and round</div>
        </div>
        <div style={{ position: 'relative' }}>
          <span className="stk bob" style={{ ['--r' as string]: '7deg', position: 'absolute', right: -6, top: -34, zIndex: 2 }}>no vibes. just CAP data.</span>
          <HeroChat />
          <span className="hand bob" style={{ position: 'absolute', left: -30, bottom: -54, ['--r' as string]: '-4deg' }}>your score → your list</span>
        </div>
      </div>
      <div className="tick" aria-hidden="true">
        <div className="trk">
          {[...worries, ...worries].map((w, i) => (<span key={i}>{w}</span>))}
        </div>
      </div>
    </header>
  );
}
