import Link from "next/link";
import { MapStub, type MapPin } from "@/components/MapStub";
import { ObjectsTable } from "@/components/ObjectsTable";
import { PixelBars } from "@/components/PixelBars";
import { getCurrentUser, getDashboard, getObjects } from "@/lib/api";
import type { CssVars } from "@/lib/css";
import { T } from "@/lib/texts";
import type { PropertyObject } from "@/lib/types";

const t = T.objects;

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

function mapPins(objects: PropertyObject[]): MapPin[] {
  // Позиции схематичные: настоящие координаты придут вместе с картой
  const spots = [
    { left: 15, top: 68 },
    { left: 50, top: 50 },
    { left: 78, top: 26 },
    { left: 78, top: 76 },
  ];
  const short: Record<string, string> = {
    "office-tverskaya": "Офис",
    "hotel-sosnovy-bor": "«Сосновый бор»",
    "flat-spb-78": "3-комн.",
    "house-12": "Дом",
  };
  return objects.slice(0, spots.length).map((o, i) => ({
    label: `${short[o.id] ?? o.title} · ${o.readiness}`,
    good: o.readiness >= 60,
    ...spots[i],
  }));
}

export default async function ObjectsPage() {
  const [user, objects, d] = await Promise.all([getCurrentUser(), getObjects(), getDashboard()]);

  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">{t.crumb}</div>
          <h1>
            {t.greeting}, {user.firstName}
          </h1>
          <p className="mut">{t.hint}</p>
        </div>
        <div className="tools">
          <div className="search">
            {t.search} <kbd>⌘K</kbd>
          </div>
          <div className="ib">🔔</div>
          <Link className="btn pri" href="/new">
            {t.add}
          </Link>
        </div>
      </div>

      <div className="grid g4">
        <div className="card kpi">
          <div className="l">{t.kpi.objects}</div>
          <b>{d.objectsInWork}</b>
          <div className="d">
            <i>{d.objectsDelta}</i> {t.kpi.objectsDelta}
          </div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.leads}</div>
          <span className="dial" style={{ "--p": "55%" } as CssVars}>
            ✉
          </span>
          <b>{d.leadsWeek}</b>
          <div className="d">
            <i>{d.leadsDelta}</i> {t.kpi.leadsDelta}
          </div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.readiness}</div>
          <span className="dial" style={{ "--p": `${d.avgReadiness}%` } as CssVars}>
            ◎
          </span>
          <b>
            {d.avgReadiness} <small>{t.kpi.readinessOf}</small>
          </b>
          <div className="d">
            <i className="r">{d.gapsCount}</i> {t.kpi.gaps}
          </div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.views}</div>
          <b>{d.views}</b>
          <div className="d">
            <i>{d.viewsDelta}</i> {t.kpi.viewsDelta}
          </div>
        </div>
      </div>

      <div className="r2">
        <div className="card">
          <div className="hd">
            {t.leadsByDay}
            <div className="seg">
              <span>{t.periods.d7}</span>
              <span className="on">{t.periods.d30}</span>
              <span>{t.periods.m3}</span>
            </div>
          </div>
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
            <div className="seg">
              <span className="on">{t.periods.d30}</span>
              <span>{t.periods.m3}</span>
            </div>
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
        <ObjectsTable demo={objects} />
      </div>

      <div className="m2">
        <div className="card deep">
          <div className="hd">
            {t.map.title}
            <div className="seg">
              <span className="on">{t.map.all}</span>
              <span>{t.map.gaps}</span>
            </div>
          </div>
          <MapStub pins={mapPins(objects)} />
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
