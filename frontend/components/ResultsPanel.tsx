import type { AnalyzeResponse } from "@/lib/types";
import { MetricCard } from "./MetricCard";

const fmt = new Intl.NumberFormat("ru-RU");

const RENT_SOURCE_LABEL: Record<string, string> = {
  reference_table: "справочная таблица по району",
  user_override: "введено вручную",
  citywide_default: "средняя по городу (район не распознан)",
};

export function ResultsPanel({ data }: { data: AnalyzeResponse }) {
  const m = data.metrics;

  return (
    <div className="flex flex-col gap-4">
      {data.data_quality.warnings.length > 0 && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-800">
          {data.data_quality.warnings.map((w, i) => (
            <div key={i}>⚠ {w}</div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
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

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="mb-2 text-sm font-semibold text-slate-800">AI-резюме локации</h3>
        <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">{data.llm_summary}</p>
      </div>
    </div>
  );
}
