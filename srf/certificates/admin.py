from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Certificate


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display  = ('title_or_uuid', 'uuid_short', 'uploaded_at', 'download_count', 'actions_col')
    list_display_links = ('title_or_uuid',)
    search_fields = ('uuid', 'title')
    ordering      = ('-uploaded_at',)
    readonly_fields = ('uuid', 'uploaded_at', 'download_count', 'download_link', 'qr_preview')
    list_per_page = 25

    fields = ('title', 'file', 'uuid', 'uploaded_at', 'download_count', 'download_link', 'qr_preview')

    def title_or_uuid(self, obj):
        return obj.title or str(obj.uuid)
    title_or_uuid.short_description = 'Sarlavha / UUID'

    def uuid_short(self, obj):
        s = str(obj.uuid)
        return format_html('<code style="font-size:12px;">{}</code>', s[:8] + '…')
    uuid_short.short_description = 'UUID'

    def download_link(self, obj):
        url = reverse('certificate_download', kwargs={'cert_uuid': obj.uuid})
        return format_html(
            '<a href="{}" target="_blank" class="button">'
            '<i class="fas fa-download"></i> PDF ni ochish</a>', url
        )
    download_link.short_description = 'Yuklab olish havolasi'

    def qr_preview(self, obj):
        if not obj.pk:
            return '—'
        url = reverse('certificate_qr', kwargs={'cert_uuid': obj.uuid})
        return format_html(
            '<img src="{}" style="width:160px;height:160px;border:1px solid #e2e8f0;'
            'border-radius:8px;padding:4px;" alt="QR Code">', url
        )
    qr_preview.short_description = 'QR Kod'

    def actions_col(self, obj):
        dl  = reverse('certificate_download', kwargs={'cert_uuid': obj.uuid})
        det = reverse('certificate_detail',   kwargs={'cert_uuid': obj.uuid})
        return format_html(
            '<a href="{}" target="_blank" title="PDF" style="margin-right:8px;">'
            '<i class="fas fa-file-pdf text-danger"></i></a>'
            '<a href="{}" target="_blank" title="Detail">'
            '<i class="fas fa-qrcode text-primary"></i></a>',
            dl, det,
        )
    actions_col.short_description = 'Havolalar'
