import { T } from "@/lib/texts";

export default function Loading() {
  return (
    <div className="pubwrap" aria-busy="true">
      <div className="pub">
        <span className="sr-only">{T.wizard.loading}</span>
        <div className="skel" style={{ height: 340, borderRadius: 14, marginBottom: 20 }} />
        <div className="skel" style={{ width: 320, height: 30, marginBottom: 10 }} />
        <div className="skel" style={{ width: 200, height: 16 }} />
      </div>
    </div>
  );
}
