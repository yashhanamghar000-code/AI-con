import { Link } from 'react-router-dom';
import { SiteNav } from '@/components/site/SiteNav';
import { FinalCTA, Footer } from '@/components/site/Sections';
import { Reveal } from '@/components/ui/atoms';
import { Icon, type IconName } from '@/components/ui/Icon';

const points: { icon: IconName; title: string; body: string }[] = [
  { icon: 'shield', title: 'Guidance, not guarantees', body: 'Every number shows its year, round and category. Nothing is presented as a promise.' },
  { icon: 'rupee', title: 'Fees and placements, verified', body: 'We show fees and packages only once verified from an official source. Otherwise we say so.' },
  { icon: 'route', title: 'CAP, explained step by step', body: 'A plain-language timeline of every stage, with what to do now and what comes next.' },
  { icon: 'file-check', title: 'Document checklist', body: 'Personalised to your child’s category, so nothing is missed before the deadline.' },
];

export default function Parents() {
  return (
    <div className="bg-paper">
      <SiteNav />
      <main>
        <section className="-mt-[88px] bg-ink px-4 pb-20 pt-[160px] text-paper sm:px-8 lg:px-16">
          <div className="mx-auto max-w-content">
            <Reveal><p className="font-mono text-mono-m uppercase text-volt">Admiro for Parents</p></Reveal>
            <Reveal delay={0.05}><h1 className="mt-4 max-w-[900px] font-display text-m-display font-extrabold sm:text-display-l">Understand CAP counselling <span className="font-serif font-normal italic text-volt">together.</span></h1></Reveal>
            <Reveal delay={0.1}><p className="mt-6 max-w-[620px] text-body-xl text-muted-dark">Plain-language guidance, verified cutoffs and a shared shortlist — so families can decide together.</p></Reveal>
            <Reveal delay={0.15}>
              <Link to="/family" className="mt-8 inline-flex items-center gap-2 rounded-pill bg-volt px-6 py-3 text-label-l font-bold text-ink">
                Have a code from your child? See their progress <Icon name="arrow-right" size={18} />
              </Link>
            </Reveal>
          </div>
        </section>
        <section className="px-4 py-20 sm:px-8 lg:px-16">
          <div className="mx-auto grid max-w-content gap-5 sm:grid-cols-2">
            {points.map((p, i) => (
              <Reveal key={p.title} delay={i * 0.06}>
                <div className="h-full rounded-xl border border-line bg-white p-7">
                  <span className="flex h-12 w-12 items-center justify-center rounded-full bg-volt"><Icon name={p.icon} size={24} /></span>
                  <h2 className="mt-5 text-h3">{p.title}</h2>
                  <p className="mt-2 text-body-m text-muted">{p.body}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </section>
        <FinalCTA />
      </main>
      <Footer />
    </div>
  );
}
