import { useParams, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { Page, TopBar } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { AIAvatar, IconButton, TierBadge } from '@/components/ui/atoms';
import { branches, colleges, profile } from '@/data/sample';

export function CollegeDetails() {
  const { id } = useParams();
  const nav = useNavigate();
  const c = colleges.find((x) => x.id === id) ?? colleges[1];
  const [saved, setSaved] = useState(false);
  const [listed, setListed] = useState(false);
  return (
    <>
      <TopBar title="College details" action={<IconButton icon="bookmark" label="Bookmark" onClick={() => setSaved((s) => !s)} />} />
      <Page className="pb-32">
        <section className="flex flex-col gap-2.5 rounded-28 bg-ink p-5 text-paper">
          <div className="flex gap-2"><TierBadge tier={c.tier} /><span className="rounded-pill bg-ink-3 px-2 py-1 font-mono text-mono-s uppercase text-muted-dark">Sample</span>{saved && <span className="text-label-s text-volt">Saved</span>}</div>
          <h2 className="font-display text-m-h2">{c.name}</h2>
          <p className="flex items-center gap-1.5 text-body-s text-muted-dark"><Icon name="map-pin" size={16} />{c.city} · {c.area}</p>
          <div className="grid grid-cols-3 gap-2">
            {[['BEST FIT', 'Computer'], ['YOUR %ILE', profile.percentile.toFixed(2)], ['DATA', '2025 · R1']].map(([l, v]) => (
              <div key={l} className="rounded-14 bg-ink-2 p-3"><p className="font-mono text-mono-s uppercase text-muted-dark">{l}</p><p className="mt-1 text-label-strong">{v}</p></div>
            ))}
          </div>
        </section>

        <section className="flex flex-col gap-3 rounded-lg bg-white p-[18px]">
          <h3 className="flex items-center gap-2 text-h5"><Icon name="sparkle" size={18} className="text-iris" />Why it’s on your list</h3>
          {['92.40 is just above Computer’s 2025 R1 closing (92.10) for GOPENH.', 'Matches your preferred branch and Pune location.', 'Cutoffs move every year — keep Safe options in your list too.'].map((t) => (
            <p key={t} className="flex gap-2 text-body-s"><Icon name="check" size={16} className="mt-0.5 shrink-0 text-mint" />{t}</p>
          ))}
        </section>

        <section className="overflow-hidden rounded-lg bg-white">
          <div className="px-[18px] py-4"><h3 className="text-h5">Branches & last closing</h3><p className="text-body-xs text-muted">2025 · CAP Round 1 · GOPENH · sample</p></div>
          {branches.map((b) => (
            <div key={b.name} className="flex h-12 items-center gap-2 border-t border-paper-2 px-[18px]">
              <span className="flex-1 text-label-m">{b.name}</span><span className="text-label-strong">{b.value.toFixed(2)}</span><TierBadge tier={b.tier} />
            </div>
          ))}
        </section>

        <section className="flex items-center gap-3 rounded-20 bg-paper-2 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white"><Icon name="lock" /></span>
          <div><p className="text-label-strong">Annual tuition fee</p><p className="text-body-xs text-muted">Shown only once verified from an official source.</p></div>
        </section>
      </Page>
      <div className="fixed inset-x-0 bottom-0 z-40 mx-auto flex max-w-app gap-2.5 border-t border-line bg-white px-4 pb-[calc(30px+env(safe-area-inset-bottom))] pt-3">
        <Button variant="outline" full onClick={() => nav(`/app/compare?ids=${c.id}`)}>Compare</Button>
        <Button full variant={listed ? 'dark' : 'primary'} onClick={() => setListed((l) => !l)}>{listed ? 'Shortlisted ✓' : 'Shortlist'}</Button>
      </div>
    </>
  );
}

export function Compare() {
  const [a, b] = [colleges[1], colleges[2]];
  const rows: [string, React.ReactNode, React.ReactNode][] = [
    ['BRANCH', 'Computer', 'Computer'],
    ['LAST CLOSING · 2025 R1 · GOPENH', a.lastClosing!.toFixed(2), b.lastClosing!.toFixed(2)],
    ['YOUR BUFFER', '+0.30', <span className="rounded-pill bg-mint-light px-2 py-1 text-label-s">+1.05 · bigger buffer</span>],
    ['LOCATION', <span className="rounded-pill bg-iris-light px-2 py-1 text-label-s">Kothrud · your pick</span>, 'PCMC'],
    ['ANNUAL FEE', <Locked t="Awaiting verified data" />, <Locked t="Awaiting verified data" />],
    ['PLACEMENTS', <Locked t="Not yet verified" />, <Locked t="Not yet verified" />],
  ];
  return (
    <>
      <TopBar title="Compare (2)" />
      <Page className="pb-32">
        <div className="grid grid-cols-2 gap-2.5">
          {[a, b].map((c) => (
            <div key={c.id} className="flex flex-col gap-2 rounded-20 bg-ink p-3.5 text-paper"><TierBadge tier="match" className="w-fit" /><p className="text-label-strong">{c.name}</p><p className="text-body-xs text-muted-dark">{c.city === 'Pune' ? 'Pune · Kothrud' : c.city}</p></div>
          ))}
        </div>
        <div className="overflow-hidden rounded-20 bg-white">
          {rows.map(([l, x, y]) => (
            <div key={l} className="flex flex-col gap-2 border-b border-paper-2 px-3.5 py-3 last:border-0">
              <p className="font-mono text-mono-s uppercase text-muted">{l}</p>
              <div className="grid grid-cols-2 gap-2.5 text-label-strong"><div>{x}</div><div>{y}</div></div>
            </div>
          ))}
        </div>
        <section className="flex flex-col gap-2 rounded-20 bg-iris-light p-4">
          <div className="flex items-center gap-2"><AIAvatar /><h3 className="text-h5">Neev’s take</h3></div>
          <p className="text-body-s">Both are realistic for you. Hillcrest has a slightly larger buffer; Riverbend is in your preferred area. Keep both — the order is your call.</p>
        </section>
      </Page>
      <div className="fixed inset-x-0 bottom-0 z-40 mx-auto max-w-app border-t border-line bg-white px-4 pb-[calc(30px+env(safe-area-inset-bottom))] pt-3"><Button full>Save both to shortlist</Button></div>
    </>
  );
}
const Locked = ({ t }: { t: string }) => <span className="flex items-center gap-1.5 text-body-xs font-normal text-muted"><Icon name="lock" size={14} />{t}</span>;
