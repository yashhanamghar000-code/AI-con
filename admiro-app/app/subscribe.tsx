import Ionicons from '@expo/vector-icons/Ionicons';
import { Redirect, useRouter } from 'expo-router';
import * as WebBrowser from 'expo-web-browser';
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { Theme } from '@/constants/Theme';
import { useAccess } from '@/lib/access';
import { api, session, type Checkout, type Plan } from '@/lib/api';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

type RazorpayResult = { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string };
type RazorpayCtor = new (opts: Record<string, unknown>) => { open: () => void };

/** Expo Web only: load Razorpay Checkout and resolve with the signed payment result. */
function payOnWeb(c: Checkout, email?: string): Promise<RazorpayResult> {
  return new Promise((resolve, reject) => {
    const w = window as unknown as { Razorpay?: RazorpayCtor };
    const open = () => {
      if (!w.Razorpay) return reject(new Error('Payment gateway failed to load.'));
      new w.Razorpay({
        key: c.key_id,
        order_id: c.order_id,
        amount: c.amount_paise,
        currency: c.currency,
        name: 'Admiro',
        description: c.description,
        prefill: email ? { email } : undefined,
        theme: { color: Theme.ink },
        handler: (r: RazorpayResult) => resolve(r),
        modal: { ondismiss: () => reject(new Error('Payment cancelled.')) },
      }).open();
    };
    if (w.Razorpay) return open();
    const s = document.createElement('script');
    s.src = 'https://checkout.razorpay.com/v1/checkout.js';
    s.onload = open;
    s.onerror = () => reject(new Error('Payment gateway failed to load.'));
    document.body.appendChild(s);
  });
}

/** Where the web app lives (its /pricing page runs Razorpay Checkout for native users). */
function webAppUrl(): string {
  const env = process.env.EXPO_PUBLIC_WEB_URL;
  if (env && env.trim()) return env.trim().replace(/\/$/, '');
  return session.apiUrl.replace(/:8000$/, ':5173');
}

