import Ionicons from '@expo/vector-icons/Ionicons';
import * as DocumentPicker from 'expo-document-picker';
import { useRouter } from 'expo-router';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import {
  api,
  ApiError,
  type AptitudeQuestions,
  type AptitudeResult,
  type Branch,
  type DocCheck,
  type PracticeAttempt,
  type PracticeMeta,
  type PracticeResult,
  type PracticeTest,
} from '@/lib/api';
import { useAppConfig } from '@/lib/appConfig';
import { useLanguage, type StringKey } from '@/lib/i18n';
import { FamilyInviteCard, PushCard, ReferralCard, WhatsAppCard } from '@/components/Admission';

const errText = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Something went wrong.');

function ErrorNote({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return <Text style={s.error}>{msg}</Text>;
}

function Btn({ label, onPress, kind = 'dark', disabled, busy }: { label: string; onPress: () => void; kind?: 'dark' | 'volt' | 'outline'; disabled?: boolean; busy?: boolean }) {
  const bg = kind === 'dark' ? Theme.ink : kind === 'volt' ? Theme.volt : Theme.white;
  const fg = kind === 'dark' ? Theme.paper : Theme.ink;
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={disabled || busy}
      style={[s.btn, { backgroundColor: bg, opacity: disabled ? 0.45 : 1 }, kind === 'outline' && s.btnOutline]}
    >
      {busy && <ActivityIndicator size="small" color={fg} />}
      <Text style={[s.btnText, { color: fg }]}>{label}</Text>
    </Pressable>
  );
}

function Bar({ value }: { value: number }) {
  return (
    <View style={s.barTrack}>
      <View style={[s.barFill, { width: `${Math.max(0, Math.min(100, Math.round(value * 100)))}%` }]} />
    </View>
  );
}

/* ================================================================ report */

export function ReportButton() {
  const { t, lang } = useLanguage();
  return <Btn label={t('chat.downloadReport')} onPress={() => Linking.openURL(api.reportUrl(lang))} />;
}

/* ================================================================ hub */

const ADMISSION_CARDS: { route: string; feature?: string; icon: React.ComponentProps<typeof Ionicons>['name']; title: StringKey; sub: StringKey }[] = [
  { route: '/tools/option-form', feature: 'option_form', icon: 'layers-outline', title: 'tools.optionForm', sub: 'tools.optionFormSub' },
  { route: '/tools/simulator', feature: 'simulator', icon: 'git-network-outline', title: 'tools.simulator', sub: 'tools.simulatorSub' },
  { route: '/tools/allotment', feature: 'allotment_advisor', icon: 'checkmark-done-outline', title: 'tools.allotment', sub: 'tools.allotmentSub' },
  { route: '/tools/costs', feature: 'cost_calculator', icon: 'wallet-outline', title: 'tools.costs', sub: 'tools.costsSub' },
  { route: '/notifications', icon: 'notifications-outline', title: 'tools.notifications', sub: 'tools.notificationsSub' },
];

const CARDS: { route: string; icon: React.ComponentProps<typeof Ionicons>['name']; title: StringKey; sub: StringKey }[] = [
  { route: '/tools/aptitude', icon: 'compass-outline', title: 'tools.aptitude', sub: 'tools.aptitudeSub' },
  { route: '/tools/branches', icon: 'git-compare-outline', title: 'tools.branches', sub: 'tools.branchesSub' },
  { route: '/tools/practice', icon: 'list-outline', title: 'tools.practice', sub: 'tools.practiceSub' },
  { route: '/documents', icon: 'document-text-outline', title: 'tools.docCheck', sub: 'tools.docCheckSub' },
];

