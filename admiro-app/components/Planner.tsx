import { useRouter } from 'expo-router';
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { api, ApiError, type CostInput, type CostResult, type IncomeBand, type SimResult, type SimRound } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';

const errText = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Something went wrong.');
const rupees = (n?: number | null) => (n == null ? '—' : `₹${Math.round(n).toLocaleString('en-IN')}`);
const LINE_BG: Record<SimResult['lines'][number]['kind'], string> = {
  round: Theme.white,
  final: Theme.irisLight,
  warn: '#FFF6D9',
  info: Theme.paper2,
};

function Btn({ label, onPress, busy }: { label: string; onPress: () => void; busy?: boolean }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} disabled={busy} style={s.btn}>
      {busy && <ActivityIndicator size="small" color={Theme.paper} />}
      <Text style={s.btnText}>{label}</Text>
    </Pressable>
  );
}

function ToggleRow({ label, value, onChange }: { label: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <Pressable style={s.toggle} onPress={() => onChange(!value)} accessibilityRole="switch" accessibilityState={{ checked: value }}>
      <Text style={[s.body, { flex: 1 }]}>{label}</Text>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: Theme.ink, false: Theme.line }} thumbColor={value ? Theme.volt : Theme.white} accessibilityLabel={label} />
    </Pressable>
  );
}

/* ================================================================ CAP round simulator */

function RoundRow({ r, first }: { r: SimRound; first: boolean }) {
  const { t } = useLanguage();
  const has = r.preference_no != null;
  return (
    <View style={s.roundRow}>
      <View style={{ alignItems: 'center' }}>
        <View style={[s.roundDot, { backgroundColor: has ? Theme.volt : Theme.line }]}>
          <Text style={s.roundNo}>{r.round}</Text>
        </View>
        <View style={s.roundLine} />
      </View>
      <View style={{ flex: 1, gap: 2, paddingBottom: 14 }}>
        <View style={[s.spread, { justifyContent: 'flex-start' }]}>
          <Text style={s.kicker}>{t('sim.round', { r: r.round })}</Text>
          {has && !(r.upgraded && first) && (
            <View style={[s.pill, { backgroundColor: r.upgraded ? Theme.irisLight : Theme.paper2 }]}>
              <Text style={s.pillText}>{r.upgraded ? t('sim.upgraded') : t('sim.kept')}</Text>
            </View>
          )}
        </View>
        {has ? (
          <>
            <Text style={s.rowTitle}>#{r.preference_no} · {r.institute_name || r.institute_code}</Text>
            <Text style={s.rowSub}>{r.branch}</Text>
            {r.closing_percentile != null && r.margin != null && (
              <Text style={s.mono}>
                {t('sim.closing', { c: r.closing_percentile.toFixed(2), m: r.margin.toFixed(2) })} · {r.seat_category}
              </Text>
            )}
          </>
        ) : (
          <Text style={s.rowSub}>{t('sim.noSeat')}</Text>
        )}
      </View>
    </View>
  );
}

export function SimulatorScreen() {
  const { t, lang } = useLanguage();
  const router = useRouter();
  const [res, setRes] = useState<SimResult | null>(null);
  const [pct, setPct] = useState('');
  const [year, setYear] = useState('');
  const [female, setFemale] = useState(false);
  const [busy, setBusy] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [needForm, setNeedForm] = useState<string | null>(null);

  const run = useCallback(
    async (body: { percentile?: number | null; year?: string | null; female?: boolean }, firstLoad = false) => {
      setBusy(true);
      setErr(null);
      try {
        const r = await api.simulate(body, lang);
        setRes(r);
        setNeedForm(null);
        setPct(String(r.percentile));
        setYear(r.year);
      } catch (e) {
        if (firstLoad && e instanceof ApiError && e.status === 400) setNeedForm(e.message);
        else setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    [lang],
  );
  useEffect(() => {
    run({}, true);
  }, [run]);

  const rounds = res?.simulation.rounds || [];
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container} keyboardShouldPersistTaps="handled">
      <Text style={s.sub}>{t('sim.sub')}</Text>
      {needForm ? (
        <View style={s.card}>
          <Text style={s.body}>{needForm}</Text>
          <Btn label={t('sim.openForm')} onPress={() => router.push('/tools/option-form' as never)} />
        </View>
      ) : (
        <View style={s.card}>
          <Text style={s.kicker}>{t('sim.percentile')}</Text>
          <TextInput style={s.input} keyboardType="decimal-pad" value={pct} onChangeText={setPct} accessibilityLabel={t('sim.percentile')} placeholderTextColor={Theme.muted} />
          {res && res.years.length > 1 && (
            <>
              <Text style={s.kicker}>{t('sim.year')}</Text>
              <View style={s.wrap}>
                {res.years.map((y) => (
                  <Pressable key={y} style={[s.chip, year === y && s.chipOn]} onPress={() => setYear(y)} accessibilityRole="button">
                    <Text style={[s.chipText, year === y && { color: Theme.paper }]}>{y}</Text>
                  </Pressable>
                ))}
              </View>
            </>
          )}
          <ToggleRow label={t('sim.female')} value={female} onChange={setFemale} />
          <Btn
            label={t('sim.run')}
            busy={busy}
            onPress={() => {
              const n = Number(pct);
              run({ percentile: pct && Number.isFinite(n) ? n : null, year: year || null, female });
            }}
          />
        </View>
      )}
      {err && <Text style={s.error}>{err}</Text>}
      {res && (
        <>
          <View style={s.card}>
            <View style={s.spread}>
              <Text style={s.kicker}>{t('sim.rounds')} · {res.year}</Text>
              <Text style={s.rowSub}>{t('sim.choices', { n: res.choices_count })}</Text>
            </View>
            {rounds.map((r, i) => (
              <RoundRow key={r.round} r={r} first={i === 0 || rounds[i - 1].preference_no == null} />
            ))}
          </View>
          <View style={s.card}>
            <Text style={s.kicker}>{t('sim.notes')}</Text>
            {res.lines.filter((l) => l.kind !== 'round').map((l, i) => (
              <Text key={i} style={[s.line, { backgroundColor: LINE_BG[l.kind] }, l.kind === 'final' && { fontWeight: '700' }]}>{l.text}</Text>
            ))}
            <Text style={s.rowSub}>{res.disclaimer}</Text>
          </View>
        </>
      )}
    </ScrollView>
  );
}

