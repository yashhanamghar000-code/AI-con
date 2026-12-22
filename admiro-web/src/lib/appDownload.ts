/**
 * Centralized configuration and platform detection for Admiro mobile & PWA app downloads.
 * All store/APK URLs are read from Vite environment variables (never hardcoded).
 */

export type AppPlatform = 'android' | 'ios' | 'desktop';

export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>;
}

export const APP_DOWNLOAD_CONFIG = {
  androidPlayUrl: (import.meta.env.VITE_ANDROID_PLAY_URL as string | undefined)?.trim() || '',
  androidApkUrl: (import.meta.env.VITE_ANDROID_APK_URL as string | undefined)?.trim() || '',
  androidApkVersion: (import.meta.env.VITE_ANDROID_APK_VERSION as string | undefined)?.trim() || '1.0.0',
  androidApkSize: (import.meta.env.VITE_ANDROID_APK_SIZE as string | undefined)?.trim() || '',
  iosAppStoreUrl: (import.meta.env.VITE_IOS_APP_STORE_URL as string | undefined)?.trim() || '',
};

export function detectPlatform(): AppPlatform {
  if (typeof navigator === 'undefined') return 'desktop';
  const ua = navigator.userAgent || '';
  if (/android/i.test(ua)) return 'android';
  if (/iPad|iPhone|iPod/.test(ua) && !(window as unknown as { MSStream?: unknown }).MSStream) return 'ios';
  return 'desktop';
}

export function isStandaloneInstalled(): boolean {
  if (typeof window === 'undefined') return false;
  const nav = window.navigator as unknown as { standalone?: boolean };
  return window.matchMedia?.('(display-mode: standalone)')?.matches === true || nav.standalone === true;
}

export function trackAppDownloadEvent(action: string, method: string): void {
  try {
    const gtag = (window as unknown as { gtag?: (...args: unknown[]) => void }).gtag;
    if (typeof gtag === 'function') {
      gtag('event', 'app_download_interaction', {
        event_category: 'mobile_app',
        event_label: `${action}:${method}`,
      });
    }
  } catch {
    // Analytics is optional; never block user interaction
  }
}
