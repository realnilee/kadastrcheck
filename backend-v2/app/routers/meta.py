from fastapi import APIRouter

from .. import field_config, schemas

router = APIRouter()


@router.get("/meta/fields", response_model=list[schemas.FieldDefOut])
async def fields():
    """Конфиг полей мастера для трёх типов (то же, что frontend-v2/lib/wizard-config.ts)."""
    return [
        schemas.FieldDefOut(
            key=f.key,
            label=f.label,
            kind=f.kind,
            step=f.step,
            types=list(f.types) if f.types else None,
            options=list(f.options) if f.options else None,
            required=f.required,
            weight=f.weight,
            group=f.group,
        )
        for f in field_config.FIELDS
    ]
