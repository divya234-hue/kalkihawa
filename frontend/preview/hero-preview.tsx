// DESIGN PREVIEW entry. Open in dev: /preview/hero.html?aqi=150&theme=dark&lang=hi
// preview/hero-checks.mjs also calls window.__setPreview({ aqi, theme, lang }) to switch quickly without reloading.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '../src/index.css';
import { PreviewRoot } from './HeroPreview';

const params = new URLSearchParams(location.search);
const style = document.createElement('style');
style.textContent = `.preview-banner{position:fixed;z-index:10;left:0;right:0;bottom:0;margin:0;padding:.4rem .8rem;
  background:#fff;color:#000;font:600 13px/1.3 system-ui,sans-serif;border-top:3px dashed #000}`;
if (params.get('banner') === 'off') style.textContent += '.preview-banner{display:none}';
document.head.append(style);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PreviewRoot start={{
      aqi: Number(params.get('aqi') ?? 150),
      theme: params.get('theme') === 'dark' ? 'dark' : 'light',
      lang: params.get('lang') === 'hi' ? 'hi' : 'en',
    }} />
  </StrictMode>,
);
