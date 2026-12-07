import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PublicListingView } from "@/components/PublicListingView";
import { getPublicListing } from "@/lib/api";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const listing = await getPublicListing(id);
  return { title: listing ? `${listing.headline} · КадастрИО` : "КадастрИО" };
}

export default async function PublicPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const listing = await getPublicListing(id);
  if (!listing) notFound();
  return <PublicListingView listing={listing} />;
}
