/**
 * Изометрия локации. Пока заглушка без реальных данных: сцена строится
 * детерминированно (одинаково на сервере и в браузере). Позже подвязывается к данным локации.
 */
import type { CSSProperties } from "react";

type Pt = [number, number];
type Colors = [string, string, string];
type Box = [x: number, y: number, w: number, d: number, h: number, c: Colors, depth: number];

function build(U: number, ox: number, oy: number, N: number) {
  let s = 7;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const P = (x: number, y: number, z = 0): Pt => [ox + (x - y) * U * 0.866, oy + (x + y) * U * 0.5 - z * U * 0.9];
  const cs: Colors[] = [
    ["#5b6670", "#3d454d", "#2c3238"],
    ["#6a7480", "#454d56", "#323940"],
  ];
  const mag: Colors = ["#d0498f", "#8e2f62", "#6d234b"];
  const boxes: Box[] = [];

  for (let i = 0; i < N; i++) {
    for (let j = 0; j < N; j++) {
      if (i === 2 && j === 2) {
        boxes.push(
          [4.4, 4.4, 1.5, 1.5, 5, ["#f0a526", "#b87a10", "#8a5a08"], 8.8],
          [4.8, 4.8, 0.7, 0.7, 7.5, ["#ffd075", "#d89a28", "#a8741a"], 9.6],
        );
        continue;
      }
      const h = 0.8 + rnd() * rnd() * 4.5;
      const c = i >= 3 && j <= 1 ? mag : cs[Math.floor(rnd() * 2)];
      boxes.push([i * 2.2, j * 2.2, 1.5, 1.5, h, c, i * 2.2 + j * 2.2]);
    }
  }
  boxes.sort((a, b) => a[6] - b[6]);

  const poly = (p: Pt[]) => p.map((q) => q.join(",")).join(" ");
  const polys: { pts: string; fill: string }[] = [];
  for (const [x, y, w, d, h, c] of boxes) {
    polys.push({ pts: poly([P(x, y, h), P(x + w, y, h), P(x + w, y + d, h), P(x, y + d, h)]), fill: c[0] });
    polys.push({ pts: poly([P(x, y + d, h), P(x + w, y + d, h), P(x + w, y + d, 0), P(x, y + d, 0)]), fill: c[1] });
    polys.push({ pts: poly([P(x + w, y, h), P(x + w, y + d, h), P(x + w, y + d, 0), P(x + w, y, 0)]), fill: c[2] });
  }
  const [zx, zy] = P(5.15, 5.15);
  return { polys, zone: { cx: zx, cy: zy, rx: U * 5.5, ry: U * 3.2 } };
}

export function IsoScene({
  unit = 22,
  ox = 280,
  oy = 110,
  n = 5,
  viewBox = "0 0 560 330",
  preserveAspectRatio,
  style,
}: {
  unit?: number;
  ox?: number;
  oy?: number;
  n?: number;
  viewBox?: string;
  preserveAspectRatio?: string;
  style?: CSSProperties;
}) {
  const { polys, zone } = build(unit, ox, oy, n);
  return (
    <svg className="iso" viewBox={viewBox} preserveAspectRatio={preserveAspectRatio} style={style} aria-hidden="true">
      <ellipse
        cx={zone.cx}
        cy={zone.cy}
        rx={zone.rx}
        ry={zone.ry}
        fill="#35d1c4"
        fillOpacity=".13"
        stroke="#35d1c4"
        strokeOpacity=".7"
      />
      {polys.map((p, i) => (
        <polygon key={i} points={p.pts} fill={p.fill} />
      ))}
    </svg>
  );
}
