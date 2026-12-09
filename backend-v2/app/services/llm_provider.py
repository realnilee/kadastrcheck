"""Копия backend/app/services/llm_provider.py. Абстракция над провайдером LLM, используемая и генерацией AI-резюме
(llm_analysis.py), и распознаванием своего типа бизнеса (business_type_resolver.py).

Два провайдера за одним интерфейсом, выбор через config.LLM_PROVIDER:
- "ollama" — локальная модель, бесплатно, нужен запущенный Ollama (как было раньше).
- "anthropic" — платный API Claude, для хостинг-развёртывания без своего GPU-сервера.

Оба вызывающих модуля уже реализуют паттерн "закрытый список допустимых значений,
модель только выбирает из него" для structured-данных — это не меняется, провайдер
просто возвращает сырой текст ответа, валидация остаётся на вызывающей стороне.
"""

import httpx

from .. import config


class LlmError(Exception):
    pass


async def generate_text(system_prompt: str, prompt: str, *, timeout: float = 180, temperature: float | None = None) -> str:
    if config.LLM_PROVIDER == "anthropic":
        return await _generate_anthropic(system_prompt, prompt, timeout=timeout, temperature=temperature)
    return await _generate_ollama(system_prompt, prompt, timeout=timeout, json_format=False, temperature=temperature)


async def generate_json(system_prompt: str, prompt: str, *, timeout: float = 60, temperature: float | None = None) -> str:
    """Возвращает сырую строку ответа модели, ожидаемо содержащую JSON — вызывающий
    код сам парсит и валидирует её (см. business_type_resolver.py)."""
    if config.LLM_PROVIDER == "anthropic":
        return await _generate_anthropic(system_prompt, prompt, timeout=timeout, temperature=temperature)
    return await _generate_ollama(system_prompt, prompt, timeout=timeout, json_format=True, temperature=temperature)


async def _generate_ollama(system_prompt: str, prompt: str, *, timeout: float, json_format: bool,
                           temperature: float | None = None) -> str:
    payload = {
        "model": config.OLLAMA_MODEL,
        "prompt": prompt,
        "system": system_prompt,
        "stream": False,
    }
    if json_format:
        payload["format"] = "json"
    if temperature is not None:
        payload["options"] = {"temperature": temperature}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(f"{config.OLLAMA_HOST}/api/generate", json=payload)
    except httpx.HTTPError as e:
        detail = str(e) or type(e).__name__
        raise LlmError(f"Не удалось связаться с Ollama ({config.OLLAMA_HOST}): {detail}") from e

    if resp.status_code != 200:
        raise LlmError(f"Ollama вернула статус {resp.status_code}: {resp.text[:200]}")

    return resp.json().get("response", "").strip()


async def _generate_anthropic(system_prompt: str, prompt: str, *, timeout: float, temperature: float | None = None) -> str:
    import anthropic

    if not config.ANTHROPIC_API_KEY:
        raise LlmError("ANTHROPIC_API_KEY не задан, но LLM_PROVIDER=anthropic")

    client = anthropic.AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY, timeout=timeout)
    try:
        resp = await client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=2048,
            system=system_prompt,
            messages=[{"role": "user", "content": prompt}],
            **({"temperature": temperature} if temperature is not None else {}),
        )
    except anthropic.APIError as e:
        raise LlmError(f"Ошибка Anthropic API ({config.ANTHROPIC_MODEL}): {e}") from e

    return "".join(block.text for block in resp.content if block.type == "text").strip()
