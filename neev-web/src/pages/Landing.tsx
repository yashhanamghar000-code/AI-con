import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { Hero, Nav } from '@/components/landing/Top';
import { Consultant, Cta, Discover, Footer, How, Why } from '@/components/landing/Sections';
import '@/components/landing/landing.css';

export default function Landing() {
  const root = useRef<HTMLDivElement>(null);
  const { hash } = useLocation();

  useEffect(() => {
    if (hash) setTimeout(() => document.querySelector(hash)?.scrollIntoView({ behavior: 'smooth' }), 50);
  }, [hash]);

  // scroll reveal for every .rv element
  useEffect(() => {
    const els = Array.from(root.current?.querySelectorAll('.rv') ?? []);
    const io = new IntersectionObserver(
      (es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }),
      { threshold: 0.15 },
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, []);

  // thin reading-progress bar
  const bar = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const on = () => {
      const h = document.documentElement;
      const max = h.scrollHeight - h.clientHeight;
      if (bar.current) bar.current.style.transform = `scaleX(${max > 0 ? h.scrollTop / max : 0})`;
    };
    on();
    window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);

  return (
    <div ref={root} className="nl">
      <div className="prog" ref={bar} aria-hidden="true" />
      <Nav />
      <Hero />
      <Discover />
      <How />
      <Consultant />
      <Why />
      <Cta />
      <Footer />
    </div>
  );
}
