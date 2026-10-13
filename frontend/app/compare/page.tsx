"use client";

import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { BusinessParamsForm } from "@/components/BusinessParamsForm";
import { ComparisonMapView } from "@/components/ComparisonMapView";
import { ComparisonResults } from "@/components/ComparisonResults";
import { PointsList } from "@/components/PointsList";
import { Section } from "@/components/ControlPanel";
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
    <div className="flex h-screen flex-col bg-white">
      <AppHeader
        title="Сравнение точек"
        subtitle="Кликните на карту несколько раз, чтобы накопить точки для сравнения"
        active="compare"
        user={user}
        onLogout={logout}
      />

      {comparisonId ? (
        <div className="flex-1 overflow-y-auto bg-white p-5">
          <div className="mx-auto flex max-w-5xl flex-col gap-4">
            <button
              onClick={handleNewComparison}
              className="cursor-pointer self-start border border-slate-300 px-3 py-1.5 text-[13px] font-medium text-slate-700 hover:border-slate-900 hover:text-slate-900"
            >
              ← Новое сравнение
            </button>
            <ComparisonResults comparisonId={comparisonId} />
          </div>
        </div>
      ) : (
        <div className="grid flex-1 grid-cols-1 gap-px overflow-hidden bg-slate-200 md:grid-cols-[380px_1fr]">
          <div className="flex flex-col gap-4 overflow-y-auto bg-white p-5">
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
              profileId={profileId}
              onProfileIdChange={setProfileId}
            />

            <Section>
              <PointsList
                points={points}
                onLabelChange={changeLabel}
                onRemovePoint={removePoint}
                emptyHint="Кликните на карту, чтобы добавить первую точку"
              />
            </Section>

            {error && (
              <div className="border border-rose-200 bg-rose-50 px-3 py-2.5 text-[13px] text-rose-700">{error}</div>
            )}

            <button
              onClick={handleCompare}
              disabled={points.length === 0 || submitting}
              className="cursor-pointer bg-slate-900 px-4 py-2.5 text-[13px] font-medium text-white transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
            >
              {submitting
                ? "Запускаем сравнение…"
                : points.length === 0
                  ? "Отметьте точки на карте"
                  : `Сравнить ${points.length} точек`}
            </button>
          </div>

          <div className="min-h-[300px] bg-white p-5">
            <ComparisonMapView points={points} radiusM={radiusM} onMapClick={addPoint} onRemovePoint={removePoint} />
          </div>
        </div>
      )}
    </div>
  );
}
