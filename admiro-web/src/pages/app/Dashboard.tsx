import { motion } from 'framer-motion';
import { useLanguage } from '@/lib/i18n';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Page } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { AIAvatar, Chip, CountUp, ProgressBar, TierBadge } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { api, normalizeCollegeItem, session, type CollegeItem } from '@/lib/api';
import { stagger, fadeUp } from '@/lib/motion';

export default function Dashboard() {
  const nav = useNavigate();
  const { profile, completion, documents, shortlistedCodes } = useStudent();
  const [liveColleges, setLiveColleges] = useState<CollegeItem[]>([]);
  const [loadingCounts, setLoadingCounts] = useState(false);

  const { t } = useLanguage();
  const firstName = (profile.name || session.user?.name || t('home.student')).split(' ')[0];
  const hour = new Date().getHours();
  const greet = hour < 12 ? t('home.morning') : hour < 18 ? t('home.afternoon') : t('home.evening');

  useEffect(() => {
    let cancelled = false;
    if (profile.percentile == null) {
      setLiveColleges([]);
      return;
    }
    setLoadingCounts(true);
    api
      .searchColleges({
        branch: profile.branches[0] || 'Computer Engineering',
        category: profile.category || 'OPEN',
        location: profile.locations[0] || profile.district,
        percentile: profile.percentile,
        limit: 24,
      })
      .then((res) => {
        if (!cancelled) {
          setLiveColleges(res.results.map((r, i) => normalizeCollegeItem(r, profile.percentile, i)));
        }
      })
      .catch(() => {
        if (!cancelled) setLiveColleges([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingCounts(false);
      });
    return () => {
      cancelled = true;
    };
  }, [profile.percentile, profile.category, profile.branches, profile.locations, profile.district]);

  const counts = {
    reach: liveColleges.filter((c) => c.tier === 'reach').length,
    match: liveColleges.filter((c) => c.tier === 'match').length,
    safe: liveColleges.filter((c) => c.tier === 'safe').length,
  };

  const applicableDocs = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const readyDocs = applicableDocs.filter((d) => d.status === 'done').length;

  return (
    <Page>
      <motion.div variants={stagger(0.06)} initial="hidden" animate="show" className="flex flex-col gap-5">
        <motion.header variants={fadeUp} className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div>
            <p className="text-body-s text-muted">{greet}</p>
            <h1 className="font-display text-m-h2 lg:text-h2">{firstName}</h1>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="M" to="/onboarding">
              {profile.percentile != null ? t('home.editScore') : t('home.setupScore')}
            </Button>
          </div>
        </motion.header>

        <div className="grid gap-5 lg:grid-cols-12">
          {/* Left column: Profile Summary + AI Copilot Card */}
          <div className="flex min-w-0 flex-col gap-5 lg:col-span-7">
            <motion.section variants={fadeUp} className="flex flex-col gap-3.5 rounded-lg bg-ink p-6 text-paper">
              <div className="flex items-center justify-between">
                <p className="font-mono text-mono-s uppercase text-muted-dark">
                  {profile.exam} · {profile.category}
                  {profile.locations.length ? ` · ${profile.locations.join(', ')}` : ''}
                </p>
                <Link to="/app/profile">
                  <Chip tone="dark">{t('home.edit')}</Chip>
                </Link>
              </div>
              {profile.percentile != null ? (
                <div className="flex items-baseline gap-2.5">
                  <span className="font-display text-m-h1 lg:text-h1">
                    <CountUp to={profile.percentile} decimals={2} />
                  </span>
                  <span className="text-body-m text-muted-dark">percentile</span>
                </div>
              ) : (
                <div className="rounded-md bg-ink-2 p-4">
                  <p className="text-h5 text-volt">{t('home.noScore')}</p>
                  <p className="mt-1 text-body-s text-muted-dark">
                    Add your real MHT-CET score in Onboarding or Profile to unlock personalized cutoffs and Reach/Match/Safe tiers.
                  </p>
                </div>
              )}
              <div className="flex flex-wrap gap-1.5">
                <Chip>{profile.category}</Chip>
                {profile.branches.map((b) => (
                  <Chip key={b}>{b}</Chip>
                ))}
                {profile.locations.map((loc) => (
                  <Chip key={loc}>{loc}</Chip>
                ))}
              </div>
              <div className="flex items-center gap-3 pt-1">
                <span className="whitespace-nowrap text-body-xs text-muted-dark">
                  Profile {Math.round(completion * 100)}% complete
                </span>
                <ProgressBar value={completion} theme="dark" />
              </div>
            </motion.section>

            <motion.button
              variants={fadeUp}
              onClick={() => nav('/app/chat')}
              className="flex flex-col gap-3 rounded-lg bg-volt p-5 text-left transition-shadow hover:shadow-glow"
            >
              <span className="flex items-center gap-2.5">
                <AIAvatar />
                <span className="flex-1 text-h5 text-ink">{t('home.ask')}</span>
                <Icon name="sparkle" />
              </span>
              <span className="flex h-12 items-center justify-between rounded-pill bg-white py-1.5 pl-4 pr-1.5">
                <span className="truncate text-body-s text-muted">
                  {profile.percentile != null
                    ? `Find ${profile.branches[0]} colleges in ${profile.locations[0]} for ${profile.percentile.toFixed(2)}%`
                    : 'Ask Admiro for cutoffs, fees, or CAP Round 1 guidance…'}
                </span>
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-ink text-paper">
                  <Icon name="send" size={18} />
                </span>
              </span>
            </motion.button>
          </div>

          {/* Right column: Live Tier Breakdown + Next Step */}
          <div className="flex min-w-0 flex-col gap-5 lg:col-span-5">
            <motion.section variants={fadeUp} className="grid grid-cols-3 gap-2.5">
              {(['reach', 'match', 'safe'] as const).map((t) => (
                <Link
                  key={t}
                  to={`/app/colleges?tier=${t}`}
                  className="flex flex-col gap-2 rounded-20 border border-line bg-white p-4 transition-shadow hover:shadow-card"
                >
                  <TierBadge tier={t} className="w-fit" />
                  <p className="font-display text-m-h2">
                    {loadingCounts ? '…' : profile.percentile != null ? <CountUp to={counts[t]} /> : '—'}
                  </p>
                  <p className="text-body-xs text-muted">colleges</p>
                </Link>
              ))}
            </motion.section>

            <motion.section variants={fadeUp} className="flex flex-1 flex-col justify-between gap-3 rounded-lg border border-line bg-white p-5">
              <div>
                <p className="font-mono text-mono-s uppercase text-iris">CAP Option Form &amp; Readiness</p>
                <h2 className="mt-1 text-h4">{t('home.arrange')}</h2>
                <p className="mt-1 text-body-s text-muted">
                  {shortlistedCodes.length > 0
                    ? `You have ${shortlistedCodes.length} college${shortlistedCodes.length === 1 ? '' : 's'} shortlisted. Review order and required documents.`
                    : 'Explore official CAP cutoffs, shortlist your top choices, and track required documents.'}
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                <Button variant="dark" size="M" arrow to="/app/journey">
                  CAP Journey
                </Button>
                <Link to="/app/journey/documents" className="text-body-xs font-medium text-iris underline">
                  {readyDocs} of {applicableDocs.length} docs ready ({profile.category})
                </Link>
              </div>
            </motion.section>
          </div>
        </div>
      </motion.div>
    </Page>
  );
}