/* ================================================================ 4-year cost */

const BANDS: IncomeBand[] = ['upto_2_5', 'upto_8', 'above_8'];

export function CostScreen() {
  const { t, lang } = useLanguage();
  const [f, setF] = useState<CostInput>({ income_band: null, female: false, tfws_seat: false, hostel_mess: 0, travel: 0, books_other: 0 });
  const [res, setRes] = useState<CostResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const calc = useCallback(
    async (body: CostInput) => {
      setBusy(true);
      setErr(null);
      try {
        setRes(await api.costs(body, lang));
      } catch (e) {
        setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    [lang],
  );
  useEffect(() => {
    calc({});
  }, [calc]);

  const num = (k: 'hostel_mess' | 'travel' | 'books_other', label: string) => (
    <View style={{ gap: 4 }}>
      <Text style={s.kicker}>{label}</Text>
      <TextInput
        style={s.input}
        keyboardType="number-pad"
        value={f[k] ? String(f[k]) : ''}
        placeholder="0"
        placeholderTextColor={Theme.muted}
        accessibilityLabel={label}
        onChangeText={(v) => setF({ ...f, [k]: Math.max(0, Math.min(1000000, Number(v.replace(/\D/g, '')) || 0)) })}
      />
    </View>
  );

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.container} keyboardShouldPersistTaps="handled">
      <Text style={s.sub}>{t('cost.sub')}</Text>
      <View style={s.card}>
        <Text style={s.kicker}>{t('cost.income')}</Text>
        <View style={s.wrap}>
          {BANDS.map((b) => (
            <Pressable key={b} style={[s.chip, f.income_band === b && s.chipVolt]} onPress={() => setF({ ...f, income_band: b })} accessibilityRole="radio" accessibilityState={{ checked: f.income_band === b }}>
              <Text style={s.chipText}>{t(`cost.${b}`)}</Text>
            </Pressable>
          ))}
        </View>
        <ToggleRow label={t('cost.female')} value={!!f.female} onChange={(v) => setF({ ...f, female: v })} />
        <ToggleRow label={t('cost.tfws')} value={!!f.tfws_seat} onChange={(v) => setF({ ...f, tfws_seat: v })} />
        {num('hostel_mess', t('cost.hostel'))}
        {num('travel', t('cost.travel'))}
        {num('books_other', t('cost.books'))}
        <Btn label={t('cost.calc')} busy={busy} onPress={() => calc(f)} />
      </View>
      {err && <Text style={s.error}>{err}</Text>}
      {res && (
        <>
          <Text style={s.headline}>{res.headline}</Text>
          {res.colleges.map((c) => (
            <View key={c.institute_code} style={[s.card, c.cheapest && { borderColor: Theme.ink, borderWidth: 1.5 }]}>
              <View style={s.spread}>
                <Text style={[s.rowTitle, { flex: 1 }]}>{c.institute_name || c.institute_code}</Text>
                {c.cheapest && (
                  <View style={[s.pill, { backgroundColor: Theme.volt }]}>
                    <Text style={s.pillText}>{t('cost.cheapest')}</Text>
                  </View>
                )}
              </View>
              {c.fee_available ? (
                <>
                  <Row k={t('cost.full')} v={rupees(c.fra_fee_per_year)} />
                  {c.scheme && <Row k={t('cost.saving')} v={`−${rupees(c.scheme.saving_per_year)}`} color={Theme.iris} />}
                  <Row k={t('cost.pay')} v={rupees(c.fees_you_pay_per_year)} />
                  <Row k={t('cost.living')} v={rupees(c.living_per_year)} />
                  <View style={s.total}>
                    <Text style={s.kicker}>{t('cost.total4')}</Text>
                    <Text style={s.totalNum}>{rupees(c.total_4_years)}</Text>
                  </View>
                  {c.scheme && c.saving_4_years ? (
                    <Text style={[s.rowSub, { color: Theme.iris }]}>{c.scheme.name} · {t('cost.saved4', { amt: rupees(c.saving_4_years) })}</Text>
                  ) : null}
                  <Text style={s.rowSub}>{t('cost.source', { year: c.fee_year || '', src: c.fee_source || '' })}</Text>
                </>
              ) : (
                <Text style={s.line}>{c.note}</Text>
              )}
              {c.hostel_docs.length > 0 && (
                <View style={{ gap: 2 }}>
                  <Text style={s.kicker}>{t('cost.hostelDocs')}</Text>
                  {c.hostel_docs.map((d) => (
                    <Text key={d.url} style={s.link} onPress={() => Linking.openURL(d.url)} accessibilityRole="link">{d.title || d.url}</Text>
                  ))}
                </View>
              )}
            </View>
          ))}
          <View style={s.card}>
            <Text style={s.kicker}>{t('cost.schemes')}</Text>
            {res.schemes.length ? (
              res.schemes.map((sc) => (
                <View key={sc.id} style={s.scheme}>
                  <Text style={s.rowTitle}>{sc.name}</Text>
                  <Text style={s.rowSub}>{sc.rule}</Text>
                </View>
              ))
            ) : (
              <Text style={s.rowSub}>{t('cost.noSchemes')}</Text>
            )}
            <Text style={s.rowSub}>{res.disclaimer}</Text>
          </View>
        </>
      )}
    </ScrollView>
  );
}

