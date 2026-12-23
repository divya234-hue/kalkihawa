import { useId } from 'react';
import { ROOF_VIEWBOX, rooftopPath } from './rooftops';
import { hexToRgb, type Sky, TEXT_ZONE_END } from './sky';

const FAR_ROOFS = rooftopPath(7, true);
const NEAR_ROOFS = rooftopPath(42, false);

/** Colour matrix that paints noise in one colour; alpha = a * noise + b (clamped to 0..1 by the browser). */
function tint(hex: string, a: number, b: number): string {
  const [r, g, bl] = hexToRgb(hex).map((v) => (v / 255).toFixed(3));
  return `0 0 0 0 ${r}  0 0 0 0 ${g}  0 0 0 0 ${bl}  0 0 0 ${a} ${b}`;
}

/** The sky behind the hero. Decoration only: hidden from screen readers (the text says everything). */
export function SkyBackdrop({ sky }: { sky: Sky }) {
  const id = useId().replace(/:/g, '');
  const zone = `${TEXT_ZONE_END * 100}%`;
  return (
    <div className="sky" aria-hidden="true"
      style={{ background: `linear-gradient(180deg, ${sky.top} 0%, ${sky.middle} ${zone}, ${sky.horizon} 100%)` }}>
      {/* the disc is the inner 12-16%; the glow spreads further on a clear day and hardly at all in smog */}
      <div className="sky-sun" style={{
        opacity: sky.sunOpacity,
        background: `radial-gradient(circle, ${sky.sunCore} 0 12%, ${sky.sunCore}cc 16%, ${sky.sunCore}40 ${Math.round(20 + 22 * sky.sunGlow)}%, transparent ${Math.round(34 + 36 * sky.sunGlow)}%)`,
      }} />
      <svg className="sky-layer" width="100%" height="100%" preserveAspectRatio="none">
        <defs>
          {/* fine dust grain over the whole sky */}
          <filter id={`dust-${id}`} x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="3" />
            <feColorMatrix type="matrix" values={tint(sky.dust, -1.6, 1.15)} />
          </filter>
          {/* long, soft haze bands near the horizon */}
          <filter id={`haze-${id}`} x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.0025 0.03" numOctaves="3" seed="11" />
            <feColorMatrix type="matrix" values={tint(sky.horizon, 1.4, -0.35)} />
          </filter>
          <linearGradient id={`below-text-${id}`} x1="0" x2="0" y1="0" y2="1">
            <stop offset={zone} stopColor="#fff" stopOpacity="0" />
            <stop offset="88%" stopColor="#fff" stopOpacity="1" />
          </linearGradient>
          <mask id={`haze-mask-${id}`}>
            <rect width="100%" height="100%" fill={`url(#below-text-${id})`} />
          </mask>
        </defs>
        <g opacity={sky.dustOpacity}>
          <rect width="100%" height="100%" filter={`url(#dust-${id})`} />
        </g>
        <g className="sky-drift" mask={`url(#haze-mask-${id})`} opacity={sky.hazeOpacity}>
          <rect x="-10%" width="120%" height="100%" filter={`url(#haze-${id})`} />
        </g>
      </svg>
      <svg className="sky-roofs" viewBox={ROOF_VIEWBOX} preserveAspectRatio="xMidYMax slice">
        <path d={FAR_ROOFS} fill={sky.roofs} opacity={sky.farRoofsOpacity} />
        <rect width="100%" height="100%" fill={sky.horizon} opacity={sky.hazeOpacity * 0.45} />
        <path d={NEAR_ROOFS} fill={sky.roofs} />
      </svg>
    </div>
  );
}
