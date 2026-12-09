import type { CSSProperties } from "react";

/** Стиль с CSS-переменными, например { "--p": "55%" }. */
export type CssVars = CSSProperties & Record<`--${string}`, string | number>;
