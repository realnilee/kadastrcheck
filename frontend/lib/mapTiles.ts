// Стандартный бесплатный тайл OpenStreetMap, без ключа. Пробовали CartoDB Positron
// (чище, без POI-иконок) — оказалось, что CARTO с недавних пор требует платный API-ключ
// даже для базовых тайлов (отдаёт "API KEY REQUIRED" вместо карты), так что вернулись
// на OSM. Вопрос с флагами посольств/консульств (из-за которых искали замену) решён
// отдельно — обесцвечиванием подложки через CSS (.leaflet-tile-pane в globals.css),
// а не выбором стороннего провайдера, чтобы не зависеть от чужих платных лимитов.
export const TILE_LAYER_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
export const TILE_LAYER_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
export const TILE_LAYER_MAX_ZOOM = 19;
