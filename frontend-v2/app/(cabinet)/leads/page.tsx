import { LeadsScreen } from "@/components/LeadsScreen";
import { getChatQuestions, getDashboard, getLeads, getObjects } from "@/lib/api";
import { T } from "@/lib/texts";

const t = T.leads;

export default async function LeadsPage() {
  const [leads, objects, questions, dashboard] = await Promise.all([
    getLeads(),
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
        <div className="tools">
          <div className="search">
            {t.search} <kbd>⌘K</kbd>
          </div>
          <div className="ib">🔔</div>
        </div>
      </div>
      <LeadsScreen demo={leads} titles={titles} questions={questions} weekDelta={dashboard.leadsDelta} />
    </>
  );
}
