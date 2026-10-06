from django.conf import settings
from django.contrib import messages
from django.contrib.staticfiles import finders
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import csrf_exempt
from django_ratelimit.core import is_ratelimited
from django_ratelimit.decorators import ratelimit
from django.core.cache import cache
from django.template.exceptions import TemplateDoesNotExist
from django.middleware.csrf import get_token
from django.urls import reverse
from .forms import EmailSignupForm
from .models import (
    Audio,
    Book,
    EmailSignup,
    Film,
    GalleryPhoto,
    MusicTrack,
    Order,
    Poem,
    Product,
    Workbook,
)

import resend
import stripe

stripe.api_key = settings.STRIPE_SECRET_KEY

# ====================== PROXY-SAFE IP DETECTION ======================
def get_client_ip(group, request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')

# ====================== UNIVERSAL HYBRID SYSTEM HELPER ======================
def render_hybrid(request, template_name, context=None):
    if context is None:
        context = {}

    # Check for custom header indicating an AJAX template swap
    is_template_swap = request.headers.get('X-Template-Swap') == 'true'
    requested_format = request.headers.get('X-Requested-Format')
    client_hint = request.COOKIES.get('oln_device_type')

    # Determine which folder to serve based on swap request, cookie, or user agent
    if requested_format in ('mobile', 'desktop'):
        folder = requested_format
    elif client_hint in ('mobile', 'desktop'):
        folder = client_hint
    else:
        try:
            user_agent = request.user_agent
            is_mobile_or_tablet = user_agent.is_mobile or user_agent.is_tablet
            folder = 'mobile' if is_mobile_or_tablet else 'desktop'
        except AttributeError:
            folder = 'desktop' # Fallback

    active_template = f'{folder}/{template_name}'
    context['is_mobile'] = (folder == 'mobile')

    # If JS is fetching the new layout, only return the inner template HTML
    if is_template_swap:
        return render(request, active_template, context)

    # Standard full-page load
    context['active_template'] = active_template
    return render(request, 'master_wrapper.html', context)

# ====================== AUTOMATED UNSUBSCRIBE HANDLING ======================
def unsubscribe_page(request, uidb64):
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
    if not settings.RESEND_API_KEY:
        print("Warning: RESEND_API_KEY not set. Email not sent.")
        return False

    try:
        resend.api_key = settings.RESEND_API_KEY
        workbooks = Workbook.objects.order_by('id')[:3]
        
        links_html = ""
        for wb in workbooks:
            if wb.pdf_file:
                file_url = wb.pdf_file.url
                if request and not file_url.startswith(('http://', 'https://')):
                    file_url = request.build_absolute_uri(file_url)
                links_html += f'<li><a href="{file_url}" style="color:#5588ff; font-weight:bold;">Download {wb.title}</a></li>'

        if not links_html:
            links_html = "<li>No workbooks available at this moment. Please check back soon!</li>"

        uidb64 = urlsafe_base64_encode(force_bytes(email))
        
        if request:
            unsubscribe_url = request.build_absolute_uri(reverse('unsubscribe', kwargs={'uidb64': uidb64}))
            workbooks_url = request.build_absolute_uri(reverse('companion_workbooks'))
        else:
            domain = "https://oln4peace.org"
            unsubscribe_url = f"{domain}/unsubscribe/{uidb64}/"
            workbooks_url = f"{domain}/companion-workbooks"

        html_content = f"""
        <div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px;">
            <h2 style="color: #5588ff; margin-top: 0;">Thank You for Subscribing!</h2>
            <p>We're happy to have you as part of the oln4Peace community.</p>
            <p>Here are your free Companion Guide Workbooks:</p>
            <ul style="padding-left: 20px; line-height: 1.8;">
                {links_html}
            </ul>
            <p>You can also access your workbooks through the online reading engine on the <a href="{workbooks_url}" style="color:#5588ff;">Companion Workbooks</a> page.</p>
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
        return True
    except Exception as e:  # noqa: BLE001 -- external Resend API boundary; must not crash the signup flow
        print(f"❌ Failed to send email to {email}: {e}")
        return False

# ====================== PURCHASE FULFILLMENT EMAIL ======================
def send_purchase_email(order: 'Order') -> bool:
    """
    Emails the buyer their purchased digital file as an attachment.
    Called once from the Stripe webhook after a completed checkout.
    """
    if not settings.RESEND_API_KEY:
        print("Warning: RESEND_API_KEY not set. Purchase email not sent.")
        return False

    product = order.product

    if not product.pdf_file:
        print(f"⚠️ No pdf_file set on product '{product.name}' — order #{order.id} not emailed.")
        return False

    try:
        resend.api_key = settings.RESEND_API_KEY

        with product.pdf_file.open('rb') as f:
            file_bytes = f.read()

        attachment = {
            "filename": f"{product.slug or product.name}.pdf",
            "content": list(file_bytes),
        }

        html_content = f"""
        <div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px;">
            <h2 style="color: #5588ff; margin-top: 0;">Thank You for Your Purchase!</h2>
            <p>Your copy of <strong>{product.name}</strong> is attached to this email.</p>
            <p>We hope you enjoy it — thank you for supporting One Love Nation.</p>
        </div>
        """

        params = {
            "from": "One Love Nation <workbooks@oln4Peace.org>",
            "to": order.email,
            "subject": f"Your purchase: {product.name}",
            "html": html_content,
            "attachments": [attachment],
        }

        resend.Emails.send(params)
        return True
    except Exception as e:  # noqa: BLE001 -- external Resend API boundary; must not crash the webhook
        print(f"❌ Failed to send purchase email for order #{order.id}: {e}")
        return False

# ====================== VIEWS ======================

@ratelimit(key=get_client_ip, rate='50/m', block=True)
def portal(request):
    return render_hybrid(request, 'portal.html')

@ratelimit(key=get_client_ip, rate='100/m', block=True)
def main_page(request):
    music_track = MusicTrack.objects.first()  
    return render_hybrid(request, 'main.html', {'music_track': music_track})

@ratelimit(key=get_client_ip, rate='80/m', block=True)
def radio_page(request): 
    cache_key = 'radio_audios_first_14'
    
    audios = cache.get(cache_key)
    
    if not audios:
        audios = list(Audio.objects.only('id', 'audio_file').order_by('id')[:14])
        
        cache.set(cache_key, audios, timeout=900)
    return render_hybrid(request, 'radio-shows.html', {'audios': audios})
@ratelimit(key=get_client_ip, rate='80/m', block=True)
def music_page(request): 
    cache_key_music = 'music_track_list'
    cache_key_urls = 'music_track_urls'
    
    music = cache.get(cache_key_music)
    track_urls = cache.get(cache_key_urls)
    
    if music is None or track_urls is None:
        music = list(MusicTrack.objects.only('id', 'title', 'slug', 'audio_file'))
        
        track_urls = {
            track.slug: track.audio_file.url for track in music if track.slug and track.audio_file
        }
        
        cache.set(cache_key_music, music, timeout=900)
        cache.set(cache_key_urls, track_urls, timeout=900)

    return render_hybrid(request, 'music.html', {'music': music, 'track_urls': track_urls})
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
        'companion_workbooks': Workbook.objects.order_by('id'),
        'form': form
    })

@ratelimit(key=get_client_ip, rate='70/m', block=True)
def shop_page(request):
    get_token(request)  # forces the csrftoken cookie onto this page (no <form> here otherwise)
    by_slug = {p.slug: p for p in Product.objects.all()}
    return render_hybrid(request, 'shop.html', {
        'trilogy_product': by_slug.get('the-deep-shift-trilogy'),
        'book1_product': by_slug.get('the-grand-remonstrance'),
        'book2_product': by_slug.get('we-are-out-out'),
        'book3_product': by_slug.get('the-absolute-end-of-evil'),
    })
# ====================== STRIPE PAYMENTS ======================
@ratelimit(key=get_client_ip, rate='20/m', block=True)
def create_checkout_session(request, product_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    product = get_object_or_404(Product, id=product_id)

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'gbp',
                    'product_data': {
                        'name': product.name,
                    },
                    # NOTE: assumes Product.price is a Decimal/number in whole
                    # dollars — adjust this conversion if your Product model
                    # stores price differently (e.g. already in cents).
                    'unit_amount': int(product.price * 100),
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=request.build_absolute_uri(reverse('payment_success')) + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=request.build_absolute_uri(reverse('payment_cancelled')),
            metadata={'product_id': str(product.id)},
        )
    except Exception as e:  # noqa: BLE001 -- external Stripe API boundary; surface a clean error to the client
        return JsonResponse({'error': str(e)}, status=400)

    return JsonResponse({'id': checkout_session.id, 'url': checkout_session.url})

def payment_success_page(request):
    session_id = request.GET.get('session_id')
    return render_hybrid(request, 'payment_success.html', {'session_id': session_id})

def payment_cancelled_page(request):
    return render_hybrid(request, 'payment_cancelled.html')

@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return HttpResponse(status=400)

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']

        product_id = session.get('metadata', {}).get('product_id')
        customer_email = (session.get('customer_details') or {}).get('email')
        amount_total = session.get('amount_total')  # in cents

        if product_id and customer_email:
            product = Product.objects.filter(id=product_id).first()
            if product:
                # get_or_create keyed on the session id makes this idempotent —
                # Stripe can and does retry webhook deliveries.
                order, created = Order.objects.get_or_create(
                    stripe_session_id=session['id'],
                    defaults={
                        'product': product,
                        'email': customer_email,
                        'amount_paid': (amount_total or 0) / 100,
                    },
                )
                if created:
                    email_sent = send_purchase_email(order)
                    order.email_sent = email_sent
                    order.save(update_fields=['email_sent'])
                    print(f"✅ Order #{order.id} created for {customer_email} — email_sent={email_sent}")
            else:
                print(f"⚠️ Stripe webhook: no Product found for id={product_id}")
        else:
            print(f"⚠️ Stripe webhook: missing product_id or customer email on session {session.get('id')}")

    return HttpResponse(status=200)

@ratelimit(key=get_client_ip, rate='100/m', block=True)
def community_page(request):
    return render_hybrid(request, 'community.html')

@ratelimit(key=get_client_ip, rate='30/m', block=True)
def backstory_page(request):
    return render_hybrid(request, 'backstory.html')

@ratelimit(key=get_client_ip, rate='30/m', block=True)
def response_to_windrush_page(request):
    return render_hybrid(request, 'response_to_windrush.html')

@ratelimit(key=get_client_ip, rate='50/m', block=True)
def response_to_windrush_poem_detail(request, poem_slug='response-to-windrush'):
    template_name = f'poems/{poem_slug}.html'
    try:
        return render_hybrid(request, template_name)
    except TemplateDoesNotExist:
        raise Http404("Poem page not found")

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
    poems = Poem.objects.prefetch_related('images').all()
    return render_hybrid(request, 'response_to_windrush_index.html', {'poems': poems})

@ratelimit(key=get_client_ip, rate='50/m', block=True)
def windrush_viewer_view(request, slug):
    poem = get_object_or_404(Poem.objects.prefetch_related('images'), slug=slug)
    context = {'poem': poem}
    
    # Target individual poem template file by slug
    template_name = f'poems/{slug}.html'
    
    try:
        return render_hybrid(request, template_name, context)
    except TemplateDoesNotExist:
        # Fall back to default viewer template if specific template does not exist
        return render_hybrid(request, 'windrush_viewer.html', context)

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

    cache_key = f'gallery_photos_json_{category}'
    data = cache.get(cache_key)

    if not data:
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
        
        # Cache for 1 hour (3600 seconds) since gallery photos rarely change
        cache.set(cache_key, data, timeout=3600)

    return JsonResponse({
        'category': category, 
        'label': valid_categories[category], 
        'count': len(data), 
        'photos': data
    })
def maintenance_page(request):
    return render_hybrid(request, 'maintenance.html')

@ratelimit(key=get_client_ip, rate='30/m', block=True)
def signed_pdf_url(request, workbook_id):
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
    if request.path.startswith('/api/') or request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'error': 'Resource not found'}, status=404)
    
    response = render_hybrid(request, '404.html')
    response.status_code = 404
    return response

def custom_500(request):
    """Handles Internal Server Errors (Crashes)"""
    if request.accepts('application/json'):
        return JsonResponse({'error': 'Internal server error. Our team has been notified.'}, status=500)
    
    response = render(request, '500.html')
    response.status_code = 500
    return response

def custom_403(request, exception):
    """Handles Permission Denied / CSRF failures"""
    if request.path.startswith('/api/') or request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'error': 'Permission denied or session expired'}, status=403)
        
    response = render_hybrid(request, '403.html')
    response.status_code = 403
    return response