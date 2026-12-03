import { motion } from 'framer-motion';
import { Link, useNavigate } from 'react-router-dom';
import { Page } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { AIAvatar, Chip, CountUp, IconButton, ProgressBar, TierBadge } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { profile, tierCounts } from '@/data/sample';
import { session } from '@/lib/api';
import { stagger, fadeUp } from '@/lib/motion';

export default function Dashboard() {
  const nav = useNavigate();
  const name = session.user?.name?.split(' ')[0] ?? profile.firstName;
  const hour = new Date().getHours();
  const greet = hour < 12 ? 'Good morning,' : hour < 18 ? 'Good afternoon,' : 'Good evening,';
  return (
    <Page>
      <motion.div variants={stagger(0.07)} initial="hidden" animate="show" className="flex flex-col gap-3.5">
        <motion.header variants={fadeUp} className="flex items-center justify-between pt-3">
          <div>
            <p className="text-body-s text-muted">{greet}</p>
            <h1 className="font-display text-m-h2">{name}</h1>
          </div>
          <IconButton icon="bell" label="Notifications" />
        </motion.header>

        <motion.section variants={fadeUp} className="flex flex-col gap-3 rounded-lg bg-ink p-5 text-paper">
          <div className="flex items-center justify-between">
            <p className="font-mono text-mono-s uppercase text-muted-dark">{profile.exam} · Sample profile</p>
            <Link to="/app/profile"><Chip tone="dark">Edit</Chip></Link>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-display text-m-h1"><CountUp to={profile.percentile} decimals={2} /></span>
            <span className="text-body-s text-muted-dark">percentile</span>
          </div>
          <div className="flex flex-wrap gap-1.5">{profile.tags.map((t) => <Chip key={t}>{t}</Chip>)}</div>
          <div className="flex items-center gap-2.5">
            <span className="whitespace-nowrap text-body-xs text-muted-dark">Profile {Math.round(profile.completion * 100)}%</span>
            <ProgressBar value={profile.completion} theme="dark" />
          </div>
        </motion.section>

        <motion.button variants={fadeUp} onClick={() => nav('/app/chat')} className="flex flex-col gap-3 rounded-lg bg-volt p-[18px] text-left">
          <span className="flex items-center gap-2.5"><AIAvatar /><span className="flex-1 text-h5">Ask your admission co-pilot</span><Icon name="sparkle" /></span>
          <span className="flex h-12 items-center justify-between rounded-pill bg-white py-1.5 pl-4 pr-1.5">
            <span className="text-body-s text-muted">Which colleges can I get with {profile.percentile.toFixed(2)}?</span>
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink text-paper"><Icon name="send" size={18} /></span>
          </span>
        </motion.button>

        <motion.section variants={fadeUp} className="grid grid-cols-3 gap-2.5">
          {(['reach', 'match', 'safe'] as const).map((t) => (
            <Link key={t} to={`/app/colleges?tier=${t}`} className="flex flex-col gap-2 rounded-20 border border-line bg-white p-3.5 transition-shadow hover:shadow-card">
              <TierBadge tier={t} className="w-fit" />
              <p className="font-display text-m-h2"><CountUp to={tierCounts[t]} /></p>
              <p className="text-body-xs text-muted">colleges</p>
            </Link>
          ))}
        </motion.section>

        <motion.section variants={fadeUp} className="flex flex-col gap-2 rounded-lg border border-line bg-white p-[18px]">
          <p className="font-mono text-mono-s uppercase text-iris">Next step · CAP Round 1</p>
          <h2 className="text-h4">Arrange your preference list</h2>
          <p className="text-body-s text-muted">Order your {tierCounts.total} shortlisted options from most to least preferred.</p>
          <div className="flex items-center justify-between pt-1">
            <Button variant="dark" size="M" arrow to="/app/journey">Start</Button>
            <span className="text-body-xs text-muted">4 of 6 documents ready</span>
          </div>
        </motion.section>
      </motion.div>
    </Page>
  );
}
