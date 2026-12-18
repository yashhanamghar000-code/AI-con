# Admiro teaser (30 s)

A 30-second 1920x1080 teaser with voice-over. Every animation uses Framer Motion (React). The video is
rendered frame by frame in headless Chromium, then ffmpeg adds the narration and a quiet music bed.

| Time | Scene | Voice-over |
|---|---|---|
| 0–6 s | Hook: "CAP season. Hundreds of colleges. Multiple rounds. One shot." | CAP season. Hundreds of colleges. Multiple rounds. One shot to get it right. |
| 6–10 s | Logo reveal | Meet Admiro, your admission guide for Maharashtra engineering. |
| 10–17 s | Chat in English, मराठी, हिंदी, with a real PICT cutoff (99.75, round 1, 2024-25) | Ask in English, Marathi or Hindi. Every answer comes from official CET Cell records. |
| 17–24 s | Simulator, 4-year cost, freeze/float/slide cards | Simulate your CAP rounds, see the true four-year cost, and know when to freeze, float or slide. |
| 24–30 s | End card: "Coming soon · admiro.live" | No guesswork. No fake data. Admiro. Admissions, made clear. |

The numbers on screen come from Admiro's own data (CET Cell CAP cutoffs, FRA fees) and from real outputs of
the simulator and cost tools for the example student named on each card. If the data changes, update `src/Teaser.jsx`.

## Run

```bash
npm install
npm run dev        # live preview at http://localhost:5190
npm run render     # writes out/admiro-teaser.mp4 (needs Playwright + Chromium and ffmpeg)
```

`FRAMES=60 npm run render` renders only the first 2 seconds, which is useful for a quick check.

## Voice

`audio/line1-5.wav` are made with Kokoro TTS (voice `af_heart`), using `scripts/voice.py`.
To change a line, edit the text in `scripts/voice.py` and run it again (see the script header for setup). Then make
sure the start times in `src/Teaser.jsx` (`LINES`) and `scripts/render.mjs` (`VOICE_AT`) still fit the new lengths.
