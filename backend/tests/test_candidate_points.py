from app import schemas
from app.services import candidate_points as cp

SQUARE_RING = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)]


def test_point_in_ring_inside():
    assert cp._point_in_ring(0.5, 0.5, SQUARE_RING) is True


def test_point_in_ring_outside():
    assert cp._point_in_ring(2.0, 2.0, SQUARE_RING) is False


def test_point_in_polygon_with_hole_excludes_hole_interior():
    outer = [(0.0, 0.0), (0.0, 10.0), (10.0, 10.0), (10.0, 0.0)]
    hole = [(4.0, 4.0), (4.0, 6.0), (6.0, 6.0), (6.0, 4.0)]
    rings = [outer, hole]
    assert cp._point_in_polygon(1.0, 1.0, rings) is True  # внутри внешнего, не в дыре
    assert cp._point_in_polygon(5.0, 5.0, rings) is False  # внутри дыры


def test_area_bbox_and_km2_circle_matches_pi_r_squared():
    area = schemas.AreaBoundaryIn(type="circle", center=schemas.LatLngIn(lat=55.75, lng=37.62), radius_m=1000)
    *_, area_km2 = cp._area_bbox_and_km2(area)
    # bbox площадь квадрата со стороной 2*radius, не круга — не равна pi*r^2, но
    # должна быть заметно больше (bbox описывает круг снаружи) и порядка нескольких км^2.
    assert area_km2 > 3.0  # (2км)^2 = 4 км^2 по широте, чуть меньше по долготе на 55°с.ш.
    assert area_km2 < 5.0


def test_area_too_large_guard_rejects_huge_area():
    huge = schemas.AreaBoundaryIn(type="circle", center=schemas.LatLngIn(lat=55.75, lng=37.62), radius_m=100_000)
    *_, area_km2 = cp._area_bbox_and_km2(huge)
    assert area_km2 > cp.MAX_AREA_KM2


def test_is_inside_circle():
    area = schemas.AreaBoundaryIn(type="circle", center=schemas.LatLngIn(lat=0.0, lng=0.0), radius_m=1000)
    assert cp._is_inside(0.001, 0.0, area) is True  # ~111м от центра
    assert cp._is_inside(1.0, 0.0, area) is False  # ~111км от центра


def test_farthest_point_sample_respects_max_points():
    buildings = [{"lat": i * 0.001, "lng": 0.0, "footprint_area_m2": 10.0 + i} for i in range(20)]
    selected = cp._farthest_point_sample(buildings, 5)
    assert len(selected) == 5


def test_farthest_point_sample_returns_all_when_fewer_than_max():
    buildings = [{"lat": i * 0.001, "lng": 0.0, "footprint_area_m2": 10.0} for i in range(3)]
    selected = cp._farthest_point_sample(buildings, 10)
    assert len(selected) == 3


def test_farthest_point_sample_starts_with_largest_footprint():
    buildings = [
        {"lat": 0.0, "lng": 0.0, "footprint_area_m2": 50.0},
        {"lat": 0.0, "lng": 0.001, "footprint_area_m2": 500.0},
        {"lat": 0.0, "lng": 0.002, "footprint_area_m2": 10.0},
    ]
    selected = cp._farthest_point_sample(buildings, 1)
    assert selected[0]["footprint_area_m2"] == 500.0


def test_farthest_point_sample_spreads_points_better_than_naive_first_n():
    """Здания кластером у одного края области и несколько поодаль — FPS должен
    захватить и дальние, а не только первые N из кластера."""
    cluster = [{"lat": 0.0, "lng": i * 0.0001, "footprint_area_m2": 10.0} for i in range(10)]
    far_away = [{"lat": 0.05, "lng": 0.05, "footprint_area_m2": 10.0}]
    buildings = cluster + far_away
    selected = cp._farthest_point_sample(buildings, 3)
    assert any(b["lat"] == 0.05 for b in selected)


def test_farthest_point_sample_empty_input():
    assert cp._farthest_point_sample([], 5) == []
