from django.contrib import admin
from django.urls import path
from django.views.generic.base import RedirectView
from django.urls import include
from django.conf import settings
from django.conf.urls.static import static

# 🛠️ FIXED: Added 'unsubscribe_page' to the imports below
from main.views import (
    portal, main_page,
    radio_page, companion_workbooks_page, shop_page, community_page,
    backstory_page, response_to_windrush_page, books_page, music_page,
    film_archives_page, photo_gallery_page, merangel_art_page, rainbows_end_page,
    response_to_windrush_youtubepoems_page,
    device_test,uk_photos_page, egypt_photos_page, kenya_photos_page,
    unsubscribe_page, windrush_index_view, windrush_viewer_view, health_check,
    signed_pdf_url,gallery_photos_by_category_json, maintenance_page, service_worker,
)

urlpatterns = [
    path('admin/', include('admin_honeypot.urls', namespace='admin_honeypot')),
    path(f'{settings.DJANGO_ADMIN_URL}/', admin.site.urls),
    path('', portal, name='portal'),
    path('main/', main_page, name='main'),
    path('favicon.ico', RedirectView.as_view(url='/static/mobile/images/favicon.svg', permanent=True)),
    path('radio-shows/', radio_page, name='radio-shows'),
    path('companion-workbooks/', companion_workbooks_page, name='companion_workbooks'),
    path('shop/', shop_page, name='shop'),
    path('community/', community_page, name='community'),

    path('backstory/', backstory_page, name='backstory'),
    path('response-to-windrush/', response_to_windrush_page, name='response-to-windrush'),
    path('response-to-windrush-index/', windrush_index_view, name='response-to-windrush-index'),
    path('windrush-poems/<slug:slug>/', windrush_viewer_view, name='windrush_viewer'),
    
    path('response-to-windrush-youtubepoems/', response_to_windrush_youtubepoems_page, name='response-to-windrush-youtubepoems'),

    path('books/', books_page, name='books'),
    path('music/', music_page, name='music'),
    path('film_archives/', film_archives_page, name='film_archives'),
    path('photo-gallery/', photo_gallery_page, name='photo_gallery'),
    path('merangels-art/', merangel_art_page, name='merangel_art'),
    path('rainbows-end/', rainbows_end_page, name='rainbows_end'),
    path('ukphotos/', uk_photos_page, name='ukphotos'),
    path('egyptphotos/', egypt_photos_page, name='egyptphotos'),
    path('kenyaphotos/', kenya_photos_page, name='kenyaphotos'),
    path('maintenance/', maintenance_page, name='maintenance'),
    path('health/', health_check, name='health-check'),
    path('api/signed-pdf/<int:workbook_id>/', signed_pdf_url, name='signed_pdf_url'),
    path('api/gallery-photos/<str:category>/', gallery_photos_by_category_json, name='gallery_photos_by_category_json'),
    path('sw.js', service_worker, name='service_worker'),
    
    # 🛠️ FIXED: Added the secure routing path for the base64 encoded token strings
    path('unsubscribe/<str:uidb64>/', unsubscribe_page, name='unsubscribe'),
    
    # Test route for device detection
    path('device-test/', device_test, name='device-test'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    
# ====================== ERROR ROUTING ======================
# Django looks for these specific variable names
handler404 = 'main.views.custom_404'
handler500 = 'main.views.custom_500'
handler403 = 'main.views.custom_403'