import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
} from 'expo-audio';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { api, ApiError, type LocalFile } from '@/lib/api';
import { speechLocale, type Lang } from '@/lib/strings';

export type VoiceState = 'idle' | 'listening' | 'transcribing';
export type VoiceError = 'denied' | 'unavailable' | 'failed';

type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

function browserRecognizer(): (new () => SpeechRecognitionLike) | null {
  if (Platform.OS !== 'web' || typeof window === 'undefined') return null;
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

function extOf(uri: string, fallback: string) {
  const m = /\.([a-z0-9]{2,5})(?:\?|$)/i.exec(uri);
  return m ? m[1].toLowerCase() : fallback;
}

const MIME: Record<string, string> = {
  m4a: 'audio/mp4',
  mp4: 'audio/mp4',
  caf: 'audio/x-caf',
  wav: 'audio/wav',
  webm: 'audio/webm',
  ogg: 'audio/ogg',
  '3gp': 'audio/3gpp',
  aac: 'audio/aac',
};

/**
 * Voice input:
 *  - Expo Web with a browser speech recogniser → SpeechRecognition in en-IN / mr-IN / hi-IN (no upload);
 *  - otherwise record with expo-audio and transcribe on the backend (POST /api/chat/transcribe).
 * `onText` receives the final transcript; `onError` an error kind for a friendly message.
 */
export function useVoiceInput(lang: Lang, onText: (text: string) => void, onError: (kind: VoiceError, detail?: string) => void) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [state, setState] = useState<VoiceState>('idle');
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const cbRef = useRef({ onText, onError });
  cbRef.current = { onText, onError };

  useEffect(
    () => () => {
      recRef.current?.abort();
    },
    [],
  );

  const startBrowser = useCallback(
    (Ctor: new () => SpeechRecognitionLike) => {
      const rec = new Ctor();
      rec.lang = speechLocale(lang);
      rec.interimResults = false;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      let finalText = '';
      rec.onresult = (e) => {
        for (let i = 0; i < e.results.length; i++) finalText += e.results[i][0]?.transcript ?? '';
      };
      rec.onerror = (e) => {
        if (e.error === 'not-allowed' || e.error === 'service-not-allowed') cbRef.current.onError('denied');
        else if (e.error !== 'no-speech' && e.error !== 'aborted') cbRef.current.onError('failed', e.error);
      };
      rec.onend = () => {
        recRef.current = null;
        setState('idle');
        if (finalText.trim()) cbRef.current.onText(finalText.trim());
      };
      recRef.current = rec;
      setState('listening');
      rec.start();
    },
    [lang],
  );

  const startRecorder = useCallback(async () => {
    try {
      const perm = await requestRecordingPermissionsAsync();
      if (!perm.granted) {
        cbRef.current.onError('denied');
        return;
      }
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      setState('listening');
    } catch (e) {
      setState('idle');
      cbRef.current.onError('unavailable', e instanceof Error ? e.message : String(e));
    }
  }, [recorder]);

  const stopRecorder = useCallback(async () => {
    try {
      await recorder.stop();
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true }).catch(() => {});
      const uri = recorder.uri;
      if (!uri) {
        setState('idle');
        return;
      }
      setState('transcribing');
      let file: LocalFile;
      if (Platform.OS === 'web') {
        const blob = await (await fetch(uri)).blob();
        const ext = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : 'webm';
        file = { uri, name: `voice.${ext}`, mimeType: blob.type || 'audio/webm', file: blob };
      } else {
        const ext = extOf(uri, Platform.OS === 'ios' ? 'm4a' : 'm4a');
        file = { uri, name: `voice.${ext}`, mimeType: MIME[ext] || 'audio/mp4' };
      }
      const res = await api.transcribe(file, lang);
      if (res.text?.trim()) cbRef.current.onText(res.text.trim());
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      cbRef.current.onError(e instanceof ApiError && e.status === 503 ? 'unavailable' : 'failed', msg);
    } finally {
      setState('idle');
    }
  }, [recorder, lang]);

  const toggle = useCallback(async () => {
    if (state === 'transcribing') return;
    if (state === 'listening') {
      if (recRef.current) recRef.current.stop();
      else await stopRecorder();
      return;
    }
    const Ctor = browserRecognizer();
    if (Ctor) {
      try {
        startBrowser(Ctor);
        return;
      } catch {
        // fall through to the recorder
      }
    }
    await startRecorder();
  }, [state, startBrowser, startRecorder, stopRecorder]);

  return { state, toggle };
}
