"""Фоновый раннер сравнения точек. Без очереди задач (Celery/Redis) — запускается
как asyncio.create_task сразу после создания записей в БД (routers/comparisons.py)
и обрабатывает точки ПОСЛЕДОВАТЕЛЬНО, не параллельно. Это соответствует реальному
масштабу сравнения (5-10 точек для участника бизнес-клуба) и не конфликтует с
ограничениями на число одновременных запросов к Overpass/2ГИС, рассчитанными на
один анализ за раз. При переходе к батчам франшизного масштаба (сотни точек) это
первое, что потребует нормальной очереди задач.
"""

import json

from . import db, schemas
from .business_types import BUSINESS_TYPES
from .services import analysis_service, llm_analysis, llm_provider, scoring


async def run_comparison_job(comparison_id: int) -> None:
    comparison = db.get_comparison_by_id(comparison_id)
    if not comparison:
        return

    db.update_comparison_status(comparison_id, "running")
    points = db.get_comparison_points(comparison_id)

    for point in points:
        db.update_point_status(point["id"], "running")
        req = schemas.AnalyzeRequest(
            lat=point["lat"],
            lng=point["lng"],
            radius_m=comparison["radius_m"],
            business_type=comparison["business_type"],
            custom_business_label=comparison["custom_business_label"],
            rent_override_per_m2=comparison["rent_override_per_m2"],
            rentable_area_m2=comparison["rentable_area_m2"],
            has_renovation=bool(comparison["has_renovation"]),
        )
        try:
            result = await analysis_service.run_analysis(req)
            db.save_point_result(point["id"], result.model_dump())
        except Exception as e:
            db.save_point_error(point["id"], str(e) or type(e).__name__)

    # Сводную рекомендацию генерируем ДО перевода статуса в "done" — иначе фронт,
    # который перестаёт поллить ровно при статусе "done", может не дождаться summary.
    await _generate_and_save_summary(comparison)
    db.update_comparison_status(comparison_id, "done")


async def _generate_and_save_summary(comparison: dict) -> None:
    """Сводная AI-рекомендация по всем точкам сразу — отдельно от резюме каждой
    точки, не критична для самого сравнения, поэтому её сбой не должен портить
    уже готовый результат (см. try/except ниже)."""
    done_points = [p for p in db.get_comparison_points(comparison["id"]) if p["status"] == "done"]
    if not done_points:
        return

    profile = db.get_scoring_profile_by_id(comparison["profile_id"]) if comparison["profile_id"] else None

    summary_input = []
    for p in done_points:
        result = json.loads(p["result_json"])
        metrics = result["metrics"]
        overall_score, violations = (None, [])
        if profile:
            overall_score, violations = scoring.evaluate_against_profile(schemas.Metrics(**metrics), profile)
        summary_input.append(
            {"label": p["label"], "metrics": metrics, "overall_score": overall_score, "violations": violations}
        )

    bt = BUSINESS_TYPES.get(comparison["business_type"])
    business_label = comparison["custom_business_label"] or (bt.label if bt else comparison["business_type"])

    try:
        summary = await llm_analysis.generate_comparison_summary(business_label, summary_input)
        db.save_comparison_summary(comparison["id"], summary)
    except llm_provider.LlmError:
        pass
