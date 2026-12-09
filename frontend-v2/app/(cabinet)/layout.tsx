import { AuthGate } from "@/components/AuthGate";
import { CommandPalette } from "@/components/CommandPalette";
import { Sidebar } from "@/components/Sidebar";
import { getCurrentUser, getDashboard, getLeads, getObjects, getPublicPageIds, isLive } from "@/lib/api";
import { CabinetProvider } from "@/lib/cabinet";
import { T } from "@/lib/texts";

export default async function CabinetLayout({ children }: { children: React.ReactNode }) {
  const [user, dashboard, objects, leads, pageIds] = await Promise.all([
    getCurrentUser(),
    getDashboard(),
    getObjects(),
    getLeads(),
    getPublicPageIds(),
  ]);
  return (
    <CabinetProvider value={{ user, dashboard, objects, leads, pageIds }}>
      <AuthGate>
        <a className="skip" href="#content">
          {T.ux.skip}
        </a>
        <div className="app">
          <Sidebar />
          <main className="main" id="content" tabIndex={-1}>
            {children}
          </main>
        </div>
        <CommandPalette />
      </AuthGate>
      {isLive ? null : <div className="note">{T.mockNote}</div>}
    </CabinetProvider>
  );
}