export function ToolsHub() {
  const { t } = useLanguage();
  const { feature } = useAppConfig();
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container}>
      <Text style={s.h1}>{t('tools.admission')}</Text>
      {ADMISSION_CARDS.filter((c) => !c.feature || feature(c.feature)).map((c) => (
        <ToolRow key={c.route} c={c} />
      ))}
      <PushCard />
      <Text style={s.h1}>{t('tools.title')}</Text>
      <Text style={s.sub}>{t('tools.sub')}</Text>
      {CARDS.map((c) => (
        <ToolRow key={c.route} c={c} />
      ))}
      <View style={s.card}>
        <Text style={s.rowTitle}>{t('tools.report')}</Text>
        <Text style={s.rowSub}>{t('tools.reportSub')}</Text>
        <ReportButton />
      </View>
      <Text style={s.h1}>{t('tools.share')}</Text>
      <FamilyInviteCard />
      <ReferralCard />
      <WhatsAppCard />
    </ScrollView>
  );
}

function ToolRow({ c }: { c: { route: string; icon: React.ComponentProps<typeof Ionicons>['name']; title: StringKey; sub: StringKey } }) {
  const { t } = useLanguage();
  const router = useRouter();
  return (
    <Pressable style={s.row} onPress={() => router.push(c.route as never)} accessibilityRole="button">
      <View style={s.rowIcon}>
        <Ionicons name={c.icon} size={20} color={Theme.ink} />
      </View>
      <View style={{ flex: 1 }}>
        <Text style={s.rowTitle}>{t(c.title)}</Text>
        <Text style={s.rowSub}>{t(c.sub)}</Text>
      </View>
      <Ionicons name="chevron-forward" size={16} color={Theme.muted} />
    </Pressable>
  );
}

/* ================================================================ aptitude */

function AptitudeResultView({ result, onRetake }: { result: AptitudeResult; onRetake: () => void }) {
  const { t } = useLanguage();
  const router = useRouter();
  return (
    <View style={{ gap: 12 }}>
      <View style={s.card}>
        <Text style={s.kicker}>{t('apt.resultTitle')}</Text>
        {result.branches.slice(0, 5).map((b, i) => (
          <View key={b.branch_id} style={s.fitRow}>
            <View style={s.fitHead}>
              <Text style={[s.rowTitle, { flex: 1 }]}>
                {i + 1}. {b.name}
              </Text>
              <View style={[s.pill, i === 0 && { backgroundColor: Theme.volt }]}>
                <Text style={s.pillText}>{t('apt.fit', { n: b.fit })}</Text>
              </View>
            </View>
            <Bar value={b.fit / 100} />
            {b.reasons.length > 0 && <Text style={s.rowSub}>{b.reasons.join(' · ')}</Text>}
            {i < 3 && (
              <Pressable onPress={() => router.push({ pathname: '/(tabs)/chat', params: { prompt: t('apt.askChat', { branch: b.name }) } })}>
                <Text style={s.link}>{t('apt.askChat', { branch: b.name })}</Text>
              </Pressable>
            )}
          </View>
        ))}
      </View>
      {([['apt.abilities', result.ability], ['apt.interests', result.interest]] as const).map(([title, rows]) => (
        <View key={title} style={s.card}>
          <Text style={s.kicker}>{t(title)}</Text>
          {rows.map((r) => (
            <View key={r.id} style={{ gap: 4 }}>
              <View style={s.spread}>
                <Text style={s.body}>{r.label}</Text>
                <Text style={s.mono}>{r.percent}%</Text>
              </View>
              <Bar value={r.percent / 100} />
            </View>
          ))}
        </View>
      ))}
      {!!result.disclaimer && <Text style={s.rowSub}>{result.disclaimer}</Text>}
      <Btn label={t('apt.retake')} kind="outline" onPress={onRetake} />
    </View>
  );
}

