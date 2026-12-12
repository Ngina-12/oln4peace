import base64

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
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import escape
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

# stripe-python moved this exception out of stripe.error in newer releases;
# this import works on both old and new versions.
try:
    from stripe import SignatureVerificationError
except ImportError:  # older stripe-python
    from stripe.error import SignatureVerificationError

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
            # base64 text, not list(file_bytes): a list costs 8+ bytes of RAM per file byte
            "content": base64.b64encode(file_bytes).decode('ascii'),
        }
        del file_bytes  # free the raw copy before the request body is built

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

# ====================== ADMIN ALERTS, DECLINE NOTICES & REFUNDS ======================
SITE_DOMAIN = "https://oln4peace.org"
SHOP_FROM = "One Love Nation <workbooks@oln4Peace.org>"

# Customer-friendly wording for the most common card decline codes.
# Anything not listed falls back to a generic message — raw codes go to the admin only.
DECLINE_MESSAGES = {
    'insufficient_funds': "your card has insufficient funds",
    'expired_card': "your card has expired",
    'incorrect_cvc': "the security code (CVC) didn't match",
    'incorrect_number': "the card number looks incorrect",
    'invalid_expiry_month': "the card expiry date looks incorrect",
    'invalid_expiry_year': "the card expiry date looks incorrect",
    'processing_error': "there was a temporary processing error",
}


def _send_resend(to: str, subject: str, html: str) -> bool:
    """Small shared sender for the notification emails below. Never raises."""
    if not settings.RESEND_API_KEY:
        print(f"Warning: RESEND_API_KEY not set. Email '{subject}' not sent.")
        return False
    try:
        resend.api_key = settings.RESEND_API_KEY
        resend.Emails.send({"from": SHOP_FROM, "to": to, "subject": subject, "html": html})
        return True
    except Exception as e:  # noqa: BLE001 -- external Resend API boundary; must not crash the webhook/admin
        print(f"❌ Failed to send '{subject}' to {to}: {e}")
        return False


def _shop_url() -> str:
    try:
        return SITE_DOMAIN + reverse('shop')
    except NoReverseMatch:
        return SITE_DOMAIN + "/"


def notify_admin(subject: str, body: str) -> bool:
    """Plain alert to the shop owner. Set ADMIN_NOTIFY_EMAIL in settings to enable."""
    admin_email = getattr(settings, 'ADMIN_NOTIFY_EMAIL', None)
    if not admin_email:
        print(f"⚠️ ADMIN_NOTIFY_EMAIL not set. Alert not sent: {subject} — {body}")
        return False
    html = (
        '<div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px;">'
        f'<pre style="white-space: pre-wrap; font-family: inherit;">{escape(body)}</pre></div>'
    )
    return _send_resend(admin_email, f"[OLN Shop] {subject}", html)


def send_payment_failed_email(email: str, product_name: str, decline_code: str = '') -> bool:
    """Tells the buyer their card was declined and nothing was charged."""
    reason = DECLINE_MESSAGES.get(decline_code or '', "your bank or card issuer declined the payment")
    html = f"""
    <div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px;">
        <h2 style="color: #5588ff; margin-top: 0;">Your payment didn't go through</h2>
        <p>We couldn't complete your purchase of <strong>{escape(product_name)}</strong> because {reason}.</p>
        <p><strong>You have not been charged.</strong> You can try again with the same or a different card:</p>
        <p><a href="{_shop_url()}" style="color:#5588ff; font-weight:bold;">Return to the OLN Shop</a></p>
        <p style="font-size: 0.85em; color: #777;">If you keep seeing this, please contact your bank or reply to this email and we'll help.</p>
    </div>
    """
    return _send_resend(email, f"Your payment was declined: {product_name}", html)


def send_refund_email(order: 'Order') -> bool:
    """Tells the buyer their refund has been issued."""
    html = f"""
    <div style="font-family: sans-serif; padding: 20px; color: #111; max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 8px;">
        <h2 style="color: #5588ff; margin-top: 0;">Your refund is on its way</h2>
        <p>We're sorry — your copy of <strong>{escape(order.product.name)}</strong> didn't reach you.</p>
        <p>We've refunded <strong>£{order.amount_paid}</strong> to your original payment method.
        It usually appears within 5–10 business days, depending on your bank.</p>
        <p>You're welcome to try your purchase again from the <a href="{_shop_url()}" style="color:#5588ff;">OLN Shop</a>.</p>
    </div>
    """
    return _send_resend(order.email, f"Your refund: {order.product.name}", html)


def verify_product_available(product) -> tuple:
    """Returns (ok, message). Checks the PDF is attached AND actually present in storage."""
    if not product.pdf_file:
        return False, "No PDF file is attached to this product."
    try:
        if not product.pdf_file.storage.exists(product.pdf_file.name):
            return False, "A PDF is attached but the file is missing from storage."
    except Exception as e:  # noqa: BLE001 -- storage backend boundary (local disk / S3 / etc.)
        return False, f"Could not check file storage: {e}"
    return True, "Product file is available."


