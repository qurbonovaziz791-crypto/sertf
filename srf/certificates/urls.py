from django.urls import path
from . import views

urlpatterns = [
    # Staff
    path('',                                        views.certificate_list,   name='certificate_list'),
    path('upload/',                                 views.certificate_upload, name='certificate_upload'),
    path('certificates/<uuid:cert_uuid>/delete/',   views.certificate_delete, name='certificate_delete'),

    # Public
    path('certificates/<uuid:cert_uuid>/',          views.certificate_detail,   name='certificate_detail'),
    path('certificates/<uuid:cert_uuid>.pdf',       views.certificate_download, name='certificate_download'),
    path('certificates/<uuid:cert_uuid>/qr/',       views.certificate_qr,       name='certificate_qr'),
]
