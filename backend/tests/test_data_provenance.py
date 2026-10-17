from app.services import analysis_service

EMPTY_AREA_DATA = {
    "buildings": [],
    "office_buildings": [],
    "office_points": [],
    "transit": [],
    "road_length_m": 0.0,
}


def build(**overrides):
    base = dict(
        area_data={"buildings": [1]},
        empty_area_data=EMPTY_AREA_DATA,
        competitors_source="overture",
        infra_source="overture",
        rent_source="reference_table",
        cadastre_objects=[{"declared_area_m2": 100.0}],
        fast=False,
    )
    base.update(overrides)
    return analysis_service._build_data_provenance(**base)


def test_population_unavailable_when_osm_area_fetch_failed():
    """_safe() возвращает ТОТ ЖЕ объект empty_area_data при сбое — сравнение по identity,
    не по значению, иначе area_data == {} случайно совпавший с дефолтом дал бы ложный
    'unavailable' даже при реальном успехе с нулевыми зданиями."""
    result = build(area_data=EMPTY_AREA_DATA)
    assert result.population.status == "unavailable"
    assert result.population.error is not None


def test_population_ok_when_area_data_is_different_object_even_if_empty():
    empty_but_real = dict(EMPTY_AREA_DATA)
    result = build(area_data=empty_but_real)
    assert result.population.status == "ok"


def test_competitors_overture_marked_as_factual_not_estimated():
    result = build(competitors_source="overture")
    assert result.competitors.is_estimated is False
    assert result.competitors.status == "ok"


def test_competitors_osm_fallback_marked_as_estimated_partial():
    result = build(competitors_source="osm_fallback")
    assert result.competitors.is_estimated is True
    assert result.competitors.status == "partial"
    assert result.competitors.error is not None


def test_rent_user_override_is_not_estimated():
    result = build(rent_source="user_override")
    assert result.rent.is_estimated is False
    assert result.rent.method == "user_input"


def test_rent_citywide_default_marked_insufficient_data():
    result = build(rent_source="citywide_default")
    assert result.rent.status == "insufficient_data"
    assert result.rent.is_estimated is True


def test_cadastre_skipped_in_fast_mode_distinct_from_genuine_failure():
    fast_result = build(fast=True, cadastre_objects=None)
    failed_result = build(fast=False, cadastre_objects=None)
    assert fast_result.cadastre.status == "unavailable"
    assert failed_result.cadastre.status == "unavailable"
    assert fast_result.cadastre.error != failed_result.cadastre.error


def test_cadastre_ok_when_objects_present():
    result = build(fast=False, cadastre_objects=[{"declared_area_m2": 50.0}])
    assert result.cadastre.status == "ok"
    assert result.cadastre.is_estimated is False


def test_cadastre_ok_even_with_zero_objects_found():
    """[] (найдено 0 объектов) отличается от None (кадастр не отвечал) — оба случая
    должны различаться, см. cadastral_objects_count is not None в Metrics."""
    result = build(fast=False, cadastre_objects=[])
    assert result.cadastre.status == "ok"
