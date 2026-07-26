from django.conf import settings
from django.contrib import messages
from django.contrib.staticfiles import finders
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django_ratelimit.core import is_ratelimited
from django_ratelimit.decorators import ratelimit

from .forms import EmailSignupForm
from .maintenance import maintenance_mode
from .models import (
    Audio,
    Book,
    EmailSignup,
    Film,
    GalleryPhoto,
    MusicTrack,
    Poem,
    Product,
    Workbook,
)

import resend


# ====================== PROXY-SAFE IP DETECTION ======================
def get_client_ip(group, request):
    """
    Safely extracts the user's real IP address even behind cloud 
    reverse proxies/load balancers like Render. Prevents global site lockouts.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


# ====================== UNIVERSAL HYBRID SYSTEM HELPER ======================
def render_hybrid(request, template_name, context=None):
    if context is None:
        context = {}

    try:
        user_agent = request.user_agent
        is_mobile_or_tablet = user_agent.is_mobile or user_agent.is_tablet
    except AttributeError:
        is_mobile_or_tablet = False

    client_hint = request.COOKIES.get('oln_device_type')
    if client_hint in ('mobile', 'desktop'):
        folder = client_hint
    else:
        folder = 'mobile' if is_mobile_or_tablet else 'desktop'

    context['mobile_template'] = f'mobile/{template_name}'
    context['desktop_template'] = f'desktop/{template_name}'
    context['is_mobile'] = (folder == 'mobile')

    return render(request, 'master_wrapper.html', context)


# ====================== AUTOMATED UNSUBSCRIBE HANDLING ======================
def unsubscribe_page(request, uidb64):
    """Decrypts user and cleanly shifts subscription status to inactive"""
    try:
        email = force_str(urlsafe_base64_decode(uidb64))
        subscriber = EmailSignup.objects.get(email=email)
        subscriber.is_active = False
        subscriber.save()
        return render_hybrid(request, 'unsubscribed_success.html', {'email': email})
    except (TypeError, ValueError, OverflowError, EmailSignup.DoesNotExist):
        return render_hybrid(request, 'unsubscribed_error.html')


# ====================== EMAIL SENDING FUNCTION ======================
def send_welcome_email(email: str, request=None):
    """Send welcome email with links to free workbooks"""
    if not settings.RESEND_API_KEY:
        print("Warning: RESEND_API_KEY not set. Email not sent.")
        return False

    try:
        resend.api_key = settings.RESEND_API_KEY

        workbooks = Workbook.objects.all()[:3]
        
        links_html = ""
        for wb in workbooks:
            if wb.pdf_file:
                file_url = wb.pdf_file.url
                if request and not (file_url.startswith('http://') or file_url.startswith('https://')):
                    file_url = request.build_absolute_uri(file_url)
                
                links_html += f'<li><a href="{file_url}" style="color:#5588ff; font-weight:bold;">Download {wb.title}</a></li>'

        if not links_html:
            links_html = "<li>No workbooks available at this moment. Please check back soon!</li>"

        uidb64 = urlsafe_base64_encode(force_bytes(email))
        if request:
            domain = request.build_absolute_uri('/')[:-1]
        else:
            domain = "https://oln4peace.org"
        
        unsubscribe_url = f"{domain}/unsubscribe/{uidb64}/"

        html_content = f"""
        <div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px;">
            <h2 style="color: #5588ff; margin-top: 0;">Thank You for Subscribing!</h2>
            <p>We're happy to have you as part of the One Love Nation community.</p>
            <p>Here are your <strong>free Companion Workbooks</strong>:</p>
            <ul style="padding-left: 20px; line-height: 1.8;">
                {links_html}
            </ul>
            <p>You can also access your workbooks through the online reading engine on the <a href="https://oln4peace.org/companion-workbooks" style="color:#5588ff;">Companion Workbooks</a> page.</p>
            <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
            <p style="text-align: center; margin: 0;">
                <a href="{unsubscribe_url}" style="font-size: 0.85em; color: #999; text-decoration: none;">Unsubscribe from these emails</a>
            </p>
        </div>
        """

        params = {
            "from": "One Love Nation <guides@oln4Peace.org>",
            "to": email,
            "subject": "Your Free Companion Workbooks - One Love Nation",
            "html": html_content,
        }

        resend.Emails.send(params)
        print(f"✅ Email sent successfully to {email}")
        return True

    except Exception as e:
        print(f"❌ Failed to send email to {email}: {e}")
        return False


# ====================== VIEWS ======================

@ratelimit(key=get_client_ip, rate='50/m', block=True)
def portal(request):
    return render_hybrid(request, 'portal.html')


@ratelimit(key=get_client_ip, rate='100/m', block=True)
def main_page(request):
    music_track = MusicTrack.objects.first()  
    return render_hybrid(request, 'main.html', {
        'music_track': music_track
    })


@ratelimit(key=get_client_ip, rate='80/m', block=True)
def radio_page(request): 
    audios = Audio.objects.only('id', 'audio_file').order_by('id')[:14]
    return render_hybrid(request, 'radio-shows.html', {'audios': audios})


@ratelimit(key=get_client_ip, rate='80/m', block=True)
def music_page(request): 
    music = MusicTrack.objects.only('id', 'title', 'slug', 'audio_file')
    # Card play buttons look up their preview clip by slug (see data-track-slug
    # in music.html) rather than by DB id, so admin can add/replace tracks
    # without ever touching the template.
    track_urls = {
        track.slug: track.audio_file.url
        for track in music
        if track.slug and track.audio_file
    }
    return render_hybrid(request, 'music.html', {
        'music': music,
        'track_urls': track_urls,
    })


@ratelimit(key=get_client_ip, rate='60/m', block=True)
def photo_gallery_page(request): 
    photos = GalleryPhoto.objects.only('id', 'image')
    return render_hybrid(request, 'photo_gallery.html', {'photos': photos})


@ratelimit(key=get_client_ip, rate='80/m', block=True)
def companion_workbooks_page(request):
    if request.method == 'POST':
        if is_ratelimited(request, group='companion_workbooks', key=get_client_ip, rate='2/m', method='POST', increment=True):
            messages.error(request, "You're submitting too fast. Please wait a moment.")
            return redirect('companion_workbooks')
        
        if is_ratelimited(request, group='companion_workbooks', key=get_client_ip, rate='10/h', method='POST', increment=True):
            messages.error(request, "You've reached the maximum number of signups for now. Try again after two hours.")
            return redirect('companion_workbooks')

        email_input = request.POST.get('email', '').strip()
        existing_signup = EmailSignup.objects.filter(email=email_input).first()

        if existing_signup:
            if existing_signup.is_active:
                messages.warning(request, "You are already subscribed. Thank you!")
                return redirect('companion_workbooks')
            else:
                existing_signup.is_active = True
                existing_signup.save()
                email_sent = send_welcome_email(existing_signup.email, request)
                
                if email_sent:
                    messages.success(request, "Welcome back! Your free workbooks have been sent to your email.")
                else:
                    messages.warning(request, "Your subscription was reactivated. We'll send the workbooks shortly.")
                return redirect('companion_workbooks')

        form = EmailSignupForm(request.POST)
        if form.is_valid():
            signup = form.save(commit=False)
            signup.save()

            email_sent = send_welcome_email(signup.email, request)

            if email_sent:
                messages.success(request, "Thank you! Your free workbooks have been sent to your email.")
            else:
                messages.warning(request, "Your email was saved successfully. We'll send the workbooks shortly.")
            
            return redirect('companion_workbooks')
        else:
            messages.error(request, "Please enter a valid email address.")
    else:
        form = EmailSignupForm()

    return render_hybrid(request, 'companion workbooks.html', {
        'companion_workbooks': Workbook.objects.all(),
        'form': form
    })


@maintenance_mode('shop')
@ratelimit(key=get_client_ip, rate='70/m', block=True)
def shop_page(request):
    return render_hybrid(request, 'shop.html', {'products': Product.objects.all()})


@ratelimit(key=get_client_ip, rate='100/m', block=True)
def community_page(request):
    return render_hybrid(request, 'community.html')


@ratelimit(key=get_client_ip, rate='30/m', block=True)
def backstory_page(request):
    return render_hybrid(request, 'backstory.html')


@ratelimit(key=get_client_ip, rate='30/m', block=True)
def response_to_windrush_page(request):
    return render_hybrid(request, 'response_to_windrush.html')


@ratelimit(key=get_client_ip, rate='70/m', block=True)
def books_page(request):
    return render_hybrid(request, 'books.html', {'books': Book.objects.all()})


@ratelimit(key=get_client_ip, rate='60/m', block=True)
def film_archives_page(request):
    return render_hybrid(request, 'film_archive.html', {'films': Film.objects.all()})


@ratelimit(key=get_client_ip, rate='80/m', block=True)
def merangel_art_page(request):
    return render_hybrid(request, 'merangel_art.html')


@ratelimit(key=get_client_ip, rate='80/m', block=True)
def rainbows_end_page(request):
    return render_hybrid(request, 'rainbows_end.html')


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def windrush_index_view(request):
    viewport_device = request.COOKIES.get('viewport_device')
    
    if viewport_device:
        is_mobile = (viewport_device == 'mobile')
    else:
        if hasattr(request, 'user_agent'):
            is_mobile = request.user_agent.is_mobile and not request.user_agent.is_tablet
        else:
            is_mobile = False

    # Fetch records with prefetched images to optimize performance across all viewports
    poems = Poem.objects.prefetch_related('images').all()

    if is_mobile:
        # ✅ FIX: Point to the index template. render_hybrid will route it to mobile/response_to_windrush_index.html
        return render_hybrid(request, 'response_to_windrush_index.html', {'poems': poems})
    
    # Desktop & Tablet Logic
    return render_hybrid(request, 'response_to_windrush_index.html', {'poems': poems})


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def windrush_viewer_view(request, slug):
    poem = get_object_or_404(Poem.objects.prefetch_related('images'), slug=slug)
    return render_hybrid(request, 'windrush_viewer.html', {'poem': poem})


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def response_to_windrush_youtubepoems_page(request):
    return render_hybrid(request, 'response_to_windrush_youtubepoems.html')


def service_worker(request):
    path = finders.find('js/sw.js')
    with open(path, 'rb') as f:
        return HttpResponse(f.read(), content_type='application/javascript')


def device_test(request):
    user_agent = request.user_agent
    context = {
        'device_type': 'hybrid_managed_view',
        'is_mobile': user_agent.is_mobile,
        'is_tablet': user_agent.is_tablet,
        'is_pc': user_agent.is_pc,
        'browser': user_agent.browser.family,
        'os': user_agent.os.family,
        'user_agent_string': request.META.get('HTTP_USER_AGENT', 'No UA'),
    }
    return render_hybrid(request, 'device_test.html', context)


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def uk_photos_page(request):
    photos = GalleryPhoto.objects.filter(category=GalleryPhoto.CATEGORY_UK)
    return render_hybrid(request, 'ukphotos.html', {'photos': photos})


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def egypt_photos_page(request):
    photos = GalleryPhoto.objects.filter(category=GalleryPhoto.CATEGORY_EGYPT)
    return render_hybrid(request, 'egyptphotos.html', {'photos': photos})


@ratelimit(key=get_client_ip, rate='50/m', block=True)
def kenya_photos_page(request):
    photos = GalleryPhoto.objects.filter(category=GalleryPhoto.CATEGORY_KENYA)
    return render_hybrid(request, 'kenyaphotos.html', {'photos': photos})


@ratelimit(key=get_client_ip, rate='120/m', block=True)
def gallery_photos_by_category_json(request, category):
    valid_categories = dict(GalleryPhoto.CATEGORY_CHOICES)
    if category not in valid_categories:
        return JsonResponse({'error': 'Unknown category'}, status=404)

    photos = (
        GalleryPhoto.objects
        .filter(category=category)
        .select_related('location')
        .order_by('location__order', 'order', 'id')
    )

    data = [
        {
            'title': p.title,
            'description': p.description,
            'url': p.image.url,
            'location': p.location.slug if p.location_id else None,
        }
        for p in photos
    ]

    return JsonResponse({
        'category': category,
        'label': valid_categories[category],
        'count': len(data),
        'photos': data,
    })


def maintenance_page(request):
    return render_hybrid(request, 'maintenance.html')


@ratelimit(key=get_client_ip, rate='30/m', block=True)
def signed_pdf_url(request, workbook_id):
    """
    Returns a fresh Cloudinary signed URL for a workbook PDF.
    Called by the frontend at PDF load time so the URL is never stale.
    """
    workbook = get_object_or_404(Workbook, id=workbook_id)
    url = workbook.get_signed_url()
    if not url:
        return JsonResponse({'error': 'No PDF available'}, status=404)
    return JsonResponse({'url': url})


def health_check(request):
    return HttpResponse("OK", status=200)
    
# ====================== ERROR HANDLERS ======================

def custom_404(request, exception):
    """Handles Page Not Found errors"""
    # Only return JSON if it's an explicit API route or an AJAX/Fetch request
    if request.path.startswith('/api/') or request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'error': 'Resource not found'}, status=404)
    
    # Otherwise, safely render your custom HTML template via render_hybrid
    return render_hybrid(request, '404.html')

def custom_500(request):
    """Handles Internal Server Errors (Crashes)"""
    if request.accepts('application/json'):
        return JsonResponse({'error': 'Internal server error. Our team has been notified.'}, status=500)
    
    # CRITICAL: We DO NOT use render_hybrid here. If the error was caused by 
    # the user_agent parser or DB, render_hybrid will crash again. 
    # Keep it simple and bulletproof.
    return render(request, '500.html', status=500)


def custom_403(request, exception):
    """Handles Permission Denied / CSRF failures"""
    if request.path.startswith('/api/') or request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'error': 'Permission denied or session expired'}, status=403)
    return render_hybrid(request, '403.html')
