"""Выгрузка базы знаний для проверки юристом: docs/LAWYER_REVIEW.md.

    python export_for_lawyer.py

Документ собирается из app/knowledge/*.yaml — ровно те формулировки, которые видит пользователь.
После правок юриста исправьте YAML (текст, источник, checked_at, legal_checked: true) и
перезапустите скрипт.
"""

import pathlib

from app import field_config
from app.services import knowledge

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "LAWYER_REVIEW.md"
TYPE_NAMES = {"private": "частная", "commercial": "коммерческая", "investment": "инвестиционная"}


def _condition(entry: knowledge.Entry) -> str:
    if not entry.when:
        return "всегда для этого типа"
    parts = []
    for key, cond in entry.when.items():
        label = field_config.FIELDS_BY_KEY[key].label
        if isinstance(cond, bool):
            parts.append(f"«{label}» {'отмечено' if cond else 'не отмечено'}")
        elif "eq" in cond:
            parts.append(f"«{label}» = {cond['eq']}")
        elif "in" in cond:
            parts.append(f"«{label}» одно из: {', '.join(map(str, cond['in']))}")
        elif "gte" in cond:
            parts.append(f"«{label}» ≥ {cond['gte']}")
        elif "lt" in cond:
            parts.append(f"«{label}» < {cond['lt']}")
        elif "empty" in cond:
            parts.append(f"«{label}» {'не заполнено' if cond['empty'] else 'заполнено'}")
    return "; ".join(parts)


def main() -> None:
    entries = knowledge.load()
    legal = [e for e in entries if e.legal]
    other = [e for e in entries if not e.legal]
    lines = [
        "# Проверка базы знаний юристом",
        "",
        "Документ сгенерирован из `backend-v2/app/knowledge/*.yaml` скриптом `backend-v2/export_for_lawyer.py` —",
        "это ровно те тексты, которые КадастрИО показывает собственнику в отчёте и покупателю на странице объекта.",
        "",
        "**Что нужно от юриста:** по каждой записи отметить «верно» или «исправить» и, если нужно, дать",
        "правильную формулировку и норму. Особое внимание — записям с пометкой «покупателю», они публичные.",
        "",
        f"Юридических записей: **{len(legal)}**, проверено юристом: **{sum(e.legal_checked for e in legal)}**.",
        "",
        "## Вопросы, которые не сводятся к отдельной записи",
        "",
        "1. **Персональные данные покупателей (152-ФЗ).** Заявка содержит имя и телефон/ник. Они хранятся в базе",
        "   сервиса и пересылаются владельцу через Telegram (иностранный сервис). Допустимо ли это при текущем тексте",
        "   согласия? Нужна ли локализация хранения в РФ уже на пилоте? Нужен текст согласия и политики конфиденциальности.",
        "2. **LLM.** По умолчанию модель локальная (Ollama). Есть режим с API Claude (иностранный сервис): в модель уходят",
        "   только публичные факты карточки, телефоны и почта из вопросов покупателей вырезаются. Достаточно ли этого?",
        "3. **Реклама (38-ФЗ).** Сервис генерирует тексты объявлений и запрещает обещания доходности. Нужны ли",
        "   обязательные оговорки для инвестиционных объектов и в какой формулировке?",
        "4. **Привлечение средств.** Сервис только собирает контакты, деньги через него не проходят. Не делает ли",
        "   публикация инвестиционного объекта с суммой «сколько нужно привлечь» деятельность платформы по 259-ФЗ?",
        "5. **Ответственность.** Достаточен ли дисклеймер «Это не юридическая консультация…» в отчёте и на странице?",
        "",
        "## Юридические записи",
        "",
    ]
    for e in legal:
        audience = "владельцу и покупателю" if e.public else "владельцу"
        lines += [
            f"### {e.title}",
            "",
            f"- **id:** `{e.id}` · **тип объекта:** {', '.join(TYPE_NAMES[t] for t in e.types)} · **кому видно:** {audience}",
            f"- **Когда показывается:** {_condition(e)}",
            f"- **Серьёзность:** {e.badge or e.severity or '—'}",
            f"- **Источник:** {e.source or '—'} (сверено {e.checked_at:%d.%m.%Y})",
            "",
            f"> {e.text}",
            "",
        ]
        if e.how:
            lines += [f"**Как исправить (совет владельцу):** {e.how}", ""]
        if e.public:
            lines += [f"**Покупателю:** {e.public}", ""]
        lines += ["- [ ] верно  - [ ] исправить: ______________________", ""]
    lines += [
        "## Прочие записи (практика рынка, не нормы)",
        "",
        "Юрист может пропустить, но стоит пробежать глазами формулировки.",
        "",
    ]
    for e in other:
        lines.append(f"- **{e.title}** (`{e.id}`): {e.text}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{OUT} — {len(legal)} юридических записей, {len(other)} прочих")


if __name__ == "__main__":
    main()
