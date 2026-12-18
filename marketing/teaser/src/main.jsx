import '@fontsource/inter/400.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';
import '@fontsource/inter/800.css';
import '@fontsource/noto-sans-devanagari/500.css';
import '@fontsource/noto-sans-devanagari/700.css';
import { createRoot } from 'react-dom/client';
import { useEffect, useState } from 'react';
import Teaser from './Teaser.jsx';

// In the browser the video plays at once. The renderer opens ?render=1, waits for the fonts and then
// calls window.__start(), so frame 0 is the true start of the timeline.
function Root() {
  const rendering = new URLSearchParams(location.search).has('render');
  const [started, setStarted] = useState(!rendering);
  useEffect(() => {
    window.__start = () => setStarted(true);
    const faces = ['400', '600', '700', '800'].map((w) => document.fonts.load(`${w} 40px Inter`, 'Admiro'))
      .concat(['500', '700'].map((w) => document.fonts.load(`${w} 40px "Noto Sans Devanagari"`, 'मराठी हिंदी')));
    Promise.all(faces).then(() => { window.__ready = true; });
  }, []);
  return started ? <Teaser /> : null;
}

createRoot(document.getElementById('root')).render(<Root />);
