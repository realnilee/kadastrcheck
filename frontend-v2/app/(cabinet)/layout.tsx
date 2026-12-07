import { Sidebar } from "@/components/Sidebar";
import { getCurrentUser, getDashboard } from "@/lib/api";
import { T } from "@/lib/texts";

export default async function CabinetLayout({ children }: { children: React.ReactNode }) {
  const [user, dashboard] = await Promise.all([getCurrentUser(), getDashboard()]);
  return (
    <>
      <div className="app">
        <Sidebar user={user} newLeads={dashboard.newLeads} />
        <main className="main">{children}</main>
      </div>
      <div className="note">{T.mockNote}</div>
    </>
  );
}
