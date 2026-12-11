import Ionicons from '@expo/vector-icons/Ionicons';
import * as DocumentPicker from 'expo-document-picker';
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
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { Theme, tierColors } from '@/constants/Theme';
import { api, normalizeCollegeItem, session, type CollegeItem, type StructuredAnswer, type UploadedDoc } from '@/lib/api';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';
import { useVoiceInput, type VoiceError } from '@/lib/voice';

const PDF_MAX_BYTES = 10 * 1024 * 1024;

type Msg = {
  role: 'user' | 'ai';
  text: string;
  structured?: StructuredAnswer;
  shortlist?: CollegeItem[];
  pdfUrl?: string | null;
  attachment?: string | null;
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
  const { t, tierLabel } = useLanguage();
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

  // Sections carry explanations, PDF facts and guidance. With a ranked shortlist the cards replace the
  // per-college bullet sections, except when the answer is grounded on an uploaded PDF.
  const showSections = colleges.length === 0 || s.grounded_on_pdf;

  return (
    <View style={styles.aiBubble}>
      <View style={styles.aiHeaderRow}>
        <Text style={styles.aiTag}>NEEV AI · {t('chat.verified').toUpperCase()}</Text>
        {s.profile_applied?.percentile != null && (
          <View style={styles.ctxPill}>
            <Text style={styles.ctxPillText}>
              {Number(s.profile_applied.percentile).toFixed(2)}% {s.profile_applied.category || ''}
            </Text>
          </View>
        )}
      </View>

      {s.grounded_on_pdf && s.document && (
        <View style={styles.groundedPill}>
          <Ionicons name="document-attach-outline" size={12} color={Theme.ink} />
          <Text style={styles.groundedText} numberOfLines={1}>
            {s.document.filename}
          </Text>
        </View>
      )}

      <Text style={styles.aiTitle}>{s.title}</Text>
      <Text style={styles.aiSummary}>{s.summary}</Text>

      {s.tier_summary && s.tier_summary.total > 0 && (
        <View style={styles.tierSummaryRow}>
          <View style={[styles.tierSummaryBox, { backgroundColor: Theme.irisLight }]}>
            <Text style={styles.tierSummaryLabel} numberOfLines={1}>
              {tierLabel('reach')}
            </Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.reach}</Text>
          </View>
          <View style={[styles.tierSummaryBox, { backgroundColor: '#FAF0C8' }]}>
            <Text style={styles.tierSummaryLabel} numberOfLines={1}>
              {tierLabel('match')}
            </Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.target}</Text>
          </View>
          <View style={[styles.tierSummaryBox, { backgroundColor: Theme.mintLight }]}>
            <Text style={styles.tierSummaryLabel} numberOfLines={1}>
              {tierLabel('safe')}
            </Text>
            <Text style={styles.tierSummaryVal}>{s.tier_summary.safety}</Text>
          </View>
        </View>
      )}

      {showSections &&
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

      {colleges.length > 0 && (
        <View style={styles.cardsWrap}>
          {visibleColleges.map((c, idx) => {
            const tc = tierColors(c.tier);
            return (
              <Pressable key={`${c.institute_code}-${idx}`} style={styles.collegeRow} onPress={() => onOpenCollege(c.institute_code)}>
                <View style={{ alignItems: 'flex-start', gap: 4 }}>
                  <Text style={styles.rankTag}>#{idx + 1}</Text>
                  <View style={[styles.smallTier, { backgroundColor: tc.bg }]}>
                    <Text style={[styles.smallTierText, { color: tc.fg }]}>{tierLabel(c.tier)}</Text>
                  </View>
                </View>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text numberOfLines={2} style={styles.collegeName}>
                    {c.institute_name}
                  </Text>
                  <Text style={styles.collegeMeta}>
                    {c.branch} · {c.institute_code}
                    {c.choice_code ? ` · CAP ${c.choice_code}` : ''}
                  </Text>
                  <View style={styles.metricsLine}>
                    <Text style={styles.metricBold}>
                      {t('chat.cutoff')}: {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </Text>
                    {c.predicted_cutoff != null && (
                      <Text style={styles.metricIris}>
                        {t('chat.predicted')}: ~{c.predicted_cutoff.toFixed(2)}%
                      </Text>
                    )}
                    {c.annual_fee != null && (
                      <Text style={styles.metricMuted}>₹{Math.round(c.annual_fee).toLocaleString('en-IN')}</Text>
                    )}
                  </View>
                </View>
                <Ionicons name="chevron-forward" size={16} color={Theme.muted} />
              </Pressable>
            );
          })}

          <View style={styles.cardsFooter}>
            {colleges.length > 5 ? (
              <Pressable onPress={() => setShowAll((v) => !v)}>
                <Text style={styles.showAllText}>{showAll ? 'Top 5' : `${colleges.length} ↓`}</Text>
              </Pressable>
            ) : (
              <View />
            )}
            {m.pdfUrl && (
              <Pressable style={styles.pdfBtn} onPress={() => Linking.openURL(api.pdfDownloadUrl(m.pdfUrl as string))}>
                <Ionicons name="document-text-outline" size={14} color={Theme.paper} />
                <Text style={styles.pdfBtnText}>{t('chat.download')}</Text>
              </Pressable>
            )}
          </View>
        </View>
      )}

      {s.citations?.length > 0 && (
        <View style={styles.citations}>
          <Text style={styles.citeHead}>{t('chat.sources')}</Text>
          {s.citations.slice(0, 5).map((c) => (
            <Text key={c} style={styles.citeText} numberOfLines={2}>
              • {c}
            </Text>
          ))}
        </View>
      )}

      {!!s.translation_note && <Text style={styles.disclaimer}>{s.translation_note}</Text>}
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
  const { t, lang } = useLanguage();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [doc, setDoc] = useState<UploadedDoc | null>(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState('');
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);

  const voice = useVoiceInput(
    lang,
    (spoken) => setText((cur) => (cur.trim() ? `${cur.trim()} ${spoken}` : spoken)),
    (kind: VoiceError, detail?: string) => {
      setNotice(kind === 'denied' ? t('chat.micDenied') : kind === 'unavailable' ? t('chat.micUnavailable') : detail || t('chat.micUnavailable'));
    },
  );

  useEffect(() => {
    let off = false;
    // History is per account: never request it without a token (guests have none).
    if (!session.token) {
      setLoaded(true);
      return;
    }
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

  async function pickPdf() {
    setNotice('');
    try {
      const res = await DocumentPicker.getDocumentAsync({ type: 'application/pdf', multiple: false, copyToCacheDirectory: true });
      if (res.canceled || !res.assets?.length) return;
      const a = res.assets[0];
      const isPdf = (a.mimeType || '').includes('pdf') || /\.pdf$/i.test(a.name);
      if (!isPdf) {
        setNotice(t('chat.pdfOnly'));
        return;
      }
      if (a.size != null && a.size > PDF_MAX_BYTES) {
        setNotice(t('chat.pdfTooBig'));
        return;
      }
      setUploading(true);
      const previous = doc;
      const up = await api.uploadPdf({ uri: a.uri, name: a.name, mimeType: a.mimeType || 'application/pdf', file: a.file ?? null });
      setDoc(up.document);
      if (previous && previous.doc_id !== up.document.doc_id) api.deleteDocument(previous.doc_id).catch(() => {});
    } catch (e) {
      setNotice(e instanceof Error ? e.message : String(e));
    } finally {
      setUploading(false);
    }
  }

  function removePdf() {
    if (doc) api.deleteDocument(doc.doc_id).catch(() => {});
    setDoc(null);
  }

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    setText('');
    setNotice('');
    setBusy(true);
    setMsgs((prev) => [...prev, { role: 'user', text: query, attachment: doc?.filename ?? null }]);
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);

    try {
      const res = await api.chat(query, { language: lang, uploadedDocId: doc?.doc_id });
      const shortlist = (res.shortlist || []).map((r, i) => normalizeCollegeItem(r, profile.percentile, i));
      setMsgs((prev) => [
        ...prev,
        { role: 'ai', text: res.message, structured: res.structured_answer, shortlist, pdfUrl: res.pdf_url },
      ]);
    } catch (e) {
      setMsgs((prev) => [...prev, { role: 'ai', text: `${t('chat.error')} ${e instanceof Error ? e.message : ''}`.trim() }]);
    } finally {
      setBusy(false);
      setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 120);
    }
  }

  const starterPrompts = [t('chat.s1'), t('chat.s2'), t('chat.s3')];
  const listening = voice.state === 'listening';

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 84 : 0}
      >
        <View style={styles.header}>
          <View style={styles.avatar}>
            <Ionicons name="sparkles" size={16} color={Theme.volt} />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.title}>{t('chat.title')}</Text>
            <Text style={styles.subtitle} numberOfLines={1}>
              {t('chat.sub')}
            </Text>
          </View>
          {msgs.length > 0 && (
            <Pressable accessibilityLabel="Clear chat messages" style={styles.iconChip} onPress={() => setMsgs([])}>
              <Ionicons name="trash-outline" size={14} color={Theme.ink} />
            </Pressable>
          )}
        </View>

        <View style={styles.contextBar}>
          <LanguageSwitcher />
          <Pressable style={styles.ctxChip} onPress={() => router.push('/(tabs)/profile')}>
            <Text style={styles.ctxChipText} numberOfLines={1}>
              {profile.percentile != null ? `${profile.percentile.toFixed(2)}%` : t('home.setupScore')} · {profile.category}
            </Text>
          </Pressable>
        </View>

        <ConnectionBanner />

        <ScrollView ref={scrollRef} style={styles.flex} contentContainerStyle={styles.chatContent} showsVerticalScrollIndicator={false}>
          {loaded && msgs.length === 0 && (
            <View style={styles.welcomeCard}>
              <Text style={styles.welcomeTitle}>{t('chat.emptyTitle')}</Text>
              <Text style={styles.welcomeBody}>{t('chat.emptyBody')}</Text>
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
                {!!m.attachment && <Text style={styles.userAttach}>📄 {m.attachment}</Text>}
                <Text style={styles.userText}>{m.text}</Text>
              </View>
            ) : (
              <FormattedAnswerCard key={i} m={m} onFollowUp={send} onOpenCollege={(code) => router.push(`/college/${code}`)} />
            ),
          )}

          {busy && (
            <View style={styles.typingRow}>
              <ActivityIndicator size="small" color={Theme.iris} />
              <Text style={styles.typingText}>{t('chat.thinking')}</Text>
            </View>
          )}
        </ScrollView>

        {/* Composer sits above the persistent bottom tab bar */}
        <View style={styles.composer}>
          {(doc || uploading) && (
            <View style={styles.docChipRow}>
              <Pressable style={styles.docChip} onPress={pickPdf} disabled={uploading} accessibilityLabel={t('common.replace')}>
                {uploading ? (
                  <ActivityIndicator size="small" color={Theme.ink} />
                ) : (
                  <Text style={styles.docChipText} numberOfLines={1}>
                    📄 {doc?.filename}
                  </Text>
                )}
                {uploading && <Text style={styles.docChipText}>{t('chat.uploading')}</Text>}
              </Pressable>
              {doc && !uploading && (
                <Pressable style={styles.docX} onPress={removePdf} accessibilityLabel={t('common.remove')} hitSlop={8}>
                  <Ionicons name="close" size={14} color={Theme.ink} />
                </Pressable>
              )}
            </View>
          )}
          {doc && !uploading && <Text style={styles.docHint}>{t('chat.pdfHint')} · {doc.page_count}p</Text>}
          {!!notice && <Text style={styles.notice}>{notice}</Text>}
          {voice.state !== 'idle' && (
            <Text style={styles.listening}>{voice.state === 'listening' ? t('chat.listening') : t('chat.transcribing')}</Text>
          )}
          <View style={styles.inputRow}>
            <Pressable
              style={styles.iconBtn}
              onPress={pickPdf}
              disabled={uploading}
              accessibilityLabel={t('chat.attach')}
              hitSlop={6}
            >
              <Ionicons name="attach" size={20} color={Theme.ink} />
            </Pressable>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={t('chat.placeholder')}
              placeholderTextColor={Theme.muted}
              returnKeyType="send"
              onSubmitEditing={() => send(text)}
            />
            <Pressable
              style={[styles.iconBtn, listening && styles.micOn]}
              onPress={voice.toggle}
              disabled={voice.state === 'transcribing'}
              accessibilityLabel={listening ? t('chat.listening') : 'Voice input'}
              hitSlop={6}
            >
              {voice.state === 'transcribing' ? (
                <ActivityIndicator size="small" color={Theme.ink} />
              ) : (
                <Ionicons name={listening ? 'stop' : 'mic-outline'} size={19} color={listening ? Theme.paper : Theme.ink} />
              )}
            </Pressable>
            <Pressable
              style={[styles.sendBtn, (!text.trim() || busy) && { opacity: 0.4 }]}
              disabled={!text.trim() || busy}
              onPress={() => send(text)}
              accessibilityLabel="Send"
            >
              <Ionicons name="send" size={17} color={Theme.ink} />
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
  inputRow: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingLeft: 4, paddingRight: 5, height: 48 },
  input: { flex: 1, minWidth: 0, fontSize: 14, color: Theme.ink, paddingHorizontal: 4 },
  iconBtn: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  micOn: { backgroundColor: '#B4471F' },
  iconChip: { backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 9, paddingVertical: 6 },
  docChipRow: { flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 4 },
  docChip: { flexDirection: 'row', alignItems: 'center', gap: 6, maxWidth: '85%', backgroundColor: Theme.irisLight, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  docChipText: { fontSize: 12, fontWeight: '700', color: Theme.ink, flexShrink: 1 },
  docX: { width: 26, height: 26, borderRadius: 13, backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, alignItems: 'center', justifyContent: 'center' },
  docHint: { fontSize: 11, color: Theme.muted, marginBottom: 4 },
  notice: { fontSize: 12, color: '#B4471F', fontWeight: '600', marginBottom: 4 },
  listening: { fontSize: 12, color: Theme.iris, fontWeight: '700', marginBottom: 4 },
  userAttach: { color: Theme.volt, fontSize: 11, fontWeight: '700', marginBottom: 2 },
  groundedPill: { flexDirection: 'row', alignItems: 'center', gap: 5, alignSelf: 'flex-start', backgroundColor: '#FAF0C8', borderRadius: 999, paddingHorizontal: 9, paddingVertical: 3, maxWidth: '100%' },
  groundedText: { fontSize: 11, fontWeight: '700', color: Theme.ink, flexShrink: 1 },
  citations: { borderTopWidth: 1, borderTopColor: Theme.paper2, paddingTop: 8, gap: 2 },
  citeHead: { fontSize: 10, fontWeight: '700', color: Theme.muted, textTransform: 'uppercase' },
  citeText: { fontSize: 11, color: Theme.muted },
  sendBtn: { width: 36, height: 36, borderRadius: 18, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
});
