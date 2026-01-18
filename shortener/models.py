import uuid

from django.db import models


class LinkTemplate(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="ID",
    )
    name = models.CharField(max_length=255, unique=True, verbose_name="Название")
    pattern = models.TextField(verbose_name="Шаблон")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")

    class Meta:
        verbose_name = "Шаблон ссылки"
        verbose_name_plural = "Шаблоны ссылок"

    def __str__(self) -> str:
        return self.name


class ShortLink(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="ID",
    )
    code = models.CharField(max_length=64, unique=True, verbose_name="Код")
    target_url = models.URLField(verbose_name="Целевая ссылка")
    payload = models.JSONField(default=dict, blank=True, verbose_name="Данные")
    template = models.ForeignKey(
        LinkTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="short_links",
        verbose_name="Шаблон",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    is_active = models.BooleanField(default=True, verbose_name="Активна")

    class Meta:
        verbose_name = "Короткая ссылка"
        verbose_name_plural = "Короткие ссылки"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(code=""),
                name="shortlink_code_not_empty",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} -> {self.target_url}"


class ClickEvent(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="ID",
    )
    short_link = models.ForeignKey(
        ShortLink,
        on_delete=models.CASCADE,
        related_name="clicks",
        verbose_name="Короткая ссылка",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    ip = models.GenericIPAddressField(null=True, blank=True, verbose_name="IP")
    user_agent = models.TextField(
        null=True,
        blank=True,
        verbose_name="User-Agent",
    )

    class Meta:
        verbose_name = "Клик"
        verbose_name_plural = "Клики"

    def __str__(self) -> str:
        return f"{self.short_link.code} @ {self.created_at.isoformat()}"


class ImportBatch(models.Model):
    class Status(models.TextChoices):
        QUEUED = "QUEUED", "В очереди"
        PROCESSING = "PROCESSING", "В обработке"
        DONE = "DONE", "Готово"
        FAILED = "FAILED", "Ошибка"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="ID",
    )
    file = models.FileField(upload_to="imports/", verbose_name="Файл")
    template = models.ForeignKey(
        LinkTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="import_batches",
        verbose_name="Шаблон",
    )
    default_payload = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Данные по умолчанию",
    )
    export_file = models.FileField(
        upload_to="exports/",
        null=True,
        blank=True,
        verbose_name="Экспорт",
    )
    qr_zip_file = models.FileField(
        upload_to="qrs/",
        null=True,
        blank=True,
        verbose_name="QR архив",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.QUEUED,
        verbose_name="Статус",
    )
    total_rows = models.IntegerField(default=0, verbose_name="Всего строк")
    processed_rows = models.IntegerField(default=0, verbose_name="Обработано")
    success_rows = models.IntegerField(default=0, verbose_name="Успешно")
    failed_rows = models.IntegerField(default=0, verbose_name="Ошибок")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создано")
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Начато",
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Завершено",
    )
    error = models.TextField(blank=True, verbose_name="Ошибка")

    class Meta:
        verbose_name = "Импорт"
        verbose_name_plural = "Импорты"

    def __str__(self) -> str:
        return f"{self.id} ({self.status})"


class ImportRow(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Ожидает"
        DONE = "DONE", "Готово"
        FAILED = "FAILED", "Ошибка"

    batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.CASCADE,
        related_name="rows",
        verbose_name="Пакет импорта",
    )
    row_number = models.IntegerField(verbose_name="Номер строки")
    source_url = models.URLField(blank=True, verbose_name="Исходная ссылка")
    payload = models.JSONField(default=dict, blank=True, verbose_name="Данные")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name="Статус",
    )
    error = models.TextField(blank=True, verbose_name="Ошибка")
    short_link = models.ForeignKey(
        ShortLink,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="import_rows",
        verbose_name="Короткая ссылка",
    )

    class Meta:
        verbose_name = "Строка импорта"
        verbose_name_plural = "Строки импорта"

    def __str__(self) -> str:
        return f"{self.batch_id}#{self.row_number}"
