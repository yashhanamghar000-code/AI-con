import { useAppConfig, withFeature } from '@/lib/appConfig';
import Ionicons from '@expo/vector-icons/Ionicons';
import * as DocumentPicker from 'expo-document-picker';
import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Image,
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
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import { ChatToolCard } from '@/components/ChatToolCard';
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { Theme, tierColors } from '@/constants/Theme';
import { api, normalizeCollegeItem, session, type CollegeItem, type FeasibilityFilter, type StructuredAnswer, type UploadedDoc } from '@/lib/api';

// Which colleges the answer may suggest: the same four choices as the website's chat.
const FILTERS = [
  { id: 'all', label: 'chat.filterAll' },
  { id: 'match_safe', label: 'chat.filterMatchSafe' },
  { id: 'match_only', label: 'chat.filterMatch' },
  { id: 'safe_only', label: 'chat.filterSafe' },
] as const satisfies readonly { id: FeasibilityFilter; label: string }[];
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { speak, stopSpeaking } from '@/lib/speech';
import { useStudent } from '@/lib/StudentContext';
import { useVoiceInput, type VoiceError } from '@/lib/voice';

const PDF_MAX_BYTES = 10 * 1024 * 1024;
const DOC_MIME = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp'];
const DOC_RE = /\.(pdf|jpe?g|png|webp)$/i;

