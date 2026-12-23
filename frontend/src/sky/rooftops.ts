// A low city skyline in the style of Indian rooftops: flat roofs, parapets, stair-heads and water tanks.
// Generated from a fixed seed, so it is the same on every visit. No landmarks, no real city.

const WIDTH = 1600;
const HEIGHT = 180;

function seeded(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}

/** SVG path of one rooftop row. `tall` makes taller, thinner buildings (the far row). */
export function rooftopPath(seed: number, tall: boolean): string {
  const rand = seeded(seed);
  const parts: string[] = [`M0 ${HEIGHT}`];
  let x = 0;
  while (x < WIDTH) {
    const w = tall ? 40 + rand() * 70 : 60 + rand() * 110;
    const h = tall ? 70 + rand() * 90 : 35 + rand() * 55;
    const top = HEIGHT - h;
    parts.push(`L${x} ${top}`);
    const features = rand();
    if (features < 0.45 && w > 70) {
      // a stair-head (mumty) on the roof
      const sx = x + w * (0.15 + rand() * 0.4);
      parts.push(`L${sx} ${top}`, `L${sx} ${top - 16}`, `L${sx + 22} ${top - 16}`, `L${sx + 22} ${top}`);
    }
    if (features > 0.35) {
      // a round water tank on short legs
      const tx = x + w * (0.55 + rand() * 0.3) - 14;
      parts.push(`L${tx} ${top}`, `L${tx + 3} ${top - 5}`, `L${tx} ${top - 6}`,
        `Q${tx} ${top - 22} ${tx + 14} ${top - 22}`, `Q${tx + 28} ${top - 22} ${tx + 28} ${top - 6}`,
        `L${tx + 25} ${top - 5}`, `L${tx + 28} ${top}`);
    }
    parts.push(`L${x + w} ${top}`);
    x += w;
    const gap = tall ? rand() * 30 : rand() * 8;
    if (gap > 4) {
      parts.push(`L${x} ${HEIGHT - 20}`, `L${x + gap} ${HEIGHT - 20}`);
      x += gap;
    }
  }
  parts.push(`L${WIDTH} ${HEIGHT}`, 'Z');
  return parts.join(' ');
}

export const ROOF_VIEWBOX = `0 0 ${WIDTH} ${HEIGHT}`;
