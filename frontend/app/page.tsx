"use client";

import { useEffect, useState } from "react";
import { MapView } from "@/components/MapView";
import { ControlPanel } from "@/components/ControlPanel";
import { ResultsPanel } from "@/components/ResultsPanel";
import { AnalysisProgress } from "@/components/AnalysisProgress";
import { Sidebar } from "@/components/Sidebar";
import { TopBar } from "@/components/TopBar";
import { analyzeLocation, fetchBusinessTypes } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";
import type { AnalyzeResponse, BusinessType } from "@/lib/types";

export default function Home() {
  const { user, checked, logout } = useRequireAuth();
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

  if (!checked) return null;
  if (!user) return null;

  return (
    <div className="flex h-screen bg-background">
      <Sidebar active="single" />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title="Оценка локации для офлайн-бизнеса"
          subtitle="Кликните на карту или найдите адрес, чтобы начать"
          user={user}
          onLogout={logout}
        />

        <div className="grid flex-1 grid-cols-1 gap-4 overflow-hidden p-4 md:grid-cols-[380px_1fr]">
          <div className="flex flex-col gap-4 overflow-y-auto">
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
              <div className="rounded-xl border border-danger/30 bg-danger-bg px-3 py-2.5 text-[13px] text-danger">
                {error}
              </div>
            )}

            {result && !loading && <ResultsPanel data={result} />}
          </div>

          <div className="min-h-[300px]">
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
    </div>
  );
}
