import { ReportPending } from "@/components/ReportPending";
import { ReportView } from "@/components/ReportView";
import { StoredReport } from "@/components/StoredReport";
import { getObject, getReport } from "@/lib/api";
import { T } from "@/lib/texts";

export default async function ReportPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const object = await getObject(id);

  // Не демо-объект: возможно, он добавлен в мастере и лежит в браузере
  if (!object) return <StoredReport id={id} />;

  const report = await getReport(id);
  if (!report) {
    return <ReportPending title={object.title} text={`${T.report.demoMissingTitle}. ${T.report.demoMissingText}`} />;
  }
  return <ReportView object={object} report={report} />;
}
