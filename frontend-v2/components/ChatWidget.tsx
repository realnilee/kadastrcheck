"use client";

import { useEffect, useRef, useState } from "react";
import { logQuestion } from "@/lib/chatlog";
import { T } from "@/lib/texts";
import type { ChatQuick } from "@/lib/types";

const c = T.pub.chat;
interface Msg {
  from: "bot" | "me";
  text: string;
}

/**
 * Помощник по объекту. Пока нет ИИ: отвечает заготовленными ответами на готовые вопросы,
 * на свободный ввод честно говорит, что подключится позже. Выдуманных ответов нет.
 */
export function ChatWidget({ greeting, quick }: { greeting: string; quick: ChatQuick[] }) {
  // Закрыт по умолчанию: открытый чат закрывает цену и форму заявки
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", text: greeting }]);
  const [text, setText] = useState("");
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [msgs, open]);

  function ask(question: string, answer: string) {
    logQuestion(question);
    setMsgs((m) => [...m, { from: "me", text: question }, { from: "bot", text: answer }]);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = text.trim();
    if (!q) return;
    ask(q, c.fallback);
    setText("");
  }

  return (
    <>
      <div className={open ? "chat open" : "chat"} id="chat" role="dialog" aria-label={c.title}>
        <header>
          <b>{c.title}</b>
          <small>{c.sub}</small>
        </header>
        <div className="msgs" ref={box} aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className={m.from === "me" ? "m me" : "m bot"}>
              {m.text}
            </div>
          ))}
        </div>
        <div className="quick">
          {quick.map((q) => (
            <button key={q.question} type="button" onClick={() => ask(q.question, q.answer)}>
              {q.question}
            </button>
          ))}
        </div>
        <form onSubmit={submit}>
          <input placeholder={c.placeholder} value={text} onChange={(e) => setText(e.target.value)} aria-label={c.placeholder} />
          <button type="submit" className="btn pri">
            {c.send}
          </button>
        </form>
      </div>
      <button type="button" className="btn pri chatbtn lg" aria-expanded={open} aria-controls="chat" onClick={() => setOpen((o) => !o)}>
        {c.button}
      </button>
    </>
  );
}
