import { Bus, Building2, Landmark, Sparkles, Store, Users, Wallet, Wrench } from "lucide-react";
import ReactMarkdown from "react-markdown";
import type { AnalyzeResponse } from "@/lib/types";
import { MetricCard } from "./MetricCard";

export const markdownComponents = {
  h1: (props: React.ComponentPropsWithoutRef<"h2">) => (
    <h2 className="mb-1.5 mt-3 text-sm font-semibold text-text-primary first:mt-0" {...props} />
  ),
  h2: (props: React.ComponentPropsWithoutRef<"h2">) => (
    <h2 className="mb-1.5 mt-3 text-sm font-semibold text-text-primary first:mt-0" {...props} />
  ),
  h3: (props: React.ComponentPropsWithoutRef<"h3">) => (
    <h3 className="mb-1 mt-3 text-sm font-semibold text-text-primary first:mt-0" {...props} />
  ),
  p: (props: React.ComponentPropsWithoutRef<"p">) => (
    <p className="mb-2 text-sm leading-relaxed text-text-secondary last:mb-0" {...props} />
  ),
  ul: (props: React.ComponentPropsWithoutRef<"ul">) => (
    <ul className="mb-2 list-disc space-y-0.5 pl-5 text-sm leading-relaxed text-text-secondary" {...props} />
  ),
  ol: (props: React.ComponentPropsWithoutRef<"ol">) => (
    <ol className="mb-2 list-decimal space-y-0.5 pl-5 text-sm leading-relaxed text-text-secondary" {...props} />
  ),
  strong: (props: React.ComponentPropsWithoutRef<"strong">) => (
    <strong className="font-semibold text-text-primary" {...props} />
  ),
};

const fmt = new Intl.NumberFormat("ru-RU");

const RENT_SOURCE_LABEL: Record<string, string> = {
  reference_table: "справочная таблица по району",
  user_override: "введено вручную",
  distance_estimate: "оценка по удалённости от центра",
  citywide_default: "средняя по городу (город вне справочника)",
};

function potentialTier(avgScore: number): { label: string; tone: "success" | "warning" | "danger" } {
  if (avgScore >= 66) return { label: "Высокий потенциал", tone: "success" };
  if (avgScore >= 40) return { label: "Средний потенциал", tone: "warning" };
  return { label: "Низкий потенциал", tone: "danger" };
}

const TIER_BADGE_CLASS: Record<"success" | "warning" | "danger", string> = {
  success: "bg-success-bg text-success",
  warning: "bg-warning-bg text-warning",
  danger: "bg-danger-bg text-danger",
};

export function ResultsPanel({ data }: { data: AnalyzeResponse }) {
  const m = data.metrics;
  const ratedCompetitors = data.points
    .filter((p) => p.category === "competitor" && p.rating)
    .sort((a, b) => (b.review_count ?? 0) - (a.review_count ?? 0))
    .slice(0, 5);

  const avgScore =
    (m.footfall_score + m.competition_score + m.accessibility_score + m.affordability_score) / 4;
  const tier = potentialTier(avgScore);

  return (
    <div className="flex cursor-default flex-col gap-4">
      <div className="flex items-center justify-between rounded-xl border border-border bg-surface p-4 shadow-sm">
        <span className="text-[13px] font-medium text-text-primary">Общая оценка локации</span>
        <span className={`rounded-full px-2.5 py-1 text-[12px] font-medium ${TIER_BADGE_CLASS[tier.tone]}`}>
          {tier.label}
        </span>
      </div>

      {data.data_quality.warnings.length > 0 && (
        <div className="rounded-xl border border-warning/30 bg-warning-bg p-3 text-[12px] leading-snug text-warning">
          {data.data_quality.warnings.map((w, i) => (
            <div key={i} className={i > 0 ? "mt-1.5" : undefined}>
              {w}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <MetricCard
          icon={Users}
          tone="accent"
          label="Население в радиусе"
          value={`${fmt.format(m.population_estimate)} чел.`}
          hint={`${m.residential_buildings_count} жилых зданий`}
          score={m.footfall_score}
          scoreCaption="потенциальный поток, больше = лучше"
        />
        <MetricCard
          icon={Building2}
          tone="accent"
          label="Офисная аудитория"
          value={`${fmt.format(m.office_audience_estimate)} чел.`}
          hint={`${m.office_buildings_count} офисных зданий`}
        />
        <MetricCard
          icon={Store}
          tone="danger"
          label="Конкуренты"
          value={`${m.competitors_count}`}
          hint={`${m.competitors_density_per_km2.toFixed(1)} на км²`}
          score={m.competition_score}
          scoreCaption="низкая конкуренция, больше = лучше"
        />
        <MetricCard
          icon={Bus}
          tone="success"
          label="Доступность"
          value={`${m.transit_stops_count} остановок`}
          hint={`${fmt.format(Math.round(m.road_length_m))} м дорог/пешеходных путей`}
          score={m.accessibility_score}
          scoreCaption="транспорт/пешеходы, больше = лучше"
        />
        <MetricCard
          icon={Wallet}
          tone="warning"
          label="Аренда"
          value={`${fmt.format(m.rent_per_m2_month)} ₽/м²/мес`}
          hint={RENT_SOURCE_LABEL[m.rent_source]}
          score={m.affordability_score}
          scoreCaption="доступность по цене, больше = дешевле"
        />
        <MetricCard
          icon={Wrench}
          tone="warning"
          label="Расходы на запуск"
          value={`${fmt.format(m.estimated_startup_cost)} ₽`}
          hint={`площадь ${m.typical_area_m2} м² (${
            m.area_source === "user_provided" ? "введена вручную" : "типичная для бизнеса"
          }), ${m.has_renovation ? "с отделкой" : "без отделки"}, аренда ${fmt.format(m.estimated_monthly_rent)} ₽/мес`}
        />
        {m.cadastral_objects_count !== null && (
          <MetricCard
            icon={Landmark}
            tone="accent"
            label="Объекты ЕГРН (НСПД)"
            value={`${m.cadastral_objects_count}`}
            hint={
              m.cadastral_total_declared_area_m2
                ? `суммарно ${fmt.format(Math.round(m.cadastral_total_declared_area_m2))} м² по данным ЕГРН`
                : "экспериментальные данные, не для всех объектов известна площадь"
            }
          />
        )}
      </div>

      {ratedCompetitors.length > 0 && (
        <div className="rounded-xl border border-border bg-surface p-4 shadow-sm">
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-text-secondary">
            Заметные конкуренты рядом
          </h3>
          <ul className="flex flex-col gap-1">
            {ratedCompetitors.map((c, i) => (
              <li key={i} className="flex items-center gap-3 rounded-lg px-1 py-1.5 text-[13px] hover:bg-surface-muted">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-danger-bg text-danger">
                  <Store size={14} />
                </span>
                <span className="min-w-0 flex-1 truncate text-text-primary">{c.name}</span>
                <span className="shrink-0 whitespace-nowrap tabular-nums text-text-secondary">
                  {c.rating}★ · {c.review_count ?? 0}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[11px] leading-snug text-text-secondary">
            Рейтинг и отзывы из 2ГИС — не финансовые показатели, выручка/прибыль конкурентов нигде не публикуются.
          </p>
        </div>
      )}

      <div className="rounded-xl border border-accent/30 bg-accent-soft p-4 shadow-sm">
        <h3 className="mb-3 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-accent">
          <Sparkles size={13} />
          AI-резюме локации
        </h3>
        <ReactMarkdown components={markdownComponents}>{data.llm_summary}</ReactMarkdown>
      </div>
    </div>
  );
}
