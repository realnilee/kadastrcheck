/** Пути с id объекта: id приходит от API и может содержать лишние символы, поэтому кодируем. */
const e = encodeURIComponent;
export const objectPath = (id: string) => `/objects/${e(id)}`;
export const publicPath = (id: string) => `/o/${e(id)}`;
export const editPath = (id: string) => `/new?edit=${e(id)}`;
export const draftPath = (id: string) => `/new?draft=${e(id)}`;
