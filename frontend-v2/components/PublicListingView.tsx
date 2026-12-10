"use client";

import Link from "next/link";
import { ViewTracker } from "@/components/ViewTracker";
import { ChatWidget } from "@/components/ChatWidget";
import { IsoScene } from "@/components/IsoScene";
import { LeadForm } from "@/components/LeadForm";
import { PublicMap } from "@/components/PublicMap";
import { StaticMap } from "@/components/StaticMap";
import { T } from "@/lib/texts";
import type { PublicListing } from "@/lib/types";
import { objectPath } from "@/lib/paths";

const p = T.pub;
// Компонент работает и на сервере, и внутри клиентского LiveListing, поэтому читаем переменную напрямую
const live = Boolean(process.env.NEXT_PUBLIC_API_BASE_URL);


/** Публичная страница объекта: её видит покупатель без входа в кабинет. */
export function PublicListingView({ listing, photos }: { listing: PublicListing; photos?: string[] }) {
  return (
    <div className="pubwrap">
      <main className="pub" id="content">
        <div className="pubbar">
          <div className="logo" style={{ padding: 0 }}>
            <i>К</i>
            {T.brand}
          </div>
          <Link className="btn sm" href={objectPath(listing.objectId)}>
            {p.back}
          </Link>
        </div>

        <div className="gal">
          <div className="ph">
            {photos?.[0] ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={photos[0]} alt={listing.headline} />
            ) : (
              <IsoScene
                unit={26}
                ox={300}
                oy={120}
                n={5}
                viewBox="0 0 600 350"
                preserveAspectRatio="xMidYMid slice"
                style={{ background: "radial-gradient(circle at 50% 40%,#2a2d32,#0b0b0c)" }}
              />
            )}
          </div>
          {[photos?.[1], photos?.[2]].map((src, i) => (
            <div className="ph" key={i}>
              {src ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={src} alt={`${listing.headline}, фото ${i + 2}`} />
              ) : i === 0 ? (
                p.photo2
              ) : (
                p.plan
              )}
            </div>
          ))}
        </div>

        <div className="lay">
          <div>
            <div className="row" style={{ gap: 8, marginBottom: 8 }}>
              {listing.chips.map((c) => (
                <span key={c.label} className={`chip ${c.tone}`}>
                  {c.label}
                </span>
              ))}
            </div>
            <h1 style={{ fontSize: 28 }}>{listing.headline}</h1>
            <p className="mut">{listing.address}</p>

            <div className="facts">
              {listing.facts.map((f) => (
                <div key={f.label}>
                  <b>{f.value}</b>
                  <span>{f.label}</span>
                </div>
              ))}
            </div>

            <div className="card" style={{ marginBottom: 12 }}>
              <h2>{p.about}</h2>
              <p>{listing.about}</p>
              {listing.advantages.length ? (
                <>
                  <h3 style={{ marginTop: 14 }}>{p.advantages}</h3>
                  <ul className="mut" style={{ margin: 0, paddingLeft: 18 }}>
                    {listing.advantages.map((a) => (
                      <li key={a}>{a}</li>
                    ))}
                  </ul>
                </>
              ) : null}
            </div>

            <div className="card" style={{ marginBottom: 12 }}>
              <h2>{p.mustKnow}</h2>
              <p className="mut small">{p.mustKnowNote}</p>
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {listing.mustKnow.map((m) => (
                  <li key={m}>{m}</li>
                ))}
              </ul>
            </div>

            <div className="card deep">
              <h2>{p.location}</h2>
              {listing.lat != null && listing.lng != null ? (
                <PublicMap lat={listing.lat} lng={listing.lng} label={listing.address || listing.headline} />
              ) : (
                <StaticMap pins={listing.pins} />
              )}
            </div>
          </div>

          <aside className="lead card">
            <div className="price">{listing.priceLabel}</div>
            <p className="mut small">{listing.pricePerUnit}</p>
            <LeadForm objectId={listing.objectId} />
          </aside>
        </div>
      </main>

      <ChatWidget objectId={listing.objectId} greeting={listing.chat.greeting} quick={listing.chat.quick} />
      <ViewTracker objectId={listing.objectId} />
      {live ? null : (
        <div className="note" style={{ left: 14, right: "auto" }}>
          {p.note}
        </div>
      )}
    </div>
  );
}
