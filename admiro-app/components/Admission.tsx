import Ionicons from '@expo/vector-icons/Ionicons';
import { useLocalSearchParams } from 'expo-router';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, ScrollView, Share, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import {
  api,
  ApiError,
  type AllotmentAdvice,
  type AllotmentInput,
  type AllotmentRecord,
  type AppNotification,
  type ChanceBand,
  type Check,
  type CollegeExtras,
  type OptionAudit,
  type OptionChoice,
  type ReferralSummary,
  type StudentSummary,
  type WhatsAppStatus,
} from '@/lib/api';
import { useLanguage } from '@/lib/i18n';
import { enablePush, pushState, type PushState } from '@/lib/push';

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

function Field(props: React.ComponentProps<typeof TextInput>) {
  return <TextInput placeholderTextColor={Theme.muted} {...props} style={[s.input, props.style]} />;
}

/* ================================================================ chance */

const BAND: Record<ChanceBand, { bg: string; fg: string }> = {
  safe: { bg: Theme.volt, fg: Theme.ink },
  target: { bg: Theme.irisLight, fg: Theme.iris },
  dream: { bg: Theme.coralLight, fg: Theme.ink },
  unknown: { bg: Theme.paper2, fg: Theme.muted },
};

export function ChanceBadge({ chance, band, compact }: { chance?: number | null; band?: ChanceBand; compact?: boolean }) {
  const { t } = useLanguage();
  if (chance == null) return null;
  const b: ChanceBand = band && band !== 'unknown' ? band : chance >= 80 ? 'safe' : chance >= 40 ? 'target' : 'dream';
  return (
    <View style={[s.pill, { backgroundColor: BAND[b].bg }]} accessibilityLabel={t('chance.label', { n: chance })}>
      <Text style={[s.pillText, { color: BAND[b].fg }]}>
        {compact ? `${chance}%` : t('chance.label', { n: chance })} · {t(`chance.${b}` as const)}
      </Text>
    </View>
  );
}

/* ================================================================ college extras */

