"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { FormattedInput } from "@/components/FormattedInput";
import { startSession } from "@/lib/auth";
import { T } from "@/lib/texts";
import { rules } from "@/lib/validators";

type Key = "email" | "password";

/** Форма входа-заглушка: проверяет вид почты и длину пароля, а настоящая проверка будет на бэкенде. */
export function LoginForm() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("12345678");
  const [shown, setShown] = useState<Record<Key, boolean>>({ email: false, password: false });

  const problems: Record<Key, string | null> = {
    email: email ? rules.email.validate(email) : T.validation.required,
    password: password.length >= 8 ? null : T.validation.password,
  };
  const err = (k: Key) => (shown[k] ? problems[k] : null);
  const touch = (k: Key) => setShown((s) => ({ ...s, [k]: true }));

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setShown({ email: true, password: true });
    if (problems.email || problems.password) return;
    startSession(email);
    router.push("/objects");
  }

  return (
    <form onSubmit={submit} noValidate>
      <h1>{T.login.heading}</h1>
      <p className="mut">{T.login.audience}</p>
      <div className="field" style={{ marginTop: 20 }}>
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
      <button type="submit" className="btn pri lg" style={{ width: "100%" }}>
        {T.login.submit}
      </button>
      <p className="mut small" style={{ textAlign: "center", marginTop: 12 }}>
        {T.login.noAccount} <a href="#">{T.login.register}</a>
      </p>
    </form>
  );
}
