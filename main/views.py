from django.shortcuts import render, redirect
from django.contrib import messages
from django_ratelimit.decorators import ratelimit
from .models import (
    Audio, Workbook, Article, Product, About,
    Book, GalleryPhoto, Film, MusicTrack
)
from .forms import EmailSignupForm   # Make sure this file exists


# ====================== IMPROVED DEVICE DETECTION ======================
def get_template_prefix(request):
    """
    Returns template folder: mobile/, tablet/, or desktop/
    Uses django-user-agents for accurate detection.
    """
    user_agent = request.user_agent
    
    if user_agent.is_mobile:
        return 'mobile/'
    elif user_agent.is_tablet:
        return 'tablet/'
    else:
        return 'desktop/'


# ====================== VIEWS WITH RATE LIMITING ======================

@ratelimit(key='ip', rate='100/m', block=True)
def portal(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}portal.html')


@ratelimit(key='ip', rate='100/m', block=True)
def main_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}main.html')


@ratelimit(key='ip', rate='80/m', block=True)
def radio_page(request): 
    audios = Audio.objects.only('id', 'audio_file').order_by('id')[:14]
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}radio-shows.html', {'audios': audios})


@ratelimit(key='ip', rate='70/m', block=True)
def teachings_page(request): 
    articles = Article.objects.only('id', 'title', 'date').order_by('-date')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}teachings.html', {'articles': articles})


@ratelimit(key='ip', rate='80/m', block=True)
def music_page(request): 
    music = MusicTrack.objects.only('id', 'title', 'audio_file')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}music.html', {'music': music})


@ratelimit(key='ip', rate='60/m', block=True)
def photo_gallery_page(request): 
    photos = GalleryPhoto.objects.only('id', 'image')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}photo_gallery.html', {'photos': photos})


@ratelimit(key='ip', rate='80/m', block=True)   # General page browsing limit
def companion_workbooks_page(request):
    prefix = get_template_prefix(request)
    
    if request.method == 'POST':
        # === STRICT RATE LIMITING FOR EMAIL SIGNUP ===
        # Check per minute
        if ratelimit(key='ip', rate='3/m', block=True)(lambda r: None)(request) is not None:
            messages.error(request, "You're submitting too fast. Please wait a moment.")
            return redirect('companion_workbooks')
        
        # Check per hour
        if ratelimit(key='ip', rate='10/h', block=True)(lambda r: None)(request) is not None:
            messages.error(request, "You've reached the maximum number of signups for now. Try again later.")
            return redirect('companion_workbooks')

        form = EmailSignupForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you! Your free books have been sent to your email.")
            return redirect('companion_workbooks')
        else:
            messages.error(request, "Please enter a valid email address.")
    else:
        form = EmailSignupForm()

    return render(request, f'{prefix}companion workbooks.html', {
        'companion_workbooks': Workbook.objects.all(),
        'form': form
    })


@ratelimit(key='ip', rate='70/m', block=True)
def shop_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}shop.html', 
                 {'products': Product.objects.all()})


@ratelimit(key='ip', rate='80/m', block=True)
def about_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}about.html', 
                 {'about': About.objects.first()})


@ratelimit(key='ip', rate='100/m', block=True)
def community_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}community.html')


@ratelimit(key='ip', rate='80/m', block=True)
def backstory_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}backstory.html')


@ratelimit(key='ip', rate='80/m', block=True)
def response_to_windrush_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush.html')


@ratelimit(key='ip', rate='70/m', block=True)
def books_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}books.html', 
                 {'books': Book.objects.all()})


@ratelimit(key='ip', rate='60/m', block=True)
def film_archives_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}film_archive.html', 
                 {'films': Film.objects.all()})


@ratelimit(key='ip', rate='80/m', block=True)
def merangel_art_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}merangel_art.html')


@ratelimit(key='ip', rate='80/m', block=True)
def rainbows_end_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}rainbows_end.html')


@ratelimit(key='ip', rate='80/m', block=True)
def response_to_windrush_index_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush_index.html')


@ratelimit(key='ip', rate='80/m', block=True)
def response_to_windrush_youtubepoems_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush_youtubepoems.html')


# ==================== TEMPORARY DEVICE TEST VIEW ====================
@ratelimit(key='ip', rate='50/m', block=True)
def device_test(request):
    """Test view to verify device detection is working"""
    prefix = get_template_prefix(request)
    user_agent = request.user_agent
    
    context = {
        'device_type': prefix.strip('/'),
        'is_mobile': user_agent.is_mobile,
        'is_tablet': user_agent.is_tablet,
        'is_pc': user_agent.is_pc,
        'browser': user_agent.browser.family,
        'os': user_agent.os.family,
        'user_agent_string': request.META.get('HTTP_USER_AGENT', 'No UA'),
    }
    return render(request, 'device_test.html', context)