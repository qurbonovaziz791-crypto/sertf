import io
import uuid
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from .models import Certificate

User = get_user_model()

TINY_PDF = (
    b'%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n'
    b'2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'
    b'3 0 obj<</Type/Page/MediaBox[0 0 3 3]>>endobj\n'
    b'xref\n0 4\n0000000000 65535 f\n'
    b'0000000009 00000 n\n0000000058 00000 n\n'
    b'0000000115 00000 n\ntrailer<</Size 4/Root 1 0 R>>\n'
    b'startxref\n190\n%%EOF'
)


def make_pdf_file(name='test.pdf'):
    return SimpleUploadedFile(name, TINY_PDF, content_type='application/pdf')


def make_cert(title='Test Sertifikat'):
    cert = Certificate.objects.create(title=title)
    cert.file = make_pdf_file()
    cert.save()
    return cert


def make_staff():
    u = User.objects.create_user('staffuser', password='pass123', is_staff=True)
    return u


def make_user():
    u = User.objects.create_user('normaluser', password='pass123', is_staff=False)
    return u


# ── Model tests ───────────────────────────────────────────────────────────────

class CertificateModelTest(TestCase):

    def test_uuid_auto_generated(self):
        cert = Certificate.objects.create(title='Test')
        self.assertIsNotNone(cert.uuid)
        self.assertIsInstance(cert.uuid, uuid.UUID)

    def test_uuid_unique(self):
        c1 = Certificate.objects.create(title='A')
        c2 = Certificate.objects.create(title='B')
        self.assertNotEqual(c1.uuid, c2.uuid)

    def test_str_returns_title(self):
        cert = Certificate.objects.create(title='My Cert')
        self.assertEqual(str(cert), 'My Cert')

    def test_str_returns_uuid_when_no_title(self):
        cert = Certificate.objects.create(title='')
        self.assertEqual(str(cert), str(cert.uuid))

    def test_download_count_default_zero(self):
        cert = Certificate.objects.create(title='X')
        self.assertEqual(cert.download_count, 0)

    def test_get_download_url(self):
        cert = Certificate.objects.create(title='X')
        url = cert.get_download_url()
        self.assertIn(str(cert.uuid), url)
        self.assertTrue(url.endswith('.pdf'))

    def test_get_qr_url(self):
        cert = Certificate.objects.create(title='X')
        url = cert.get_qr_url()
        self.assertIn(str(cert.uuid), url)
        self.assertIn('qr', url)

    def test_get_detail_url(self):
        cert = Certificate.objects.create(title='X')
        url = cert.get_detail_url()
        self.assertIn(str(cert.uuid), url)

    def test_ordering_latest_first(self):
        c1 = Certificate.objects.create(title='First')
        c2 = Certificate.objects.create(title='Second')
        certs = list(Certificate.objects.all())
        self.assertEqual(certs[0], c2)
        self.assertEqual(certs[1], c1)


# ── Download view tests ───────────────────────────────────────────────────────

class DownloadViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.cert = make_cert()

    def test_download_returns_pdf(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/pdf')

    def test_download_increments_count(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        self.client.get(url)
        self.cert.refresh_from_db()
        self.assertEqual(self.cert.download_count, 1)

    def test_download_multiple_increments(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        self.client.get(url)
        self.client.get(url)
        self.client.get(url)
        self.cert.refresh_from_db()
        self.assertEqual(self.cert.download_count, 3)

    def test_download_inline_by_default(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertIn('inline', r['Content-Disposition'])

    def test_download_attachment_with_param(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url + '?download=1')
        self.assertIn('attachment', r['Content-Disposition'])

    def test_download_wrong_uuid_returns_404(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': uuid.uuid4()})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 404)

    def test_filename_contains_uuid(self):
        url = reverse('certificate_download', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertIn(str(self.cert.uuid), r['Content-Disposition'])


# ── QR view tests ─────────────────────────────────────────────────────────────

class QRViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.cert = make_cert()

    def test_qr_returns_png(self):
        url = reverse('certificate_qr', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'image/png')

    def test_qr_content_is_valid_png(self):
        url = reverse('certificate_qr', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        content = b''.join(r.streaming_content) if hasattr(r, 'streaming_content') else r.content
        self.assertTrue(content.startswith(b'\x89PNG'))

    def test_qr_wrong_uuid_returns_404(self):
        url = reverse('certificate_qr', kwargs={'cert_uuid': uuid.uuid4()})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 404)

    def test_qr_only_get_allowed(self):
        url = reverse('certificate_qr', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.post(url)
        self.assertEqual(r.status_code, 405)


# ── Detail view tests ─────────────────────────────────────────────────────────

class DetailViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.cert = make_cert('IELTS 7.5 — Jasur Karimov')

    def test_detail_page_loads(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)

    def test_detail_shows_title(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertContains(r, 'IELTS 7.5')

    def test_detail_shows_uuid(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertContains(r, str(self.cert.uuid))

    def test_detail_wrong_uuid_returns_404(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': uuid.uuid4()})
        r = self.client.get(url)
        self.assertEqual(r.status_code, 404)

    def test_detail_contains_qr_image_tag(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertContains(r, 'qr/')

    def test_detail_contains_download_link(self):
        url = reverse('certificate_detail', kwargs={'cert_uuid': self.cert.uuid})
        r = self.client.get(url)
        self.assertContains(r, '.pdf')


# ── Upload view tests ─────────────────────────────────────────────────────────

class UploadViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.staff = make_staff()
        self.url = reverse('certificate_upload')

    def test_upload_requires_staff(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)

    def test_upload_blocked_for_normal_user(self):
        self.client.force_login(make_user())
        r = self.client.get(self.url)
        self.assertNotEqual(r.status_code, 200)

    def test_upload_page_loads_for_staff(self):
        self.client.force_login(self.staff)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_upload_creates_certificate(self):
        self.client.force_login(self.staff)
        r = self.client.post(self.url, {
            'title': 'Yangi Sertifikat',
            'pdf': make_pdf_file(),
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Certificate.objects.filter(title='Yangi Sertifikat').exists())

    def test_upload_without_file_shows_error(self):
        self.client.force_login(self.staff)
        r = self.client.post(self.url, {'title': 'No file'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'PDF fayl tanlanmadi')

    def test_upload_non_pdf_shows_error(self):
        self.client.force_login(self.staff)
        fake = SimpleUploadedFile('doc.txt', b'not a pdf', content_type='text/plain')
        r = self.client.post(self.url, {'title': 'Bad', 'pdf': fake})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Faqat PDF')

    def test_upload_redirects_to_detail(self):
        self.client.force_login(self.staff)
        r = self.client.post(self.url, {
            'title': 'Redirect Test',
            'pdf': make_pdf_file(),
        })
        cert = Certificate.objects.get(title='Redirect Test')
        self.assertRedirects(r, reverse('certificate_detail', kwargs={'cert_uuid': cert.uuid}))


# ── List view tests ───────────────────────────────────────────────────────────

class ListViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.staff = make_staff()
        self.url = reverse('certificate_list')

    def test_list_requires_staff(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)

    def test_list_loads_for_staff(self):
        self.client.force_login(self.staff)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_list_shows_certificates(self):
        Certificate.objects.create(title='Cert Alpha')
        Certificate.objects.create(title='Cert Beta')
        self.client.force_login(self.staff)
        r = self.client.get(self.url)
        self.assertContains(r, 'Cert Alpha')
        self.assertContains(r, 'Cert Beta')

    def test_list_empty_state(self):
        self.client.force_login(self.staff)
        r = self.client.get(self.url)
        self.assertContains(r, 'Hech qanday sertifikat')


# ── Delete view tests ─────────────────────────────────────────────────────────

class DeleteViewTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.staff = make_staff()

    def test_delete_requires_staff(self):
        cert = Certificate.objects.create(title='To delete')
        url = reverse('certificate_delete', kwargs={'cert_uuid': cert.uuid})
        r = self.client.post(url)
        self.assertNotEqual(r.status_code, 200)
        self.assertTrue(Certificate.objects.filter(pk=cert.pk).exists())

    def test_delete_removes_certificate(self):
        cert = Certificate.objects.create(title='Gone')
        url = reverse('certificate_delete', kwargs={'cert_uuid': cert.uuid})
        self.client.force_login(self.staff)
        r = self.client.post(url)
        self.assertRedirects(r, reverse('certificate_list'))
        self.assertFalse(Certificate.objects.filter(pk=cert.pk).exists())

    def test_delete_get_not_allowed(self):
        cert = Certificate.objects.create(title='Safe')
        url = reverse('certificate_delete', kwargs={'cert_uuid': cert.uuid})
        self.client.force_login(self.staff)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 405)


# ── Error handler tests ───────────────────────────────────────────────────────

class ErrorHandlerTest(TestCase):

    def test_404_page(self):
        r = self.client.get('/nonexistent-url-xyz/')
        self.assertEqual(r.status_code, 404)

    def test_404_contains_text(self):
        r = self.client.get('/nonexistent-url-xyz/')
        self.assertContains(r, '404', status_code=404)
