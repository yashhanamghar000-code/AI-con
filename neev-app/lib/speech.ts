import * as Speech from 'expo-speech';
import { speechLocale, type Lang } from '@/lib/strings';

let voiceLangs: string[] | null = null;

async function localeFor(lang: Lang): Promise<string> {
  const want = speechLocale(lang);
  if (lang !== 'mr') return want;
  try {
    if (!voiceLangs) voiceLangs = (await Speech.getAvailableVoicesAsync()).map((v) => v.language.toLowerCase());
  } catch {
    voiceLangs = [];
  }
  // Marathi voices are rare; a Hindi voice reads Devanagari far better than an English one.
  if (voiceLangs.some((l) => l.startsWith('mr'))) return want;
  if (voiceLangs.some((l) => l.startsWith('hi'))) return 'hi-IN';
  return want;
}

/** Reads an answer aloud in the student's language (expo-speech: native TTS on iOS/Android, speechSynthesis on web). */
export async function speak(text: string, lang: Lang, onEnd?: () => void): Promise<boolean> {
  const clean = text.replace(/\s+/g, ' ').trim();
  if (!clean) return false;
  try {
    await Speech.stop();
    const language = await localeFor(lang);
    Speech.speak(clean.slice(0, Speech.maxSpeechInputLength ?? 4000), {
      language,
      rate: 0.98,
      onDone: onEnd,
      onStopped: onEnd,
      onError: onEnd,
    });
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking() {
  Speech.stop().catch(() => {});
}