function Row({ k, v, color }: { k: string; v: string; color?: string }) {
  return (
    <View style={s.spread}>
      <Text style={s.rowSub}>{k}</Text>
      <Text style={[s.mono, { color: color || Theme.ink, fontSize: 13 }]}>{v}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 12, paddingBottom: 32 },
  sub: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  body: { fontSize: 13, color: Theme.ink, lineHeight: 19 },
  kicker: { fontSize: 10, fontWeight: '700', color: Theme.muted, textTransform: 'uppercase', letterSpacing: 0.6 },
  link: { fontSize: 12, fontWeight: '600', color: Theme.iris, textDecorationLine: 'underline' },
  error: { backgroundColor: Theme.coralLight, borderColor: Theme.coral, borderWidth: 1, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 10 },
  rowTitle: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  rowSub: { fontSize: 12, color: Theme.muted, lineHeight: 17 },
  mono: { fontFamily: 'SpaceMono', fontSize: 11, color: Theme.muted },
  btn: { minHeight: 44, borderRadius: 999, paddingHorizontal: 18, flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: Theme.ink },
  btnText: { fontSize: 14, fontWeight: '700', color: Theme.paper },
  pill: { borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  pillText: { fontSize: 11, fontWeight: '700', color: Theme.ink },
  spread: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8 },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipVolt: { backgroundColor: Theme.volt, borderColor: Theme.ink },
  chipText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  input: { minHeight: 46, borderRadius: 12, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, paddingHorizontal: 12, fontSize: 14, color: Theme.ink },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  roundRow: { flexDirection: 'row', gap: 12 },
  roundDot: { width: 32, height: 32, borderRadius: 16, alignItems: 'center', justifyContent: 'center' },
  roundNo: { fontSize: 13, fontWeight: '800', color: Theme.ink },
  roundLine: { width: 1, flex: 1, backgroundColor: Theme.line },
  line: { borderRadius: 12, borderWidth: 1, borderColor: Theme.line, padding: 10, fontSize: 13, color: Theme.ink, lineHeight: 19, overflow: 'hidden', backgroundColor: Theme.paper2 },
  headline: { backgroundColor: Theme.irisLight, borderRadius: 12, padding: 12, fontSize: 14, fontWeight: '700', color: Theme.ink, overflow: 'hidden' },
  total: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between', backgroundColor: Theme.paper2, borderRadius: 12, padding: 10 },
  totalNum: { fontSize: 20, fontWeight: '800', color: Theme.ink },
  scheme: { borderWidth: 1, borderColor: Theme.line, borderRadius: 12, padding: 10, gap: 2 },
});
