import { useId } from 'react';
import { ROOF_VIEWBOX, rooftopPath } from './rooftops';
import { hexToRgb, type Sky } from './sky';

const FAR_ROOFS = rooftopPath(7, true);
const NEAR_ROOFS = rooftopPath(42, false);

/** Colour matrix that paints noise in one colour; alpha = a * noise + b (clamped to 0..1 by the browser). */
function tint(hex: string, a: number, b: number): string {
  const [r, g, bl] = hexToRgb(hex).map((v) => (v / 255).toFixed(3));
  return `0 0 0 0 ${r}  0 0 0 0 ${g}  0 0 0 0 ${bl}  0 0 0 ${a} ${b}`;
}

/** Hex colour plus an alpha from 0 to 1, as #rrggbbaa. */
const withAlpha = (hex: string, alpha: number) =>
  hex + Math.round(Math.min(1, Math.max(0, alpha)) * 255).toString(16).padStart(2, '0');

/**
 * The sky behind the hero. Decoration only: hidden from screen readers (the text says everything).
 * Layout (see .sky in index.css): the text area is everything above the band at the bottom (height --below).
 * The gradient reaches its `middle` colour exactly where that band begins; the haze, the low sun and the
 * rooftops live inside the band, so nothing busy ever sits behind the big number.
 */
export function SkyBackdrop({ sky }: { sky: Sky }) {
  const id = useId().replace(/:/g, '');
  return (
    <div className="sky" aria-hidden="true"
      style={{ background: `linear-gradient(180deg, ${sky.top} 0%, ${sky.middle} calc(100% - var(--below)), ${sky.horizon} 100%)` }}>
      {/* fine dust grain over the whole sky */}
      <svg className="sky-layer" width="100%" height="100%">
        <filter id={`dust-${id}`} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="3" />
          <feColorMatrix type="matrix" values={tint(sky.dust, -1.6, 1.15)} />
        </filter>
        <rect width="100%" height="100%" filter={`url(#dust-${id})`} opacity={sky.dustOpacity} />
      </svg>
      {/* the low sun: a soft disc whose glow spreads on a clear day and hardly at all in smog */}
      <div className="sky-sun" style={{
        opacity: sky.sunOpacity,
        background: `radial-gradient(circle closest-side, ${sky.sunCore} 0 34%, ${withAlpha(sky.sunCore, 0.8)} 44%, `
          + `${withAlpha(sky.sunCore, 0.25)} ${Math.round(56 + 18 * sky.sunGlow)}%, transparent 100%)`,
      }} />
      {/* long, soft haze bands, faded in by a CSS mask from where the text area ends (no hard edge) */}
      <svg className="sky-layer sky-haze" width="100%" height="100%">
        <filter id={`haze-${id}`} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.0025 0.03" numOctaves="3" seed="11" />
          <feColorMatrix type="matrix" values={tint(sky.horizon, 1.4, -0.35)} />
        </filter>
        <g className="sky-drift" opacity={sky.hazeOpacity}>
          <rect x="-10%" width="120%" height="100%" filter={`url(#haze-${id})`} />
        </g>
      </svg>
      <svg className="sky-roofs" viewBox={ROOF_VIEWBOX} preserveAspectRatio="xMidYMax slice">
        <path d={FAR_ROOFS} fill={sky.roofs} opacity={sky.farRoofsOpacity} />
      </svg>
      {/* haze between the far and the near rooftops: a gradient that starts fully transparent, so it has no edge */}
      <div className="sky-roofs"
        style={{ background: `linear-gradient(180deg, transparent, ${withAlpha(sky.horizon, sky.hazeOpacity * 0.5)})` }} />
      <svg className="sky-roofs" viewBox={ROOF_VIEWBOX} preserveAspectRatio="xMidYMax slice">
        <path d={NEAR_ROOFS} fill={sky.roofs} />
      </svg>
    </div>
  );
}
