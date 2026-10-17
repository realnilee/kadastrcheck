import type { LucideIcon } from "lucide-react";

interface Props {
  icon: LucideIcon;
  tone?: "accent" | "success" | "warning" | "danger";
  label: string;
  value: string;
  hint?: string;
  score?: number;
  scoreCaption?: string;
}

const TONE_CLASSES: Record<NonNullable<Props["tone"]>, string> = {
  accent: "bg-accent-soft text-accent",
  success: "bg-success-bg text-success",
  warning: "bg-warning-bg text-warning",
  danger: "bg-danger-bg text-danger",
};

function scoreColor(score: number): string {
  if (score >= 66) return "bg-success";
  if (score >= 33) return "bg-warning";
  return "bg-danger";
}

export function MetricCard({ icon: Icon, tone = "accent", label, value, hint, score, scoreCaption }: Props) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4 shadow-sm">
      <div className={`mb-3 flex h-9 w-9 items-center justify-center rounded-lg ${TONE_CLASSES[tone]}`}>
        <Icon size={18} />
      </div>
      <div className="text-lg font-semibold tabular-nums text-text-primary">{value}</div>
      <div className="mt-0.5 text-[12px] text-text-secondary">{label}</div>
      {hint && <div className="mt-1 text-[11px] leading-snug text-text-secondary">{hint}</div>}
      {score !== undefined && (
        <div className="mt-3">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
            <div className={`h-full rounded-full ${scoreColor(score)}`} style={{ width: `${Math.max(score, 4)}%` }} />
          </div>
          <div className="mt-1 flex justify-between text-[10px] text-text-secondary">
            <span>{scoreCaption ?? "оценка фактора, больше = лучше"}</span>
            <span className="tabular-nums">{score}/100</span>
          </div>
        </div>
      )}
    </div>
  );
}
