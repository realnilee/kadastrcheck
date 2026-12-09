"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { FormattedInput } from "@/components/FormattedInput";
import { apiLive, apiLogin, apiRegister } from "@/lib/api-client";
import { startSession } from "@/lib/auth";
import { T } from "@/lib/texts";
import { rules } from "@/lib/validators";

type Key = "email" | "password" | "name";

/** Форма входа-заглушка: проверяет вид почты и длину пароля, а настоящая проверка будет на бэкенде. */
export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  // Без бэкенда пароль подставлен для демо; с бэкендом — нет: у настоящего кабинета свой пароль
  const [password, setPassword] = useState(apiLive ? "" : "12345678");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [shown, setShown] = useState<Record<Key, boolean>>({ email: false, password: false, name: false });

  const problems: Record<Key, string | null> = {
    email: email ? rules.email.validate(email) : T.validation.required,
    password: password.length >= 8 ? null : T.validation.password,
    name: mode === "register" ? (name ? rules.name.validate(name) : T.validation.required) : null,
  };
  const err = (k: Key) => (shown[k] ? problems[k] : null);
  const touch = (k: Key) => setShown((s) => ({ ...s, [k]: true }));

  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setShown({ email: true, password: true, name: true });
    if (problems.email || problems.password || problems.name) return;
    setFormError(null);
    if (apiLive) {
      setBusy(true);
      try {
        if (mode === "register") await apiRegister(name.trim(), email, password);
        await apiLogin(email, password);
      } catch (x) {
        setFormError(x instanceof Error ? x.message : T.ux.register.failed);
        setBusy(false);
        return;
      }
      setBusy(false);
    }
    startSession(email, mode === "register" ? name.trim() : undefined);
    router.push("/objects");
  }

  return (
    <form onSubmit={submit} noValidate>
      <h2 className="h1">{mode === "register" ? T.ux.register.heading : T.login.heading}</h2>
      <p className="mut">{T.login.audience}</p>
      {mode === "register" ? (
        <div className="field" style={{ marginTop: 20 }}>
          <label htmlFor="name">{T.ux.register.name}</label>
          <FormattedInput
            id="name"
            rule={rules.name}
            placeholder={T.ux.register.namePlaceholder}
            value={name}
            invalid={!!err("name")}
            describedBy={err("name") ? "name-err" : undefined}
            onValueChange={setName}
            onBlur={() => touch("name")}
          />
          {err("name") ? (
            <p className="err" id="name-err">
              {err("name")}
            </p>
          ) : null}
        </div>
      ) : null}
      <div className="field" style={{ marginTop: mode === "register" ? 0 : 20 }}>
        <label htmlFor="email">{T.login.email}</label>
        <FormattedInput
          id="email"
          rule={rules.email}
          placeholder="you@example.com"
          value={email}
          invalid={!!err("email")}
          describedBy={err("email") ? "email-err" : undefined}
          onValueChange={setEmail}
          onBlur={() => touch("email")}
        />
        {err("email") ? (
          <p className="err" id="email-err">
            {err("email")}
          </p>
        ) : null}
      </div>
      <div className="field">
        <label htmlFor="password">{T.login.password}</label>
        <FormattedInput
          id="password"
          type="password"
          value={password}
          invalid={!!err("password")}
          describedBy={err("password") ? "password-err" : undefined}
          onValueChange={setPassword}
          onBlur={() => touch("password")}
        />
        {err("password") ? (
          <p className="err" id="password-err">
            {err("password")}
          </p>
        ) : null}
      </div>
      {formError ? (
        <p className="err" role="alert">
          {formError}
        </p>
      ) : null}
      <button type="submit" className="btn pri lg" style={{ width: "100%" }} disabled={busy}>
        {mode === "register" ? T.ux.register.submit : T.login.submit}
      </button>
      <p className="mut small" style={{ textAlign: "center", marginTop: 12 }}>
        {mode === "register" ? T.ux.register.haveAccount : T.login.noAccount}{" "}
        <button
          type="button"
          className="linkbtn"
          onClick={() => {
            setMode(mode === "register" ? "login" : "register");
            // Новый кабинет не должен получить подставленный демо-пароль
            if (mode === "login" && apiLive) setPassword("");
            setShown({ email: false, password: false, name: false });
          }}
        >
          {mode === "register" ? T.ux.register.login : T.login.register}
        </button>
      </p>
      {mode === "register" ? (
        <p className="hint" style={{ textAlign: "center" }}>{apiLive ? T.live.registerNote : T.ux.register.note}</p>
      ) : apiLive ? (
        <p className="hint" style={{ textAlign: "center" }}>{T.live.loginDemo}</p>
      ) : null}
    </form>
  );
}
