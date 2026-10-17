"""Фоновый раннер сравнения точек. Без очереди задач (Celery/Redis) — запускается
как asyncio.create_task сразу после создания записей в БД (routers/comparisons.py)
и обрабатывает точки ПОСЛЕДОВАТЕЛЬНО, не параллельно. Это соответствует реальному
масштабу сравнения (5-10 точек для участника бизнес-клуба) и не конфликтует с
ограничениями на число одновременных запросов к Overpass/2ГИС, рассчитанными на
один анализ за раз. При переходе к батчам франшизного масштаба (сотни точек) это
первое, что потребует нормальной очереди задач.

Если у сравнения задан screening_top_n (автоподбор по району, см. routers/comparisons.py)
— двухфазный отбор: сначала БЫСТРЫЙ анализ (без кадастра НСПД и AI-резюме, см.
analysis_service.run_analysis(fast=True)) всех точек, затем ПОЛНЫЙ подробный анализ
только у стольких лучших по баллу. Экономит время там, где он дороже всего (кадастр
может занимать до 45с на точку, LLM-резюме — ещё десятки секунд), не теряя точности
отбора, потому что scores считаются из структурных метрик, не из кадастра/LLM."""

import asyncio
import json

from . import db, schemas
from .business_types import BUSINESS_TYPES
from .services import analysis_service, llm_analysis, llm_provider, scoring

# Реестр запущенных джоб — только для отмены (routers/comparisons.py:
# POST /comparisons/{id}/cancel). Раньше при любом необработанном исключении где-то
# за пределами per-point try/except (например, в _generate_and_save_summary) джоба
# тихо умирала, а сравнение навсегда зависало в статусе "running" без возможности
# это заметить или поправить — теперь и top-level try/except ниже, и явная отмена.
_active_tasks: dict[int, asyncio.Task] = {}


def register_task(comparison_id: int, task: asyncio.Task) -> None:
    _active_tasks[comparison_id] = task
    task.add_done_callback(lambda _: _active_tasks.pop(comparison_id, None))


def cancel_task(comparison_id: int) -> bool:
    task = _active_tasks.get(comparison_id)
    if task and not task.done():
        task.cancel()
        return True
    return False


async def run_comparison_job(comparison_id: int) -> None:
    comparison = db.get_comparison_by_id(comparison_id)
    if not comparison:
        return

    db.update_comparison_status(comparison_id, "running")
    try:
        points = db.get_comparison_points(comparison_id)
        screening_top_n = comparison["screening_top_n"]

        if screening_top_n:
            await _run_screening_then_detail(comparison, points, screening_top_n)
        else:
            for point in points:
                await _analyze_and_save_point(point, comparison, fast=False)

        # Сводную рекомендацию генерируем ДО перевода статуса в "done" — иначе фронт,
        # который перестаёт поллить ровно при статусе "done", может не дождаться summary.
        await _generate_and_save_summary(comparison)
        db.update_comparison_status(comparison_id, "done")
    except asyncio.CancelledError:
        db.update_comparison_status(comparison_id, "cancelled")
        raise
    except Exception as e:
        db.save_comparison_error(comparison_id, str(e) or type(e).__name__)


async def _analyze_and_save_point(point: dict, comparison: dict, *, fast: bool) -> None:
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
        result = await analysis_service.run_analysis(req, fast=fast)
        db.save_point_result(point["id"], result.model_dump())
    except Exception as e:
        db.save_point_error(point["id"], str(e) or type(e).__name__)


