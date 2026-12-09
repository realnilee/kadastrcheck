import { IsoScene } from "@/components/IsoScene";
import { LoginForm } from "@/components/LoginForm";
import { T } from "@/lib/texts";

export default function LoginPage() {
  return (
    <div className="login">
      <section className="hero">
        <div className="logo" style={{ padding: 0 }}>
          <i>К</i>
          {T.brand}
        </div>
        <div>
          <h1>{T.login.title}</h1>
          <p>{T.login.lead}</p>
          <IsoScene />
          <div className="feat">
            {T.login.features.map((f) => (
              <div key={f}>{f}</div>
            ))}
          </div>
        </div>
        <span className="small mut">{T.login.versionNote}</span>
      </section>
      <main className="form" id="content">
        <div className="box">
          <LoginForm />
        </div>
      </main>
    </div>
  );
}
