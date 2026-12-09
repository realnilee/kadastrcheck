import { readinessLevel } from "@/lib/types";

const FILL = { good: "f", gaps: "w", bad: "b" } as const;

/** Пиксельная шкала. value — 0–100. Цвет по умолчанию берётся из уровня готовности. */
export function Meter({
  value,
  cells = 20,
  size,
  fill,
}: {
  value: number;
  cells?: number;
  size?: "sm" | "lg";
  fill?: "f" | "w" | "b";
}) {
  const cls = fill ?? FILL[readinessLevel(value)];
  const on = Math.round((value / 100) * cells);
  return (
    <div className={size ? `meter ${size}` : "meter"}>
      {Array.from({ length: cells }, (_, k) => (
        <u key={k} className={k < on ? cls : undefined} />
      ))}
    </div>
  );
}
