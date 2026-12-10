"use client";

import Link from "next/link";
import { PublicListingView } from "@/components/PublicListingView";
import { useStoredObjects } from "@/lib/storage";
import { toPropertyObject } from "@/lib/storage";
import { useHydrated } from "@/lib/local-store";
import { buildListing } from "@/lib/listing";
import { T } from "@/lib/texts";
import type { PropertyObject } from "@/lib/types";

/** Публичная страница объекта из мастера или изменённого демо-объекта: собирается из введённых фактов. */
export function LiveListing({ id, demo }: { id: string; demo: PropertyObject | null }) {
  const hydrated = useHydrated();
  const stored = useStoredObjects().find((o) => o.id === id);
  if (!hydrated) return <div className="card mut" style={{ margin: 24 }}>{T.wizard.loading}</div>;

  const object = stored ? (stored.deleted ? null : { ...toPropertyObject(stored), place: demo?.place ?? "", lat: demo?.lat, lng: demo?.lng }) : demo;
  const listing = object ? buildListing(object) : null;
  if (!listing) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
        <div className="card" style={{ maxWidth: 460 }}>
          <h1>{T.ux.publicNotReady.title}</h1>
          <p className="mut">{T.ux.publicNotReady.text}</p>
          <Link className="btn pri" href="/objects">
            {T.ux.publicNotReady.back}
          </Link>
        </div>
      </div>
    );
  }
  return <PublicListingView
      listing={listing}
      photos={object?.photos}
    />;
}
