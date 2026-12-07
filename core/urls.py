from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic.base import RedirectView, TemplateView
from core.sitemaps import StaticViewSitemap
from main.views import (
    backstory_page,
    books_page,
    community_page,
    companion_workbooks_page,
    create_checkout_session,
    device_test,
    egypt_photos_page,
    film_archives_page,
    gallery_photos_by_category_json,
    health_check,
    kenya_photos_page,
    main_page,
    maintenance_page,
    merangel_art_page,
    music_page,
    payment_cancelled_page,
    payment_success_page,
    photo_gallery_page,
    portal,
    radio_page,
    rainbows_end_page,
    response_to_windrush_page,
    response_to_windrush_poem_detail,
    response_to_windrush_youtubepoems_page,
    service_worker,
    shop_page,
    signed_pdf_url,
    stripe_webhook,
    uk_photos_page,
    unsubscribe_page,
    windrush_index_view,
    windrush_viewer_view,
)
from main.traffic import beacon, report_trigger
sitemaps = {
    'static': StaticViewSitemap,
}
urlpatterns = [
    path('admin/', include('admin_honeypot.urls', namespace='admin_honeypot')),
    path(f'{settings.DJANGO_ADMIN_URL}/', admin.site.urls),
    path('', portal, name='portal'),
    
    # --- UPDATED URL PATHS ---
    path('homepage/', main_page, name='main'),
    path('favicon.ico', RedirectView.as_view(url='/static/mobile/images/favicon.svg', permanent=True)),
    path('oln-radio-shows/', radio_page, name='radio-shows'),
    path('oln-companion-workbooks/', companion_workbooks_page, name='companion_workbooks'),
    path('oln-shop/', shop_page, name='shop'),
    path('community/', community_page, name='community'),

    # ---- Stripe payments ----
    path('create-checkout-session/<int:product_id>/', create_checkout_session, name='create_checkout_session'),
    path('payment-success/', payment_success_page, name='payment_success'),
    path('payment-cancelled/', payment_cancelled_page, name='payment_cancelled'),
    path('stripe-webhook/', stripe_webhook, name='stripe_webhook'),

    path('oln-backstory/', backstory_page, name='oln-backstory'),
    path('response-to-windrush/', response_to_windrush_page, name='response-to-windrush'),
    path('response-to-windrush-poems/', response_to_windrush_poem_detail, name='response-to-windrush-poems'),
    path('response-to-windrush-poems/<slug:poem_slug>/', response_to_windrush_poem_detail, name='response-to-windrush-poem-detail'),
    path('response-to-windrush-index/', windrush_index_view, name='response-to-windrush-index'),
    path('windrush-poems/<slug:slug>/', windrush_viewer_view, name='windrush_viewer'),
    
    path('response-to-windrush-youtubepoems/', response_to_windrush_youtubepoems_page, name='response-to-windrush-youtubepoems'),

    path('oln-books/', books_page, name='books'),
    path('music/', music_page, name='music'),
    path('oln-film-archives/', film_archives_page, name='film_archives'),
    path('oln-photo-gallery/', photo_gallery_page, name='photo_gallery'),
    path('merangel-108-art-gallery/', merangel_art_page, name='merangel_art'),
    path('rainbows-end/', rainbows_end_page, name='rainbows_end'),
    
    # --- REMAINING UNCHANGED PATHS ---
    path('ukphotos/', uk_photos_page, name='ukphotos'),
    path('egyptphotos/', egypt_photos_page, name='egyptphotos'),
    path('kenyaphotos/', kenya_photos_page, name='kenyaphotos'),
    path('maintenance/', maintenance_page, name='maintenance'),
    path('health/', health_check, name='health-check'),
    path('api/signed-pdf/<int:workbook_id>/', signed_pdf_url, name='signed_pdf_url'),
    path('api/gallery-photos/<str:category>/', gallery_photos_by_category_json, name='gallery_photos_by_category_json'),
    path('sw.js', service_worker, name='service_worker'),
    
    path('unsubscribe/<str:uidb64>/', unsubscribe_page, name='unsubscribe'),
    path('device-test/', device_test, name='device-test'),

    # ---- SEO: sitemap & robots ----
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
    path(
        'robots.txt',
        TemplateView.as_view(
            template_name='robots.txt',
            content_type='text/plain',
            extra_context={'admin_url': settings.DJANGO_ADMIN_URL},
        ),
        name='robots_txt',
    ),
    path('api/beacon/', beacon, name='beacon'),
    path('api/traffic-report/', report_trigger, name='traffic_report'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    
# ====================== ERROR ROUTING ======================
handler404 = 'main.views.custom_404'
handler500 = 'main.views.custom_500'
handler403 = 'main.views.custom_403'