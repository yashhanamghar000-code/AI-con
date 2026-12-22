import { useEffect, useState } from 'react';
import {
  APP_DOWNLOAD_CONFIG,
  BeforeInstallPromptEvent,
  detectPlatform,
  isStandaloneInstalled,
  trackAppDownloadEvent,
} from '@/lib/appDownload';

type Props = {
  open: boolean;
  onClose: () => void;
};

export function DownloadAppModal({ open, onClose }: Props) {
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [installed, setInstalled] = useState(() => isStandaloneInstalled());
  const platform = detectPlatform();

  useEffect(() => {
    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };
    const onAppInstalled = () => {
      setInstalled(true);
      setDeferredPrompt(null);
      trackAppDownloadEvent('pwa_installed', platform);
    };
    window.addEventListener('beforeinstallprompt', onBeforeInstall);
    window.addEventListener('appinstalled', onAppInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
      window.removeEventListener('appinstalled', onAppInstalled);
    };
  }, [platform]);

  if (!open) return null;

  const { androidPlayUrl, androidApkUrl, androidApkVersion, androidApkSize, iosAppStoreUrl } = APP_DOWNLOAD_CONFIG;
  const hasAndroid = Boolean(androidPlayUrl || androidApkUrl);
  const hasIos = Boolean(iosAppStoreUrl);

  async function handlePwaInstall() {
    if (!deferredPrompt) return;
    trackAppDownloadEvent('pwa_prompt_open', platform);
    await deferredPrompt.prompt();
    const choice = await deferredPrompt.userChoice;
    trackAppDownloadEvent(`pwa_${choice.outcome}`, platform);
    if (choice.outcome === 'accepted') {
      setDeferredPrompt(null);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="download-app-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-2xl border border-line bg-paper p-6 text-ink shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="font-mono text-mono-s uppercase tracking-wider text-ink-soft">Admiro Mobile</p>
            <h2 id="download-app-title" className="mt-1 font-display text-h3 text-ink">
              Get Admiro on your phone
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close download modal"
            className="rounded-lg px-2 py-1 text-ink-soft hover:bg-ink/5 hover:text-ink"
          >
            ✕
          </button>
        </div>

        <p className="mt-2 text-body-s text-ink-soft">
          Check MHT-CET CAP cutoffs, compare colleges, and track your option form on the go.
        </p>

        <div className="mt-5 space-y-3">
          {/* Android */}
          {androidPlayUrl ? (
            <a
              href={androidPlayUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => trackAppDownloadEvent('click_play_store', platform)}
              className="flex w-full items-center justify-between rounded-xl bg-ink px-4 py-3 text-paper transition hover:bg-ink/90"
            >
              <span className="font-medium">Get it on Google Play</span>
              <span className="font-mono text-xs uppercase text-volt">Android →</span>
            </a>
          ) : androidApkUrl ? (
            <div className="rounded-xl border border-line bg-white p-3.5">
              <a
                href={androidApkUrl}
                download
                onClick={() => trackAppDownloadEvent('click_apk_download', platform)}
                className="flex w-full items-center justify-between rounded-lg bg-ink px-4 py-2.5 text-paper transition hover:bg-ink/90"
              >
                <span className="font-medium">Download Android APK (v{androidApkVersion})</span>
                <span className="font-mono text-xs text-volt">{androidApkSize || 'APK'} ↓</span>
              </a>
              <p className="mt-2 text-xs text-ink-soft">
                To install: open the downloaded <code>.apk</code> file and allow &ldquo;Install from this source&rdquo; if prompted.
              </p>
            </div>
          ) : (
            <div className="flex items-center justify-between rounded-xl border border-line bg-white/70 px-4 py-3 text-ink-soft">
              <span className="text-sm font-medium">Android (Google Play)</span>
              <span className="rounded-full bg-ink/10 px-2.5 py-0.5 font-mono text-[11px] uppercase">Coming Soon</span>
            </div>
          )}

          {/* iOS */}
          {hasIos ? (
            <a
              href={iosAppStoreUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => trackAppDownloadEvent('click_app_store', platform)}
              className="flex w-full items-center justify-between rounded-xl border border-line bg-white px-4 py-3 text-ink transition hover:border-ink/40"
            >
              <span className="font-medium">Download on the App Store</span>
              <span className="font-mono text-xs uppercase text-ink-soft">iOS →</span>
            </a>
          ) : (
            <div className="flex items-center justify-between rounded-xl border border-line bg-white/70 px-4 py-3 text-ink-soft">
              <span className="text-sm font-medium">iOS (App Store)</span>
              <span className="rounded-full bg-ink/10 px-2.5 py-0.5 font-mono text-[11px] uppercase">Coming Soon</span>
            </div>
          )}

          {/* Smart PWA Install */}
          {installed ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900">
              ✓ Admiro is already installed on this device.
            </div>
          ) : deferredPrompt ? (
            <button
              type="button"
              onClick={handlePwaInstall}
              className="flex w-full items-center justify-between rounded-xl border border-ink bg-volt/20 px-4 py-3 text-ink transition hover:bg-volt/35"
            >
              <span className="font-medium">Install Web App (Instant)</span>
              <span className="font-mono text-xs uppercase">Install →</span>
            </button>
          ) : platform === 'ios' ? (
            <div className="rounded-xl border border-line bg-white px-4 py-3 text-xs text-ink-soft">
              <p className="font-medium text-ink">Install on iPhone / iPad:</p>
              <p className="mt-1">Tap the <strong>Share</strong> icon in Safari, then choose <strong>Add to Home Screen</strong>.</p>
            </div>
          ) : !hasAndroid && !hasIos ? (
            <p className="text-xs text-ink-soft">
              Native store builds are in review. You can use Admiro directly in your mobile browser today.
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}
