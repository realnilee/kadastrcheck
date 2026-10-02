import math

EARTH_RADIUS_M = 6_371_000


def haversine_distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def project_to_local_meters(lat: float, lng: float, origin_lat: float, origin_lng: float) -> tuple[float, float]:
    """Грубая равнопромежуточная проекция в метры относительно точки origin. Точности
    достаточно для площадей зданий в пределах радиуса в несколько км."""
    x = math.radians(lng - origin_lng) * EARTH_RADIUS_M * math.cos(math.radians(origin_lat))
    y = math.radians(lat - origin_lat) * EARTH_RADIUS_M
    return x, y


def unproject_from_local_meters(x: float, y: float, origin_lat: float, origin_lng: float) -> tuple[float, float]:
    """Обратное преобразование к project_to_local_meters: (x, y) в метрах -> (lat, lng)."""
    lat = origin_lat + math.degrees(y / EARTH_RADIUS_M)
    lng = origin_lng + math.degrees(x / (EARTH_RADIUS_M * math.cos(math.radians(origin_lat))))
    return lat, lng


def generate_grid_points(
    center_lat: float, center_lng: float, radius_m: int, spacing_m: float
) -> list[tuple[float, float]]:
    """Точки сетки с шагом spacing_m, попадающие внутрь круга радиуса radius_m."""
    points = []
    steps = int(radius_m // spacing_m) + 1
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            x, y = i * spacing_m, j * spacing_m
            if x * x + y * y <= radius_m * radius_m:
                points.append(unproject_from_local_meters(x, y, center_lat, center_lng))
    return points


def polygon_area_m2(coords: list[tuple[float, float]], origin_lat: float, origin_lng: float) -> float:
    """Площадь полигона (список (lat, lng)) в м^2 по формуле шнурков в локальной проекции."""
    if len(coords) < 3:
        return 0.0
    pts = [project_to_local_meters(lat, lng, origin_lat, origin_lng) for lat, lng in coords]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0
