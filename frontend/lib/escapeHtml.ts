/** Leaflet рендерит содержимое bindTooltip/bindPopup/divIcon как сырой HTML, не
 * экранируя его (в отличие от React JSX). Имена точек/конкурентов приходят из
 * OSM/2ГИС — данных третьей стороны, которые теоретически может задать кто угодно
 * (владелец заведения в OSM), поэтому их нужно экранировать перед тем, как
 * подставлять в HTML-строку для Leaflet. */
export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
