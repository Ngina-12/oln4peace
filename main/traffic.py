"""
Request tagging + human-confirmation beacon + clean traffic report (OLN4PEACE).

What lives here:
  TrafficMiddleware   Tags every dynamic request as user / crawler / bot / scanner /
                      background / webhook and keeps one counter row per day per kind.
                      Static files never reach it (WhiteNoise answers them first), and
                      /health/ pings are skipped.
  beacon              POST /api/beacon/. static/js/beacon.js calls it once a real person is
                      probably on the page. Counts human page views + unique visitors.
  build_report /      A tidy CSV summary (one row per day) plus a top-pages CSV, emailed to
  email_report /      ADMIN_NOTIFY_EMAIL through Resend.
  report_trigger

No cookies are used: a "visitor" is a daily-rotating hash of IP + browser, so people can't
be followed from one day to the next.
"""
import csv
import hashlib
import hmac
import io
import json
import logging
import os
import re
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from .models import DailyPageView, DailyTraffic, DailyVisitor

log = logging.getLogger('traffic')

KINDS = ('user', 'crawler', 'bot', 'scanner', 'background', 'webhook')

# Self-declared bots: search engines, AI crawlers, link previews, uptime monitors.
CRAWLER_UA = re.compile(
    r'googlebot|google-inspectiontool|googleother|adsbot-google|bingbot|bingpreview|duckduckbot|'
    r'baiduspider|yandex|applebot|facebookexternalhit|facebot|twitterbot|linkedinbot|slackbot|'
    r'whatsapp|telegrambot|discordbot|pinterest|oai-searchbot|gptbot|chatgpt-user|claudebot|'
    r'claude-user|claude-searchbot|anthropic|perplexitybot|ccbot|bytespider|amazonbot|petalbot|'
    r'semrushbot|ahrefsbot|mj12bot|dotbot|uptimerobot|pingdom|statuscake|betteruptime',
    re.I,
)

# Scripts and libraries that don't announce themselves as a crawler.
GENERIC_BOT_UA = re.compile(
    r'bot|crawl|spider|scrape|slurp|curl|wget|python-requests|python-urllib|aiohttp|httpx|'
    r'go-http-client|java/|okhttp|libwww|scrapy|headless|phantomjs|selenium|puppeteer|'
    r'playwright|axios|node-fetch|postman|http-client',
    re.I,
)

SCANNER_PREFIXES = (
    '/wp-', '/wordpress', '/xmlrpc', '/.env', '/.git', '/phpmyadmin', '/pma', '/cgi-bin',
    '/vendor/', '/server-status', '/actuator', '/config', '/backup', '/shell', '/boaform',
    '/administrator',
)
SCANNER_SUFFIXES = (
    '.php', '.asp', '.aspx', '.jsp', '.cgi', '.env', '.sql', '.bak', '.old', '.zip', '.tar.gz',
)

# Paths the beacon must never record as a "page".
NON_PAGE_PREFIXES = ('/api/', '/admin/', '/stripe-webhook/', '/health/', '/sw.js', '/unsubscribe/')


# ---------------------------------------------------------------- helpers
def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')


def _ip_key(group, request):
    return _client_ip(request)


def _real_admin_prefix():
    return '/' + getattr(settings, 'DJANGO_ADMIN_URL', 'this-admin').strip('/') + '/'


def _is_scanner_path(path):
    lowered = path.lower()
    if lowered.startswith('/admin/') and not lowered.startswith(_real_admin_prefix().lower()):
        return True  # the admin_honeypot lives here; nobody legitimate visits it
    return lowered.startswith(SCANNER_PREFIXES) or lowered.endswith(SCANNER_SUFFIXES)


def _is_non_page(path):
    lowered = path.lower()
    return (
        lowered.startswith(NON_PAGE_PREFIXES)
        or lowered.startswith(_real_admin_prefix().lower())
        or _is_scanner_path(path)
    )


