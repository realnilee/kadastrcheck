import math

from app.services import overture_client


def test_bbox_for_radius_longitude_widens_at_high_latitude():
    min_lng, min_lat, max_lng, max_lat = overture_client._bbox_for_radius(lat=55.75, lng=37.62, radius_m=1000)
    lng_span = max_lng - min_lng
    lat_span = max_lat - min_lat
    assert lng_span > lat_span


def test_bbox_for_radius_centered_on_input_point():
    min_lng, min_lat, max_lng, max_lat = overture_client._bbox_for_radius(lat=55.75, lng=37.62, radius_m=1000)
    assert math.isclose((min_lng + max_lng) / 2, 37.62, rel_tol=1e-6)
    assert math.isclose((min_lat + max_lat) / 2, 55.75, rel_tol=1e-6)


def test_dedupe_by_proximity_merges_close_records_keeps_highest_confidence():
    places = [
        {"id": "a", "name": "Библиотека RU", "lat": 55.75, "lng": 37.62, "_confidence": 0.98},
        {"id": "b", "name": "Library EN", "lat": 55.750001, "lng": 37.620001, "_confidence": 0.73},
        {"id": "c", "name": "Kütüphane TR", "lat": 55.749999, "lng": 37.619999, "_confidence": 0.80},
    ]
    result = overture_client._dedupe_by_proximity(places)
    assert len(result) == 1
    assert result[0]["id"] == "a"


def test_dedupe_by_proximity_keeps_distant_records_separate():
    places = [
        {"id": "a", "name": "Кафе 1", "lat": 55.75, "lng": 37.62, "_confidence": 0.9},
        {"id": "b", "name": "Кафе 2", "lat": 55.80, "lng": 37.70, "_confidence": 0.9},
    ]
    result = overture_client._dedupe_by_proximity(places)
    assert len(result) == 2


def test_dedupe_by_proximity_strips_internal_confidence_field():
    places = [{"id": "a", "name": "X", "lat": 55.75, "lng": 37.62, "_confidence": 0.9}]
    result = overture_client._dedupe_by_proximity(places)
    assert "_confidence" not in result[0]
