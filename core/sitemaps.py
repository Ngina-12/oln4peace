from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticViewSitemap(Sitemap):
    """Sitemap for the site's static, publicly-crawlable pages."""
    priority = 0.7
    changefreq = 'weekly'

    def items(self):
        return [
            'portal',
            'main',
            'radio-shows',
            'companion_workbooks',
            'shop',
            'community',
            'oln-backstory',
            'response-to-windrush',
            'response-to-windrush-poems',
            'response-to-windrush-index',
            'response-to-windrush-youtubepoems',
            'books',
            'music',
            'film_archives',
            'photo_gallery',
            'merangel_art',
            'rainbows_end',
            'ukphotos',
            'egyptphotos',
            'kenyaphotos',
        ]

    def location(self, item):
        return reverse(item)