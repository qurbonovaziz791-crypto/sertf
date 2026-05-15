import uuid
from django.db import models
from django.urls import reverse


def certificate_upload_path(instance, filename):
    return f'certificates/{instance.uuid}.pdf'


class Certificate(models.Model):
    uuid        = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    file        = models.FileField(upload_to=certificate_upload_path)
    title       = models.CharField(max_length=255, blank=True, verbose_name='Sarlavha')
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='Yuklangan vaqt')
    download_count = models.PositiveIntegerField(default=0, verbose_name='Yuklab olishlar soni')

    class Meta:
        verbose_name        = 'Sertifikat'
        verbose_name_plural = 'Sertifikatlar'
        ordering            = ['-uploaded_at']
        indexes             = [models.Index(fields=['uuid'])]

    def __str__(self):
        return self.title or str(self.uuid)

    def get_download_url(self):
        return reverse('certificate_download', kwargs={'cert_uuid': self.uuid})

    def get_qr_url(self):
        return reverse('certificate_qr', kwargs={'cert_uuid': self.uuid})

    def get_detail_url(self):
        return reverse('certificate_detail', kwargs={'cert_uuid': self.uuid})
