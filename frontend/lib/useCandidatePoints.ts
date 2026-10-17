"use client";

import { useEffect, useRef, useState } from "react";
import { reverseGeocode, reverseGeocodeSequential } from "./geo";
import type { CandidatePoint } from "./types";

function makePointId(): string {
  return typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
}

/** Общее управление списком точек — для ручного добавления кликом по карте
 * ("Сравнение точек") и для точек, пришедших из автоподбора по району. Каждая
 * новая точка сразу получает адрес через обратный геокодинг (см. lib/geo.ts). */
export function useCandidatePoints() {
  const [points, setPoints] = useState<CandidatePoint[]>([]);
  // Если пользователь перегенерирует точки до того, как предыдущая пакетная geocode-
  // последовательность (до ~40 точек × 1.1с) закончилась, или уходит со страницы —
  // останавливаем старую, а не даём двум последовательностям идти параллельно (риск
  // превысить лимит частоты запросов общего для всех пользователей Nominatim).
  const geocodeGenerationRef = useRef(0);

  useEffect(() => {
    return () => {
      geocodeGenerationRef.current += 1;
    };
  }, []);

  function updateAddress(id: string, address: string | null) {
    setPoints((prev) => prev.map((p) => (p.id === id ? { ...p, address } : p)));
  }

  function addPoint(lat: number, lng: number) {
    const id = makePointId();
    setPoints((prev) => [...prev, { id, lat, lng, label: `Точка ${prev.length + 1}` }]);
    reverseGeocode({ lat, lng })
      .then((address) => updateAddress(id, address))
      .catch(() => updateAddress(id, null));
  }

  /** Заменяет весь список сгенерированными точками (без адреса — lat/lng), запускает
   * последовательный (не параллельный — см. geo.ts) обратный геокодинг для всех сразу. */
  function setGeneratedPoints(generated: { lat: number; lng: number }[]) {
    const myGeneration = ++geocodeGenerationRef.current;
    const withIds: CandidatePoint[] = generated.map((p, i) => ({
      id: makePointId(),
      lat: p.lat,
      lng: p.lng,
      label: `Точка ${i + 1}`,
    }));
    setPoints(withIds);
    reverseGeocodeSequential(withIds, updateAddress, () => geocodeGenerationRef.current === myGeneration);
  }

  function removePoint(index: number) {
    setPoints((prev) => prev.filter((_, i) => i !== index));
  }

  function changeLabel(index: number, label: string) {
    setPoints((prev) => prev.map((p, i) => (i === index ? { ...p, label } : p)));
  }

  function reset() {
    setPoints([]);
  }

  return { points, addPoint, setGeneratedPoints, removePoint, changeLabel, reset };
}
