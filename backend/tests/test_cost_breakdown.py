from app.services import analysis_service


def build(**overrides):
    base = dict(
        rent_per_m2_month=5000.0,
        typical_area_m2=60.0,
        area_source="business_type_default",
        has_renovation=False,
        rent_override_per_m2=None,
        fitout_cost_per_m2=30000.0,
    )
    base.update(overrides)
    return analysis_service._build_cost_breakdown(**base)


def test_three_scenarios_present_in_low_base_high_order():
    result = build()
    labels = [s.label for s in result.scenarios]
    assert labels == ["low", "base", "high"]


def test_renovation_cost_increases_monotonically_low_to_high():
    result = build()
    low, base, high = result.scenarios
    assert low.renovation_cost < base.renovation_cost < high.renovation_cost


def test_equipment_cost_always_zero_no_fabricated_split():
    """Нет честного источника данных, из которого можно вывести долю 'ремонт vs
    оборудование' — equipment_cost всегда 0, а не придуманное число (см. комментарий
    в analysis_service._build_cost_breakdown)."""
    result = build()
    for scenario in result.scenarios:
        assert scenario.equipment_cost == 0.0


def test_renovation_ready_reduces_cost_vs_from_scratch():
    with_renovation = build(has_renovation=True, fitout_cost_per_m2=30000.0 * 0.3)
    without = build(has_renovation=False, fitout_cost_per_m2=30000.0)
    assert with_renovation.scenarios[1].renovation_cost < without.scenarios[1].renovation_cost


def test_security_deposit_is_two_months_rent():
    result = build(rent_per_m2_month=5000.0, typical_area_m2=60.0)
    monthly_rent = 5000.0 * 60.0
    assert result.scenarios[0].monthly_rent == monthly_rent
    assert result.scenarios[0].security_deposit == monthly_rent * analysis_service.RENT_BUFFER_MONTHS


def test_one_time_total_is_sum_of_its_own_components():
    result = build()
    for s in result.scenarios:
        expected = s.security_deposit + s.renovation_cost + s.equipment_cost + s.misc_cost + s.contingency
        assert abs(s.one_time_total - expected) < 0.01


def test_assumptions_disclose_user_override_vs_system_estimate():
    overridden = build(rent_override_per_m2=5000.0)
    estimated = build(rent_override_per_m2=None)
    assert any("введена пользователем" in a for a in overridden.assumptions)
    assert any("оценена системой" in a for a in estimated.assumptions)
