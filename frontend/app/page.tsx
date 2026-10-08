"use client";

import { useEffect, useState } from "react";
import { MapView } from "@/components/MapView";
import { ControlPanel } from "@/components/ControlPanel";
import { ResultsPanel } from "@/components/ResultsPanel";
import { AnalysisProgress } from "@/components/AnalysisProgress";
import { analyzeLocation, fetchBusinessTypes } from "@/lib/api";
import type { AnalyzeResponse, BusinessType } from "@/lib/types";

export default function Home() {
  const [businessTypes, setBusinessTypes] = useState<BusinessType[]>([]);
  const [businessType, setBusinessType] = useState("coffee");
  const [customBusinessLabel, setCustomBusinessLabel] = useState("");
  const [radiusM, setRadiusM] = useState(500);
  const [rentOverride, setRentOverride] = useState("");
  const [rentableArea, setRentableArea] = useState("");
  const [hasRenovation, setHasRenovation] = useState(false);
  const [point, setPoint] = useState<{ lat: number; lng: number } | null>(null);
  const [mapZoomToken, setMapZoomToken] = useState(0);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchBusinessTypes()
      .then((types) => {
        setBusinessTypes(types);
        if (types.length > 0) setBusinessType(types[0].key);
      })
      .catch((e) => setError(e.message));
  }, []);

  function handleAddressSelect(lat: number, lng: number) {
    setPoint({ lat, lng });
    setMapZoomToken((t) => t + 1);
  }

  async function handleAnalyze() {
    if (!point) return;
    setLoading(true);
    setError(null);
    try {
      const res = await analyzeLocation({
        lat: point.lat,
        lng: point.lng,
        radius_m: radiusM,
        business_type: businessType,
        custom_business_label: customBusinessLabel.trim() || null,
        rent_override_per_m2: rentOverride ? Number(rentOverride) : null,
        rentable_area_m2: rentableArea ? Number(rentableArea) : null,
        has_renovation: hasRenovation,
      });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex h-screen flex-col bg-white">
      <header className="flex items-center gap-3 border-b border-slate-200 px-6 py-4">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center bg-slate-900 text-[13px] font-semibold text-white">
          Л
        </div>
        <div className="min-w-0">
          <h1 className="text-[15px] font-semibold leading-none tracking-tight text-slate-900">
            Оценка локации для офлайн-бизнеса
          </h1>
          <p className="mt-1 text-[13px] leading-none text-slate-500">
            Кликните на карту или найдите адрес, чтобы начать
          </p>
        </div>
      </header>

      <div className="grid flex-1 grid-cols-1 gap-px overflow-hidden bg-slate-200 md:grid-cols-[380px_1fr]">
        <div className="flex flex-col gap-4 overflow-y-auto bg-white p-5">
          <ControlPanel
            businessTypes={businessTypes}
            businessType={businessType}
            onBusinessTypeChange={setBusinessType}
            customBusinessLabel={customBusinessLabel}
            onCustomBusinessLabelChange={setCustomBusinessLabel}
            radiusM={radiusM}
            onRadiusChange={setRadiusM}
            rentOverride={rentOverride}
            onRentOverrideChange={setRentOverride}
            rentableArea={rentableArea}
            onRentableAreaChange={setRentableArea}
            hasRenovation={hasRenovation}
            onHasRenovationChange={setHasRenovation}
            hasPoint={!!point}
            loading={loading}
            onAnalyze={handleAnalyze}
            onAddressSelect={handleAddressSelect}
          />

          {loading && <AnalysisProgress />}

          {error && (
            <div className="border border-rose-200 bg-rose-50 px-3 py-2.5 text-[13px] text-rose-700">{error}</div>
          )}

          {result && !loading && <ResultsPanel data={result} />}
        </div>

        <div className="min-h-[300px] bg-white p-5">
          <MapView
            point={point}
            radiusM={radiusM}
            points={result?.points ?? []}
            onMapClick={(lat, lng) => setPoint({ lat, lng })}
            flyToToken={mapZoomToken}
          />
        </div>
      </div>
    </div>
  );
}
