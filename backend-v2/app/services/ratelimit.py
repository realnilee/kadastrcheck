"""Простое ограничение частоты в памяти процесса (скользящее окно). Для одного процесса
uvicorn в MVP достаточно; при нескольких воркерах понадобится общее хранилище (Redis)."""

import time
from collections import defaultdict, deque

_hits: dict[str, deque] = defaultdict(deque)


def allow(key: str, limit: int, window_s: float) -> bool:
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window_s:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def reset() -> None:
    _hits.clear()
