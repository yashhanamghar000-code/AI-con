import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import type { ChatTool } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';

const rupees = (n?: number | null) => (n == null ? '—' : `₹${Math.round(n).toLocaleString('en-IN')}`);

/** The web links are /app/tools/...; the app routes are /tools/... */
const appPath = (link: string) => link.replace(/^\/app(?=\/)/, '');

/** The answer card shown in chat when the reply came from a planner tool (same numbers as the Tools screens). */
export function ChatToolCard({ tool }: { tool: ChatTool }) {
  const { t } = useLanguage();
  const router = useRouter();
  const need =
    tool.needs === 'login'
      ? { to: '/auth', label: t('auth.login') }
      : tool.needs === 'subscription'
        ? { to: '/subscribe', label: t('common.viewPlans') }
        : tool.needs === 'option_form'
          ? { to: '/tools/option-form', label: t('sim.openForm') }
          : null;
  const go = (to: string) => router.push(to as never);

  return (
    <View style={styles.wrap} testID={`tool-card-${tool.type}`}>
      {tool.type === 'simulator' && tool.data && <SimBody data={tool.data} />}
      {tool.type === 'cost' && tool.data && <CostBody data={tool.data} />}
      {tool.type === 'allotment' && tool.data && <AllotBody advice={tool.data.advice} />}
      {need ? (
        <Pressable style={[styles.btn, styles.btnDark]} onPress={() => go(need.to)} accessibilityRole="button" testID="tool-need">
          <Text style={styles.btnDarkText}>{need.label}</Text>
          <Ionicons name="arrow-forward" size={14} color={Theme.paper} />
        </Pressable>
      ) : (
        <Pressable style={styles.btn} onPress={() => go(appPath(tool.link))} accessibilityRole="button" testID="tool-open">
          <Text style={styles.btnText}>{t('chat.openTool')}</Text>
          <Ionicons name="arrow-forward" size={14} color={Theme.ink} />
        </Pressable>
      )}
    </View>
  );
}

function SimBody({ data }: { data: NonNullable<Extract<ChatTool, { type: 'simulator' }>['data']> }) {
  const { t } = useLanguage();
  const final = data.simulation.final;
  return (
    <>
      <View style={styles.list}>
        {data.simulation.rounds.map((r, i, rounds) => {
          const has = r.preference_no != null;
          const movedUp = has && r.upgraded && i > 0 && rounds[i - 1].preference_no != null;
          return (
            <View key={r.round} style={styles.row} testID="tool-round">
              <View style={[styles.dot, { backgroundColor: has ? Theme.volt : Theme.line }]}>
                <Text style={styles.dotText}>{r.round}</Text>
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                {has ? (
                  <>
                    <Text style={styles.strong}>
                      #{r.preference_no} · {r.institute_name || r.institute_code}
                    </Text>
                    <Text style={styles.meta}>
                      {r.branch}
                      {r.closing_percentile != null && r.margin != null
                        ? ` · ${t('sim.closing', { c: r.closing_percentile.toFixed(2), m: r.margin.toFixed(2) })}`
                        : ''}
                    </Text>
                  </>
                ) : (
                  <Text style={styles.meta}>{t('sim.noSeat')}</Text>
                )}
              </View>
              {movedUp && (
                <View style={styles.upPill}>
                  <Text style={styles.upText}>{t('sim.upgraded')}</Text>
                </View>
              )}
            </View>
          );
        })}
      </View>
      {final && (
        <View style={styles.final}>
          <Text style={styles.label}>
            {t('chat.toolFinal').toUpperCase()} · {data.simulation.year}
          </Text>
          <Text style={styles.strong}>
            #{final.preference_no} · {final.institute_name || final.institute_code}
          </Text>
          <Text style={styles.meta}>{final.branch}</Text>
        </View>
      )}
      {data.lines
        .filter((l) => l.kind === 'warn')
        .map((w) => (
          <Text key={w.text} style={styles.warn}>
            {w.text}
          </Text>
        ))}
    </>
  );
}

