from django.contrib import admin
from django.utils.html import format_html

from .models import ClickEvent, ImportBatch, ImportRow, LinkTemplate, ShortLink


@admin.register(LinkTemplate)
class LinkTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "pattern", "created_at")
    search_fields = ("name", "pattern")
    list_filter = ("created_at",)


@admin.register(ShortLink)
class ShortLinkAdmin(admin.ModelAdmin):
    list_display = ("code", "target_url", "template", "is_active", "created_at")
    search_fields = ("code", "target_url", "template__name")
    list_filter = ("is_active", "created_at", "template")


@admin.register(ClickEvent)
class ClickEventAdmin(admin.ModelAdmin):
    list_display = ("short_link", "ip", "created_at")
    search_fields = ("short_link__code", "ip", "user_agent")
    list_filter = ("created_at",)


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "created_at", "export_link", "qr_link")
    list_filter = ("status", "created_at")
    readonly_fields = (
        "export_link",
        "qr_link",
        "created_at",
        "started_at",
        "finished_at",
    )

    def export_link(self, obj: ImportBatch) -> str:
        if not obj.export_file:
            return "-"
        return format_html('<a href="{}">export.xlsx</a>', obj.export_file.url)

    def qr_link(self, obj: ImportBatch) -> str:
        if not obj.qr_zip_file:
            return "-"
        return format_html('<a href="{}">qrs.zip</a>', obj.qr_zip_file.url)

    export_link.short_description = "Экспорт"
    qr_link.short_description = "QR архив"


@admin.register(ImportRow)
class ImportRowAdmin(admin.ModelAdmin):
    list_display = ("batch", "row_number", "status", "short_link")
    search_fields = ("batch__id", "source_url", "short_link__code")
    list_filter = ("status",)
