import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Page } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Chip, IconButton, ProgressBar } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { profile } from '@/data/sample';
import { session } from '@/lib/api';

const rows = [['Exam', 'MHT-CET 2026'], ['Percentile', '92.40'], ['JEE Main', 'Not appeared'], ['Category', 'OPEN'], ['Gender', 'Male'], ['Candidature', 'Maharashtra State'], ['Home university', 'Pune region']];

function Toggles({ title, initial }: { title: string; initial: [string, boolean][] }) {
  const [state, setState] = useState(initial);
  return (
    <section className="flex flex-col gap-2.5">
      <h2 className="font-mono text-mono-s uppercase text-iris">{title}</h2>
      <div className="flex flex-wrap gap-2">
        {state.map(([n, on], i) => <Chip key={n} tone="filter" selected={on} onClick={() => setState((s) => s.map((x, j) => (j === i ? [x[0], !x[1]] : x)))}>{n}</Chip>)}
        <Chip tone="add" icon="plus">Add</Chip>
      </div>
    </section>
  );
}

export default function Profile() {
  const nav = useNavigate();
  const user = session.user;
  return (
    <Page className="gap-5">
      <header className="flex items-center gap-3.5 pt-3">
        <span className="flex h-16 w-16 items-center justify-center rounded-full bg-volt font-display text-h3">{profile.initials}</span>
        <div className="flex flex-1 flex-col gap-1.5">
          <h1 className="text-h4">{user?.name ?? profile.name}</h1>
          <ProgressBar value={profile.completion} className="w-40" />
          <p className="text-body-xs text-muted">Profile 80% complete · sample</p>
        </div>
        <IconButton icon="edit" label="Edit profile" />
      </header>
      <section className="overflow-hidden rounded-lg bg-white">
        <p className="px-4 py-3 font-mono text-mono-s uppercase text-iris">Academic & eligibility</p>
        {rows.map(([l, v]) => (
          <button key={l} className="flex h-[43px] w-full items-center gap-2 border-t border-paper-2 px-4 text-left"><span className="flex-1 text-body-s text-muted">{l}</span><span className="text-label-strong">{v}</span><Icon name="chevron-right" size={16} /></button>
        ))}
      </section>
      <Toggles title="Preferred branches" initial={[['Computer', true], ['IT', true], ['AI & DS', true], ['E&TC', false]]} />
      <Toggles title="Preferred locations" initial={[['Pune', true], ['Pimpri-Chinchwad', true], ['Mumbai', false]]} />
      <p className="flex items-center gap-2 rounded-md bg-paper-2 p-3 text-body-xs"><Icon name="shield" size={18} />Your details are used only to personalise your guidance.</p>
      {user && <Button variant="outline" full onClick={() => { session.clear(); nav('/'); }}>Log out</Button>}
    </Page>
  );
}