export default function SubscribeScreen() {
  const router = useRouter();
  const { t, lang } = useLanguage();
  const { ready, signedIn, subscribed, subscription, refresh } = useAccess();
  const { refreshProfile } = useStudent();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [provider, setProvider] = useState<string>('mock');
  const [loading, setLoading] = useState(true);
  const [busyPlan, setBusyPlan] = useState<string | null>(null);
  const [msg, setMsg] = useState('');
  const [awaitingExternal, setAwaitingExternal] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.plans();
      setPlans(res.plans);
      setProvider(res.payment_provider);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (signedIn) refresh().catch(() => {});
  }, [signedIn, refresh]);

  if (ready && !signedIn) return <Redirect href="/auth" />;

  async function choose(plan: Plan) {
    setMsg('');
    setBusyPlan(plan.id);
    try {
      const { checkout } = await api.checkout(plan.id);
      if (checkout.provider === 'mock') {
        await api.activate({ order_id: checkout.order_id });
      } else if (checkout.provider === 'razorpay') {
        if (Platform.OS === 'web') {
          const r = await payOnWeb(checkout, session.user?.email);
          await api.activate({ order_id: r.razorpay_order_id, payment_id: r.razorpay_payment_id, signature: r.razorpay_signature });
        } else {
          setAwaitingExternal(true);
          await WebBrowser.openBrowserAsync(`${webAppUrl()}/pricing?plan=${encodeURIComponent(plan.id)}&lang=${lang}`);
          const s = await refresh();
          if (!s?.active) setMsg(t('pay.notActive'));
        }
      }
      if (session.hasAccess) {
        await refreshProfile();
        router.replace('/(tabs)/home');
      }
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyPlan(null);
    }
  }

  async function checkAgain() {
    setMsg('');
    const s = await refresh().catch(() => null);
    if (s?.active) {
      await refreshProfile();
      router.replace('/(tabs)/home');
    } else setMsg(t('pay.notActive'));
  }

  const sub = subscription?.subscription;

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <ConnectionBanner showFix={false} />
      <View style={styles.topRow}>
        <Text style={styles.brand}>Admiro.</Text>
        <LanguageSwitcher />
      </View>

      {subscribed && sub ? (
        <View style={styles.activeCard}>
          <Ionicons name="checkmark-circle" size={28} color={Theme.volt} />
          <Text style={styles.activeTitle}>{t('pay.activeTitle')}</Text>
          <Text style={styles.activeSub}>
            {t('pay.activeUntil', { plan: sub.plan_name, date: new Date(sub.expires_at).toLocaleDateString('en-IN') })} ·{' '}
            {t('pay.daysLeft', { n: sub.days_left })}
          </Text>
          <Pressable style={styles.voltBtn} onPress={() => router.replace('/(tabs)/home')}>
            <Text style={styles.voltBtnText}>{t('pay.continue')}</Text>
          </Pressable>
        </View>
      ) : (
        <>
          <Text style={styles.title}>{t('pay.title')}</Text>
          <Text style={styles.sub}>{t('pay.sub')}</Text>
        </>
      )}

      {loading ? (
        <ActivityIndicator size="large" color={Theme.ink} style={{ marginTop: 24 }} />
      ) : (
        plans.map((p) => (
          <View key={p.id} style={[styles.planCard, p.recommended && styles.planCardOn]}>
            <View style={styles.planHead}>
              <Text style={[styles.planName, p.recommended && { color: Theme.paper }]}>{p.name}</Text>
              {p.recommended && (
                <View style={styles.badge}>
                  <Text style={styles.badgeText}>{t('pay.recommended')}</Text>
                </View>
              )}
            </View>
            <Text style={[styles.price, p.recommended && { color: Theme.volt }]}>{p.price_display}</Text>
            <Text style={[styles.days, p.recommended && { color: Theme.mutedDark }]}>{t('pay.days', { n: p.duration_days })}</Text>
            {p.features.map((f) => (
              <View key={f} style={styles.featRow}>
                <Ionicons name="checkmark" size={14} color={p.recommended ? Theme.volt : Theme.iris} />
                <Text style={[styles.feat, p.recommended && { color: Theme.paper }]}>{f}</Text>
              </View>
            ))}
            <Pressable
              style={[p.recommended ? styles.voltBtn : styles.darkBtn, busyPlan && { opacity: 0.6 }]}
              disabled={!!busyPlan}
              onPress={() => choose(p)}
            >
              {busyPlan === p.id ? (
                <ActivityIndicator size="small" color={p.recommended ? Theme.ink : Theme.paper} />
              ) : (
                <Text style={p.recommended ? styles.voltBtnText : styles.darkBtnText}>{t('pay.choose', { plan: p.price_display })}</Text>
              )}
            </Pressable>
          </View>
        ))
      )}

      <Text style={styles.note}>{provider === 'mock' ? t('pay.testMode') : t('pay.secure')}</Text>
      {provider === 'razorpay' && Platform.OS !== 'web' && <Text style={styles.note}>{t('pay.razorpayNote')}</Text>}
      {(awaitingExternal || provider === 'razorpay') && !subscribed && (
        <Pressable style={styles.ghostBtn} onPress={checkAgain}>
          <Text style={styles.ghostText}>{t('pay.refresh')}</Text>
        </Pressable>
      )}
      {!!msg && <Text style={styles.err}>{msg}</Text>}

      {!!session.token && !subscribed && (
        <Pressable style={styles.ghostBtn} onPress={() => router.push('/family' as never)}>
          <Text style={styles.ghostText}>{t('fam.parentTitle')} →</Text>
        </Pressable>
      )}
      <View style={styles.footerRow}>
        {!!session.user?.email && <Text style={styles.note}>{t('pay.signedInAs', { email: session.user.email })}</Text>}
        <Pressable
          onPress={async () => {
            router.replace('/');
            await api.logout();
          }}
        >
          <Text style={styles.link}>{t('common.signOut')}</Text>
        </Pressable>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 20, gap: 14, paddingBottom: 40, maxWidth: 560, width: '100%', alignSelf: 'center' },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  brand: { fontSize: 24, fontWeight: '900', color: Theme.ink, letterSpacing: -0.5 },
  title: { fontSize: 26, fontWeight: '800', color: Theme.ink, lineHeight: 32 },
  sub: { fontSize: 14, color: Theme.muted, lineHeight: 20 },
  activeCard: { backgroundColor: Theme.ink, borderRadius: 22, padding: 18, gap: 8 },
  activeTitle: { color: Theme.paper, fontSize: 20, fontWeight: '800' },
  activeSub: { color: Theme.mutedDark, fontSize: 13 },
  planCard: { backgroundColor: Theme.white, borderRadius: 22, borderWidth: 1, borderColor: Theme.line, padding: 18, gap: 8 },
  planCardOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  planHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  planName: { fontSize: 17, fontWeight: '800', color: Theme.ink },
  badge: { backgroundColor: Theme.volt, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3 },
  badgeText: { fontSize: 11, fontWeight: '800', color: Theme.ink },
  price: { fontSize: 34, fontWeight: '900', color: Theme.ink },
  days: { fontSize: 12, color: Theme.muted, marginTop: -4 },
  featRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 8 },
  feat: { flex: 1, fontSize: 13, color: Theme.ink, lineHeight: 18 },
  voltBtn: { backgroundColor: Theme.volt, borderRadius: 999, paddingVertical: 13, alignItems: 'center', marginTop: 6 },
  voltBtnText: { color: Theme.ink, fontSize: 15, fontWeight: '800' },
  darkBtn: { backgroundColor: Theme.ink, borderRadius: 999, paddingVertical: 13, alignItems: 'center', marginTop: 6 },
  darkBtnText: { color: Theme.paper, fontSize: 15, fontWeight: '800' },
  ghostBtn: { borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingVertical: 11, alignItems: 'center' },
  ghostText: { color: Theme.ink, fontSize: 14, fontWeight: '700' },
  note: { fontSize: 12, color: Theme.muted, textAlign: 'center' },
  err: { color: '#B4471F', fontSize: 13, fontWeight: '600', textAlign: 'center' },
  footerRow: { alignItems: 'center', gap: 6, marginTop: 6 },
  link: { color: Theme.iris, fontSize: 13, fontWeight: '700', textDecorationLine: 'underline' },
});
