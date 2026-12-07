import React, { useEffect, useRef, useState } from 'react';
import {
  Animated,
  Easing,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { router } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { Theme } from '@/constants/Theme';
import { useStudent } from '@/lib/StudentContext';

type VibeBandKey = 'top' | 'high' | 'mid' | 'base';
type CategoryKey = 'OPEN' | 'OBC / EWS' | 'TFWS' | 'SC / ST';

const VIBE_BANDS: Record<
  VibeBandKey,
  {
    label: string;
    tag: string;
    mix: { dream: number; target: number; safe: number };
    strategy: string;
    roundNote: string;
  }
> = {
  top: {
    label: '98.5+ %ile',
    tag: 'Peak Tier',
    mix: { dream: 40, target: 40, safe: 20 },
    strategy: 'Lean aggressive on autonomous CS/IT & AI branches, keeping 2-3 high-cutoff Pune/Mumbai backups.',
    roundNote: 'Lock strong Cap Round 1 choices early — minimal lateral drift needed.',
  },
  high: {
    label: '94 - 98.4 %ile',
    tag: 'Sweet Spot',
    mix: { dream: 30, target: 45, safe: 25 },
    strategy: 'Balance prime city branches with autonomous IT/EnTC options where Round 2 cutoffs soften.',
    roundNote: 'Best leverage for TFWS & Round 2 betterment float.',
  },
  mid: {
    label: '86 - 93.9 %ile',
    tag: 'Tactical Play',
    mix: { dream: 20, target: 45, safe: 35 },
    strategy: 'Prioritize accredited regional institutes, branch flexibility, and 9-digit DTE code ordering.',
    roundNote: 'Stack Safe backups below Target picks so Round 1 seat stays secured.',
  },
  base: {
    label: 'Under 86 %ile',
    tag: 'Wide Net',
    mix: { dream: 15, target: 40, safe: 45 },
    strategy: 'Cast a clean multi-city net across CAP Rounds 1-3 and verify vacancy-round openings early.',
    roundNote: 'Focus on accredited branches with lower fee burden & verified labs.',
  },
};

const FEE_WAIVER_GUIDE: Record<
  CategoryKey,
  { badge: string; rule: string; docs: string }
> = {
  OPEN: {
    badge: 'Standard / EBC Option',
    rule: 'Full tuition unless eligible for Rajarshi Shahu Maharaj EBC (50% tuition waiver if family income < ₹8L).',
    docs: 'Income Certificate + Domicile',
  },
  'OBC / EWS': {
    badge: '50% Tuition Waiver',
    rule: 'Eligible for 50% tuition waiver under MahaDBT Post-Matric / EWS scheme (subject to valid NCL / EWS).',
    docs: 'Caste Validity / EWS + Non-Creamy Layer',
  },
  TFWS: {
    badge: '100% Tuition Waiver',
    rule: 'Zero tuition fee across allotted CAP seat if income < ₹8L — uses separate 9-digit T-suffix DTE code.',
    docs: 'Income Certificate (< ₹8L) + CAP TFWS Option',
  },
  'SC / ST': {
    badge: '100% Tuition & Exam Aid',
    rule: 'Full tuition & mandatory exam fee coverage via MahaDBT GOI Post-Matric scholarship.',
    docs: 'Caste Certificate + Caste Validity',
  },
};

const FAQS = [
  {
    q: 'Does Neev use official CET Cell cutoffs?',
    a: 'Yes — Neev AI and College Explorer cross-check official Maharashtra CAP cutoff data, DTE institute codes, and fee structures rather than guessing numbers.',
  },
  {
    q: 'What is the difference between TFWS and regular CAP codes?',
    a: 'TFWS seats waive 100% of tuition fees for eligible families under ₹8L income and carry a separate 9-digit DTE choice code ending in T.',
  },
  {
    q: 'Can I keep chatting while checking my tabs?',
    a: 'Yes! Your bottom navigation tabs (Home, Neev AI, Colleges, Journey, Profile) stay pinned even inside Neev AI chat so you never lose context.',
  },
];

const TICKER_ITEMS = [
  'OFFICIAL CAP CUTOFFS',
  '9-DIGIT DTE CODES',
  'TFWS 100% WAIVER',
  'MHT-CET & JEE MAIN',
  'DREAM · TARGET · SAFE',
  'ZERO HARDCODED GUESSES',
];

export default function MobileLandingScreen() {
  const { profile, completion } = useStudent();
  const [selectedBand, setSelectedBand] = useState<VibeBandKey>('high');
  const [selectedCategory, setSelectedCategory] = useState<CategoryKey>('OBC / EWS');
  const [eraMode, setEraMode] = useState<'chaos' | 'neev'>('neev');
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const floatAnim = useRef(new Animated.Value(0)).current;
  const heroFade = useRef(new Animated.Value(0)).current;
  const heroSlide = useRef(new Animated.Value(18)).current;
  const marqueeAnim = useRef(new Animated.Value(0)).current;
  const dreamBar = useRef(new Animated.Value(30)).current;
  const targetBar = useRef(new Animated.Value(45)).current;
  const safeBar = useRef(new Animated.Value(25)).current;

  const useNative = Platform.OS !== 'web';

  useEffect(() => {
    Animated.parallel([
      Animated.timing(heroFade, {
        toValue: 1,
        duration: 550,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: useNative,
      }),
      Animated.timing(heroSlide, {
        toValue: 0,
        duration: 550,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: useNative,
      }),
    ]).start();

    const floatLoop = Animated.loop(
      Animated.sequence([
        Animated.timing(floatAnim, {
          toValue: -6,
          duration: 1600,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: useNative,
        }),
        Animated.timing(floatAnim, {
          toValue: 0,
          duration: 1600,
          easing: Easing.inOut(Easing.sin),
          useNativeDriver: useNative,
        }),
      ])
    );
    floatLoop.start();

    const marqueeLoop = Animated.loop(
      Animated.timing(marqueeAnim, {
        toValue: -360,
        duration: 11000,
        easing: Easing.linear,
        useNativeDriver: useNative,
      })
    );
    marqueeLoop.start();

    return () => {
      floatLoop.stop();
      marqueeLoop.stop();
    };
  }, [floatAnim, heroFade, heroSlide, marqueeAnim, useNative]);

  useEffect(() => {
    const mix = VIBE_BANDS[selectedBand].mix;
    Animated.parallel([
      Animated.timing(dreamBar, {
        toValue: mix.dream,
        duration: 380,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }),
      Animated.timing(targetBar, {
        toValue: mix.target,
        duration: 380,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }),
      Animated.timing(safeBar, {
        toValue: mix.safe,
        duration: 380,
        easing: Easing.out(Easing.cubic),
        useNativeDriver: false,
      }),
    ]).start();
  }, [selectedBand, dreamBar, targetBar, safeBar]);

  const vibe = VIBE_BANDS[selectedBand];
  const waiver = FEE_WAIVER_GUIDE[selectedCategory];

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
        {/* Floating Pill Navbar */}
        <View style={styles.navbar}>
          <View style={styles.brandRow}>
            <View style={styles.brandDot} />
            <Text style={styles.brandName}>Neev.</Text>
            <View style={styles.brandBadge}>
              <Text style={styles.brandBadgeText}>CAP 2026</Text>
            </View>
          </View>
          <View style={styles.navActions}>
            <Pressable style={styles.navGhostBtn} onPress={() => router.push('/auth')}>
              <Text style={styles.navGhostText}>Sign In</Text>
            </Pressable>
            <Pressable style={styles.navPrimaryBtn} onPress={() => router.push('/(tabs)/home')}>
              <Text style={styles.navPrimaryText}>Open App</Text>
            </Pressable>
          </View>
        </View>

        {/* Active Profile Resume Strip when user already configured score */}
        {profile.is_confirmed && profile.percentile != null && (
          <Pressable style={styles.resumeBanner} onPress={() => router.push('/(tabs)/home')}>
            <View style={styles.resumeLeft}>
              <Text style={styles.resumeKicker}>SAVED PROFILE READY</Text>
              <Text style={styles.resumeTitle}>
                {profile.name || 'Student'} · {profile.percentile}%ile ({profile.category}) · {Math.round(completion * 100)}% profile
              </Text>
            </View>
            <Ionicons name="arrow-forward-circle" size={24} color={Theme.ink} />
          </Pressable>
        )}

        {/* Hero Section */}
        <Animated.View
          style={[
            styles.heroBlock,
            {
              opacity: heroFade,
              transform: [{ translateY: heroSlide }],
            },
          ]}
        >
          <Animated.View style={[styles.stickerPill, { transform: [{ translateY: floatAnim }] }]}>
            <View style={styles.liveDot} />
            <Text style={styles.stickerText}>MHT-CET &amp; JEE · NO MORE RUMOUR SPREADSHEETS</Text>
          </Animated.View>

          <Text style={styles.heroTitle}>
            CAP counselling{'\n'}
            <Text style={styles.heroHighlight}>without the chaos.</Text>
          </Text>

          <Text style={styles.heroSubtitle}>
            Your score, official Maharashtra CET cutoffs, MahaDBT fee waivers, and an AI counsellor that keeps receipts — built for Gen-Z speed on mobile.
          </Text>

          <View style={styles.heroCtaStack}>
            <Pressable style={styles.ctaDark} onPress={() => router.push('/onboarding')}>
              <Text style={styles.ctaDarkText}>Get Started — Setup My Score</Text>
              <Ionicons name="arrow-up-outline" size={18} color={Theme.volt} style={{ transform: [{ rotate: '45deg' }] }} />
            </Pressable>

            <View style={styles.ctaSplitRow}>
              <Pressable style={styles.ctaVolt} onPress={() => router.push('/(tabs)/home')}>
                <Ionicons name="grid-outline" size={16} color={Theme.ink} />
                <Text style={styles.ctaVoltText}>Workspace</Text>
              </Pressable>
              <Pressable style={styles.ctaOutline} onPress={() => router.push('/(tabs)/chat')}>
                <Ionicons name="sparkles-outline" size={16} color={Theme.ink} />
                <Text style={styles.ctaOutlineText}>Ask Neev AI</Text>
              </Pressable>
            </View>
          </View>
        </Animated.View>

        {/* Animated Marquee Ticker */}
        <View style={styles.tickerWrap}>
          <Animated.View style={[styles.tickerTrack, { transform: [{ translateX: marqueeAnim }] }]}>
            {[...TICKER_ITEMS, ...TICKER_ITEMS].map((item, idx) => (
              <View key={`${item}-${idx}`} style={styles.tickerItem}>
                <Text style={styles.tickerStar}>✦</Text>
                <Text style={styles.tickerLabel}>{item}</Text>
              </View>
            ))}
          </Animated.View>
        </View>

        {/* Dark Forest Live Strategy Preview Card */}
        <View style={styles.darkFeatureCard}>
          <View style={styles.darkCardHeader}>
            <View>
              <Text style={styles.darkKicker}>INTERACTIVE VIBE CHECK</Text>
              <Text style={styles.darkHeading}>Preview your CAP split</Text>
            </View>
            <View style={styles.tagPill}>
              <Text style={styles.tagPillText}>{vibe.tag}</Text>
            </View>
          </View>

          {/* Percentile Band Pills */}
          <Text style={styles.simLabel}>1. Tap a percentile range</Text>
          <View style={styles.chipGrid}>
            {(Object.keys(VIBE_BANDS) as VibeBandKey[]).map((key) => {
              const active = selectedBand === key;
              return (
                <Pressable
                  key={key}
                  style={[styles.simChip, active && styles.simChipActive]}
                  onPress={() => setSelectedBand(key)}
                >
                  <Text style={[styles.simChipText, active && styles.simChipTextActive]}>
                    {VIBE_BANDS[key].label}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          {/* Animated Mix Bars */}
          <View style={styles.barsBlock}>
            <View style={styles.barItem}>
              <View style={styles.barLabelRow}>
                <Text style={styles.barName}>Dream Reach</Text>
                <Text style={styles.barPct}>{vibe.mix.dream}%</Text>
              </View>
              <View style={styles.barTrack}>
                <Animated.View
                  style={[
                    styles.barFill,
                    {
                      backgroundColor: Theme.coral,
                      width: dreamBar.interpolate({ inputRange: [0, 100], outputRange: ['0%', '100%'] }),
                    },
                  ]}
                />
              </View>
            </View>

            <View style={styles.barItem}>
              <View style={styles.barLabelRow}>
                <Text style={styles.barName}>Target Match</Text>
                <Text style={styles.barPct}>{vibe.mix.target}%</Text>
              </View>
              <View style={styles.barTrack}>
                <Animated.View
                  style={[
                    styles.barFill,
                    {
                      backgroundColor: Theme.volt,
                      width: targetBar.interpolate({ inputRange: [0, 100], outputRange: ['0%', '100%'] }),
                    },
                  ]}
                />
              </View>
            </View>

            <View style={styles.barItem}>
              <View style={styles.barLabelRow}>
                <Text style={styles.barName}>Safe Anchor</Text>
                <Text style={styles.barPct}>{vibe.mix.safe}%</Text>
              </View>
              <View style={styles.barTrack}>
                <Animated.View
                  style={[
                    styles.barFill,
                    {
                      backgroundColor: Theme.sky,
                      width: safeBar.interpolate({ inputRange: [0, 100], outputRange: ['0%', '100%'] }),
                    },
                  ]}
                />
              </View>
            </View>
          </View>

          <Text style={styles.simBody}>{vibe.strategy}</Text>
          <Text style={styles.simNote}>Tip: {vibe.roundNote}</Text>

          {/* Category MahaDBT Fee Waiver Selector */}
          <Text style={[styles.simLabel, { marginTop: 12 }]}>2. Check MahaDBT tuition waiver tier</Text>
          <View style={styles.chipGrid}>
            {(Object.keys(FEE_WAIVER_GUIDE) as CategoryKey[]).map((cat) => {
              const active = selectedCategory === cat;
              return (
                <Pressable
                  key={cat}
                  style={[styles.simChip, active && styles.simChipActive]}
                  onPress={() => setSelectedCategory(cat)}
                >
                  <Text style={[styles.simChipText, active && styles.simChipTextActive]}>{cat}</Text>
                </Pressable>
              );
            })}
          </View>

          <View style={styles.waiverBox}>
            <Text style={styles.waiverBadge}>{waiver.badge}</Text>
            <Text style={styles.waiverRule}>{waiver.rule}</Text>
            <Text style={styles.waiverDocs}>Required: {waiver.docs}</Text>
          </View>

          <Pressable style={styles.darkCardCta} onPress={() => router.push('/onboarding')}>
            <Text style={styles.darkCardCtaText}>Calculate My Exact College List →</Text>
          </Pressable>
        </View>

        {/* Chaos Era vs With Neev Interactive Switch */}
        <View style={styles.sectionCard}>
          <Text style={styles.sectionKicker}>OLD WAY VS NEEV WAY</Text>
          <Text style={styles.sectionTitle}>Ditch the late-night PDF spiral.</Text>

          <View style={styles.eraSwitch}>
            <Pressable
              style={[styles.eraTab, eraMode === 'chaos' && styles.eraTabOn]}
              onPress={() => setEraMode('chaos')}
            >
              <Text style={[styles.eraTabText, eraMode === 'chaos' && styles.eraTabTextOn]}>Chaos Era</Text>
            </Pressable>
            <Pressable
              style={[styles.eraTab, eraMode === 'neev' && styles.eraTabOn]}
              onPress={() => setEraMode('neev')}
            >
              <Text style={[styles.eraTabText, eraMode === 'neev' && styles.eraTabTextOn]}>With Neev</Text>
            </Pressable>
          </View>

          {eraMode === 'chaos' ? (
            <View style={styles.compareList}>
              <View style={styles.compareRowBad}>
                <Ionicons name="close-circle" size={18} color={Theme.ink} />
                <Text style={styles.compareText}>Digging through 600-page CAP PDFs on a tiny phone screen</Text>
              </View>
              <View style={styles.compareRowBad}>
                <Ionicons name="close-circle" size={18} color={Theme.ink} />
                <Text style={styles.compareText}>Forgetting TFWS T-suffix DTE codes until Round 1 locks</Text>
              </View>
              <View style={styles.compareRowBad}>
                <Ionicons name="close-circle" size={18} color={Theme.ink} />
                <Text style={styles.compareText}>Random group chat advice with outdated fee numbers</Text>
              </View>
            </View>
          ) : (
            <View style={styles.compareList}>
              <View style={styles.compareRowGood}>
                <Ionicons name="checkmark-circle" size={18} color={Theme.ink2} />
                <Text style={styles.compareText}>Dream / Target / Safe shortlist ranked for your exact score</Text>
              </View>
              <View style={styles.compareRowGood}>
                <Ionicons name="checkmark-circle" size={18} color={Theme.ink2} />
                <Text style={styles.compareText}>One-tap 9-digit DTE codes + side-by-side college comparison</Text>
              </View>
              <View style={styles.compareRowGood}>
                <Ionicons name="checkmark-circle" size={18} color={Theme.ink2} />
                <Text style={styles.compareText}>Ask Neev AI with clean structured answers &amp; persistent tabs</Text>
              </View>
            </View>
          )}
        </View>

        {/* 3-Step CAP Playbook */}
        <View style={styles.playbookWrap}>
          <Text style={styles.sectionKicker}>3-STEP PLAYBOOK</Text>
          <Text style={styles.sectionTitle}>From score to seat in minutes.</Text>

          <View style={styles.stepRow}>
            <Pressable style={[styles.stepCard, { backgroundColor: Theme.mintLight }]} onPress={() => router.push('/onboarding')}>
              <Text style={styles.stepNum}>01</Text>
              <Text style={styles.stepHead}>Drop Your Score</Text>
              <Text style={styles.stepCopy}>Enter percentile, category &amp; city vibe in 4 taps.</Text>
            </Pressable>

            <Pressable style={[styles.stepCard, { backgroundColor: Theme.coralLight }]} onPress={() => router.push('/(tabs)/colleges')}>
              <Text style={styles.stepNum}>02</Text>
              <Text style={styles.stepHead}>Explore Tiers</Text>
              <Text style={styles.stepCopy}>Filter Dream, Target &amp; Safe colleges live.</Text>
            </Pressable>

            <Pressable style={[styles.stepCard, { backgroundColor: Theme.skyLight }]} onPress={() => router.push('/documents')}>
              <Text style={styles.stepNum}>03</Text>
              <Text style={styles.stepHead}>Lock CAP Docs</Text>
              <Text style={styles.stepCopy}>Verify MahaDBT &amp; FC checklist zero errors.</Text>
            </Pressable>
          </View>
        </View>

        {/* Quick FAQ Accordion */}
        <View style={styles.sectionCard}>
          <Text style={styles.sectionKicker}>FAQ</Text>
          <Text style={styles.sectionTitle}>Quick answers, zero fluff.</Text>
          {FAQS.map((item, idx) => {
            const expanded = openFaq === idx;
            return (
              <Pressable
                key={item.q}
                style={styles.faqItem}
                onPress={() => setOpenFaq(expanded ? null : idx)}
              >
                <View style={styles.faqHeader}>
                  <Text style={styles.faqQ}>{item.q}</Text>
                  <Ionicons name={expanded ? 'chevron-up' : 'chevron-down'} size={18} color={Theme.ink} />
                </View>
                {expanded && <Text style={styles.faqA}>{item.a}</Text>}
              </Pressable>
            );
          })}
        </View>

        {/* Footer CTA */}
        <View style={styles.footerCard}>
          <Text style={styles.footerTitle}>Ready to build your CAP shortlist?</Text>
          <Text style={styles.footerSub}>Jump right into the Neev mobile dashboard or start guided onboarding.</Text>
          <Pressable style={styles.footerBtn} onPress={() => router.push('/(tabs)/home')}>
            <Text style={styles.footerBtnText}>Launch Neev Workspace →</Text>
          </Pressable>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  scroll: { padding: 16, gap: 18, paddingBottom: 36 },
  navbar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: Theme.white,
    borderWidth: 1.5,
    borderColor: Theme.ink,
    borderRadius: 999,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  brandDot: { width: 12, height: 12, borderRadius: 6, backgroundColor: Theme.volt, borderWidth: 1.5, borderColor: Theme.ink },
  brandName: { fontSize: 18, fontWeight: '800', color: Theme.ink, letterSpacing: -0.4 },
  brandBadge: { backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 7, paddingVertical: 2 },
  brandBadgeText: { fontSize: 10, fontWeight: '800', color: Theme.ink2 },
  navActions: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  navGhostBtn: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 999 },
  navGhostText: { fontSize: 12, fontWeight: '700', color: Theme.ink },
  navPrimaryBtn: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  navPrimaryText: { fontSize: 12, fontWeight: '700', color: Theme.paper },

  resumeBanner: {
    backgroundColor: Theme.volt,
    borderRadius: 16,
    borderWidth: 1.5,
    borderColor: Theme.ink,
    padding: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
  },
  resumeLeft: { flex: 1, gap: 2 },
  resumeKicker: { fontSize: 10, fontWeight: '800', color: Theme.ink2 },
  resumeTitle: { fontSize: 13, fontWeight: '700', color: Theme.ink },

  heroBlock: { gap: 14, paddingTop: 4 },
  stickerPill: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: Theme.volt,
    borderWidth: 1.5,
    borderColor: Theme.ink,
    borderRadius: 999,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  liveDot: { width: 7, height: 7, borderRadius: 4, backgroundColor: Theme.ink },
  stickerText: { fontSize: 10, fontWeight: '800', color: Theme.ink, letterSpacing: 0.4 },
  heroTitle: { fontSize: 36, lineHeight: 44, fontWeight: '800', color: Theme.ink, letterSpacing: -1 },
  heroHighlight: { backgroundColor: Theme.volt, color: Theme.ink },
  heroSubtitle: { fontSize: 15, lineHeight: 22, color: Theme.muted },
  heroCtaStack: { gap: 10, marginTop: 4 },
  ctaDark: {
    backgroundColor: Theme.ink,
    borderRadius: 999,
    paddingVertical: 15,
    paddingHorizontal: 18,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  ctaDarkText: { fontSize: 15, fontWeight: '800', color: Theme.paper },
  ctaSplitRow: { flexDirection: 'row', gap: 10 },
  ctaVolt: {
    flex: 1,
    backgroundColor: Theme.volt,
    borderWidth: 1.5,
    borderColor: Theme.ink,
    borderRadius: 999,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  ctaVoltText: { fontSize: 13, fontWeight: '800', color: Theme.ink },
  ctaOutline: {
    flex: 1,
    backgroundColor: Theme.white,
    borderWidth: 1.5,
    borderColor: Theme.ink,
    borderRadius: 999,
    paddingVertical: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  ctaOutlineText: { fontSize: 13, fontWeight: '800', color: Theme.ink },

  tickerWrap: {
    overflow: 'hidden',
    backgroundColor: Theme.ink,
    borderRadius: 12,
    paddingVertical: 10,
  },
  tickerTrack: { flexDirection: 'row', alignItems: 'center', width: 920 },
  tickerItem: { flexDirection: 'row', alignItems: 'center', marginRight: 18, gap: 8 },
  tickerStar: { color: Theme.volt, fontSize: 12 },
  tickerLabel: { color: Theme.paper, fontSize: 11, fontWeight: '800', letterSpacing: 0.7 },

  darkFeatureCard: {
    backgroundColor: Theme.ink2,
    borderRadius: 24,
    padding: 18,
    gap: 12,
  },
  darkCardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 },
  darkKicker: { fontSize: 10, fontWeight: '800', color: Theme.volt, letterSpacing: 0.8 },
  darkHeading: { fontSize: 21, fontWeight: '800', color: Theme.paper, marginTop: 2 },
  tagPill: { backgroundColor: Theme.ink3, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  tagPillText: { fontSize: 11, fontWeight: '700', color: Theme.volt },
  simLabel: { fontSize: 12, fontWeight: '700', color: Theme.mutedDark },
  chipGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  simChip: {
    borderRadius: 999,
    borderWidth: 1,
    borderColor: Theme.ink3,
    backgroundColor: Theme.ink,
    paddingHorizontal: 11,
    paddingVertical: 7,
  },
  simChipActive: { backgroundColor: Theme.volt, borderColor: Theme.volt },
  simChipText: { fontSize: 12, fontWeight: '700', color: Theme.paper },
  simChipTextActive: { color: Theme.ink },

  barsBlock: { gap: 10, marginTop: 4 },
  barItem: { gap: 4 },
  barLabelRow: { flexDirection: 'row', justifyContent: 'space-between' },
  barName: { fontSize: 12, fontWeight: '600', color: Theme.paper },
  barPct: { fontSize: 12, fontWeight: '800', color: Theme.volt },
  barTrack: { height: 10, borderRadius: 999, backgroundColor: Theme.ink, overflow: 'hidden' },
  barFill: { height: '100%', borderRadius: 999 },

  simBody: { fontSize: 13, lineHeight: 19, color: Theme.paper, marginTop: 4 },
  simNote: { fontSize: 11, color: Theme.mutedDark },
  waiverBox: {
    backgroundColor: Theme.ink,
    borderRadius: 16,
    padding: 12,
    gap: 4,
    borderWidth: 1,
    borderColor: Theme.ink3,
  },
  waiverBadge: { fontSize: 12, fontWeight: '800', color: Theme.volt },
  waiverRule: { fontSize: 12, lineHeight: 18, color: Theme.paper },
  waiverDocs: { fontSize: 11, fontWeight: '600', color: Theme.sky, marginTop: 2 },
  darkCardCta: {
    backgroundColor: Theme.volt,
    borderRadius: 999,
    paddingVertical: 13,
    alignItems: 'center',
    marginTop: 4,
  },
  darkCardCtaText: { fontSize: 14, fontWeight: '800', color: Theme.ink },

  sectionCard: {
    backgroundColor: Theme.white,
    borderRadius: 22,
    borderWidth: 1.5,
    borderColor: Theme.line,
    padding: 16,
    gap: 10,
  },
  sectionKicker: { fontSize: 10, fontWeight: '800', color: Theme.iris, letterSpacing: 0.9 },
  sectionTitle: { fontSize: 20, fontWeight: '800', color: Theme.ink, letterSpacing: -0.4 },
  eraSwitch: { flexDirection: 'row', backgroundColor: Theme.paper2, borderRadius: 999, padding: 4 },
  eraTab: { flex: 1, borderRadius: 999, paddingVertical: 8, alignItems: 'center' },
  eraTabOn: { backgroundColor: Theme.ink },
  eraTabText: { fontSize: 13, fontWeight: '700', color: Theme.muted },
  eraTabTextOn: { color: Theme.paper },
  compareList: { gap: 8, marginTop: 4 },
  compareRowBad: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: Theme.coralLight,
    borderRadius: 12,
    padding: 10,
  },
  compareRowGood: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: Theme.mintLight,
    borderRadius: 12,
    padding: 10,
  },
  compareText: { flex: 1, fontSize: 13, lineHeight: 18, color: Theme.ink, fontWeight: '500' },

  playbookWrap: { gap: 10 },
  stepRow: { gap: 10 },
  stepCard: {
    borderRadius: 18,
    borderWidth: 1,
    borderColor: Theme.line,
    padding: 14,
    gap: 4,
  },
  stepNum: { fontSize: 11, fontWeight: '800', color: Theme.ink2 },
  stepHead: { fontSize: 16, fontWeight: '800', color: Theme.ink },
  stepCopy: { fontSize: 13, color: Theme.muted },

  faqItem: {
    borderTopWidth: 1,
    borderTopColor: Theme.line,
    paddingTop: 10,
    gap: 6,
  },
  faqHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 10 },
  faqQ: { flex: 1, fontSize: 14, fontWeight: '700', color: Theme.ink },
  faqA: { fontSize: 13, lineHeight: 19, color: Theme.muted },

  footerCard: {
    backgroundColor: Theme.ink,
    borderRadius: 22,
    padding: 20,
    gap: 10,
  },
  footerTitle: { fontSize: 20, fontWeight: '800', color: Theme.paper },
  footerSub: { fontSize: 13, lineHeight: 19, color: Theme.mutedDark },
  footerBtn: {
    backgroundColor: Theme.volt,
    borderRadius: 999,
    paddingVertical: 14,
    alignItems: 'center',
    marginTop: 4,
  },
  footerBtnText: { fontSize: 14, fontWeight: '800', color: Theme.ink },
});