export function AptitudeScreen() {
  const { t, lang } = useLanguage();
  const [bank, setBank] = useState<AptitudeQuestions | null>(null);
  const [latest, setLatest] = useState<AptitudeResult | null>(null);
  const [mode, setMode] = useState<'intro' | 'test' | 'result'>('intro');
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null);

  useEffect(() => {
    let live = true;
    Promise.all([api.aptitudeQuestions(lang), api.latestAptitude(lang)])
      .then(([q, l]) => {
        if (!live) return;
        setBank(q);
        setLatest(l.result);
      })
      .catch((e) => live && setErr(errText(e)));
    return () => {
      live = false;
    };
  }, [lang]);

  const qs = bank?.questions ?? [];
  const q = qs[idx];
  const start = () => {
    setAnswers({});
    setIdx(0);
    setMode('test');
  };
  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      const r = await api.submitAptitude(answers, lang);
      setLatest(r.result);
      setMode('result');
      scroll.current?.scrollTo({ y: 0, animated: false });
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };
  const choose = (v: number) => {
    if (!q) return;
    setAnswers((a) => ({ ...a, [q.id]: v }));
    if (idx < qs.length - 1) setTimeout(() => setIdx((i) => Math.min(i + 1, qs.length - 1)), 160);
  };
  const options = q ? (q.kind === 'ability' ? (q.options || []).map((o, i) => ({ value: i, label: o })) : bank?.likert || []) : [];
  const unanswered = qs.filter((x) => answers[x.id] === undefined).length;

  return (
    <ScrollView ref={scroll} style={s.screen} contentContainerStyle={s.container}>
      <ErrorNote msg={err} />
      {mode === 'intro' && (
        <>
          <View style={s.card}>
            <Text style={s.body}>{t('apt.intro')}</Text>
            <Text style={s.rowSub}>{t('tools.aptitudeSub')}</Text>
            <Btn label={t('apt.start')} kind="volt" onPress={start} disabled={!bank} />
          </View>
          {latest && (
            <>
              <Text style={s.kicker}>{t('apt.lastResult')}</Text>
              <AptitudeResultView result={latest} onRetake={start} />
            </>
          )}
        </>
      )}
      {mode === 'test' && q && (
        <View style={s.card}>
          <View style={s.spread}>
            <Text style={s.rowSub}>{t('apt.question', { n: idx + 1, total: qs.length })}</Text>
            {unanswered > 0 && <Text style={s.rowSub}>{t('apt.unanswered', { n: unanswered })}</Text>}
          </View>
          <Bar value={(idx + 1) / qs.length} />
          {q.kind === 'ability' && !!bank && <Text style={s.kickerIris}>{bank.dimensions[q.dimension || ''] || ''}</Text>}
          <Text style={s.question}>{q.text}</Text>
          {options.map((o) => {
            const on = answers[q.id] === o.value;
            return (
              <Pressable
                key={o.value}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                onPress={() => choose(o.value)}
                style={[s.option, on && s.optionOn]}
              >
                <Text style={[s.optionText, on && { color: Theme.paper }]}>{o.label}</Text>
              </Pressable>
            );
          })}
          <View style={s.spread}>
            <Btn label={t('pr.prev')} kind="outline" disabled={idx === 0} onPress={() => setIdx((i) => Math.max(0, i - 1))} />
            {idx < qs.length - 1 ? (
              <Btn label={t('common.next')} onPress={() => setIdx((i) => i + 1)} />
            ) : (
              <Btn label={busy ? t('apt.submitting') : t('apt.finish')} kind="volt" busy={busy} onPress={submit} />
            )}
          </View>
        </View>
      )}
      {mode === 'result' && latest && <AptitudeResultView result={latest} onRetake={start} />}
    </ScrollView>
  );
}

/* ================================================================ branches */

function Dots({ n }: { n: number }) {
  return (
    <View style={{ flexDirection: 'row', gap: 3 }}>
      {[1, 2, 3, 4, 5].map((i) => (
        <View key={i} style={[s.dot, i <= n && { backgroundColor: Theme.ink }]} />
      ))}
    </View>
  );
}

