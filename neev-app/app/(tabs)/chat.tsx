import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Linking,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme, tierColors } from '@/constants/Theme';
import { api, normalizeCollegeItem, session, type CollegeItem, type StructuredAnswer } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';

type Msg = {
  role: 'user' | 'ai';
  text: string;
  structured?: StructuredAnswer;
  shortlist?: CollegeItem[];
  pdfUrl?: string | null;
};

function FormattedAnswerCard({
  m,
  onFollowUp,
  onOpenCollege,
}: {
  m: Msg;
  onFollowUp: (q: string) => void;
  onOpenCollege: (code: string) => void;
}) {
  const s = m.structured;
  const colleges = m.shortlist || [];
  const [showAll, setShowAll] = useState(false);
  const visibleColleges = showAll ? colleges : colleges.slice(0, 5);

  if (!s) {
    const cleanLines = m.text
      .split('\n')
      .map((l) => l.trim())
      .filter((l) => l && l !== '---' && !l.startsWith('|'))
      .map((l) => l.replace(/\*\*/g, '').replace(/`/g, '').replace(/^#+\s*/, ''));
    return (
      <View style={styles.aiBubble}>
        <Text style={styles.aiTag}>NEEV AI</Text>
        {cleanLines.map((line, i) => (
          <Text key={i} style={styles.aiText}>
            {line}
          </Text>
        ))}
      </View>
    );
  }

  return (
    <View style={styles.aiBubble}>
      <View style={styles.aiHeaderRow}>
        <Text style={styles.aiTag}>NEEV AI · VERIFIED FORMAT</Text>
        {s.profile_applied?.percentile != null && (
          <View style={styles.ctxPill}>
            <Text style={styles.ctxPillText}>
              {Number(s.profile_applied.percentile).toFixed(2)}% {s.profile_applied.category || ''}
            </Text>
          </View>
        )}
      </View>

      <Text style={styles.aiTitle}>{s.title}</Text>
      <Text style={styles.aiSummary}>{s.summary}</Text>

      {/* Tier Summary Strip */}
      {s.tier_summary && s.tier_summary.total > 0 && (
        <View style={styles.tierSummaryRow}>
          <View style={[styles.tierSummaryBox, { backgroundColor: Theme.irisLight }]}>
            <Text style={styles.tierSummaryLabel}>REACH</Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.reach}</Text>
          </View>
          <View style={[styles.tierSummaryBox, { backgroundColor: '#FAF0C8' }]}>
            <Text style={styles.tierSummaryLabel}>TARGET</Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.target}</Text>
          </View>
          <View style={[styles.tierSummaryBox, { backgroundColor: Theme.mintLight }]}>
            <Text style={styles.tierSummaryLabel}>SAFETY</Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.safety}</Text>
          </View>
        </View>
      )}

      {/* Structured Sections for explanatory / single college queries */}
      {colleges.length === 0 &&
        s.sections.map((sec, idx) => (
          <View key={idx} style={styles.sectionBox}>
            <Text style={styles.sectionHeading}>{sec.heading}</Text>
            {sec.items.map((item, j) => (
              <View key={j} style={styles.bulletRow}>
                <View style={styles.bulletDot} />
                <Text style={styles.bulletText}>{item}</Text>
              </View>
            ))}
          </View>
        ))}

      {/* Structured College Shortlist Cards */}
      {colleges.length > 0 && (
        <View style={styles.cardsWrap}>
          {visibleColleges.map((c, idx) => {
            const tc = tierColors(c.tier);
            return (
              <Pressable key={`${c.institute_code}-${idx}`} style={styles.collegeRow} onPress={() => onOpenCollege(c.institute_code)}>
                <View style={{ alignItems: 'flex-start', gap: 4 }}>
                  <Text style={styles.rankTag}>#{idx + 1}</Text>
                  <View style={[styles.smallTier, { backgroundColor: tc.bg }]}>
                    <Text style={[styles.smallTierText, { color: tc.fg }]}>{tc.label}</Text>
                  </View>
                </View>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text numberOfLines={2} style={styles.collegeName}>
                    {c.institute_name}
                  </Text>
                  <Text style={styles.collegeMeta}>
                    {c.branch} · Code {c.institute_code}
                    {c.choice_code ? ` · CAP ${c.choice_code}` : ''}
                  </Text>
                  <View style={styles.metricsLine}>
                    <Text style={styles.metricBold}>
                      Cutoff: {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </Text>
                    {c.predicted_cutoff != null && (
                      <Text style={styles.metricIris}>Pred: ~{c.predicted_cutoff.toFixed(2)}%</Text>
                    )}
                    {c.annual_fee != null && (
                      <Text style={styles.metricMuted}>Fee: Rs. {Math.round(c.annual_fee).toLocaleString('en-IN')}</Text>
                    )}
                  </View>
                </View>
                <Ionicons name="chevron-forward" size={16} color={Theme.muted} />
              </Pressable>
            );
          })}

          <View style={styles.cardsFooter}>
            {colleges.length > 5 && (
              <Pressable onPress={() => setShowAll((v) => !v)}>
                <Text style={styles.showAllText}>{showAll ? 'Show top 5' : `See all ${colleges.length}`}</Text>
              </Pressable>
            )}
            {m.pdfUrl && (
              <Pressable
                style={styles.pdfBtn}
                onPress={() => Linking.openURL(`${session.apiUrl}${m.pdfUrl}`)}
              >
                <Ionicons name="document-text-outline" size={14} color={Theme.paper} />
                <Text style={styles.pdfBtnText}>Download PDF</Text>
              </Pressable>
            )}
          </View>
        </View>
      )}

      <Text style={styles.disclaimer}>{s.disclaimer}</Text>

      {s.follow_ups.length > 0 && (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.followUps}>
          {s.follow_ups.map((f) => (
            <Pressable key={f} style={styles.promptChip} onPress={() => onFollowUp(f)}>
              <Ionicons name="sparkles" size={12} color={Theme.iris} />
              <Text style={styles.promptChipText}>{f}</Text>
            </Pressable>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

export default function MobileChatScreen() {
  const router = useRouter();
  const { profile } = useStudent();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);

  useEffect(() => {
    let off = false;
    api
      .getChatHistory(session.userId)
      .then((res) => {
        if (off) return;
        if (Array.isArray(res.history) && res.history.length > 0) {
          setMsgs(res.history.slice(-15).map((h) => ({ role: h.role === 'user' ? 'user' : 'ai', text: h.content })));
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!off) setLoaded(true);
      });
    return () => {
      off = true;
    };
  }, []);

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    setText('');
    setBusy(true);
    setMsgs((prev) => [...prev, { role: 'user', text: query }]);
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);

    try {
      const res = await api.chat(query);
      const shortlist = (res.shortlist || []).map((r, i) => normalizeCollegeItem(r, profile.percentile, i));
      setMsgs((prev) => [
        ...prev,
        {
          role: 'ai',
          text: res.message,
          structured: res.structured_answer,
          shortlist,
          pdfUrl: res.pdf_url,
        },
      ]);
    } catch (e) {
      setMsgs((prev) => [
        ...prev,
        {
          role: 'ai',
          text:
            e instanceof Error
              ? `Could not reach backend (${session.apiUrl}): ${e.message}`
              : 'Could not reach Neev backend.',
        },
      ]);
    } finally {
      setBusy(false);
      setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 120);
    }
  }

  const starterPrompts =
    profile.percentile != null
      ? [
          `Suggest 20 ${profile.branches[0] || 'Computer Engineering'} colleges in ${profile.locations[0] || 'Pune'} for ${profile.percentile.toFixed(2)} percentile ${profile.category}`,
          'Compare COEP vs PICT for Computer Engineering',
          'Explain CAP Round 1 Freeze vs Float rules',
        ]
      : [
          'Explain MHT-CET CAP Round 1 Freeze vs Float rules',
          'What documents are required for TFWS fee waiver?',
          'Compare COEP vs PICT for Computer Engineering',
        ];

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 84 : 0}
      >
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.avatar}>
            <Ionicons name="sparkles" size={16} color={Theme.volt} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.title}>Neev AI Counsellor</Text>
            <Text style={styles.subtitle}>Structured DTE CAP · FRA · NIRF Answers</Text>
          </View>
          <Pressable style={styles.ctxChip} onPress={() => router.push('/(tabs)/profile')}>
            <Text style={styles.ctxChipText}>
              {profile.percentile != null ? `${profile.percentile.toFixed(2)}%` : 'Set Score'} · {profile.category}
            </Text>
          </Pressable>
          {msgs.length > 0 && (
            <Pressable
              accessibilityLabel="Clear chat messages"
              style={styles.ctxChip}
              onPress={() => setMsgs([])}
            >
              <Ionicons name="trash-outline" size={14} color={Theme.ink} />
            </Pressable>
          )}
        </View>

        {/* Active Profile Context Strip */}
        <View style={styles.contextBar}>
          <Text style={styles.contextLabel}>USING</Text>
          {[
            profile.percentile != null ? `${profile.percentile.toFixed(2)} %ile` : 'Score not set',
            profile.category,
            profile.branches[0] || 'Engineering',
            profile.locations[0] || profile.district,
          ].map((c) => (
            <View key={c} style={styles.ctxChip}>
              <Text style={styles.ctxChipText}>{c}</Text>
            </View>
          ))}
        </View>

        {/* Messages Scroll Area */}
        <ScrollView ref={scrollRef} style={styles.flex} contentContainerStyle={styles.chatContent} showsVerticalScrollIndicator={false}>
          {loaded && msgs.length === 0 && (
            <View style={styles.welcomeCard}>
              <Text style={styles.welcomeTitle}>Ask Neev anything about MHT-CET &amp; CAP</Text>
              <Text style={styles.welcomeBody}>
                Responses are structured into Reach / Target / Safety tiers with official cutoffs, FRA fees, and source IDs.
              </Text>
              <View style={styles.starterWrap}>
                {starterPrompts.map((p) => (
                  <Pressable key={p} style={styles.promptChip} onPress={() => send(p)}>
                    <Ionicons name="sparkles" size={12} color={Theme.iris} />
                    <Text style={styles.promptChipText}>{p}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
          )}

          {msgs.map((m, i) =>
            m.role === 'user' ? (
              <View key={i} style={styles.userBubble}>
                <Text style={styles.userText}>{m.text}</Text>
              </View>
            ) : (
              <FormattedAnswerCard
                key={i}
                m={m}
                onFollowUp={send}
                onOpenCollege={(code) => router.push(`/college/${code}`)}
              />
            ),
          )}

          {busy && (
            <View style={styles.typingRow}>
              <ActivityIndicator size="small" color={Theme.iris} />
              <Text style={styles.typingText}>Checking verified DTE cutoffs &amp; FRA data…</Text>
            </View>
          )}
        </ScrollView>

        {/* Composer anchored cleanly above the persistent downside TabBar */}
        <View style={styles.composer}>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder="Ask Neev for cutoffs, Pune colleges, fees…"
              placeholderTextColor={Theme.muted}
              returnKeyType="send"
              onSubmitEditing={() => send(text)}
            />
            <Pressable
              style={[styles.sendBtn, (!text.trim() || busy) && { opacity: 0.4 }]}
              disabled={!text.trim() || busy}
              onPress={() => send(text)}
            >
              <Ionicons name="send" size={18} color={Theme.ink} />
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  flex: { flex: 1 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 14, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: Theme.line },
  avatar: { width: 32, height: 32, borderRadius: 8, backgroundColor: Theme.ink, alignItems: 'center', justifyContent: 'center' },
  title: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  subtitle: { fontSize: 11, color: Theme.muted },
  contextBar: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6, paddingHorizontal: 14, paddingVertical: 8, backgroundColor: Theme.paper2 },
  contextLabel: { fontSize: 10, fontWeight: '700', color: Theme.muted },
  ctxChip: { backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 9, paddingVertical: 4 },
  ctxChipText: { fontSize: 11, fontWeight: '600', color: Theme.ink },
  chatContent: { padding: 14, gap: 12, paddingBottom: 16 },
  welcomeCard: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 16, gap: 8 },
  welcomeTitle: { fontSize: 17, fontWeight: '700', color: Theme.ink },
  welcomeBody: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  starterWrap: { gap: 8, marginTop: 4 },
  userBubble: { alignSelf: 'flex-end', maxWidth: '82%', backgroundColor: Theme.ink, borderRadius: 18, borderBottomRightRadius: 4, paddingHorizontal: 14, paddingVertical: 10 },
  userText: { color: Theme.paper, fontSize: 14, lineHeight: 20 },
  aiBubble: { backgroundColor: Theme.white, borderRadius: 18, borderTopLeftRadius: 4, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 8 },
  aiHeaderRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 6 },
  aiTag: { fontSize: 10, fontWeight: '700', color: Theme.iris },
  ctxPill: { backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  ctxPillText: { fontSize: 10, fontWeight: '600', color: Theme.ink },
  aiTitle: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  aiSummary: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  aiText: { fontSize: 13, color: Theme.ink, lineHeight: 19 },
  tierSummaryRow: { flexDirection: 'row', gap: 8, marginTop: 4 },
  tierSummaryBox: { flex: 1, borderRadius: 12, paddingVertical: 8, alignItems: 'center' },
  tierSummaryLabel: { fontSize: 10, fontWeight: '700', color: Theme.ink },
  tierSummaryVal: { fontSize: 18, fontWeight: '800', color: Theme.ink },
  sectionBox: { borderTopWidth: 1, borderTopColor: Theme.paper2, paddingTop: 8, gap: 4 },
  sectionHeading: { fontSize: 11, fontWeight: '700', color: Theme.iris, textTransform: 'uppercase' },
  bulletRow: { flexDirection: 'row', gap: 8, alignItems: 'flex-start' },
  bulletDot: { width: 5, height: 5, borderRadius: 3, backgroundColor: Theme.iris, marginTop: 7 },
  bulletText: { flex: 1, fontSize: 13, color: Theme.ink, lineHeight: 19 },
  cardsWrap: { borderWidth: 1, borderColor: Theme.line, borderRadius: 14, overflow: 'hidden', backgroundColor: Theme.paper },
  collegeRow: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: Theme.white, padding: 12, borderBottomWidth: 1, borderBottomColor: Theme.paper2 },
  rankTag: { fontSize: 11, fontWeight: '700', color: Theme.muted },
  smallTier: { borderRadius: 999, paddingHorizontal: 7, paddingVertical: 2 },
  smallTierText: { fontSize: 9, fontWeight: '700' },
  collegeName: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  collegeMeta: { fontSize: 11, color: Theme.muted },
  metricsLine: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 2 },
  metricBold: { fontSize: 11, fontWeight: '700', color: Theme.ink },
  metricIris: { fontSize: 11, fontWeight: '600', color: Theme.iris },
  metricMuted: { fontSize: 11, color: Theme.muted },
  cardsFooter: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', padding: 10, backgroundColor: Theme.paper },
  showAllText: { fontSize: 12, fontWeight: '700', color: Theme.iris, textDecorationLine: 'underline' },
  pdfBtn: { flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  pdfBtnText: { color: Theme.paper, fontSize: 12, fontWeight: '600' },
  disclaimer: { fontSize: 11, color: Theme.muted, fontStyle: 'italic' },
  followUps: { gap: 8, paddingTop: 4 },
  promptChip: { flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 7 },
  promptChipText: { fontSize: 12, color: Theme.ink, fontWeight: '500' },
  typingRow: { flexDirection: 'row', alignItems: 'center', gap: 8, padding: 8 },
  typingText: { fontSize: 12, color: Theme.muted },
  composer: { borderTopWidth: 1, borderTopColor: Theme.line, backgroundColor: Theme.paper, paddingHorizontal: 12, paddingVertical: 8 },
  inputRow: { flexDirection: 'row', alignItems: 'center', backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingLeft: 16, paddingRight: 6, height: 48 },
  input: { flex: 1, fontSize: 14, color: Theme.ink },
  sendBtn: { width: 36, height: 36, borderRadius: 18, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
});
