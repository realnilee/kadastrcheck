"use client";

import { useAccount } from "@/lib/auth";
import { useCabinet } from "@/lib/cabinet";
import { T } from "@/lib/texts";

/** Приветствие с именем: после регистрации подставляется имя из формы. */
export function Greeting() {
  const user = useAccount(useCabinet().user);
  return (
    <h1>
      {T.objects.greeting}, {user.firstName}
    </h1>
  );
}