function CostBody({ data }: { data: NonNullable<Extract<ChatTool, { type: 'cost' }>['data']> }) {
  const { t } = useLanguage();
  return (
    <View style={styles.list}>
      {data.colleges.map((c) => (
        <View key={c.institute_code} style={styles.costRow} testID="tool-cost-row">
          <View style={styles.costHead}>
            <Text style={[styles.strong, { flex: 1 }]}>{c.institute_name || c.institute_code}</Text>
            {c.cheapest && (
              <View style={styles.cheap}>
                <Text style={styles.upText}>{t('cost.cheapest')}</Text>
              </View>
            )}
          </View>
          {c.fee_available ? (
            <>
              <Text style={styles.meta}>
                {t('cost.total4')} <Text style={styles.total}>{rupees(c.total_4_years)}</Text>
              </Text>
              <Text style={styles.meta}>
                {t('cost.pay')}: {rupees(c.fees_you_pay_per_year)}
              </Text>
              {c.scheme && !!c.saving_4_years && (
                <Text style={styles.scheme}>
                  {c.scheme.name} · {t('cost.saved4', { amt: rupees(c.saving_4_years) })}
                </Text>
              )}
              {!!c.fee_year && !!c.fee_source && <Text style={styles.mono}>{t('cost.source', { year: c.fee_year, src: c.fee_source })}</Text>}
            </>
          ) : (
            <Text style={styles.meta}>{c.note}</Text>
          )}
        </View>
      ))}
    </View>
  );
}

function AllotBody({ advice }: { advice: NonNullable<Extract<ChatTool, { type: 'allotment' }>['data']>['advice'] }) {
  return (
    <View style={styles.allot}>
      <Text style={styles.body}>{advice.explanation}</Text>
      {advice.steps.map((s, i) => (
        <Text key={i} style={styles.body}>
          {i + 1}. {s}
        </Text>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 10, marginTop: 10 },
  list: { borderWidth: 1, borderColor: Theme.line, borderRadius: 14, overflow: 'hidden', backgroundColor: Theme.white },
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: 10, paddingHorizontal: 12, paddingVertical: 9, borderBottomWidth: 1, borderBottomColor: Theme.line },
  dot: { width: 26, height: 26, borderRadius: 13, alignItems: 'center', justifyContent: 'center' },
  dotText: { fontSize: 12, fontWeight: '700', color: Theme.ink },
  strong: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  meta: { fontSize: 12, color: Theme.muted },
  mono: { fontSize: 11, color: Theme.muted, fontFamily: 'monospace', marginTop: 2 },
  label: { fontSize: 11, fontWeight: '700', color: Theme.iris, letterSpacing: 0.5 },
  upPill: { backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  upText: { fontSize: 11, fontWeight: '600', color: Theme.ink },
  final: { backgroundColor: Theme.irisLight, borderRadius: 12, padding: 12, gap: 2, borderWidth: 1, borderColor: Theme.iris },
  warn: { backgroundColor: '#FFF6D9', borderColor: Theme.volt, borderWidth: 1, borderRadius: 12, padding: 10, fontSize: 13, color: Theme.ink },
  costRow: { paddingHorizontal: 12, paddingVertical: 10, gap: 3, borderBottomWidth: 1, borderBottomColor: Theme.line },
  costHead: { flexDirection: 'row', alignItems: 'flex-start', gap: 8 },
  cheap: { backgroundColor: Theme.mintLight, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  total: { fontSize: 16, fontWeight: '800', color: Theme.ink },
  scheme: { fontSize: 12, fontWeight: '600', color: Theme.ink },
  allot: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 14, padding: 12, gap: 6 },
  body: { fontSize: 13, color: Theme.ink, lineHeight: 19 },
  btn: { alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: 6, borderWidth: 1, borderColor: Theme.ink, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8 },
  btnText: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  btnDark: { backgroundColor: Theme.ink },
  btnDarkText: { fontSize: 13, fontWeight: '700', color: Theme.paper },
});
