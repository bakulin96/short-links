import json

from django.conf import settings
from django.urls import reverse
from rest_framework import serializers

from shortener.models import ImportBatch, LinkTemplate, ShortLink
from shortener.services.shortlinks import CodeGenerationError, create_short_link


class ShortLinkCreateSerializer(serializers.Serializer):
    target_url = serializers.URLField()
    template_id = serializers.UUIDField(required=False)
    template_name = serializers.CharField(required=False)
    payload = serializers.JSONField(required=False)

    def validate(self, attrs):
        template_id = attrs.get("template_id")
        template_name = attrs.get("template_name")
        if template_id and template_name:
            raise serializers.ValidationError(
                "Provide either template_id or template_name, not both."
            )
        template = None
        if template_id:
            template = LinkTemplate.objects.filter(id=template_id).first()
            if template is None:
                raise serializers.ValidationError("template_id not found.")
        if template_name:
            template = LinkTemplate.objects.filter(name=template_name).first()
            if template is None:
                raise serializers.ValidationError("template_name not found.")
        attrs["template"] = template
        return attrs

    def create(self, validated_data):
        payload = validated_data.get("payload") or {}
        template = validated_data.get("template")
        target_url = validated_data["target_url"]

        try:
            return create_short_link(
                target_url=target_url,
                payload=payload,
                template=template,
            )
        except CodeGenerationError as exc:
            raise serializers.ValidationError({"code": str(exc)}) from exc


class ShortLinkReadSerializer(serializers.ModelSerializer):
    short_url = serializers.SerializerMethodField()
    qr_svg_url = serializers.SerializerMethodField()
    qr_pdf_url = serializers.SerializerMethodField()

    class Meta:
        model = ShortLink
        fields = ("id", "code", "target_url", "short_url", "qr_svg_url", "qr_pdf_url")

    def get_short_url(self, obj: ShortLink) -> str:
        path = reverse("redirect", kwargs={"code": obj.code})
        return _build_absolute_url(path, self.context.get("request"))

    def get_qr_svg_url(self, obj: ShortLink) -> str:
        path = reverse("shortener:link-qr-svg", kwargs={"link_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))

    def get_qr_pdf_url(self, obj: ShortLink) -> str:
        path = reverse("shortener:link-qr-pdf", kwargs={"link_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))


class ImportBatchCreateSerializer(serializers.ModelSerializer):
    template_id = serializers.UUIDField(required=False, write_only=True)
    template_name = serializers.CharField(required=False, write_only=True)
    default_payload = serializers.JSONField(required=False)
    status_url = serializers.SerializerMethodField()
    export_url = serializers.SerializerMethodField()
    qrs_url = serializers.SerializerMethodField()

    class Meta:
        model = ImportBatch
        fields = (
            "id",
            "status",
            "file",
            "template_id",
            "template_name",
            "default_payload",
            "status_url",
            "export_url",
            "qrs_url",
        )
        read_only_fields = ("id", "status", "status_url", "export_url", "qrs_url")

    def validate(self, attrs):
        template_id = attrs.get("template_id")
        template_name = attrs.get("template_name")
        if template_id and template_name:
            raise serializers.ValidationError(
                "Provide either template_id or template_name, not both."
            )

        template = None
        if template_id:
            template = LinkTemplate.objects.filter(id=template_id).first()
            if template is None:
                raise serializers.ValidationError("template_id not found.")
        if template_name:
            template = LinkTemplate.objects.filter(name=template_name).first()
            if template is None:
                raise serializers.ValidationError("template_name not found.")

        default_payload = attrs.get("default_payload")
        if isinstance(default_payload, str):
            try:
                parsed = json.loads(default_payload)
            except json.JSONDecodeError as exc:
                raise serializers.ValidationError(
                    {"default_payload": "Invalid JSON."}
                ) from exc
            if not isinstance(parsed, dict):
                raise serializers.ValidationError(
                    {"default_payload": "Must be a JSON object."}
                )
            attrs["default_payload"] = parsed
        attrs["template"] = template
        return attrs

    def create(self, validated_data):
        validated_data.pop("template_id", None)
        validated_data.pop("template_name", None)
        template = validated_data.pop("template", None)
        validated_data["template"] = template
        return super().create(validated_data)

    def get_status_url(self, obj: ImportBatch) -> str:
        path = reverse("shortener:batch-status", kwargs={"batch_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))

    def get_export_url(self, obj: ImportBatch) -> str:
        path = reverse("shortener:batch-export", kwargs={"batch_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))

    def get_qrs_url(self, obj: ImportBatch) -> str:
        path = reverse("shortener:batch-qrs", kwargs={"batch_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))


class ImportBatchStatusSerializer(serializers.ModelSerializer):
    export_url = serializers.SerializerMethodField()
    qrs_url = serializers.SerializerMethodField()
    is_ready = serializers.SerializerMethodField()

    class Meta:
        model = ImportBatch
        fields = (
            "id",
            "status",
            "total_rows",
            "processed_rows",
            "success_rows",
            "failed_rows",
            "created_at",
            "started_at",
            "finished_at",
            "error",
            "export_url",
            "qrs_url",
            "is_ready",
        )

    def get_export_url(self, obj: ImportBatch) -> str:
        path = reverse("shortener:batch-export", kwargs={"batch_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))

    def get_qrs_url(self, obj: ImportBatch) -> str:
        path = reverse("shortener:batch-qrs", kwargs={"batch_id": obj.id})
        return _build_absolute_url(path, self.context.get("request"))

    def get_is_ready(self, obj: ImportBatch) -> bool:
        return obj.status == ImportBatch.Status.DONE and bool(
            obj.export_file and obj.qr_zip_file
        )


class ImportBatchListSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = (
            "id",
            "status",
            "created_at",
            "total_rows",
            "processed_rows",
            "success_rows",
            "failed_rows",
        )


def _build_absolute_url(path: str, request) -> str:
    if request is not None:
        return request.build_absolute_uri(path)
    base_url = getattr(settings, "PUBLIC_BASE_URL", "")
    if base_url:
        return f"{base_url}{path}"
    return path
