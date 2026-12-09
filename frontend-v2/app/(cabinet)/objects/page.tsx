import type { Metadata } from "next";
import { MapStub } from "@/components/MapStub";
import { ObjectsKpis } from "@/components/ObjectsKpis";
import { ObjectsTable } from "@/components/ObjectsTable";
import { PixelBars } from "@/components/PixelBars";
import { TopTools } from "@/components/TopTools";
import { Greeting } from "@/components/Greeting";
import { getDashboard } from "@/lib/api";
import { T } from "@/lib/texts";

const t = T.objects;

export const metadata: Metadata = { title: "Мои объекты" };

/** Конический градиент для кольцевой диаграммы источников. */
function donutGradient(sources: { share: number; color: string }[]): string {
  let from = 0;
  const parts = sources.map((s) => {
    const part = `${s.color} ${from}% ${from + s.share}%`;
    from += s.share;
    return part;
  });
  return `conic-gradient(${parts.join(",")})`;
}

export default async function ObjectsPage() {
  const d = await getDashboard();

  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">{t.crumb}</div>
          <Greeting />
          <p className="mut">{t.hint}</p>
        </div>
        <TopTools add={{ label: t.add, href: "/new" }} />
      </div>

      <ObjectsKpis />

      <div className="r2">
        <div className="card">
          <div className="hd">
            {t.leadsByDay}
            <span className="chip">{T.ux.objects.periodLabel}</span>
          </div>
          <div style={{ height: 34 }} />
          <PixelBars
            values={d.leadsByDay.values}
            labels={d.leadsByDay.labels}
            hot={d.leadsByDay.hotIndex}
            rows={22}
            height={172}
            unit={5}
            tipLabel={t.leadsTip}
            style={{ padding: "20px 8px 0" }}
          />
          <div style={{ height: 22 }} />
        </div>
        <div className="card">
          <div className="hd">
            {t.sources}
            <span className="chip">{T.ux.objects.periodLabel}</span>
          </div>
          <div className="row" style={{ flexWrap: "nowrap", gap: 16 }}>
            <div className="donut" style={{ background: donutGradient(d.sources) }}>
              <div>
                <span>
                  <b>{d.sourcesTotal}</b>
                  {t.sourcesUnit}
                </span>
              </div>
            </div>
            <div className="leg">
              {d.sources.map((s) => (
                <div key={s.label}>
                  <span>
                    <i style={{ background: s.color }} />
                    {s.label}
                  </span>
                  {s.share}%
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 12, padding: 8 }}>
        <ObjectsTable />
      </div>

      <div className="m2">
        <div className="card deep">
          <div className="hd">
            {t.map.title}
          </div>
          <MapStub />
        </div>
        <div className="card chatc">
          <div className="hd" style={{ marginBottom: 0 }}>
            {t.chat.title}
          </div>
          <div className="u">{t.chat.user}</div>
          <div className="a">
            {t.chat.answer}
            <small>{t.chat.source}</small>
          </div>
          <div className="sug">
            {t.chat.suggestions.map((s) => (
              <span key={s}>{s}</span>
            ))}
          </div>
          <div className="inp">
            {t.chat.placeholder}
            <i>➤</i>
          </div>
        </div>
      </div>
    </>
  );
}