def refund_order(order: 'Order') -> tuple:
    """
    Refund policy: only for orders that were PAID (verified live with Stripe) where the
    admin has confirmed the buyer never received the product. Returns (ok, message).
    Safe to call twice — it's idempotent on both our side and Stripe's.
    """
    if order.refund_status == 'refunded':
        return False, "Already refunded."
    if not order.admin_confirmed_not_delivered:
        return False, "Admin has not confirmed the email was not delivered. Tick the confirmation box first."
    if not order.payment_intent_id:
        return False, "No Stripe payment on record for this order, so there is nothing to refund."

    try:
        intent = stripe.PaymentIntent.retrieve(order.payment_intent_id)
        if intent['status'] != 'succeeded':
            return False, f"Stripe reports this payment as '{intent['status']}', so there is nothing to refund."

        # Already refunded (e.g. from the Stripe Dashboard)? Sync instead of erroring.
        existing = stripe.Refund.list(payment_intent=order.payment_intent_id, limit=1)['data']
        if existing and existing[0]['status'] in ('succeeded', 'pending'):
            refund = existing[0]
            created_now = False
        else:
            refund = stripe.Refund.create(
                payment_intent=order.payment_intent_id,
                reason='requested_by_customer',
                metadata={'order_id': str(order.id), 'cause': 'product_not_delivered'},
                idempotency_key=f"refund-order-{order.id}",
            )
            created_now = True
    except Exception as e:  # noqa: BLE001 -- external Stripe API boundary; report to admin, don't crash the admin page
        order.refund_status = 'failed'
        order.save(update_fields=['refund_status'])
        return False, f"Stripe refund failed: {e}"

    order.refund_status = 'refunded'
    order.stripe_refund_id = refund['id']
    order.refunded_at = timezone.now()
    order.save(update_fields=['refund_status', 'stripe_refund_id', 'refunded_at'])

    if created_now:
        send_refund_email(order)
    return True, f"Refunded £{order.amount_paid} (Stripe refund {refund['id']})."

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
    slugs = ['the-deep-shift-trilogy', 'the-grand-remonstrance', 'we-are-out-out',
             'the-absolute-end-of-evil', 'game-over']
    by_slug = {p.slug: p for p in Product.objects.filter(slug__in=slugs)}
    return render_hybrid(request, 'shop.html', {
        'trilogy_product': by_slug.get('the-deep-shift-trilogy'),
        'book1_product': by_slug.get('the-grand-remonstrance'),
        'book2_product': by_slug.get('we-are-out-out'),
        'book3_product': by_slug.get('the-absolute-end-of-evil'),
        'book4_product': by_slug.get('game-over'),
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
            # Copied onto the PaymentIntent so payment_failed events can name the product.
            payment_intent_data={'metadata': {'product_id': str(product.id)}},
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
    except (ValueError, SignatureVerificationError) as e:
        print(f"⚠️ Stripe webhook rejected (check STRIPE_WEBHOOK_SECRET / stripe listen secret): {e}")
        return HttpResponse(status=400)

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']

        # Only fulfil money that has actually been collected.
        if session.get('payment_status') != 'paid':
            print(f"⚠️ Stripe webhook: session {session.get('id')} completed but payment_status={session.get('payment_status')} — not fulfilled.")
            return HttpResponse(status=200)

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
                        'payment_intent_id': session.get('payment_intent') or '',
                    },
                )
                if created:
                    email_sent = send_purchase_email(order)
                    order.email_sent = email_sent
                    order.save(update_fields=['email_sent'])
                    print(f"✅ Order #{order.id} created for     {customer_email} — email_sent={email_sent}")
                    if not email_sent:
                        # Buyer has paid but received nothing: flag it so it gets handled
                        # (resend or refund) from the admin Orders page.
                        notify_admin(
                            f"Paid order #{order.id} NOT delivered",
                            f"{customer_email} paid £{order.amount_paid} for '{product.name}' "
                            f"but the purchase email failed to send.\n"
                            f"Open Orders in the admin, select order #{order.id} and use "
                            f"'Check product availability' / 'Resend purchase email', "
                            f"or confirm non-delivery and refund.",
                        )
            else:
                print(f"⚠️ Stripe webhook: no Product found for id={product_id}")
                notify_admin(
                    "Paid session with unknown product",
                    f"Session {session.get('id')} ({customer_email}) paid for product id={product_id}, "
                    f"which no longer exists. Manual follow-up/refund needed.",
                )
        else:
            print(f"⚠️ Stripe webhook: missing product_id or customer email on session {session.get('id')}")
            notify_admin(
                "Paid session missing product or email",
                f"Session {session.get('id')} was paid but has no product_id or customer email. "
                f"Check it in the Stripe Dashboard.",
            )

    elif event['type'] == 'payment_intent.payment_failed':
        # Card declined (or other payment failure). Stripe's hosted Checkout page already
        # shows the buyer an inline error and lets them retry; this adds an email + admin log.
        intent = event['data']['object']
        error = intent.get('last_payment_error') or {}
        decline_code = error.get('decline_code') or error.get('code') or ''
        billing = (error.get('payment_method') or {}).get('billing_details') or {}
        buyer_email = billing.get('email') or intent.get('receipt_email')
        failed_product_id = (intent.get('metadata') or {}).get('product_id')
        failed_product = Product.objects.filter(id=failed_product_id).first() if failed_product_id else None
        product_name = failed_product.name if failed_product else "your order"

        print(f"⚠️ Payment failed ({decline_code or 'unknown'}) for {buyer_email or 'unknown buyer'} — {product_name}")
        if buyer_email:
            send_payment_failed_email(buyer_email, product_name, decline_code)

    elif event['type'] == 'charge.refunded':
        # Keeps the Order in sync if a refund is issued from the Stripe Dashboard instead.
        charge = event['data']['object']
        if charge.get('refunded') and charge.get('payment_intent'):
            Order.objects.filter(payment_intent_id=charge['payment_intent']).exclude(
                refund_status='refunded'
            ).update(refund_status='refunded', refunded_at=timezone.now())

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