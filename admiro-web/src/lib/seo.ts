import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

/**
 * Per-page title, description, canonical link and robots tag. The website is one page app, so without this
 * every page would share the home page's tags. Public pages get their own; private areas get noindex.
 */
export const SITE_URL = 'https://admiro.live';
const DEFAULT_TITLE = 'Admiro – Maharashtra Engineering Admissions & MHT-CET CAP Counselling';

type PageSeo = { title: string; description: string };

const PUBLIC_PAGES: Record<string, PageSeo> = {
  '/': {
    title: DEFAULT_TITLE,
    description:
      'Admiro helps Maharashtra engineering aspirants find realistic MHT-CET colleges using official State CET Cell CAP cutoffs (2020-21 to 2025-26), Safe / Match / Reach tiers and clearly labelled predictions. In English, Marathi and Hindi.',
  },
  '/parents': {
    title: 'For parents – Admiro MHT-CET CAP admissions guide',
    description:
      'How Admiro helps parents check realistic engineering colleges, fees and CAP option-form strategy for their child, from official CET Cell records.',
  },
  '/pricing': {
    title: 'Pricing – Admiro MHT-CET CAP counselling plans',
    description: 'Admiro plans for students and families: college matching from official CAP cutoffs, option form builder, round simulator and cost calculator.',
  },
};

const PRIVATE_PREFIXES = ['/app', '/onboarding', '/login', '/signup', '/subscribe', '/family', '/admin'];

function setMeta(attr: 'name' | 'property', key: string, content: string) {
  let el = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`);
  if (!el) {
    el = document.createElement('meta');
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute('content', content);
}

function setCanonical(href: string) {
  let el = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!el) {
    el = document.createElement('link');
    el.rel = 'canonical';
    document.head.appendChild(el);
  }
  el.href = href;
}

export function RouteSeo() {
  const { pathname } = useLocation();
  useEffect(() => {
    const path = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
    const page = PUBLIC_PAGES[path];
    const isPrivate = PRIVATE_PREFIXES.some((p) => path === p || path.startsWith(p + '/'));
    if (path.startsWith('/admin')) {
      setMeta('name', 'robots', 'noindex, nofollow');
      return; // the admin panel sets its own title
    }
    if (page) {
      document.title = page.title;
      setMeta('name', 'description', page.description);
      setMeta('property', 'og:title', page.title);
      setMeta('property', 'og:description', page.description);
      setMeta('property', 'og:url', SITE_URL + (path === '/' ? '/' : path));
      setMeta('name', 'twitter:title', page.title);
      setMeta('name', 'twitter:description', page.description);
      setCanonical(SITE_URL + (path === '/' ? '/' : path));
      setMeta('name', 'robots', 'index, follow, max-snippet:-1, max-image-preview:large');
    } else {
      document.title = isPrivate ? 'Admiro' : DEFAULT_TITLE;
      setCanonical(SITE_URL + '/');
      setMeta('name', 'robots', 'noindex, nofollow');
    }
  }, [pathname]);
  return null;
}