async def _run_screening_then_detail(comparison: dict, points: list[dict], screening_top_n: int) -> None:
    # Фаза 1: быстрый анализ всех точек-кандидатов.
    for point in points:
        await _analyze_and_save_point(point, comparison, fast=True)

    # Статус "detailing" — отдельный от "running", чтобы фронт мог явно показать
    # переход между этапами, а не выглядящий как "недосчитанный" откат прогресса
    # (у финалистов ниже status на время фазы 2 снова станет "running").
    db.update_comparison_status(comparison["id"], "detailing")

    profile = db.get_scoring_profile_by_id(comparison["profile_id"]) if comparison["profile_id"] else None
    scored: list[tuple[dict, float]] = []
    for point in db.get_comparison_points(comparison["id"]):
        if point["status"] != "done" or not point["result_json"]:
            continue
        metrics = schemas.Metrics(**json.loads(point["result_json"])["metrics"])
        if profile:
            score = scoring.evaluate_against_profile(metrics, profile).overall_score
        else:
            # Без профиля единственный скор, осмысленный сам по себе (без контекста
            # пользовательских предпочтений) — поток; совпадает с тем, что пойдёт в
            # overall_score на фронте для сравнений без профиля (см. evaluate_against_profile).
            score = metrics.footfall_score
        scored.append((point, score))

    scored.sort(key=lambda item: item[1], reverse=True)
    finalists = [point for point, _ in scored[:screening_top_n]]

    # Фаза 2: полный подробный анализ только у финалистов — перезаписывает их
    # быстрый результат детальным (с кадастром и настоящим AI-резюме). Помечаем
    # is_finalist ДО перезапуска анализа, чтобы фронт сразу видел прогресс фазы 2
    # по этому флагу, не дожидаясь готовых результатов.
    for point in finalists:
        db.mark_point_finalist(point["id"])
    for point in finalists:
        await _analyze_and_save_point(point, comparison, fast=False)


async def _generate_and_save_summary(comparison: dict) -> None:
    """Сводная AI-рекомендация по всем точкам сразу — отдельно от резюме каждой
    точки, не критична для самого сравнения, поэтому её сбой не должен портить
    уже готовый результат (см. try/except ниже)."""
    done_points = [p for p in db.get_comparison_points(comparison["id"]) if p["status"] == "done"]
    if not done_points:
        return

    profile = db.get_scoring_profile_by_id(comparison["profile_id"]) if comparison["profile_id"] else None

    scored_points = []
    for p in done_points:
        result = json.loads(p["result_json"])
        metrics = result["metrics"]
        overall_score, violations = (None, [])
        if profile:
            evaluation = scoring.evaluate_against_profile(schemas.Metrics(**metrics), profile)
            overall_score, violations = evaluation.overall_score, evaluation.violations
        # Без профиля overall_score остаётся None (как и в ответе API) — для СОРТИРОВКИ
        # промпта всё равно нужен какой-то порядок, используем footfall_score как и на
        # этапе отбора в автоподборе (см. _run_screening_then_detail).
        sort_key = overall_score if overall_score is not None else metrics["footfall_score"]
        scored_points.append(
            {
                "label": p["label"],
                "metrics": metrics,
                "overall_score": overall_score,
                "violations": violations,
                "_sort_key": sort_key,
            }
        )

    # Критично: сортируем ДО того, как отдать модели — раньше точки шли в произвольном
    # порядке (как в БД), и модели (особенно небольшой локальной) приходилось самой
    # сравнивать баллы по списку из десятков строк, что регулярно приводило к ошибкам
    # вида "точка X — лидер по баллу", хотя по факту у неё был далеко не первый балл.
    # Передавая уже готовый порядок (и явный номер места для каждой), убираем из задачи
    # модели саму необходимость сравнивать числа — ей остаётся только объяснить словами.
    scored_points.sort(key=lambda item: item["_sort_key"], reverse=True)
    summary_input = [
        {"rank": i + 1, **{k: v for k, v in item.items() if k != "_sort_key"}}
        for i, item in enumerate(scored_points)
    ]

    bt = BUSINESS_TYPES.get(comparison["business_type"])
    business_label = comparison["custom_business_label"] or (bt.label if bt else comparison["business_type"])

    try:
        summary = await llm_analysis.generate_comparison_summary(business_label, summary_input)
        db.save_comparison_summary(comparison["id"], summary)
    except llm_provider.LlmError:
        pass