export function BranchesScreen() {
  const { t, lang } = useLanguage();
  const [all, setAll] = useState<Branch[]>([]);
  const [note, setNote] = useState('');
  const [picked, setPicked] = useState<string[]>(['computer', 'entc']);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .branches(lang)
      .then((r) => {
        setAll(r.branches);
        setNote(r.note || '');
      })
      .catch((e) => setErr(errText(e)));
  }, [lang]);

  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 3 ? [...p.slice(1), id] : [...p, id]));
  const chosen = picked.map((id) => all.find((b) => b.id === id)).filter(Boolean) as Branch[];
  const ratings: { key: StringKey; get: (b: Branch) => number }[] = [
    { key: 'br.difficulty', get: (b) => b.difficulty },
    { key: 'br.maths', get: (b) => b.maths_intensity },
    { key: 'br.coding', get: (b) => b.coding_intensity },
    { key: 'br.lab', get: (b) => b.lab_field_work },
    { key: 'br.demand', get: (b) => b.future_demand ?? 0 },
  ];
  const lists: { key: StringKey; get: (b: Branch) => string[] | undefined }[] = [
    { key: 'br.subjects', get: (b) => b.core_subjects },
    { key: 'br.jobs', get: (b) => b.job_roles },
    { key: 'br.skills', get: (b) => b.skills },
    { key: 'br.higher', get: (b) => b.higher_study },
    { key: 'br.govt', get: (b) => b.government_jobs },
  ];

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container}>
      <ErrorNote msg={err} />
      <Text style={s.sub}>{t('br.pick')}</Text>
      <View style={s.wrap}>
        {all.map((b) => {
          const on = picked.includes(b.id);
          return (
            <Pressable key={b.id} onPress={() => toggle(b.id)} accessibilityState={{ selected: on }} style={[s.chip, on && s.chipOn]}>
              <Text style={[s.chipText, on && { color: Theme.paper }]}>{b.name}</Text>
            </Pressable>
          );
        })}
      </View>
      {chosen.map((b) => (
        <View key={b.id} style={s.card}>
          <Text style={s.h2}>{b.name}</Text>
          <Text style={s.rowSub}>{b.summary}</Text>
          <View style={s.salary}>
            <Text style={s.kicker}>{t('br.salary')}</Text>
            <Text style={s.rowTitle}>{t('br.salaryRange', { min: b.salary_lpa.min, max: b.salary_lpa.max, typical: b.salary_lpa.typical })}</Text>
          </View>
          {ratings.map((r) => (
            <View key={r.key} style={s.spread}>
              <Text style={s.body}>{t(r.key)}</Text>
              <Dots n={r.get(b)} />
            </View>
          ))}
          {!!b.demand_note && <Text style={s.rowSub}>{b.demand_note}</Text>}
          {lists.map((r) => {
            const items = r.get(b);
            if (!items?.length) return null;
            return (
              <View key={r.key} style={{ gap: 2 }}>
                <Text style={s.kicker}>{t(r.key)}</Text>
                {items.map((x) => (
                  <Text key={x} style={s.body}>
                    • {x}
                  </Text>
                ))}
              </View>
            );
          })}
        </View>
      ))}
      {!!note && <Text style={s.rowSub}>{note}</Text>}
    </ScrollView>
  );
}

/* ================================================================ practice */

const clock = (sec: number) => `${Math.floor(Math.max(0, sec) / 60)}:${String(Math.max(0, sec) % 60).padStart(2, '0')}`;

function confirmAsync(message: string): Promise<boolean> {
  if (Platform.OS === 'web') return Promise.resolve(typeof window !== 'undefined' ? window.confirm(message) : true);
  return new Promise((resolve) =>
    Alert.alert('', message, [
      { text: '✕', style: 'cancel', onPress: () => resolve(false) },
      { text: 'OK', onPress: () => resolve(true) },
    ]),
  );
}

