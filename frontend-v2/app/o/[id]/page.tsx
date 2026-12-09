import type { Metadata } from "next";
import { LiveListing } from "@/components/LiveListing";
import { PublicListingView } from "@/components/PublicListingView";
import { getObject, getPublicListing, isLive } from "@/lib/api";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const listing = await getPublicListing(id);
  return { title: listing ? listing.headline : "Страница объекта" };
}

export default async function PublicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const listing = await getPublicListing(id);
  // Подготовленная страница (демо-офис) собирается на сервере; для остальных объектов её строит браузер из введённых фактов
  if (listing) return <PublicListingView listing={listing} photos={listing.photos} />;
  // С бэкендом страница есть только у опубликованных объектов, а покупатель без входа не может
  // запросить объект из кабинета — показываем «страница не готова»
  return <LiveListing id={id} demo={isLive ? null : await getObject(id)} />;
}
