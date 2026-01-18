from django.db import IntegrityError, transaction

from shortener.models import LinkTemplate, ShortLink
from shortener.services.codegen import generate_code


class CodeGenerationError(Exception):
    pass


def create_short_link(
    *,
    target_url: str,
    payload: dict | None = None,
    template: LinkTemplate | None = None,
    max_attempts: int = 10,
) -> ShortLink:
    payload = payload or {}
    for _ in range(max_attempts):
        code = generate_code(template, payload)
        try:
            with transaction.atomic():
                return ShortLink.objects.create(
                    code=code,
                    target_url=target_url,
                    payload=payload,
                    template=template,
                )
        except IntegrityError:
            continue
    raise CodeGenerationError("Unable to generate unique code.")