export function CollegeExtrasCard({ code, district }: { code: string; district?: string }) {
  const { t } = useLanguage();
  const [x, setX] = useState<CollegeExtras | null>(null);
  useEffect(() => {
    let live = true;
    api.collegeExtras(code, district).then((r) => live && setX(r)).catch(() => {});
    return () => {
      live = false;
    };
  }, [code, district]);
  if (!x) return null;
  const site = x.website ? (/^https?:\/\//i.test(x.website) ? x.website : `https://${x.website}`) : null;
  const row = (label: string, value: string | null, onPress?: () => void) => (
    <View style={s.spread}>
      <Text style={s.sub}>{label}</Text>
      <Text style={[s.body, { flex: 1, textAlign: 'right' }, onPress && s.link]} onPress={onPress}>
        {value || '—'}
      </Text>
    </View>
  );
  return (
    <View style={s.card}>
      <Text style={s.kicker}>{t('cx.title')}</Text>
      {row(t('cx.website'), x.website, site ? () => Linking.openURL(site) : undefined)}
      {row(t('cx.phone'), x.phone, x.phone ? () => Linking.openURL(`tel:${x.phone!.replace(/[^\d+]/g, '')}`) : undefined)}
      {row(t('cx.email'), x.email, x.email ? () => Linking.openURL(`mailto:${x.email}`) : undefined)}
      <Text style={s.sub}>{t('cx.hostel')}</Text>
      {x.hostel_documents.length ? (
        x.hostel_documents.slice(0, 4).map((d) => (
          <Text key={d.url} style={s.link} onPress={() => Linking.openURL(d.url)}>
            {d.title || d.url}
          </Text>
        ))
      ) : (
        <Text style={s.sub}>{t('cx.hostelNone')}</Text>
      )}
      {x.distance_km != null && x.home_district ? (
        <>
          <Text style={s.body}>📍 {t('cx.distance', { km: x.distance_km, home: x.home_district })}</Text>
          <Text style={s.sub}>{t('cx.distanceNote')}</Text>
        </>
      ) : (
        <Text style={s.sub}>{t('cx.setHome')}</Text>
      )}
    </View>
  );
}

export function AddToFormButton({ c }: { c: OptionChoice }) {
  const { t, lang } = useLanguage();
  const [state, setState] = useState<'idle' | 'busy' | 'added' | 'already'>('idle');
  return (
    <Pressable
      accessibilityRole="button"
      disabled={state !== 'idle'}
      onPress={async () => {
        setState('busy');
        try {
          setState(await api.addToOptionForm(c, lang));
        } catch {
          setState('idle');
        }
      }}
    >
      <Text style={s.link}>{state === 'added' ? t('of.added') : state === 'already' ? t('of.already') : state === 'busy' ? '…' : `+ ${t('of.addToForm')}`}</Text>
    </Pressable>
  );
}

/* ================================================================ option form */

const STATUS_BG: Record<Check['status'], string> = { ok: Theme.irisLight, warn: '#FFF6D9', fail: Theme.coralLight };

function AuditView({ audit }: { audit: OptionAudit }) {
  const { t } = useLanguage();
  return (
    <View style={s.card}>
      <View style={s.spread}>
        <Text style={s.rowTitle}>{audit.overall === 'ok' ? t('dc.ok') : audit.overall === 'warn' ? t('dc.warn') : t('dc.fail')}</Text>
        <Text style={s.sub}>{t('of.bands', { d: audit.bands.dream || 0, t: audit.bands.target || 0, s: audit.bands.safe || 0 })}</Text>
      </View>
      {audit.checks.map((c) => (
        <Text key={c.id} style={[s.check, { backgroundColor: STATUS_BG[c.status] }]}>
          {c.status === 'ok' ? '✓' : c.status === 'warn' ? '!' : '✕'} {c.message}
        </Text>
      ))}
      <Text style={s.sub}>{audit.disclaimer}</Text>
    </View>
  );
}

export function OptionFormScreen() {
  const { t, lang } = useLanguage();
  const [choices, setChoices] = useState<OptionChoice[]>([]);
  const [audit, setAudit] = useState<OptionAudit | null>(null);
  const [dirty, setDirty] = useState(false);
  const [draft, setDraft] = useState(false);
  const [busy, setBusy] = useState<'' | 'load' | 'build' | 'check' | 'save'>('load');
  const [err, setErr] = useState<string | null>(null);
  const [add, setAdd] = useState({ institute_code: '', branch: '', choice_code: '' });

  const chanceOf = useMemo(() => {
    const m = new Map<string, OptionChoice>();
    (audit?.choices || []).forEach((c) => m.set(`${c.institute_code}|${c.branch.toLowerCase()}`, c));
    return (c: OptionChoice) => m.get(`${c.institute_code}|${c.branch.toLowerCase()}`);
  }, [audit]);

  useEffect(() => {
    api
      .optionForm(lang)
      .then((f) => {
        setChoices(f.choices);
        setAudit(f.audit);
      })
      .catch((e) => setErr(errText(e)))
      .finally(() => setBusy(''));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const change = (next: OptionChoice[]) => {
    setChoices(next);
    setDirty(true);
  };
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= choices.length) return;
    const next = [...choices];
    [next[i], next[j]] = [next[j], next[i]];
    change(next);
  };
  const run = async (kind: 'build' | 'check' | 'save') => {
    setBusy(kind);
    setErr(null);
    try {
      if (kind === 'build') {
        const f = await api.buildOptionForm(lang);
        setChoices(f.choices);
        setAudit(f.audit);
        setDirty(true);
        setDraft(true);
      } else if (kind === 'check') {
        setAudit(await api.checkOptionForm(choices, lang));
      } else {
        const f = await api.saveOptionForm(choices, lang);
        setAudit(f.audit);
        setDirty(false);
        setDraft(false);
      }
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy('');
    }
  };

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container} keyboardShouldPersistTaps="handled">
      <Text style={s.sub}>{t('of.sub')}</Text>
      <View style={s.wrap}>
        <Btn kind="volt" label={busy === 'build' ? t('of.building') : t('of.build')} busy={busy === 'build'} disabled={!!busy} onPress={() => run('build')} />
        <Btn kind="outline" label={t('of.check')} busy={busy === 'check'} disabled={!!busy || !choices.length} onPress={() => run('check')} />
        <Btn label={dirty ? t('of.save') : t('of.saved')} busy={busy === 'save'} disabled={!!busy || !dirty} onPress={() => run('save')} />
        <Btn kind="outline" label={t('of.export')} disabled={!!busy || dirty || !choices.length} onPress={() => Linking.openURL(api.optionFormCsvUrl())} />
      </View>
      {draft && <Text style={s.info}>{t('of.draft')}</Text>}
      <ErrorNote msg={err} />
      {audit && audit.choices.length > 0 && <AuditView audit={audit} />}
      <View style={s.card}>
        <Text style={s.kicker}>{t('of.count', { n: choices.length })}</Text>
        {busy === 'load' ? (
          <ActivityIndicator color={Theme.ink} />
        ) : choices.length === 0 ? (
          <Text style={s.sub}>{t('of.empty')}</Text>
        ) : (
          choices.map((c, i) => {
            const ev = chanceOf(c);
            return (
              <View key={`${c.institute_code}-${c.branch}-${i}`} style={s.choice}>
                <Text style={s.prefNo}>{i + 1}</Text>
                <View style={{ flex: 1, gap: 4 }}>
                  <Text style={s.rowTitle} numberOfLines={2}>{c.institute_name || c.institute_code}</Text>
                  <Text style={s.rowSub} numberOfLines={1}>
                    {c.branch}
                    {c.choice_code ? ` · ${c.choice_code}` : ''}
                  </Text>
                  <ChanceBadge chance={ev?.chance ?? c.chance} band={ev?.band ?? c.band} compact />
                </View>
                <View style={{ gap: 4 }}>
                  <Pressable accessibilityLabel={t('of.up')} style={s.icon} onPress={() => move(i, -1)} disabled={i === 0}>
                    <Ionicons name="chevron-up" size={16} color={i === 0 ? Theme.line : Theme.ink} />
                  </Pressable>
                  <Pressable accessibilityLabel={t('of.down')} style={s.icon} onPress={() => move(i, 1)} disabled={i === choices.length - 1}>
                    <Ionicons name="chevron-down" size={16} color={i === choices.length - 1 ? Theme.line : Theme.ink} />
                  </Pressable>
                  <Pressable accessibilityLabel={t('common.remove')} style={s.icon} onPress={() => change(choices.filter((_, k) => k !== i))}>
                    <Ionicons name="close" size={16} color={Theme.coral} />
                  </Pressable>
                </View>
              </View>
            );
          })
        )}
        <Field placeholder={t('of.instCode')} value={add.institute_code} maxLength={12} onChangeText={(v) => setAdd({ ...add, institute_code: v })} />
        <Field placeholder={t('of.branch')} value={add.branch} maxLength={120} onChangeText={(v) => setAdd({ ...add, branch: v })} />
        <Field placeholder={t('of.choiceCode')} value={add.choice_code} maxLength={12} autoCapitalize="characters" onChangeText={(v) => setAdd({ ...add, choice_code: v })} />
        <Btn
          kind="outline"
          label={t('of.add')}
          disabled={!add.institute_code.trim() || !add.branch.trim()}
          onPress={() => {
            change([...choices, { institute_code: add.institute_code.trim(), branch: add.branch.trim(), choice_code: add.choice_code.trim() || null }]);
            setAdd({ institute_code: '', branch: '', choice_code: '' });
          }}
        />
      </View>
    </ScrollView>
  );
}

