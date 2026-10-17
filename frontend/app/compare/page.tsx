"use client";

import { useEffect, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { BusinessParamsForm } from "@/components/BusinessParamsForm";
import { ComparisonMapView } from "@/components/ComparisonMapView";
import { ComparisonResults } from "@/components/ComparisonResults";
import { PointsList } from "@/components/PointsList";
import { ScoringProfileEditor } from "@/components/ScoringProfileEditor";
import { Sidebar } from "@/components/Sidebar";
import { TopBar } from "@/components/TopBar";
import { createComparison, fetchBusinessTypes } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";
import { useCandidatePoints } from "@/lib/useCandidatePoints";
import type { BusinessType } from "@/lib/types";

export default function ComparePage() {
  const { user, checked, logout } = useRequireAuth();
  const [businessTypes, setBusinessTypes] = useState<BusinessType[]>([]);
  const [businessType, setBusinessType] = useState("coffee");
  const [customBusinessLabel, setCustomBusinessLabel] = useState("");
  const [radiusM, setRadiusM] = useState(500);
  const [rentableArea, setRentableArea] = useState("");
  const [rentOverride, setRentOverride] = useState("");
  const [hasRenovation, setHasRenovation] = useState(false);
  const [profileId, setProfileId] = useState<number | null>(null);
  const [comparisonId, setComparisonId] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { points, addPoint, removePoint, changeLabel, reset: resetPoints } = useCandidatePoints();

  useEffect(() => {
    fetchBusinessTypes()
      .then((types) => {
        setBusinessTypes(types);
        if (types.length > 0) setBusinessType(types[0].key);
      })
      .catch((e) => setError(e.message));
  }, []);

  async function handleCompare() {
    if (points.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await createComparison({
        business_type: businessType,
        custom_business_label: customBusinessLabel.trim() || null,
        radius_m: radiusM,
        rentable_area_m2: rentableArea ? Number(rentableArea) : null,
        has_renovation: hasRenovation,
        rent_override_per_m2: rentOverride ? Number(rentOverride) : null,
        profile_id: profileId,
        points: points.map(({ lat, lng, label }) => ({ lat, lng, label })),
      });
      setComparisonId(res.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSubmitting(false);
    }
  }

  function handleNewComparison() {
    setComparisonId(null);
    resetPoints();
  }

  if (!checked) return null;
  if (!user) return null;

  return (
    <div className="flex h-screen bg-background">
      <Sidebar active="compare" />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title="Сравнение точек"
          subtitle="Кликните на карту несколько раз, чтобы накопить точки для сравнения"
          user={user}
          onLogout={logout}
        />

        {comparisonId ? (
          <div className="flex-1 overflow-y-auto p-4">
            <div className="mx-auto flex max-w-5xl flex-col gap-4">
              <button
                onClick={handleNewComparison}
                className="flex cursor-pointer items-center gap-1.5 self-start rounded-lg border border-border px-3 py-1.5 text-[13px] font-medium text-text-primary hover:border-accent hover:text-accent"
              >
                <ArrowLeft size={14} />
                Новое сравнение
              </button>
              <ComparisonResults comparisonId={comparisonId} />
            </div>
          </div>
        ) : (
          <div className="grid flex-1 grid-cols-1 gap-4 overflow-hidden p-4 md:grid-cols-[380px_1fr]">
            <div className="flex flex-col gap-4 overflow-y-auto">
              <BusinessParamsForm
                businessTypes={businessTypes}
                businessType={businessType}
                onBusinessTypeChange={setBusinessType}
                customBusinessLabel={customBusinessLabel}
                onCustomBusinessLabelChange={setCustomBusinessLabel}
                radiusM={radiusM}
                onRadiusChange={setRadiusM}
                radiusLabel="Радиус анализа (общий для всех точек)"
                rentableArea={rentableArea}
                onRentableAreaChange={setRentableArea}
                hasRenovation={hasRenovation}
                onHasRenovationChange={setHasRenovation}
                rentOverride={rentOverride}
                onRentOverrideChange={setRentOverride}
              />

              <ScoringProfileEditor selectedProfileId={profileId} onSelectProfileId={setProfileId} />

              <PointsList
                points={points}
                onLabelChange={changeLabel}
                onRemovePoint={removePoint}
                emptyHint="Кликните на карту, чтобы добавить первую точку"
              />

              {error && (
                <div className="rounded-xl border border-danger/30 bg-danger-bg px-3 py-2.5 text-[13px] text-danger">
                  {error}
                </div>
              )}

              <button
                onClick={handleCompare}
                disabled={points.length === 0 || submitting}
                className="cursor-pointer rounded-lg bg-accent px-4 py-2.5 text-[13px] font-medium text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-surface-muted disabled:text-text-secondary"
              >
                {submitting
                  ? "Запускаем сравнение…"
                  : points.length === 0
                    ? "Отметьте точки на карте"
                    : `Сравнить ${points.length} точек`}
              </button>
            </div>

            <div className="min-h-[300px]">
              <ComparisonMapView points={points} radiusM={radiusM} onMapClick={addPoint} onRemovePoint={removePoint} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
