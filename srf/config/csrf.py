from django.middleware.csrf import CsrfViewMiddleware
from django.conf import settings


class OpenCsrfMiddleware(CsrfViewMiddleware):
    """
    ALLOWED_HOSTS=['*'] bo'lsa istalgan origindan POST qabul qiladi.
    Ngrok, tunnel, yoki har qanday domen orqali admin/login ishlaydi.
    """

    def _check_origin(self, request, good_origin):
        if '*' in getattr(settings, 'ALLOWED_HOSTS', []):
            return True
        return super()._check_origin(request, good_origin)

    def process_view(self, request, callback, callback_args, callback_kwargs):
        if '*' in getattr(settings, 'ALLOWED_HOSTS', []):
            # Referer/Origin headerini host bilan moslashtirish
            request.META.setdefault(
                'HTTP_REFERER',
                request.build_absolute_uri('/')
            )
        return super().process_view(request, callback, callback_args, callback_kwargs)
