from django.shortcuts import render
from .models import (
    Audio, Workbook, Article, Product, About,
    Book, GalleryPhoto, Film, MusicTrack
)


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


# ====================== UPDATED VIEWS ======================
def portal(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}portal.html')


def main_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}main.html')


def radio_page(request): 
    audios = Audio.objects.only('id', 'audio_file').order_by('id')[:14]
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}radio-shows.html', {'audios': audios})


def teachings_page(request): 
    articles = Article.objects.only('id', 'title', 'date').order_by('-date')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}teachings.html', {'articles': articles})


def music_page(request): 
    music = MusicTrack.objects.only('id', 'title', 'audio_file')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}music.html', {'music': music})


def photo_gallery_page(request): 
    photos = GalleryPhoto.objects.only('id', 'image')
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}photo_gallery.html', {'photos': photos})


def companion_workbooks_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}companion workbooks.html', 
                 {'companion_workbooks': Workbook.objects.all()})


def shop_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}shop.html', 
                 {'products': Product.objects.all()})


def about_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}about.html', 
                 {'about': About.objects.first()})


def community_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}community.html')


def backstory_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}backstory.html')


def response_to_windrush_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush.html')


def books_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}books.html', 
                 {'books': Book.objects.all()})


def film_archives_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}film_archive.html', 
                 {'films': Film.objects.all()})


def merangel_art_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}merangel_art.html')


def rainbows_end_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}rainbows_end.html')


def response_to_windrush_index_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush_index.html')


def response_to_windrush_youtubepoems_page(request):
    prefix = get_template_prefix(request)
    return render(request, f'{prefix}response_to_windrush_youtubepoems.html')


# ==================== TEMPORARY DEVICE TEST VIEW ====================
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