from app.services.analysis_service import _exclude_duplicates


def test_excludes_infra_place_that_is_also_a_competitor_by_id():
    competitors = [{"id": "osm-1", "name": "Пятёрочка", "lat": 55.75, "lng": 37.61}]
    infra = [
        {"id": "osm-1", "name": "Пятёрочка", "lat": 55.75, "lng": 37.61},
        {"id": "osm-2", "name": "Школа №5", "lat": 55.76, "lng": 37.62},
    ]
    result = _exclude_duplicates(infra, competitors)
    assert [p["id"] for p in result] == ["osm-2"]


def test_excludes_by_name_and_coords_when_no_id():
    """OSM-клиент (в отличие от 2ГИС) не возвращает id — дедупликация по имени и
    округлённым координатам, тот же ключ, что уже используется в _dedupe_by_id."""
    competitors = [{"name": "Магнит", "lat": 55.750001, "lng": 37.610001}]
    infra = [{"name": "Магнит", "lat": 55.750002, "lng": 37.610002}]
    result = _exclude_duplicates(infra, competitors)
    assert result == []


def test_keeps_infra_places_not_in_competitors():
    competitors = [{"id": "osm-1", "name": "Пятёрочка", "lat": 55.75, "lng": 37.61}]
    infra = [{"id": "osm-2", "name": "Школа №5", "lat": 55.76, "lng": 37.62}]
    result = _exclude_duplicates(infra, competitors)
    assert len(result) == 1


def test_empty_competitors_keeps_all_infra():
    infra = [{"id": "osm-2", "name": "Школа №5", "lat": 55.76, "lng": 37.62}]
    result = _exclude_duplicates(infra, [])
    assert result == infra