/** What we read aloud: title, summary and the first few colleges or points. */
function spokenText(m: Msg): string {
  const s = m.structured;
  if (!s) return m.text.replace(/[#*`|]/g, ' ');
  const parts = [s.title, s.summary];
  if (m.shortlist?.length) parts.push(...m.shortlist.slice(0, 3).map((c, i) => `${i + 1}. ${c.institute_name}, ${c.branch}.`));
  else for (const sec of s.sections.slice(0, 2)) parts.push(sec.heading, ...sec.items.slice(0, 3));
  return parts.filter(Boolean).join('. ').replace(/\*\*/g, '');
}

type Msg = {
  role: 'user' | 'ai';
  text: string;
  structured?: StructuredAnswer;
  shortlist?: CollegeItem[];
  pdfUrl?: string | null;
  attachment?: string | null;
  status?: string;
  pending?: boolean;
  cached?: boolean;
};

/** 👍 / 👎 under an answer; the team sees 👎 answers in the admin panel (Chat quality). */
function AnswerFeedback({ query, answer, lang }: { query: string; answer: string; lang: string }) {
  const { t } = useLanguage();
  const [sent, setSent] = useState<0 | 1 | -1>(0);
  async function rate(rating: 1 | -1) {
    setSent(rating);
    try {
      await api.chatFeedback({ rating, query: query.slice(0, 2000), answer: answer.slice(0, 4000), language: lang });
    } catch {
      setSent(0);
    }
  }
  if (sent) return <Text style={styles.feedbackThanks}>{t('chat.feedbackThanks')}</Text>;
  return (
    <View style={styles.feedbackRow}>
      <Pressable onPress={() => rate(1)} accessibilityRole="button" accessibilityLabel={t('chat.helpful')} hitSlop={8} style={styles.feedbackBtn}>
        <Ionicons name="thumbs-up-outline" size={15} color={Theme.muted} />
      </Pressable>
      <Pressable onPress={() => rate(-1)} accessibilityRole="button" accessibilityLabel={t('chat.notHelpful')} hitSlop={8} style={styles.feedbackBtn}>
        <Ionicons name="thumbs-down-outline" size={15} color={Theme.muted} />
      </Pressable>
    </View>
  );
}

function SpeakButton({ speaking, onPress }: { speaking: boolean; onPress: () => void }) {
  const { t } = useLanguage();
  return (
    <Pressable
      onPress={onPress}
      style={[styles.speakBtn, speaking && styles.speakBtnOn]}
      accessibilityRole="button"
      accessibilityLabel={speaking ? t('chat.stopSpeaking') : t('chat.speak')}
      hitSlop={6}
    >
      <Ionicons name={speaking ? 'stop' : 'volume-high-outline'} size={13} color={speaking ? Theme.paper : Theme.ink} />
    </Pressable>
  );
}

const STEP_RE = /^(\d{1,2})[.)]\s+(.*)$/;
const LABEL_RE = /^([^:*`]{2,32}):\s+(.+)$/;
const SECTION_LIMIT = 6;
const plainText = (x: string) => x.replace(/\*\*/g, '').replace(/`/g, '');

/** One answer line: "1. Step" gets a numbered circle, "Label: value" gets a bold label, else a bullet. */
function AnswerItem({ text }: { text: string }) {
  const clean = plainText(text);
  const step = clean.match(STEP_RE);
  if (step) {
    return (
      <View style={styles.bulletRow}>
        <View style={styles.stepCircle}>
          <Text style={styles.stepNum}>{step[1]}</Text>
        </View>
        <Text style={styles.bulletText}>{step[2]}</Text>
      </View>
    );
  }
  const label = clean.match(LABEL_RE);
  return (
    <View style={styles.bulletRow}>
      <View style={styles.bulletDot} />
      <Text style={styles.bulletText}>
        {label ? (
          <>
            <Text style={styles.bulletLabel}>{label[1]}:</Text> {label[2]}
          </>
        ) : (
          clean
        )}
      </Text>
    </View>
  );
}

function AnswerSection({ heading, items }: { heading: string; items: string[] }) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  // Numbered steps are read in order, so never hide part of a process.
  const isSteps = items.some((x) => STEP_RE.test(x.replace(/\*\*/g, '')));
  const shown = open || isSteps ? items : items.slice(0, SECTION_LIMIT);
  const hidden = isSteps ? 0 : items.length - SECTION_LIMIT;
  return (
    <View style={styles.sectionBox}>
      <View style={styles.sectionHeadRow}>
        <View style={styles.sectionAccent} />
        <Text style={styles.sectionHeading}>{heading}</Text>
      </View>
      {shown.map((item, j) => (
        <AnswerItem key={j} text={item} />
      ))}
      {hidden > 0 && (
        <Pressable onPress={() => setOpen((v) => !v)} accessibilityRole="button">
          <Text style={styles.showAllText}>{open ? t('chat.showLess') : t('chat.showMore', { n: hidden })}</Text>
        </Pressable>
      )}
    </View>
  );
}

function FormattedAnswerCard({
  m,
  onFollowUp,
  onOpenCollege,
  speaking,
  onSpeak,
}: {
  m: Msg;
  onFollowUp: (q: string) => void;
  onOpenCollege: (code: string) => void;
  speaking: boolean;
  onSpeak: () => void;
}) {
  const { t, tierLabel, lang } = useLanguage();
  const s = m.structured;
  const colleges = m.shortlist || [];
  const [showAll, setShowAll] = useState(false);
  const [showSources, setShowSources] = useState(false);
  const visibleColleges = showAll ? colleges : colleges.slice(0, 5);

  if (!s) {
    const cleanLines = m.text
      .split('\n')
      .map((l) => l.trim())
      .filter((l) => l && l !== '---' && !l.startsWith('|'))
      .map((l) => l.replace(/\*\*/g, '').replace(/`/g, '').replace(/^#+\s*/, ''));
    return (
      <View style={styles.aiBubble}>
        <View style={styles.aiHeaderRow}>
          <Text style={styles.aiTag}>ADMIRO</Text>
          {cleanLines.length > 0 && <SpeakButton speaking={speaking} onPress={onSpeak} />}
        </View>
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
        <View style={styles.tagRow}>
          <Text style={styles.aiTag}>ADMIRO · {t('chat.verified').toUpperCase()}</Text>
          {m.cached && (
            <View style={styles.cachedPill}>
              <Text style={styles.cachedText}>⚡ {t('chat.cached')}</Text>
            </View>
          )}
          {!m.pending && <SpeakButton speaking={speaking} onPress={onSpeak} />}
        </View>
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
      {!!s.summary && (
        <View style={styles.inShort}>
          <Text style={styles.inShortLabel}>{t('chat.inShort').toUpperCase()}</Text>
          <Text style={styles.inShortText}>{plainText(s.summary)}</Text>
        </View>
      )}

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

      {s.tool && <ChatToolCard tool={s.tool} />}

      {showSections && !s.tool?.data &&
        s.sections.map((sec, idx) => <AnswerSection key={idx} heading={sec.heading} items={sec.items} />)}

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
              <Pressable style={styles.pdfBtn} onPress={() => {
                  const u = m.pdfUrl as string;
                  Linking.openURL(api.pdfDownloadUrl(`${u}${u.includes('?') ? '&' : '?'}language=${lang}`));
                }}>
                <Ionicons name="document-text-outline" size={14} color={Theme.paper} />
                <Text style={styles.pdfBtnText}>{t('chat.download')}</Text>
              </Pressable>
            )}
          </View>
        </View>
      )}

      {s.citations?.length > 0 && (
        <View style={styles.citations}>
          <Pressable style={styles.citeToggle} onPress={() => setShowSources((v) => !v)} accessibilityRole="button">
            <Ionicons name={showSources ? 'chevron-down' : 'chevron-forward'} size={12} color={Theme.muted} />
            <Text style={styles.citeHead}>
              {t('chat.sources')} ({s.citations.length})
            </Text>
          </Pressable>
          {showSources &&
            s.citations.slice(0, 5).map((c) => (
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

function MobileChatScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ prompt?: string }>();
  const { profile, updateProfile } = useStudent();
  const { t, lang } = useLanguage();
  const insets = useSafeAreaInsets();
  const { feature } = useAppConfig();
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [voiceMode, setVoiceMode] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const [autofill, setAutofill] = useState<'none' | 'offer' | 'done'>('none');
  const voiceModeRef = useRef(voiceMode);
  voiceModeRef.current = voiceMode;
  const sendRef = useRef<(q: string) => void>(() => {});
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [doc, setDoc] = useState<UploadedDoc | null>(null);
  const [filter, setFilter] = useState<FeasibilityFilter>('all');
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState('');
  const scrollRef = useRef<React.ComponentRef<typeof ScrollView>>(null);

  const voice = useVoiceInput(
    lang,
    (spoken) => {
      // Voice mode: send the transcript straight away; the answer is read aloud.
      if (voiceModeRef.current) sendRef.current(spoken);
      else setText((cur) => (cur.trim() ? `${cur.trim()} ${spoken}` : spoken));
    },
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

  const loadSuggestions = useCallback(() => {
    api
      .suggestions(lang)
      .then((r) => setSuggestions(r.suggestions || []))
      .catch(() => setSuggestions([]));
  }, [lang]);
  useEffect(loadSuggestions, [loadSuggestions, profile.percentile, profile.category]);
  useEffect(() => () => stopSpeaking(), []);

  // A prompt handed over from another screen (e.g. aptitude result → colleges for a branch).
  const lastPrompt = useRef<string | null>(null);
  useEffect(() => {
    const p = typeof params.prompt === 'string' ? params.prompt : '';
    if (p && loaded && lastPrompt.current !== p) {
      lastPrompt.current = p;
      router.setParams({ prompt: '' });
      sendRef.current(p);
    }
  }, [params.prompt, loaded, router]);

  const toggleSpeak = async (idx: number, m: Msg) => {
    if (speakingIdx === idx) {
      stopSpeaking();
      setSpeakingIdx(null);
      return;
    }
    const ok = await speak(spokenText(m), lang, () => setSpeakingIdx((cur) => (cur === idx ? null : cur)));
    if (ok) setSpeakingIdx(idx);
    else setNotice(t('chat.ttsUnavailable'));
  };

  async function applyAutofill() {
    const sug = doc?.profile_suggestion;
    if (!sug) return;
    const patch: { percentile?: number; category?: string; name?: string } = {};
    if (sug.percentile != null) patch.percentile = sug.percentile;
    if (sug.category) patch.category = sug.category.toUpperCase();
    if (sug.name && !profile.name) patch.name = sug.name;
    await updateProfile(patch);
    setAutofill('done');
    loadSuggestions();
  }

  async function pickPdf() {
    setNotice('');
    try {
      const res = await DocumentPicker.getDocumentAsync({ type: DOC_MIME, multiple: false, copyToCacheDirectory: true });
      if (res.canceled || !res.assets?.length) return;
      const a = res.assets[0];
      const supported = DOC_MIME.includes(a.mimeType || '') || DOC_RE.test(a.name);
      if (!supported) {
        setNotice(t('chat.pdfOrPhoto'));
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
      const sug = up.document.profile_suggestion;
      const differs =
        !!sug &&
        ((sug.percentile != null && sug.percentile !== profile.percentile) ||
          (!!sug.category && sug.category.toUpperCase() !== (profile.category || '').toUpperCase()));
      setAutofill(differs ? 'offer' : 'none');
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
    setAutofill('none');
  }

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    stopSpeaking();
    setSpeakingIdx(null);
    setText('');
    setNotice('');
    setBusy(true);
    const aiIndex = msgs.length + 1;
    setMsgs((prev) => [
      ...prev,
      { role: 'user', text: query, attachment: doc?.filename ?? null },
      { role: 'ai', text: '', pending: true, status: t('chat.status.received') },
    ]);
    const patchAi = (fn: (cur: Msg) => Msg) => setMsgs((prev) => prev.map((x, i) => (i === aiIndex ? fn(x) : x)));
    setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);

    try {
      const res = await api.chatStream(query, { language: lang, uploadedDocId: doc?.doc_id, feasibilityFilter: filter }, (e) => {
        if (e.event === 'status') {
          patchAi((cur) => ({ ...cur, status: e.data.stage === 'received' ? t('chat.status.received') : t('chat.status.working') }));
        } else if (e.event === 'meta') {
          patchAi((cur) => ({ ...cur, structured: { ...(e.data as unknown as StructuredAnswer), sections: [] }, cached: !!e.data.cached }));
        } else if (e.event === 'section') {
          patchAi((cur) =>
            cur.structured
              ? { ...cur, structured: { ...cur.structured, sections: [...cur.structured.sections, e.data.section as StructuredAnswer['sections'][number]] } }
              : cur,
          );
        }
      });
      const shortlist = (res.shortlist || []).map((r, i) => normalizeCollegeItem(r, profile.percentile, i));
      const final: Msg = {
        role: 'ai',
        text: res.message,
        structured: res.structured_answer,
        shortlist,
        pdfUrl: res.pdf_url,
        cached: !!(res as { cached?: boolean }).cached,
      };
      patchAi(() => final);
      if (voiceModeRef.current && (await speak(spokenText(final), lang, () => setSpeakingIdx((cur) => (cur === aiIndex ? null : cur))))) {
        setSpeakingIdx(aiIndex);
      }
      loadSuggestions();
    } catch (e) {
      patchAi(() => ({ role: 'ai', text: `${t('chat.error')} ${e instanceof Error ? e.message : ''}`.trim() }));
    } finally {
      setBusy(false);
      setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 120);
    }
  }
  sendRef.current = send;

  const starterPrompts = suggestions.length ? suggestions.slice(0, 4) : [t('chat.s1'), t('chat.s2'), t('chat.s3')];
  const listening = voice.state === 'listening';

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        keyboardVerticalOffset={Platform.OS === 'ios' ? 80 + insets.bottom : 0}
      >
        <View style={styles.header}>
          <View style={styles.avatar}>
            <Image source={require('@/assets/images/logo-dark.png')} style={styles.avatarMark} accessibilityIgnoresInvertColors />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.title}>{t('chat.title')}</Text>
            <Text style={styles.subtitle} numberOfLines={1}>
              {t('chat.sub')}
            </Text>
          </View>
          <Pressable
            accessibilityRole="switch"
            accessibilityState={{ checked: voiceMode }}
            accessibilityLabel={t('chat.voiceMode')}
            style={[styles.iconChip, voiceMode && styles.iconChipOn]}
            onPress={() => {
              const next = !voiceMode;
              setVoiceMode(next);
              if (!next) {
                stopSpeaking();
                setSpeakingIdx(null);
              }
            }}
          >
            <Ionicons name="volume-high-outline" size={14} color={voiceMode ? Theme.paper : Theme.ink} />
          </Pressable>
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
        {voiceMode && <Text style={styles.voiceBanner}>{t('chat.voiceModeOn')}</Text>}

        <ScrollView ref={scrollRef} style={styles.flex} contentContainerStyle={styles.chatContent} showsVerticalScrollIndicator={false}>
          {loaded && msgs.length === 0 && (
            <View style={styles.welcomeCard}>
              <Text style={styles.welcomeTitle}>{t('chat.emptyTitle')}</Text>
              <Text style={styles.welcomeBody}>{t('chat.emptyBody')}</Text>
              {suggestions.length > 0 && <Text style={styles.citeHead}>{t('chat.suggested')}</Text>}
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
            m.pending && !m.structured ? null : m.role === 'user' ? (
              <View key={i} style={styles.userBubble}>
                {!!m.attachment && <Text style={styles.userAttach}>📄 {m.attachment}</Text>}
                <Text style={styles.userText}>{m.text}</Text>
              </View>
            ) : (
              <React.Fragment key={i}>
                <FormattedAnswerCard
                  m={m}
                  onFollowUp={send}
                  onOpenCollege={(code) => router.push(`/college/${code}`)}
                  speaking={speakingIdx === i}
                  onSpeak={() => toggleSpeak(i, m)}
                />
                {!m.pending && i > 0 && msgs[i - 1]?.role === 'user' && (
                  <AnswerFeedback query={msgs[i - 1].text} answer={m.text} lang={lang} />
                )}
              </React.Fragment>
            ),
          )}

          {busy && msgs[msgs.length - 1]?.pending && !msgs[msgs.length - 1]?.structured && (
            <View style={styles.typingRow}>
              <ActivityIndicator size="small" color={Theme.iris} />
              <Text style={styles.typingText}>{msgs[msgs.length - 1]?.status || t('chat.thinking')}</Text>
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
          {doc?.read_with_ocr && !uploading && <Text style={styles.ocrNote}>{t('chat.ocrNote')}</Text>}
          {doc && autofill !== 'none' && doc.profile_suggestion && (
            <View style={styles.autofill}>
              <Text style={styles.autofillTitle}>
                {t('chat.autofillTitle')}: {doc.profile_suggestion.percentile != null ? `${doc.profile_suggestion.percentile}%` : ''}
                {doc.profile_suggestion.category ? ` · ${doc.profile_suggestion.category}` : ''}
              </Text>
              {autofill === 'offer' ? (
                <View style={styles.autofillBtns}>
                  <Pressable style={styles.autofillApply} onPress={applyAutofill}>
                    <Text style={styles.autofillApplyText}>{t('chat.autofillApply')}</Text>
                  </Pressable>
                  <Pressable style={styles.autofillLater} onPress={() => setAutofill('none')}>
                    <Text style={styles.autofillLaterText}>{t('chat.autofillDismiss')}</Text>
                  </Pressable>
                </View>
              ) : (
                <Text style={styles.autofillDone}>{t('chat.autofillDone')}</Text>
              )}
            </View>
          )}
          {msgs.length > 0 && !doc && !uploading && suggestions.length > 0 && (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.suggestRow} style={{ marginBottom: 6 }}>
              {suggestions.slice(0, 4).map((q) => (
                <Pressable key={q} style={styles.promptChip} onPress={() => send(q)}>
                  <Ionicons name="sparkles" size={12} color={Theme.iris} />
                  <Text style={styles.promptChipText}>{q}</Text>
                </Pressable>
              ))}
            </ScrollView>
          )}
          <View style={styles.filterRow} accessibilityRole="radiogroup">
            {FILTERS.map((opt) => {
              const on = filter === opt.id;
              return (
                <Pressable key={opt.id} onPress={() => setFilter(opt.id)} accessibilityRole="radio" accessibilityState={{ selected: on }}
                  style={[styles.filterChip, on && styles.filterChipOn]}>
                  <Text style={[styles.filterText, on && styles.filterTextOn]}>{t(opt.label)}</Text>
                </Pressable>
              );
            })}
          </View>
          {!!notice && <Text style={styles.notice}>{notice}</Text>}
          {voice.state !== 'idle' && (
            <Text style={styles.listening}>{voice.state === 'listening' ? t('chat.listening') : t('chat.transcribing')}</Text>
          )}
          <View style={styles.inputRow}>
            {feature('pdf_upload') && (
              <Pressable
                style={styles.iconBtn}
                onPress={pickPdf}
                disabled={uploading}
                accessibilityLabel={t('chat.attach')}
                hitSlop={6}
              >
                <Ionicons name="attach" size={20} color={Theme.ink} />
              </Pressable>
            )}
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={t('chat.placeholder')}
              placeholderTextColor={Theme.muted}
              returnKeyType="send"
              onSubmitEditing={() => send(text)}
            />
            {feature('voice') && (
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
            )}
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
  avatarMark: { width: 28, height: 28 },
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
  sectionBox: { backgroundColor: Theme.paper, borderWidth: 1, borderColor: Theme.line, borderRadius: 12, padding: 10, gap: 6 },
  sectionHeadRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 2 },
  sectionAccent: { width: 4, height: 14, borderRadius: 2, backgroundColor: Theme.iris },
  sectionHeading: { flex: 1, fontSize: 13, fontWeight: '700', color: Theme.ink },
  stepCircle: { width: 20, height: 20, borderRadius: 10, backgroundColor: Theme.iris, alignItems: 'center', justifyContent: 'center', marginTop: 1 },
  stepNum: { fontSize: 11, fontWeight: '700', color: Theme.paper },
  bulletLabel: { fontWeight: '700', color: Theme.ink },
  inShort: { borderLeftWidth: 4, borderLeftColor: Theme.volt, backgroundColor: '#FCF4D9', borderRadius: 12, paddingHorizontal: 12, paddingVertical: 8, gap: 2 },
  inShortLabel: { fontSize: 10, fontWeight: '700', color: Theme.muted, letterSpacing: 0.6 },
  inShortText: { fontSize: 14, color: Theme.ink, lineHeight: 20 },
  citeToggle: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  bulletRow: { flexDirection: 'row', gap: 8, alignItems: 'flex-start' },
  bulletDot: { width: 6, height: 6, borderRadius: 3, backgroundColor: Theme.volt, marginTop: 7 },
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
  filterRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 },
  filterChip: { borderRadius: 999, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, paddingHorizontal: 12, paddingVertical: 5 },
  filterChipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  filterText: { fontSize: 11, fontWeight: '600', letterSpacing: 0.6, textTransform: 'uppercase', color: Theme.muted },
  filterTextOn: { color: Theme.white },
  composer: { borderTopWidth: 1, borderTopColor: Theme.line, backgroundColor: Theme.paper, paddingHorizontal: 12, paddingVertical: 8 },
  inputRow: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingLeft: 4, paddingRight: 5, height: 48 },
  input: { flex: 1, minWidth: 0, fontSize: 14, color: Theme.ink, paddingHorizontal: 4 },
  iconBtn: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  micOn: { backgroundColor: '#B4471F' },
  feedbackRow: { flexDirection: 'row', gap: 6, marginTop: -4, marginLeft: 4 },
  feedbackBtn: { padding: 6, borderRadius: 999, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white },
  feedbackThanks: { fontSize: 12, color: Theme.muted, marginLeft: 6, marginTop: -4 },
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
  speakBtn: { width: 26, height: 26, borderRadius: 13, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, alignItems: 'center', justifyContent: 'center' },
  speakBtnOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  tagRow: { flexDirection: 'row', alignItems: 'center', gap: 6, flexShrink: 1, flexWrap: 'wrap' },
  cachedPill: { backgroundColor: '#FAF0C8', borderRadius: 999, paddingHorizontal: 7, paddingVertical: 2 },
  cachedText: { fontSize: 10, fontWeight: '700', color: Theme.ink },
  iconChipOn: { backgroundColor: Theme.ink },
  voiceBanner: { fontSize: 12, color: Theme.ink, backgroundColor: '#FAF0C8', paddingHorizontal: 14, paddingVertical: 6 },
  ocrNote: { fontSize: 11, color: Theme.iris, marginBottom: 4 },
  autofill: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.irisLight, borderRadius: 14, padding: 10, gap: 8, marginBottom: 6 },
  autofillTitle: { fontSize: 12, fontWeight: '700', color: Theme.ink },
  autofillBtns: { flexDirection: 'row', gap: 8 },
  autofillApply: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  autofillApplyText: { color: Theme.paper, fontSize: 12, fontWeight: '700' },
  autofillLater: { borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  autofillLaterText: { color: Theme.ink, fontSize: 12 },
  autofillDone: { fontSize: 12, fontWeight: '700', color: Theme.iris },
  suggestRow: { gap: 8 },
  sendBtn: { width: 36, height: 36, borderRadius: 18, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
});

export default withFeature('chat', MobileChatScreen);
