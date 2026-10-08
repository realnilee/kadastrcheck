"use client";

import { useEffect, useRef, useState } from "react";
import type { GeocodeResult } from "@/lib/types";
import { fieldLabelClass, inputClass } from "./ControlPanel";

interface Props {
  onSelect: (lat: number, lng: number, label: string) => void;
}

export function AddressSearch({ onSelect }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GeocodeResult[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const skipNextSearchRef = useRef(false);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (skipNextSearchRef.current) {
      skipNextSearchRef.current = false;
      return;
    }
    if (query.trim().length < 3) {
      setResults([]);
      return;
    }
    debounceRef.current = setTimeout(async () => {
      setLoading(true);
      try {
        const url = new URL("https://nominatim.openstreetmap.org/search");
        url.searchParams.set("q", query);
        url.searchParams.set("format", "json");
        url.searchParams.set("limit", "5");
        url.searchParams.set("accept-language", "ru");
        const res = await fetch(url.toString());
        const data: GeocodeResult[] = await res.json();
        setResults(data);
        setOpen(true);
      } catch {
        setResults([]);
      } finally {
        setLoading(false);
      }
    }, 500);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [query]);

  function handlePick(r: GeocodeResult) {
    onSelect(parseFloat(r.lat), parseFloat(r.lon), r.display_name);
    skipNextSearchRef.current = true;
    setQuery(r.display_name);
    setResults([]);
    setOpen(false);
  }

  return (
    <div className="relative">
      <label className={fieldLabelClass}>Поиск адреса</label>
      <div className="relative">
        <input
          type="text"
          placeholder="напр. Москва, Тверская 1"
          className={inputClass}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results.length > 0 && setOpen(true)}
        />
        {loading && (
          <span
            className="absolute right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 animate-spin rounded-full border-[1.5px] border-slate-300 border-t-slate-600"
            aria-hidden="true"
          />
        )}
      </div>
      {open && results.length > 0 && (
        <ul className="absolute z-[1100] mt-px max-h-60 w-full overflow-y-auto border border-slate-300 bg-white">
          {results.map((r, i) => (
            <li
              key={i}
              className="cursor-pointer border-b border-slate-100 px-3 py-2 text-[13px] text-slate-700 last:border-b-0 hover:bg-slate-50"
              onClick={() => handlePick(r)}
            >
              {r.display_name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
