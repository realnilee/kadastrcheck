interface Props {
  label: string;
  value: string;
  hint?: string;
  score?: number;
  scoreCaption?: string;
}

function scoreColor(score: number): string {
  if (score >= 66) return "bg-emerald-500";
  if (score >= 33) return "bg-amber-500";
  return "bg-rose-500";
}

export function MetricCard({ label, value, hint, score, scoreCaption }: Props) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-500">{hint}</div>}
      {score !== undefined && (
        <div className="mt-2">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className={`h-full ${scoreColor(score)}`}
              style={{ width: `${Math.max(score, 4)}%` }}
            />
          </div>
          <div className="mt-0.5 flex justify-between text-[10px] text-slate-400">
            <span>{scoreCaption ?? "оценка фактора, больше = лучше"}</span>
            <span>{score}/100</span>
          </div>
        </div>
      )}
    </div>
  );
}