function Runner({ test, onDone }: { test: PracticeTest; onDone: (r: PracticeResult, timedOut: boolean) => void }) {
  const { t, lang } = useLanguage();
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [left, setLeft] = useState(test.minutes * 60);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const started = useRef(Date.now());
  const sent = useRef(false);
  const answersRef = useRef(answers);
  answersRef.current = answers;

  const submit = useCallback(
    async (timedOut: boolean) => {
      if (sent.current) return;
      sent.current = true;
      setBusy(true);
      setErr(null);
      try {
        const r = await api.submitPractice(test.test_id, answersRef.current, Math.round((Date.now() - started.current) / 1000), lang);
        onDone(r.result, timedOut);
      } catch (e) {
        sent.current = false;
        setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    [lang, onDone, test.test_id],
  );

  useEffect(() => {
    const id = setInterval(() => {
      const remaining = test.minutes * 60 - Math.round((Date.now() - started.current) / 1000);
      setLeft(remaining);
      if (remaining <= 0) {
        clearInterval(id);
        void submit(true);
      }
    }, 1000);
    return () => clearInterval(id);
  }, [submit, test.minutes]);

  const q = test.questions[idx];
  const unanswered = test.questions.filter((x) => answers[x.id] === undefined).length;
  return (
    <View style={{ gap: 10 }}>
      <View style={[s.card, s.spread, { paddingVertical: 10 }]}>
        <Text style={s.rowSub}>{t('apt.question', { n: idx + 1, total: test.questions.length })}</Text>
        <Text style={[s.mono, left < 60 && { color: '#B4471F' }]}>
          {t('pr.timeLeft')} {clock(left)}
        </Text>
      </View>
      <ErrorNote msg={err} />
      <View style={s.card}>
        <Text style={s.kickerIris}>
          {q.topic_label || q.topic} · {t('pr.marks', { n: q.marks })}
        </Text>
        <Text style={s.question}>{q.text}</Text>
        {q.options.map((o, i) => {
          const on = answers[q.id] === i;
          return (
            <Pressable
              key={i}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              onPress={() => setAnswers((a) => ({ ...a, [q.id]: i }))}
              style={[s.option, on && s.optionOn]}
            >
              <Text style={[s.optionText, on && { color: Theme.paper }]}>
                {String.fromCharCode(65 + i)}. {o}
              </Text>
            </Pressable>
          );
        })}
        <View style={s.spread}>
          <Btn label={t('pr.prev')} kind="outline" disabled={idx === 0} onPress={() => setIdx((i) => i - 1)} />
          {idx < test.questions.length - 1 && <Btn label={t('common.next')} onPress={() => setIdx((i) => i + 1)} />}
        </View>
      </View>
      <View style={s.wrap}>
        {test.questions.map((x, i) => (
          <Pressable
            key={x.id}
            onPress={() => setIdx(i)}
            accessibilityLabel={`${i + 1}`}
            style={[s.palette, answers[x.id] !== undefined && { backgroundColor: Theme.volt }, i === idx && { borderColor: Theme.ink }]}
          >
            <Text style={s.paletteText}>{i + 1}</Text>
          </Pressable>
        ))}
      </View>
      <Btn
        label={t('pr.submit')}
        kind="volt"
        busy={busy}
        onPress={async () => {
          if (unanswered > 0 && !(await confirmAsync(t('pr.confirmSubmit', { n: unanswered })))) return;
          void submit(false);
        }}
      />
    </View>
  );
}

function ResultView({ result, timedOut, onAgain }: { result: PracticeResult; timedOut: boolean; onAgain: () => void }) {
  const { t } = useLanguage();
  const [review, setReview] = useState(false);
  return (
    <View style={{ gap: 12 }}>
      {timedOut && <Text style={s.info}>{t('pr.timeUp')}</Text>}
      <View style={s.card}>
        <Text style={s.kicker}>{t('pr.score')}</Text>
        <Text style={s.big}>
          {result.score} / {result.max_score} <Text style={s.rowSub}>({result.percent}%)</Text>
        </Text>
        <Text style={s.body}>
          {t('pr.correct')}: {result.correct} · {t('pr.wrong')}: {result.wrong} · {t('pr.skipped')}: {result.skipped}
        </Text>
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('pr.bySubject')}</Text>
        {result.subjects.map((x) => (
          <View key={x.id} style={{ gap: 4 }}>
            <View style={s.spread}>
              <Text style={s.body}>{x.label}</Text>
              <Text style={s.mono}>
                {x.score}/{x.max_score}
              </Text>
            </View>
            <Bar value={x.max_score ? x.score / x.max_score : 0} />
          </View>
        ))}
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('pr.weakTopics')}</Text>
        {result.weak_topics.length ? (
          result.weak_topics.map((w) => (
            <View key={w.topic} style={s.spread}>
              <Text style={s.body}>{w.label}</Text>
              <Text style={[s.mono, { color: '#B4471F' }]}>
                {w.correct}/{w.total}
              </Text>
            </View>
          ))
        ) : (
          <Text style={s.rowSub}>—</Text>
        )}
      </View>
      <View style={s.spread}>
        <Btn label={t('pr.review')} kind="outline" onPress={() => setReview((v) => !v)} />
        <Btn label={t('pr.again')} onPress={onAgain} />
      </View>
      {review &&
        result.review.map((r, i) => (
          <View key={r.id} style={[s.card, { borderColor: r.is_correct ? Theme.mint : Theme.coral }]}>
            <Text style={s.rowSub}>
              {i + 1}. {r.topic_label}
            </Text>
            <Text style={s.body}>{r.text}</Text>
            {r.options.map((o, j) => (
              <Text
                key={j}
                style={[
                  s.body,
                  s.reviewOpt,
                  j === r.correct_answer && { backgroundColor: Theme.mintLight, fontWeight: '700' },
                  j === r.your_answer && j !== r.correct_answer && { backgroundColor: Theme.coralLight, textDecorationLine: 'line-through' },
                ]}
              >
                {String.fromCharCode(65 + j)}. {o}
              </Text>
            ))}
            <Text style={s.rowSub}>
              {t('pr.yourAnswer')}: {r.your_answer == null ? t('pr.notAnswered') : String.fromCharCode(65 + r.your_answer)}
            </Text>
            {!!r.explanation && (
              <Text style={s.body}>
                <Text style={{ fontWeight: '700' }}>{t('pr.explanation')}: </Text>
                {r.explanation}
              </Text>
            )}
          </View>
        ))}
    </View>
  );
}

