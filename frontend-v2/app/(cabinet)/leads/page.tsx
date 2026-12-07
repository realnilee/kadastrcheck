import type { Metadata } from "next";
import { LeadsScreen } from "@/components/LeadsScreen";
import { TopTools } from "@/components/TopTools";
import { getChatQuestions, getDashboard, getObjects } from "@/lib/api";
import { T } from "@/lib/texts";

const t = T.leads;

export const metadata: Metadata = { title: "Заявки" };

export default async function LeadsPage() {
  const [objects, questions, dashboard] = await Promise.all([
    getObjects(),
    getChatQuestions(),
    getDashboard(),
  ]);
  const titles = Object.fromEntries(objects.map((o) => [o.id, o.shortTitle]));

  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">{t.crumb}</div>
          <h1>{t.title}</h1>
          <p className="mut">{t.hint}</p>
        </div>
        <TopTools />
      </div>
      <LeadsScreen titles={titles} questions={questions} weekDelta={dashboard.leadsDelta} />
    </>
  );
}