def classify(request):
    """Return the 'kind' of a request. Order matters: first match wins."""
    path = request.path
    ua = request.META.get('HTTP_USER_AGENT', '')

    if path == '/health/':
        return 'infra'
    if path == '/stripe-webhook/':
        return 'webhook'
    if _is_scanner_path(path):
        return 'scanner'
    if CRAWLER_UA.search(ua) or path in ('/robots.txt', '/sitemap.xml'):
        return 'crawler'
    if not ua or GENERIC_BOT_UA.search(ua):
        return 'bot'

    dest = request.headers.get('Sec-Fetch-Dest')
    if (
        path.startswith('/api/')
        or path in ('/sw.js', '/favicon.ico')
        or request.headers.get('X-Template-Swap') == 'true'
        or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or (dest and dest not in ('document', 'iframe'))
    ):
        return 'background'
    return 'user'


def bump(model, **lookup):
    """Race-safe 'count += 1' for a row identified by lookup (creates it on first use)."""
    if model.objects.filter(**lookup).update(count=F('count') + 1):
        return
    try:
        with transaction.atomic():
            model.objects.create(count=1, **lookup)
    except IntegrityError:  # another request created it a moment ago
        model.objects.filter(**lookup).update(count=F('count') + 1)


def visitor_hash(request, day):
    raw = '|'.join([
        settings.SECRET_KEY,
        day.isoformat(),
        _client_ip(request),
        request.META.get('HTTP_USER_AGENT', ''),
    ])
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]


# ---------------------------------------------------------------- middleware
class TrafficMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            kind = classify(request)
            if kind != 'infra':
                # Browser-looking visitor hitting a URL that doesn't exist, with no referring
                # page: almost always a scanner, not a person with a broken link.
                if (
                    kind == 'user'
                    and response.status_code == 404
                    and not request.META.get('HTTP_REFERER')
                ):
                    kind = 'scanner'
                bump(DailyTraffic, date=timezone.localdate(), kind=kind)
                log.info(
                    'kind=%s ip=%s status=%s %s %s',
                    kind, _client_ip(request), response.status_code, request.method, request.path,
                )
        except Exception:  # noqa: BLE001 -- analytics must never break the site
            log.exception('traffic tagging failed')
        return response


# ---------------------------------------------------------------- beacon
@csrf_exempt
@require_POST
@ratelimit(key=_ip_key, rate='30/m', block=True)
def beacon(request):
    """POST /api/beacon/ -- sent by static/js/beacon.js when a real person is probably there."""
    try:
        ua = request.META.get('HTTP_USER_AGENT', '')
        if not ua or CRAWLER_UA.search(ua) or GENERIC_BOT_UA.search(ua):
            return HttpResponse(status=204)
        if len(request.body) > 2048:
            return HttpResponse(status=204)

        data = json.loads(request.body or b'{}')
        path = str(data.get('p', ''))[:200] if isinstance(data, dict) else ''
        if not path.startswith('/') or _is_non_page(path):
            return HttpResponse(status=204)

        match = resolve(path)  # URLs that don't exist are ignored
        # Parametrised routes (e.g. /windrush-poems/<slug>/) are stored as the route pattern, so
        # nobody can create unlimited rows, and nothing personal (like an unsubscribe token) is kept.
        page = path if not match.kwargs else '/' + match.route.lstrip('^')

        today = timezone.localdate()
        DailyVisitor.objects.get_or_create(date=today, visitor_hash=visitor_hash(request, today))
        bump(DailyPageView, date=today, path=page[:200])
    except (ValueError, Resolver404):
        pass
    except Exception:  # noqa: BLE001 -- analytics must never raise
        log.exception('beacon failed')
    return HttpResponse(status=204)


