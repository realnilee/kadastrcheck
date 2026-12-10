"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

export interface GeoPin {
  id: string;
  label: string;
  lat: number;
  lng: number;
  good: boolean;
  href: string;
}

/** Настоящая карта (Leaflet + OpenStreetMap) с метками объектов. Тайлы грузятся с tile.openstreetmap.org. */
/**
 * attribution=false — подпись не рисуется поверх карты; тогда страница обязана показать
 * «© OpenStreetMap» рядом с картой сама (условие лицензии OSM), см. MapStub.
 */
export default function RealMap({ pins, maxZoom = 12, label = "Карта объектов", attribution = true }: { pins: GeoPin[]; maxZoom?: number; label?: string; attribution?: boolean }) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!box.current || !pins.length) return;
    const map = L.map(box.current, { zoomControl: true, attributionControl: attribution, scrollWheelZoom: false });
    // Подпись Leaflet без флажка (по умолчанию в префиксе стоит флаг); ссылка на OpenStreetMap остаётся — её требует лицензия
    if (attribution) map.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noreferrer">Leaflet</a>');
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>',
    }).addTo(map);
    for (const p of pins) {
      const icon = L.divIcon({
        className: "geo-pin",
        html: `<i class="${p.good ? "g" : ""}"></i>`,
        iconSize: [18, 18],
        iconAnchor: [9, 9],
      });
      const m = L.marker([p.lat, p.lng], { icon, title: p.label, alt: p.label, keyboard: true }).addTo(map);
      const a = document.createElement("a");
      a.href = p.href;
      a.textContent = p.label;
      m.bindPopup(a);
    }
    map.fitBounds(L.latLngBounds(pins.map((p) => [p.lat, p.lng] as [number, number])), { padding: [40, 40], maxZoom });
    return () => {
      map.remove();
    };
  }, [pins, maxZoom, attribution]);

  return <div ref={box} className="realmap" role="region" aria-label={label} />;
}