/* ================================================================ allotment */

export function AllotmentScreen() {
  const { t, lang } = useLanguage();
  const [f, setF] = useState<AllotmentInput>({ cap_round: 1, allotted: true, institute_name: '', institute_code: '', branch: '', preference_no: null, last_round: false });
  const [advice, setAdvice] = useState<AllotmentAdvice | null>(null);
  const [history, setHistory] = useState<AllotmentRecord[]>([]);
  const [prefilled, setPrefilled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback((applyPrefill: boolean) => {
    api
      .allotments()
      .then((r) => {
        setHistory(r.history);
        if (applyPrefill && r.prefill && (r.prefill.institute_name || r.prefill.institute_code)) {
          setF((x) => ({ ...x, ...Object.fromEntries(Object.entries(r.prefill || {}).filter(([, v]) => v != null && v !== '')) }));
          setPrefilled(true);
        }
      })
      .catch((e) => setErr(errText(e)));
  }, []);
  useEffect(() => load(true), [load]);

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container} keyboardShouldPersistTaps="handled">
      <Text style={s.sub}>{t('al.sub')}</Text>
      <View style={s.card}>
        {prefilled && <Text style={s.info}>{t('al.prefilled')}</Text>}
        <Text style={s.kicker}>{t('al.round')}</Text>
        <View style={s.wrap}>
          {[1, 2, 3, 4].map((n) => (
            <Pressable key={n} style={[s.chip, f.cap_round === n && s.chipOn]} onPress={() => setF({ ...f, cap_round: n })}>
              <Text style={[s.chipText, f.cap_round === n && { color: Theme.paper }]}>{n}</Text>
            </Pressable>
          ))}
        </View>
        <View style={s.wrap}>
          {([true, false] as const).map((v) => (
            <Pressable key={String(v)} style={[s.chip, f.allotted === v && s.chipOn]} onPress={() => setF({ ...f, allotted: v })}>
              <Text style={[s.chipText, f.allotted === v && { color: Theme.paper }]}>{v ? t('al.gotSeat') : t('al.noSeat')}</Text>
            </Pressable>
          ))}
        </View>
        {f.allotted && (
          <>
            <Field placeholder={t('al.college')} value={f.institute_name || ''} maxLength={200} onChangeText={(v) => setF({ ...f, institute_name: v })} />
            <Field placeholder={t('al.instCode')} value={f.institute_code || ''} maxLength={12} keyboardType="number-pad" onChangeText={(v) => setF({ ...f, institute_code: v })} />
            <Field placeholder={t('of.branch')} value={f.branch || ''} maxLength={120} onChangeText={(v) => setF({ ...f, branch: v })} />
            <Field placeholder={t('al.pref')} value={f.preference_no ? String(f.preference_no) : ''} keyboardType="number-pad" onChangeText={(v) => setF({ ...f, preference_no: v ? Number(v.replace(/\D/g, '')) || null : null })} />
            <View style={s.spread}>
              <Text style={s.body}>{t('al.lastRound')}</Text>
              <Switch value={!!f.last_round} onValueChange={(v) => setF({ ...f, last_round: v })} />
            </View>
          </>
        )}
        <Btn
          label={t('al.submit')}
          busy={busy}
          onPress={async () => {
            setBusy(true);
            setErr(null);
            try {
              const r = await api.recordAllotment({ ...f, language: lang });
              setAdvice(r.advice);
              load(false);
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        />
        <Text style={s.sub}>{t('al.noForm')}</Text>
      </View>
      <ErrorNote msg={err} />
      {advice && (
        <View style={s.card}>
          <View style={[s.pill, { backgroundColor: advice.decision === 'FLOAT' ? Theme.irisLight : advice.decision === 'NOT_ALLOTTED' ? Theme.coralLight : Theme.volt }]}>
            <Text style={s.pillText}>{advice.title}</Text>
          </View>
          <Text style={s.body}>{advice.explanation}</Text>
          {advice.higher_choices.length > 0 && <Text style={s.kicker}>{t('al.higher')}</Text>}
          {advice.higher_choices.map((h) => (
            <View key={h.preference_no} style={s.spread}>
              <Text style={[s.body, { flex: 1 }]} numberOfLines={1}>{h.preference_no}. {h.institute_name} · {h.branch}</Text>
              <ChanceBadge chance={h.chance} compact />
            </View>
          ))}
          <Text style={s.kicker}>{t('al.steps')}</Text>
          {advice.steps.map((st, i) => (
            <Text key={st} style={s.body}>{i + 1}. {st}</Text>
          ))}
          <Text style={s.sub}>{advice.disclaimer}</Text>
        </View>
      )}
      {history.length > 0 && (
        <View style={s.card}>
          <Text style={s.kicker}>{t('al.history')}</Text>
          {history.map((h) => (
            <Text key={h.id} style={s.body}>
              {t('al.round')} {h.cap_round}: {h.allotment.allotted ? `${h.allotment.institute_name || h.allotment.institute_code} · ${h.allotment.branch || ''}` : t('al.noSeat')} · {h.decision}
            </Text>
          ))}
        </View>
      )}
    </ScrollView>
  );
}

/* ================================================================ notifications */

export function PushCard() {
  const { t, lang } = useLanguage();
  const [state, setState] = useState<PushState | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    pushState().then((st) => {
      setState(st);
      if (st === 'on') enablePush(lang, false).catch(() => {}); // keep the token fresh
    });
  }, [lang]);
  if (!state || state === 'unsupported') return null;
  return (
    <View style={s.card}>
      <Text style={s.rowTitle}>{state === 'on' ? t('nt.on') : t('nt.allow')}</Text>
      <Text style={s.rowSub}>{state === 'denied' ? t('nt.denied') : t('nt.allowSub')}</Text>
      {state === 'off' && (
        <Btn
          kind="volt"
          label={t('nt.allow')}
          onPress={() =>
            enablePush(lang)
              .then(setState)
              .catch((e) => setErr(errText(e)))
          }
        />
      )}
      {state === 'denied' && <Btn kind="outline" label={t('common.retry')} onPress={() => Linking.openSettings()} />}
      <ErrorNote msg={err} />
    </View>
  );
}

