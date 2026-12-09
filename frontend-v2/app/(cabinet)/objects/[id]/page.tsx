import type { Metadata } from "next";
import { ObjectPage } from "@/components/ObjectPage";
import { getObject, getReport } from "@/lib/api";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const object = await getObject(id);
  return { title: object ? `Отчёт: ${object.shortTitle}` : "Объект" };
}

export default async function ReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ObjectPage id={id} report={await getReport(id)} />;
}
