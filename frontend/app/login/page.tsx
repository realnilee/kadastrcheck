"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api";
import { fieldLabelClass, inputClass } from "@/components/ControlPanel";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(email.trim(), password);
      router.replace("/");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex h-screen items-center justify-center bg-white">
      <form onSubmit={handleSubmit} className="w-full max-w-sm px-6">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center bg-slate-900 text-[13px] font-semibold text-white">
            Л
          </div>
          <h1 className="text-[15px] font-semibold leading-none tracking-tight text-slate-900">Вход</h1>
        </div>

        <div className="flex flex-col gap-4">
          <div>
            <label className={fieldLabelClass}>Email</label>
            <input
              type="email"
              required
              autoFocus
              className={inputClass}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <div>
            <label className={fieldLabelClass}>Пароль</label>
            <input
              type="password"
              required
              className={inputClass}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {error && (
            <div className="border border-rose-200 bg-rose-50 px-3 py-2.5 text-[13px] text-rose-700">{error}</div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="cursor-pointer bg-slate-900 px-4 py-2.5 text-[13px] font-medium text-white transition-colors hover:bg-slate-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
          >
            {loading ? "Входим…" : "Войти"}
          </button>
        </div>
      </form>
    </div>
  );
}
