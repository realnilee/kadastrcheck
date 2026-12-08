import type { Metadata } from "next";
import { LiveListing } from "@/components/LiveListing";
import { PublicListingView } from "@/components/PublicListingView";
import { getObject, getPublicListing } from "@/lib/api";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const listing = await getPublicListing(id);
  return { title: listing ? listing.headline : "Страница объекта" };
}

export default async function PublicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const listing = await getPublicListing(id);
  // Подготовленная страница (демо-офис) собирается на сервере; для остальных объектов её строит браузер из введённых фактов
  if (listing) return <PublicListingView listing={listing} />;
  return <LiveListing id={id} demo={await getObject(id)} />;
}