export function NotificationsScreen() {
  const { t } = useLanguage();
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.notifications().then(setItems).catch((e) => setErr(errText(e)));
  }, []);
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container}>
      <PushCard />
      <ErrorNote msg={err} />
      {items == null ? (
        !err && <ActivityIndicator color={Theme.ink} />
      ) : items.length === 0 ? (
        <Text style={s.sub}>{t('nt.empty')}</Text>
      ) : (
        items.map((n) => (
          <Pressable
            key={n.id}
            style={[s.card, !n.read_at && { borderColor: Theme.ink, backgroundColor: Theme.skyLight }]}
            onPress={() =>
              !n.read_at &&
              api.markNotificationRead(n.id).then(() => setItems((xs) => (xs || []).map((x) => (x.id === n.id ? { ...x, read_at: new Date().toISOString() } : x))))
            }
          >
            <Text style={s.body}>{n.message}</Text>
            <Text style={s.sub}>{new Date(n.created_at).toLocaleString()}</Text>
          </Pressable>
        ))
      )}
    </ScrollView>
  );
}

/* ================================================================ sharing cards */

function CardHead({ icon, title, sub }: { icon: React.ComponentProps<typeof Ionicons>['name']; title: string; sub: string }) {
  return (
    <View style={s.head}>
      <View style={s.rowIcon}>
        <Ionicons name={icon} size={20} color={Theme.ink} />
      </View>
      <View style={{ flex: 1 }}>
        <Text style={s.rowTitle}>{title}</Text>
        <Text style={s.rowSub}>{sub}</Text>
      </View>
    </View>
  );
}

