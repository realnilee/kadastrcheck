from app import schemas
from app.services import scoring


def make_metrics(**overrides) -> schemas.Metrics:
    base = dict(
        population_estimate=5000,
        residential_buildings_count=10,
        office_buildings_count=2,
        office_audience_estimate=100,
        competitors_count=5,
        competitors_density_per_km2=10.0,
        infra_points_count=20,
        transit_stops_count=3,
        road_length_m=5000.0,
        rent_per_m2_month=3000.0,
        rent_source="reference_table",
        typical_area_m2=60.0,
        area_source="business_type_default",
        has_renovation=False,
        estimated_monthly_rent=180000.0,
        estimated_startup_cost=500000.0,
        footfall_score=60,
        competition_score=70,
        accessibility_score=80,
        affordability_score=90,
        cadastral_objects_count=None,
        cadastral_total_declared_area_m2=None,
        nearest_transit_distance_m=None,
    )
    base.update(overrides)
    return schemas.Metrics(**base)


def make_profile(**overrides) -> dict:
    base = dict(
        weight_footfall=25,
        weight_competition=25,
        weight_accessibility=25,
        weight_affordability=25,
        max_rent_per_m2=None,
        max_competitors_count=None,
        min_population_estimate=None,
        max_estimated_startup_cost=None,
        max_nearest_transit_distance_m=None,
    )
    base.update(overrides)
    return base


def test_compute_scores_zero_inputs_do_not_crash():
    scores = scoring.compute_scores(
        population_estimate=0,
        office_audience_estimate=0,
        transit_stops_count=0,
        competitors_density_per_km2=0.0,
        road_length_m=0.0,
        radius_m=500,
        rent_per_m2_month=0.0,
    )
    assert scores["footfall_score"] == 0
    assert scores["competition_score"] == 100
    assert scores["accessibility_score"] == 0
    assert scores["affordability_score"] == 100


def test_evaluate_against_profile_equal_weights_matches_manual_average():
    metrics = make_metrics()
    profile = make_profile()
    result = scoring.evaluate_against_profile(metrics, profile)
    expected = (60 + 70 + 80 + 90) / 4
    assert result.overall_score == expected
    assert sum(result.contributions.values()) == result.overall_score


def test_evaluate_against_profile_all_zero_weights_falls_back_to_equal_not_zero():
    """Аудит 2026-10: раньше все веса = 0 давали overall_score = 0 всем точкам подряд
    (неотличимо от 'все точки одинаково плохие') — теперь это явно трактуется как
    'веса не заданы' и считается как равные веса."""
    metrics = make_metrics()
    profile = make_profile(weight_footfall=0, weight_competition=0, weight_accessibility=0, weight_affordability=0)
    result = scoring.evaluate_against_profile(metrics, profile)
    assert result.overall_score > 0
    assert result.overall_score == (60 + 70 + 80 + 90) / 4


def test_evaluate_against_profile_missing_transit_is_data_gap_not_silent_pass():
    """Нет остановок в радиусе -> nearest_transit_distance_m is None -> ограничение
    физически не проверено, это должно попасть в data_gaps, а не молча считаться
    пройденным (старый баг)."""
    metrics = make_metrics(nearest_transit_distance_m=None)
    profile = make_profile(max_nearest_transit_distance_m=500)
    result = scoring.evaluate_against_profile(metrics, profile)
    assert result.violations == []
    assert len(result.data_gaps) == 1


def test_evaluate_against_profile_transit_violation_detected_when_data_present():
    metrics = make_metrics(nearest_transit_distance_m=900.0)
    profile = make_profile(max_nearest_transit_distance_m=500)
    result = scoring.evaluate_against_profile(metrics, profile)
    assert result.data_gaps == []
    assert len(result.violations) == 1


def test_evaluate_against_profile_detects_all_constraint_violations():
    metrics = make_metrics(
        rent_per_m2_month=5000.0,
        competitors_count=10,
        population_estimate=100,
        estimated_startup_cost=1_000_000.0,
    )
    profile = make_profile(
        max_rent_per_m2=4000.0,
        max_competitors_count=5,
        min_population_estimate=1000,
        max_estimated_startup_cost=500_000.0,
    )
    result = scoring.evaluate_against_profile(metrics, profile)
    assert len(result.violations) == 4


def test_evaluate_against_profile_weighted_contribution_proportions():
    metrics = make_metrics(footfall_score=100, competition_score=0, accessibility_score=0, affordability_score=0)
    profile = make_profile(weight_footfall=100, weight_competition=0, weight_accessibility=0, weight_affordability=0)
    result = scoring.evaluate_against_profile(metrics, profile)
    assert result.overall_score == 100.0
    assert result.contributions["footfall"] == 100.0
    assert result.contributions["competition"] == 0.0
