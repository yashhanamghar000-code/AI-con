import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '@/lib/api';
import { speechLocale, type Lang } from '@/lib/strings';

export type VoiceState = 'idle' | 'listening' | 'transcribing';
export type VoiceError = 'denied' | 'unavailable' | 'failed';

type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

function recognizerCtor(): (new () => SpeechRecognitionLike) | null {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

/**
 * Voice input for the web app:
 *  1. Browser SpeechRecognition / webkitSpeechRecognition in en-IN, mr-IN or hi-IN (Chrome, Edge, Safari);
 *  2. otherwise (Firefox, or a recogniser network error) record with MediaRecorder and send the clip
 *     to POST /api/chat/transcribe for server-side speech-to-text.
 */
export function useVoiceInput(lang: Lang, onText: (text: string) => void, onError: (kind: VoiceError, detail?: string) => void) {
  const [state, setState] = useState<VoiceState>('idle');
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const cb = useRef({ onText, onError });
  cb.current = { onText, onError };

  useEffect(
    () => () => {
      recRef.current?.abort();
      if (mediaRef.current?.state === 'recording') mediaRef.current.stop();
    },
    [],
  );

  const startRecorder = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      cb.current.onError('unavailable');
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      cb.current.onError(e instanceof DOMException && e.name === 'NotAllowedError' ? 'denied' : 'unavailable');
      return;
    }
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].find((m) => MediaRecorder.isTypeSupported?.(m));
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((tr) => tr.stop());
      mediaRef.current = null;
      if (!chunks.length) {
        setState('idle');
        return;
      }
      setState('transcribing');
      try {
        const blob = new Blob(chunks, { type: rec.mimeType || 'audio/webm' });
        const res = await api.transcribe(blob, lang);
        if (res.text?.trim()) cb.current.onText(res.text.trim());
      } catch (e) {
        cb.current.onError(e instanceof ApiError && e.status === 503 ? 'unavailable' : 'failed', e instanceof Error ? e.message : String(e));
      } finally {
        setState('idle');
      }
    };
    mediaRef.current = rec;
    rec.start();
    setState('listening');
  }, [lang]);

  const startBrowser = useCallback(
    (Ctor: new () => SpeechRecognitionLike) => {
      const rec = new Ctor();
      rec.lang = speechLocale(lang);
      rec.interimResults = false;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      let text = '';
      let fallback = false;
      rec.onresult = (e) => {
        for (let i = 0; i < e.results.length; i++) text += e.results[i][0]?.transcript ?? '';
      };
      rec.onerror = (e) => {
        if (e.error === 'not-allowed' || e.error === 'service-not-allowed') cb.current.onError('denied');
        else if (e.error === 'network' || e.error === 'language-not-supported') fallback = true;
        else if (e.error !== 'no-speech' && e.error !== 'aborted') cb.current.onError('failed', e.error);
      };
      rec.onend = () => {
        recRef.current = null;
        setState('idle');
        if (text.trim()) cb.current.onText(text.trim());
        else if (fallback) void startRecorder();
      };
      recRef.current = rec;
      setState('listening');
      rec.start();
    },
    [lang, startRecorder],
  );

  const toggle = useCallback(() => {
    if (state === 'transcribing') return;
    if (state === 'listening') {
      if (recRef.current) recRef.current.stop();
      else if (mediaRef.current?.state === 'recording') mediaRef.current.stop();
      return;
    }
    const Ctor = recognizerCtor();
    if (Ctor) {
      try {
        startBrowser(Ctor);
        return;
      } catch {
        // fall through to MediaRecorder
      }
    }
    void startRecorder();
  }, [state, startBrowser, startRecorder]);

  return { state, toggle };
}
