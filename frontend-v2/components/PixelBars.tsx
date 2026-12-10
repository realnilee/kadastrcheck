import type { CSSProperties } from "react";

type Vars = CSSProperties & Record<`--${string}`, string | number>;

/** Пиксельные столбцы. Подсвеченный столбец (hot) показывает подсказку. */
export function PixelBars({
  values,
  labels = [],
  rows = 8,
  hot = -1,
  height = 34,
  unit = 3,
  tipLabel = "",
  wide = false,
  style,
}: {
  values: number[];
  labels?: string[];
  rows?: number;
  hot?: number;
  height?: number;
  unit?: number;
  tipLabel?: string;
  /** Столбцы на всю ширину карточки, без ограничения ширины */
  wide?: boolean;
  style?: CSSProperties;
}) {
  const max = Math.max(1, ...values);
  const vars: Vars = { "--h": `${height}px`, "--u": `${unit}px`, ...style };
  return (
    <div className={wide ? "px wide" : "px"} style={vars}>
      {values.map((x, i) => {
        const on = Math.round((x / max) * rows);
        return (
          <i key={i} className={i === hot ? "hot" : undefined}>
            {i === hot ? (
              <div className="tip">
                {tipLabel}
                <b>{x}</b>
              </div>
            ) : null}
            {Array.from({ length: rows }, (_, k) => (
              <u key={k} className={k < on ? "f" : undefined} />
            ))}
            {labels[i] ? <em>{labels[i]}</em> : null}
          </i>
        );
      })}
    </div>
  );
}