export function PracticeScreen() {
  const { t, lang } = useLanguage();
  const [meta, setMeta] = useState<PracticeMeta | null>(null);
  const [history, setHistory] = useState<PracticeAttempt[]>([]);
  const [weakFirst, setWeakFirst] = useState(false);
  const [test, setTest] = useState<PracticeTest | null>(null);
  const [result, setResult] = useState<{ r: PracticeResult; timedOut: boolean } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null);

  const load = useCallback(() => {
    Promise.all([api.practiceMeta(lang), api.practiceHistory()])
      .then(([m, h]) => {
        setMeta(m);
        setHistory(h.attempts);
      })
      .catch((e) => setErr(errText(e)));
  }, [lang]);
  useEffect(load, [load]);

  const subjectLabel = useMemo(() => Object.fromEntries((meta?.subjects || []).map((x) => [x.id, x.label])), [meta]);
  const title = (id: string, subject: string) =>
    id === 'quick' ? t('pr.quick') : id === 'full' ? t('pr.full') : t('pr.subjectTest', { subject: subjectLabel[subject] || subject });

  const start = async (id: string, subject: string, count: number) => {
    setBusy(id);
    setErr(null);
    try {
      const r = await api.startPractice(subject, count, weakFirst);
      setResult(null);
      setTest(r);
      scroll.current?.scrollTo({ y: 0, animated: false });
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(null);
    }
  };
  const onDone = useCallback(
    (r: PracticeResult, timedOut: boolean) => {
      setTest(null);
      setResult({ r, timedOut });
      scroll.current?.scrollTo({ y: 0, animated: false });
      load();
    },
    [load],
  );

  return (
    <ScrollView ref={scroll} style={s.screen} contentContainerStyle={s.container}>
      <ErrorNote msg={err} />
      {test ? (
        <Runner test={test} onDone={onDone} />
      ) : result ? (
        <ResultView result={result.r} timedOut={result.timedOut} onAgain={() => setResult(null)} />
      ) : (
        <>
          <Text style={s.sub}>{t('pr.sub')}</Text>
          {lang !== 'en' && <Text style={s.kickerIris}>{t('pr.questionLang')}</Text>}
          <Pressable style={s.checkRow} onPress={() => setWeakFirst((v) => !v)} accessibilityRole="checkbox" accessibilityState={{ checked: weakFirst }}>
            <Ionicons name={weakFirst ? 'checkbox' : 'square-outline'} size={20} color={Theme.ink} />
            <Text style={s.body}>{t('pr.weakFirst')}</Text>
          </Pressable>
          {(meta?.presets || []).map((p) => (
            <Pressable key={p.id} style={s.row} disabled={!!busy} onPress={() => start(p.id, p.subject, p.count)}>
              <View style={s.rowIcon}>{busy === p.id ? <ActivityIndicator color={Theme.ink} /> : <Ionicons name="list-outline" size={20} color={Theme.ink} />}</View>
              <View style={{ flex: 1 }}>
                <Text style={s.rowTitle}>{title(p.id, p.subject)}</Text>
                <Text style={s.rowSub}>{t('pr.meta', { count: p.count, minutes: p.minutes })}</Text>
              </View>
              <Ionicons name="chevron-forward" size={16} color={Theme.muted} />
            </Pressable>
          ))}
          <View style={s.card}>
            <Text style={s.kicker}>{t('pr.history')}</Text>
            {history.length ? (
              history.map((a) => (
                <View key={a.id} style={s.spread}>
                  <Text style={s.body}>{new Date(a.taken_at).toLocaleDateString(lang === 'en' ? 'en-IN' : `${lang}-IN`)}</Text>
                  <Text style={s.mono}>
                    {a.score}/{a.max_score} · {a.percent}%
                  </Text>
                </View>
              ))
            ) : (
              <Text style={s.rowSub}>{t('pr.noHistory')}</Text>
            )}
          </View>
        </>
      )}
    </ScrollView>
  );
}