# ---------------------------------------------------------------- report
def build_report(days=7):
    """Return (daily_summary_csv, top_pages_csv, plain_text_summary) for the last `days` days."""
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    span = (start, end)

    counts = {(r.date, r.kind): r.count for r in DailyTraffic.objects.filter(date__range=span)}
    visitors = dict(
        DailyVisitor.objects.filter(date__range=span)
        .values_list('date').annotate(n=Count('id')).order_by('date')
    )
    views = dict(
        DailyPageView.objects.filter(date__range=span)
        .values_list('date').annotate(n=Sum('count')).order_by('date')
    )

    header = ['date', 'human_visitors', 'human_page_views']
    header += [kind + '_requests' for kind in KINDS] + ['total_requests']

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    totals = [0] * (len(header) - 1)
    for i in range(days):
        day = start + timedelta(days=i)
        by_kind = [counts.get((day, kind), 0) for kind in KINDS]
        row = [visitors.get(day, 0), views.get(day, 0)] + by_kind + [sum(by_kind)]
        writer.writerow([day.isoformat()] + row)
        totals = [a + b for a, b in zip(totals, row)]
    writer.writerow(['TOTAL'] + totals)
    summary_csv = buf.getvalue()

    top = (
        DailyPageView.objects.filter(date__range=span)
        .values('path').annotate(n=Sum('count')).order_by('-n')[:25]
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['page', 'human_page_views'])
    for row in top:
        writer.writerow([row['path'], row['n']])
    pages_csv = buf.getvalue()

    kind_lines = '\n'.join(
        '  {}: {}'.format(kind, n) for kind, n in zip(KINDS, totals[2:-1])
    )
    text = (
        'OLN4PEACE traffic, {} to {}\n\n'
        'Confirmed human page views: {}\n'
        'Human visitor-days: {}  (one person visiting on 3 different days counts as 3)\n\n'
        'All dynamic requests: {}\n{}\n\n'
        '"user" requests look human but are not all confirmed by the beacon; the human page view '
        'figure above is the conservative one. Static files and health checks are not counted.\n'
        'CSV files attached: daily summary and top pages.'
    ).format(start, end, totals[1], totals[0], totals[-1], kind_lines)
    return summary_csv, pages_csv, text


def email_report(days=7):
    """Email the report to ADMIN_NOTIFY_EMAIL via Resend. Returns (ok, message)."""
    admin_email = getattr(settings, 'ADMIN_NOTIFY_EMAIL', None)
    if not settings.RESEND_API_KEY or not admin_email:
        return False, 'RESEND_API_KEY or ADMIN_NOTIFY_EMAIL is not set.'

    summary_csv, pages_csv, text = build_report(days)
    stamp = timezone.localdate().isoformat()
    try:
        import resend
        from .views import SHOP_FROM

        resend.api_key = settings.RESEND_API_KEY
        resend.Emails.send({
            'from': SHOP_FROM,
            'to': admin_email,
            'subject': '[OLN] Traffic report ' + stamp,
            'html': '<pre style="font-family: inherit; white-space: pre-wrap;">'
                    + escape(text) + '</pre>',
            'attachments': [
                {'filename': 'traffic-daily-' + stamp + '.csv',
                 'content': list(summary_csv.encode('utf-8'))},
                {'filename': 'traffic-pages-' + stamp + '.csv',
                 'content': list(pages_csv.encode('utf-8'))},
            ],
        })
    except Exception as e:  # noqa: BLE001 -- external Resend API boundary
        log.exception('traffic report email failed')
        return False, 'Email failed: {}'.format(e)
    return True, 'Report emailed to {}.'.format(admin_email)


@require_POST
@ratelimit(key=_ip_key, rate='5/h', block=True)
def report_trigger(request):
    """
    POST /api/traffic-report/ with header  X-Report-Token: <TRAFFIC_REPORT_TOKEN>
    Lets a free external scheduler trigger the weekly email. Anything without the token gets a 404.
    """
    expected = os.environ.get('TRAFFIC_REPORT_TOKEN', '')
    sent = request.headers.get('X-Report-Token', '')
    if not expected or not hmac.compare_digest(sent.encode('utf-8'), expected.encode('utf-8')):
        raise Http404
    ok, message = email_report(days=7)
    return JsonResponse({'ok': ok, 'message': message}, status=200 if ok else 500)