export function FamilyInviteCard() {
  const { t } = useLanguage();
  const [inv, setInv] = useState<{ code: string; expires_at: string; link: string } | null>(null);
  const [parents, setParents] = useState<{ parent_id: string; name: string; email: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const loadParents = useCallback(() => {
    api.familyParents().then(setParents).catch(() => {});
  }, []);
  useEffect(loadParents, [loadParents]);
  return (
    <View style={s.card}>
      <CardHead icon="people-outline" title={t('fam.title')} sub={t('fam.inviteSub')} />
      {inv ? (
        <View style={s.codeBox}>
          <Text style={s.code}>{inv.code}</Text>
          <Text style={s.sub}>{t('fam.expires', { date: new Date(inv.expires_at).toLocaleString() })}</Text>
          <Btn kind="outline" label={t('ref.share')} onPress={() => Share.share({ message: `${t('fam.code', { code: inv.code })} — ${inv.link}` })} />
        </View>
      ) : (
        <Btn
          label={t('fam.makeCode')}
          busy={busy}
          onPress={async () => {
            setBusy(true);
            setErr(null);
            try {
              setInv(await api.familyInvite());
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        />
      )}
      {parents.length > 0 && <Text style={s.kicker}>{t('fam.linked')}</Text>}
      {parents.map((p) => (
        <View key={p.parent_id} style={s.spread}>
          <Text style={[s.body, { flex: 1 }]}>{p.name} · {p.email}</Text>
          <Text style={[s.link, { color: Theme.coral }]} onPress={() => api.familyUnlink(p.parent_id).then(loadParents)}>{t('fam.unlink')}</Text>
        </View>
      ))}
      <ErrorNote msg={err} />
    </View>
  );
}

export function ReferralCard() {
  const { t } = useLanguage();
  const [r, setR] = useState<ReferralSummary | null>(null);
  useEffect(() => {
    api.referrals().then(setR).catch(() => {});
  }, []);
  if (!r) return null;
  return (
    <View style={s.card}>
      <CardHead icon="gift-outline" title={t('ref.title')} sub={t('ref.sub', { days: r.reward_days })} />
      <View style={s.codeBox}>
        <Text style={s.kicker}>{t('ref.code')}</Text>
        <Text style={s.code}>{r.code}</Text>
        <Btn kind="outline" label={t('ref.share')} onPress={() => Share.share({ message: t('ref.shareText', { code: r.code, link: r.link }) })} />
      </View>
      <Text style={s.sub}>{t('ref.stats', { n: r.invited, r: r.rewarded })}</Text>
    </View>
  );
}

export function WhatsAppCard() {
  const { t } = useLanguage();
  const [st, setSt] = useState<WhatsAppStatus | null>(null);
  const [code, setCode] = useState<{ message: string; display_number: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    api.whatsappStatus().then(setSt).catch(() => {});
  }, []);
  useEffect(load, [load]);
  if (!st) return null;
  const number = code?.display_number || st.display_number;
  return (
    <View style={s.card}>
      <CardHead icon="logo-whatsapp" title={t('wa.title')} sub={t('wa.sub')} />
      {!st.enabled ? (
        <Text style={s.sub}>{t('wa.off')}</Text>
      ) : st.linked ? (
        <View style={s.spread}>
          <Text style={[s.body, { flex: 1 }]}>{t('wa.linked', { phone: st.phone || '' })}</Text>
          <Btn kind="outline" label={t('wa.unlink')} onPress={() => api.whatsappUnlink().then(load)} />
        </View>
      ) : code ? (
        <View style={s.codeBox}>
          <Text style={s.body}>{t('wa.instr', { msg: code.message, number: number || 'Admiro' })}</Text>
          {number && <Btn label={t('wa.open')} onPress={() => Linking.openURL(`https://wa.me/${number.replace(/\D/g, '')}?text=${encodeURIComponent(code.message)}`)} />}
          <Btn kind="outline" label={t('common.retry')} onPress={load} />
        </View>
      ) : (
        <Btn
          label={t('wa.getCode')}
          busy={busy}
          onPress={async () => {
            setBusy(true);
            setErr(null);
            try {
              setCode(await api.whatsappLinkCode());
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        />
      )}
      <ErrorNote msg={err} />
    </View>
  );
}

/* ================================================================ parent view */

function SummaryView({ sm }: { sm: StudentSummary }) {
  const { t } = useLanguage();
  const notes = sm.counsellor_notes || sm.notes || [];
  const none = <Text style={s.sub}>{t('fam.none')}</Text>;
  const tile = (label: string, v: string | number | null | undefined) => (
    <View style={s.tile}>
      <Text style={s.kicker}>{label}</Text>
      <Text style={s.rowTitle}>{v ?? '—'}</Text>
    </View>
  );
  return (
    <View style={{ gap: 12 }}>
      <View style={s.wrap}>
        {tile(t('fam.percentile'), sm.profile.percentile)}
        {tile(t('fam.category'), sm.profile.category)}
        {tile(t('fam.choices'), sm.option_form.count)}
        {tile(t('fam.checklist'), `${sm.checklist.done}/${sm.checklist.total}`)}
      </View>
      <Text style={s.sub}>{t('fam.lastActive')}: {sm.last_login_at ? new Date(sm.last_login_at).toLocaleString() : '—'}</Text>
      <View style={s.card}>
        <Text style={s.kicker}>{t('fam.choices')}</Text>
        {sm.option_form.top.length ? sm.option_form.top.map((c, i) => <Text key={i} style={s.body}>{i + 1}. {c.institute_name} · {c.branch}</Text>) : none}
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('fam.aptitude')}</Text>
        {sm.aptitude.top_branches.length ? sm.aptitude.top_branches.map((b) => <Text key={b.name} style={s.body}>{b.name}{b.fit != null ? ` · ${b.fit}%` : ''}</Text>) : none}
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('fam.practice')}</Text>
        {sm.practice.length ? sm.practice.map((p, i) => <Text key={i} style={s.body}>{p.score}/{p.max_score} · {new Date(p.taken_at).toLocaleDateString()}</Text>) : none}
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('fam.allotments')}</Text>
        {sm.allotments.length ? sm.allotments.map((a, i) => <Text key={i} style={s.body}>{t('al.round')} {a.cap_round}: {a.institute_name || '—'} {a.branch ? `· ${a.branch}` : ''} {a.decision ? `· ${a.decision}` : ''}</Text>) : none}
      </View>
      <View style={s.card}>
        <Text style={s.kicker}>{t('fam.notes')}</Text>
        {notes.length ? notes.map((n) => <Text key={n.id} style={s.check}>{n.note}</Text>) : none}
      </View>
    </View>
  );
}

export function FamilyScreen() {
  const { t, lang } = useLanguage();
  const params = useLocalSearchParams<{ code?: string }>();
  const [code, setCode] = useState(String(params.code || '').toUpperCase());
  const [children, setChildren] = useState<{ student_id: string; name: string }[] | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [sm, setSm] = useState<StudentSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const loadChildren = useCallback(async () => {
    try {
      const c = await api.familyChildren();
      setChildren(c);
      setSel((cur) => cur || c[0]?.student_id || null);
    } catch (e) {
      setErr(errText(e));
    }
  }, []);
  useEffect(() => {
    loadChildren();
  }, [loadChildren]);
  useEffect(() => {
    if (!sel) return;
    setSm(null);
    api.familyChild(sel).then(setSm).catch((e) => setErr(errText(e)));
  }, [sel]);

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container} keyboardShouldPersistTaps="handled">
      <Text style={s.h1}>{t('fam.parentTitle')}</Text>
      <Text style={s.sub}>{t('fam.parentSub')}</Text>
      <View style={s.card}>
        <Field placeholder={t('fam.enterCode')} value={code} maxLength={16} autoCapitalize="characters" onChangeText={(v) => setCode(v.toUpperCase())} />
        <Btn
          label={t('fam.link')}
          busy={busy}
          disabled={code.trim().length < 4}
          onPress={async () => {
            setBusy(true);
            setErr(null);
            try {
              const r = await api.familyLink(code.trim());
              setCode('');
              setSel(r.student_id);
              await loadChildren();
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        />
      </View>
      <ErrorNote msg={err} />
      {children && children.length === 0 && <Text style={s.sub}>{t('fam.noChildren')}</Text>}
      {children && children.length > 1 && (
        <View style={s.wrap}>
          {children.map((c) => (
            <Pressable key={c.student_id} style={[s.chip, sel === c.student_id && s.chipOn]} onPress={() => setSel(c.student_id)}>
              <Text style={[s.chipText, sel === c.student_id && { color: Theme.paper }]}>{c.name}</Text>
            </Pressable>
          ))}
        </View>
      )}
      {sm && (
        <>
          <View style={s.spread}>
            <Text style={s.h2}>{sm.name}</Text>
            <Btn kind="outline" label={t('fam.report')} onPress={() => Linking.openURL(api.familyReportUrl(sm.student_id, lang))} />
          </View>
          <SummaryView sm={sm} />
        </>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 12, paddingBottom: 32 },
  h1: { fontSize: 22, fontWeight: '800', color: Theme.ink },
  h2: { fontSize: 17, fontWeight: '800', color: Theme.ink, flex: 1 },
  sub: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  body: { fontSize: 13, color: Theme.ink, lineHeight: 19 },
  kicker: { fontSize: 10, fontWeight: '700', color: Theme.muted, textTransform: 'uppercase', letterSpacing: 0.6 },
  link: { fontSize: 13, fontWeight: '600', color: Theme.iris, textDecorationLine: 'underline' },
  error: { backgroundColor: Theme.coralLight, borderColor: Theme.coral, borderWidth: 1, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  info: { backgroundColor: Theme.skyLight, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 10 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  rowIcon: { width: 40, height: 40, borderRadius: 12, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
  rowTitle: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  rowSub: { fontSize: 12, color: Theme.muted, lineHeight: 17 },
  btn: { minHeight: 44, borderRadius: 999, paddingHorizontal: 18, flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center' },
  btnOutline: { borderWidth: 1.5, borderColor: Theme.ink },
  btnText: { fontSize: 14, fontWeight: '700' },
  pill: { alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  pillText: { fontSize: 12, fontWeight: '700', color: Theme.ink },
  spread: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8 },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  input: { minHeight: 46, borderRadius: 12, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, paddingHorizontal: 12, fontSize: 14, color: Theme.ink },
  check: { borderRadius: 10, padding: 8, fontSize: 13, color: Theme.ink, overflow: 'hidden', backgroundColor: Theme.paper2 },
  choice: { flexDirection: 'row', gap: 10, alignItems: 'center', borderWidth: 1, borderColor: Theme.line, borderRadius: 14, padding: 10 },
  prefNo: { width: 24, textAlign: 'center', fontSize: 14, fontWeight: '700', color: Theme.muted },
  icon: { width: 30, height: 30, borderRadius: 8, borderWidth: 1, borderColor: Theme.line, alignItems: 'center', justifyContent: 'center' },
  codeBox: { backgroundColor: Theme.paper2, borderRadius: 14, padding: 12, gap: 8 },
  code: { fontSize: 22, fontWeight: '800', letterSpacing: 3, color: Theme.ink },
  tile: { flexGrow: 1, flexBasis: '45%', backgroundColor: Theme.paper2, borderRadius: 14, padding: 10, gap: 2 },
});