/* ================================================================ document checker */

const STATUS: Record<DocCheck['overall'], { bg: string; icon: React.ComponentProps<typeof Ionicons>['name']; key: StringKey }> = {
  ok: { bg: Theme.mintLight, icon: 'checkmark-circle', key: 'dc.ok' },
  warn: { bg: Theme.skyLight, icon: 'alert-circle', key: 'dc.warn' },
  fail: { bg: Theme.coralLight, icon: 'close-circle', key: 'dc.fail' },
};

export function DocumentChecker() {
  const { t, lang } = useLanguage();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [check, setCheck] = useState<DocCheck | null>(null);

  const pick = async () => {
    setErr(null);
    try {
      const res = await DocumentPicker.getDocumentAsync({ type: ['application/pdf', 'image/jpeg', 'image/png', 'image/webp'], copyToCacheDirectory: true });
      if (res.canceled || !res.assets?.length) return;
      const a = res.assets[0];
      setBusy(true);
      setCheck(null);
      const r = await api.checkDocument({ uri: a.uri, name: a.name, mimeType: a.mimeType || 'application/pdf', file: a.file ?? null }, lang);
      setCheck(r.check);
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const st = check ? STATUS[check.overall] : null;
  return (
    <View style={s.card}>
      <Text style={s.h2}>{t('dc.title')}</Text>
      <Text style={s.rowSub}>{t('dc.sub')}</Text>
      <Btn label={busy ? t('dc.checking') : t('dc.upload')} busy={busy} onPress={pick} />
      <ErrorNote msg={err} />
      {check && st && (
        <View style={{ gap: 6 }}>
          <View style={[s.statusBox, { backgroundColor: st.bg }]}>
            <Ionicons name={st.icon} size={18} color={Theme.ink} />
            <Text style={s.rowTitle}>{t(st.key)}</Text>
            <Text style={s.rowSub}>· {check.doc_type_label}</Text>
          </View>
          {check.checks.map((c) => (
            <View key={c.id} style={s.checkLine}>
              <Ionicons name={STATUS[c.status].icon} size={16} color={c.status === 'ok' ? Theme.iris : c.status === 'warn' ? Theme.muted : '#B4471F'} />
              <Text style={[s.body, { flex: 1 }]}>{c.message}</Text>
            </View>
          ))}
          {!!check.disclaimer && <Text style={s.rowSub}>{check.disclaimer}</Text>}
        </View>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 12, paddingBottom: 32 },
  h1: { fontSize: 22, fontWeight: '800', color: Theme.ink },
  h2: { fontSize: 17, fontWeight: '800', color: Theme.ink },
  sub: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  body: { fontSize: 13, color: Theme.ink, lineHeight: 19 },
  mono: { fontSize: 12, fontWeight: '700', color: Theme.ink },
  big: { fontSize: 26, fontWeight: '800', color: Theme.ink },
  kicker: { fontSize: 10, fontWeight: '700', color: Theme.muted, textTransform: 'uppercase', letterSpacing: 0.6 },
  kickerIris: { fontSize: 11, fontWeight: '700', color: Theme.iris },
  link: { fontSize: 12, fontWeight: '600', color: Theme.iris, textDecorationLine: 'underline' },
  error: { backgroundColor: Theme.coralLight, borderColor: Theme.coral, borderWidth: 1, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  info: { backgroundColor: Theme.skyLight, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 10 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: Theme.white, borderRadius: 16, borderWidth: 1, borderColor: Theme.line, padding: 14 },
  rowIcon: { width: 40, height: 40, borderRadius: 12, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
  rowTitle: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  rowSub: { fontSize: 12, color: Theme.muted, lineHeight: 17 },
  btn: { minHeight: 44, borderRadius: 999, paddingHorizontal: 18, flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center' },
  btnOutline: { borderWidth: 1.5, borderColor: Theme.ink },
  btnText: { fontSize: 14, fontWeight: '700' },
  barTrack: { height: 7, borderRadius: 999, backgroundColor: Theme.paper2, overflow: 'hidden' },
  barFill: { height: 7, borderRadius: 999, backgroundColor: Theme.volt },
  fitRow: { borderWidth: 1, borderColor: Theme.line, borderRadius: 14, padding: 10, gap: 6 },
  fitHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  pill: { backgroundColor: Theme.paper2, borderRadius: 999, paddingHorizontal: 9, paddingVertical: 3 },
  pillText: { fontSize: 11, fontWeight: '700', color: Theme.ink },
  spread: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  question: { fontSize: 16, fontWeight: '600', color: Theme.ink, lineHeight: 23 },
  option: { borderWidth: 1, borderColor: Theme.line, borderRadius: 14, paddingHorizontal: 14, paddingVertical: 12, backgroundColor: Theme.white },
  optionOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  optionText: { fontSize: 14, color: Theme.ink },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: Theme.paper2 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipText: { fontSize: 12, fontWeight: '600', color: Theme.ink },
  salary: { backgroundColor: Theme.paper, borderRadius: 12, padding: 10, gap: 4 },
  palette: { width: 34, height: 34, borderRadius: 10, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, alignItems: 'center', justifyContent: 'center' },
  paletteText: { fontSize: 12, fontWeight: '600', color: Theme.ink },
  checkRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  reviewOpt: { borderRadius: 8, paddingHorizontal: 6, paddingVertical: 3 },
  statusBox: { flexDirection: 'row', alignItems: 'center', gap: 6, borderRadius: 12, padding: 10, flexWrap: 'wrap' },
  checkLine: { flexDirection: 'row', gap: 8, alignItems: 'flex-start' },
});
