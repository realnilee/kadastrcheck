import ReactMarkdown from "react-markdown";
import type { AnalyzeResponse } from "@/lib/types";
import { MetricCard } from "./MetricCard";

export const markdownComponents = {
  h1: (props: React.ComponentPropsWithoutRef<"h2">) => (
    <h2 className="mb-1.5 mt-3 text-sm font-semibold text-slate-900 first:mt-0" {...props} />
  ),
  h2: (props: React.ComponentPropsWithoutRef<"h2">) => (
    <h2 className="mb-1.5 mt-3 text-sm font-semibold text-slate-900 first:mt-0" {...props} />
  ),
  h3: (props: React.ComponentPropsWithoutRef<"h3">) => (
    <h3 className="mb-1 mt-3 text-sm font-semibold text-slate-800 first:mt-0" {...props} />
  ),
  p: (props: React.ComponentPropsWithoutRef<"p">) => (
    <p className="mb-2 text-sm leading-relaxed text-slate-700 last:mb-0" {...props} />
  ),
  ul: (props: React.ComponentPropsWithoutRef<"ul">) => (
    <ul className="mb-2 list-disc space-y-0.5 pl-5 text-sm leading-relaxed text-slate-700" {...props} />
  ),
  ol: (props: React.ComponentPropsWithoutRef<"ol">) => (
    <ol className="mb-2 list-decimal space-y-0.5 pl-5 text-sm leading-relaxed text-slate-700" {...props} />
  ),
  strong: (props: React.ComponentPropsWithoutRef<"strong">) => (
    <strong className="font-semibold text-slate-900" {...props} />
  ),
};

const fmt = new Intl.NumberFormat("ru-RU");

const RENT_SOURCE_LABEL: Record<string, string> = {
  reference_table: "справочная таблица по району",
  user_override: "введено вручную",
  distance_estimate: "оценка по удалённости от центра",
  citywide_default: "средняя по городу (город вне справочника)",
};

export function ResultsPanel({ data }: { data: AnalyzeResponse }) {
  const m = data.metrics;
  const ratedCompetitors = data.points
    .filter((p) => p.category === "competitor" && p.rating)
    .sort((a, b) => (b.review_count ?? 0) - (a.review_count ?? 0))
    .slice(0, 5);

  return (
    <div className="flex cursor-default flex-col gap-4">
      {data.data_quality.warnings.length > 0 && (
        <div className="border border-amber-300 bg-amber-50 p-3 text-[12px] leading-snug text-amber-900">
          {data.data_quality.warnings.map((w, i) => (
            <div key={i} className={i > 0 ? "mt-1.5" : undefined}>
              {w}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-2 gap-px border border-slate-200 bg-slate-200">
        <MetricCard
          label="Население в радиусе"
          value={`${fmt.format(m.population_estimate)} чел.`}
          hint={`${m.residential_buildings_count} жилых зданий`}
          score={m.footfall_score}
          scoreCaption="потенциальный поток, больше = лучше"
        />
        <MetricCard
          label="Офисная аудитория"
          value={`${fmt.format(m.office_audience_estimate)} чел.`}
          hint={`${m.office_buildings_count} офисных зданий`}
        />
        <MetricCard
          label="Конкуренты"
          value={`${m.competitors_count}`}
          hint={`${m.competitors_density_per_km2.toFixed(1)} на км²`}
          score={m.competition_score}
          scoreCaption="низкая конкуренция, больше = лучше"
        />
        <MetricCard
          label="Доступность"
          value={`${m.transit_stops_count} остановок`}
          hint={`${fmt.format(Math.round(m.road_length_m))} м дорог/пешеходных путей`}
          score={m.accessibility_score}
          scoreCaption="транспорт/пешеходы, больше = лучше"
        />
        <MetricCard
          label="Аренда"
          value={`${fmt.format(m.rent_per_m2_month)} ₽/м²/мес`}
          hint={RENT_SOURCE_LABEL[m.rent_source]}
          score={m.affordability_score}
          scoreCaption="доступность по цене, больше = дешевле"
        />
        <MetricCard
          label="Расходы на запуск"
          value={`${fmt.format(m.estimated_startup_cost)} ₽`}
          hint={`площадь ${m.typical_area_m2} м² (${
            m.area_source === "user_provided" ? "введена вручную" : "типичная для бизнеса"
          }), ${m.has_renovation ? "с отделкой" : "без отделки"}, аренда ${fmt.format(m.estimated_monthly_rent)} ₽/мес`}
        />
        {m.cadastral_objects_count !== null && (
          <MetricCard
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
        <div className="border border-slate-200 p-4">
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Заметные конкуренты рядом
          </h3>
          <ul className="divide-y divide-slate-100">
            {ratedCompetitors.map((c, i) => (
              <li key={i} className="flex items-center justify-between gap-3 py-1.5 text-[13px] text-slate-700">
                <span className="truncate">{c.name}</span>
                <span className="shrink-0 whitespace-nowrap tabular-nums text-slate-500">
                  {c.rating}★ · {c.review_count ?? 0}
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-[11px] leading-snug text-slate-400">
            Рейтинг и отзывы из 2ГИС — не финансовые показатели, выручка/прибыль конкурентов нигде не публикуются.
          </p>
        </div>
      )}

      <div className="border border-slate-200 p-4">
        <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-slate-500">AI-резюме локации</h3>
        <ReactMarkdown components={markdownComponents}>{data.llm_summary}</ReactMarkdown>
      </div>
    </div>
  );
}
