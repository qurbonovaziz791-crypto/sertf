import io
import os
import re
import qrcode
import qrcode.image.svg

from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, FileResponse, Http404
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.cache import cache_page
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Sum

from .models import Certificate

_CHUNK = 8 * 1024 * 1024  # 8 MB chunk for range responses


def _file_iterator(path, start=0, length=None):
    remaining = length
    with open(path, 'rb') as f:
        f.seek(start)
        while True:
            chunk_size = _CHUNK if remaining is None else min(_CHUNK, remaining)
            data = f.read(chunk_size)
            if not data:
                break
            yield data
            if remaining is not None:
                remaining -= len(data)
                if remaining <= 0:
                    break


# ── Public: Download PDF ──────────────────────────────────────────────────────

@require_GET
def certificate_download(request, cert_uuid):
    """
    /cefr/certificates/<uuid>.pdf
    Inline viewer uchun Range request qo'llab-quvvatlaydi.
    ?download=1  →  attachment (qurilmaga saqlash)
    """
    cert = get_object_or_404(Certificate, uuid=cert_uuid)

    Certificate.objects.filter(pk=cert.pk).update(
        download_count=cert.download_count + 1
    )

    try:
        file_path = cert.file.path
        file_size = cert.file.size
    except Exception:
        raise Http404("Fayl topilmadi")

    if not os.path.exists(file_path):
        raise Http404("Fayl topilmadi")

    disposition = 'attachment' if request.GET.get('download') else 'inline'
    filename = f'sertifikat-{cert.uuid}.pdf'

    range_header = request.META.get('HTTP_RANGE', '').strip()
    range_match = re.match(r'bytes=(\d+)-(\d*)', range_header) if range_header else None

    if range_match:
        first = int(range_match.group(1))
        last_str = range_match.group(2)
        last = int(last_str) if last_str else file_size - 1
        last = min(last, file_size - 1)
        length = last - first + 1

        response = HttpResponse(
            _file_iterator(file_path, start=first, length=length),
            status=206,
            content_type='application/pdf',
        )
        response['Content-Range'] = f'bytes {first}-{last}/{file_size}'
        response['Content-Length'] = length
    else:
        response = HttpResponse(
            _file_iterator(file_path),
            status=200,
            content_type='application/pdf',
        )
        response['Content-Length'] = file_size

    response['Accept-Ranges'] = 'bytes'
    response['Content-Disposition'] = f'{disposition}; filename="{filename}"'
    response['Cache-Control'] = 'public, max-age=86400'
    return response


# ── Public: QR Code PNG ───────────────────────────────────────────────────────

@require_GET
@cache_page(60 * 60 * 24)  # 24 soat cache — UUID o'zgarmaydi
def certificate_qr(request, cert_uuid):
    """
    /cefr/certificates/<uuid>/qr/
    QR kod PNG rasmini qaytaradi.
    """
    cert = get_object_or_404(Certificate, uuid=cert_uuid)

    download_url = request.build_absolute_uri(cert.get_download_url())

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(download_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)

    return HttpResponse(buf, content_type='image/png')


# ── Public: Certificate detail page ──────────────────────────────────────────

@require_GET
def certificate_detail(request, cert_uuid):
    """
    /cefr/certificates/<uuid>/
    QR kod + yuklab olish havolasini ko'rsatadi.
    """
    cert = get_object_or_404(Certificate, uuid=cert_uuid)
    download_url = request.build_absolute_uri(cert.get_download_url())
    return render(request, 'certificates/detail.html', {
        'cert': cert,
        'download_url': download_url,
    })


# ── Staff-only: List all certificates ────────────────────────────────────────

@staff_member_required
@require_GET
def certificate_list(request):
    """
    /cefr/  — barcha sertifikatlar ro'yxati (faqat admin/staff).
    """
    qs = Certificate.objects.only('uuid', 'title', 'uploaded_at', 'download_count')
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get('page', 1))
    total_downloads = qs.aggregate(t=Sum('download_count'))['t'] or 0
    return render(request, 'certificates/list.html', {'page': page, 'total_downloads': total_downloads})


# ── Staff-only: Upload ────────────────────────────────────────────────────────

@staff_member_required
@require_http_methods(['GET', 'POST'])
def certificate_upload(request):
    """
    /cefr/upload/  — yangi PDF yuklash (faqat admin/staff).
    """
    if request.method == 'POST':
        f = request.FILES.get('pdf')
        title = request.POST.get('title', '').strip()

        errors = []
        if not f:
            errors.append('PDF fayl tanlanmadi.')
        elif not f.name.lower().endswith('.pdf'):
            errors.append('Faqat PDF fayl yuklash mumkin.')
        elif f.size > 20 * 1024 * 1024:
            errors.append('Fayl hajmi 20 MB dan oshmasligi kerak.')

        if errors:
            return render(request, 'certificates/upload.html', {'errors': errors})

        with transaction.atomic():
            cert = Certificate.objects.create(title=title)
            cert.file = f
            cert.save()

        return redirect('certificate_detail', cert_uuid=cert.uuid)

    return render(request, 'certificates/upload.html')


# ── Staff-only: Delete ────────────────────────────────────────────────────────

@staff_member_required
@require_http_methods(['POST'])
def certificate_delete(request, cert_uuid):
    cert = get_object_or_404(Certificate, uuid=cert_uuid)
    try:
        cert.file.delete(save=False)
    except Exception:
        pass
    cert.delete()
    return redirect('certificate_list')


# ── Error handlers ────────────────────────────────────────────────────────────

def error_404(request, exception=None):
    return render(request, '404.html', status=404)


def error_500(request):
    return render(request, '500.html', status=500)
