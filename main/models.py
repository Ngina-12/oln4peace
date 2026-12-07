import time
import math
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.db import models
from django.conf import settings
from django.utils.timezone import now
from django.utils.text import slugify 
from cloudinary_storage.storage import VideoMediaCloudinaryStorage, MediaCloudinaryStorage
from cloudinary.utils import cloudinary_url  # Import added for signed URLs
import cloudinary.api
import re

# ==========================================
# WAVEFORM PRE-COMPUTATION
# ==========================================
def generate_waveform_data(bars=150):
    """
    Generates a procedural float array for waveform rendering. 
    Offloading this math to Python prevents main-thread blocking in the browser.
    """
    data = []
    for i in range(bars):
        t = i / bars
        rise = 1 - math.exp(-t * 10)
        fall = math.pow(1 - t, 0.6)
        envelope = rise * fall
        variation = 0.55 + 0.25 * math.sin(i * 0.7123 + 0.4) \
                         + 0.12 * math.sin(i * 1.3571 + 1.1) \
                         + 0.08 * math.sin(i * 2.1 + 0.7)
        
        # Rounding reduces the JSON payload size sent to the frontend
        data.append(round(0.10 + envelope * variation * 0.88, 3)) 
    return data


class Audio(models.Model):
    title = models.CharField(max_length=500, db_index=True)
    slug = models.SlugField(max_length=500, unique=True, blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    
    audio_file = models.FileField(
        upload_to='audios/',
        storage=VideoMediaCloudinaryStorage(),
        max_length=500
    )
    
    pod_image = models.ImageField(
        upload_to='pod_images/', 
        blank=True, 
        null=True,
        help_text="Upload the custom graphic for this show pod (e.g., show13.png)"
    )
    
    waveform_data = models.JSONField(
        blank=True, 
        null=True,
        help_text="Pre-computed array of floats for frontend waveform rendering."
    )
    
    date = models.DateField(default=now)

    def save(self, *args, **kwargs):
        # Automatically generate waveform float array if it doesn't exist yet
        if not self.waveform_data:
            self.waveform_data = generate_waveform_data(bars=150)
        super().save(*args, **kwargs)


class Workbook(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    description = models.TextField(blank=True)
    pdf_file = models.FileField(upload_to='workbooks/')
    cover_image = models.ImageField(upload_to='covers/', blank=True)

    class Meta:
        ordering = ['id']

    def get_signed_url(self):
        """
        Generates a temporary, signed URL for the PDF file.
        In development (DEBUG=True), falls back to the local file URL.
        """
        if not self.pdf_file:
            return None

        # ==========================================
        # 1. DEVELOPMENT FALLBACK
        # ==========================================
        if settings.DEBUG:
            try:
                # If we are in dev and the file exists locally, return its URL
                if self.pdf_file.storage.exists(self.pdf_file.name):
                    return self.pdf_file.url
            except Exception as e: # noqa: BLE001
                print(f"DEBUG: Could not resolve local pdf_file: {e}")

        # ==========================================
        # 2. PRODUCTION CLOUDINARY LOGIC
        # ==========================================
        try:
            public_id = self.pdf_file.name
            cache_key = f"cloudinary_version:{public_id}"
            real_version = cache.get(cache_key)
            
            if real_version is None:
                resource_info = cloudinary.api.resource(public_id, resource_type="raw")
                real_version = resource_info["version"]
                cache.set(cache_key, real_version, timeout=3600)  # 1 hour

            print(f"DEBUG: Generating signed URL for: {public_id} (version {real_version})")

            url, _options = cloudinary_url(
                public_id,
                resource_type="raw",
                sign_url=True,
                version=real_version,
                expires_at=int(time.time()) + 7200,
            )
            return url
            
        except Exception as e:  # noqa: BLE001
            print(f"ERROR generating signed URL: {e}")
            return None
            
    def clean_filename(instance, filename):
    # Remove problematic chars
      name = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
      return name       

    @property
    def reader_url(self):
        if not self.pdf_file:
            return None

        if settings.DEBUG:
            try:
                exists = self.pdf_file.storage.exists(self.pdf_file.name)
                resolved_path = getattr(self.pdf_file.storage, 'location', 'n/a')
                print(f"DEBUG pdf check: DEBUG={settings.DEBUG}, storage={type(self.pdf_file.storage).__name__}, "
                      f"name={self.pdf_file.name!r}, storage_location={resolved_path!r}, exists={exists}")
                if exists:
                    return self.pdf_file.url
            except Exception as e: # noqa: BLE001
                print(f"DEBUG: Could not resolve local pdf_file, falling back to Cloudinary: {e}")
            return self.get_signed_url()
        else:
            return self.get_signed_url()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self): 
        return self.title
class Chapter(models.Model):
    workbook = models.ForeignKey(Workbook, related_name='chapters', on_delete=models.CASCADE)
    title = models.CharField(max_length=200, verbose_name="Title", db_index=True)
    header = models.CharField(
        max_length=300,
        blank=True,
        verbose_name="Chapter Header",
        help_text="Displayed above chapter pages in the reader and below the chapter title in the sidebar (replaces page numbers). Leave blank to fall back to the chapter title."
    )
    pages = models.CharField(max_length=50, help_text="e.g., 1-10", verbose_name="Pages")
    start_page = models.PositiveIntegerField(default=1, verbose_name="Start Page")
    end_page = models.PositiveIntegerField(default=1, verbose_name="End Page")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self): return f"{self.workbook.title} - {self.title}"


class Product(models.Model):
    name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='products/')
    pdf_file = models.FileField(
        upload_to='product_pdfs/',
        blank=True,
        null=True,
        help_text="The digital file emailed to the buyer after a successful purchase."
    )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) 
        super().save(*args, **kwargs)

    def __str__(self): return self.name


class Order(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='orders')
    email = models.EmailField()
    stripe_session_id = models.CharField(max_length=255, unique=True)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    email_sent = models.BooleanField(default=False)

    # --- Stripe linkage ---
    payment_intent_id = models.CharField(max_length=255, blank=True, default='', db_index=True)

    # --- Refund tracking ---
    REFUND_CHOICES = [
        ('none', 'Not refunded'),
        ('refunded', 'Refunded'),
        ('failed', 'Refund failed'),
    ]
    refund_status = models.CharField(max_length=10, choices=REFUND_CHOICES, default='none')
    stripe_refund_id = models.CharField(max_length=255, blank=True, default='')
    refunded_at = models.DateTimeField(null=True, blank=True)

    # --- Admin confirmation gate for refunds ---
    admin_confirmed_not_delivered = models.BooleanField(
        default=False,
        help_text="Tick only after you've checked the Resend dashboard / spoken to the buyer "
                  "and confirmed the product was NOT received. Required before a refund can be issued.",
    )
    admin_note = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Orders"

    def __str__(self):
        return f"{self.product.name} — {self.email} ({self.created_at:%Y-%m-%d})"

class Film(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    video_file = models.FileField(upload_to='films/', blank=True)
    youtube_url = models.URLField(blank=True)
    description = models.TextField(blank=True)
    thumbnail = models.ImageField(upload_to='films/', blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self): return self.title

class Book(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    author = models.CharField(max_length=100, blank=True)
    description = models.TextField()
    cover = models.ImageField(upload_to='books/', blank=True)
    pdf = models.FileField(upload_to='books/', blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self): return self.title

GALLERY_CATEGORY_KENYA = 'kenya'
GALLERY_CATEGORY_UK = 'uk'
GALLERY_CATEGORY_EGYPT = 'egypt'
GALLERY_CATEGORY_CHOICES = [
    (GALLERY_CATEGORY_KENYA, 'Kenya'),
    (GALLERY_CATEGORY_UK, 'UK'),
    (GALLERY_CATEGORY_EGYPT, 'Egypt'),
]


class GalleryLocation(models.Model):
    """
    A 'sub-folder' for one hotspot/collage area within a country page
    (e.g. Red Sea, Luxor). Create this ONCE per hotspot, then add photos
    to it directly via the inline on this location's admin page — you
    never have to type or reselect the location per photo again.
    """
    category = models.CharField(max_length=10, choices=GALLERY_CATEGORY_CHOICES, db_index=True)
    slug = models.SlugField(
        help_text="Must exactly match the hotspot's data-location value in the HTML, e.g. 'red-sea'."
    )
    display_name = models.CharField(
        max_length=100,
        help_text="Shown in admin and as the photo viewer title, e.g. 'Red Sea'."
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('category', 'slug')
        ordering = ['category', 'order', 'display_name']

    def __str__(self):
        return f"[{self.get_category_display()}] {self.display_name}"


class GalleryPhoto(models.Model):
    CATEGORY_KENYA = GALLERY_CATEGORY_KENYA
    CATEGORY_UK = GALLERY_CATEGORY_UK
    CATEGORY_EGYPT = GALLERY_CATEGORY_EGYPT
    CATEGORY_CHOICES = GALLERY_CATEGORY_CHOICES

    title = models.CharField(max_length=200)
    category = models.CharField(
        max_length=10,
        choices=CATEGORY_CHOICES,
        db_index=True,
        help_text="Determines which gallery page (Kenya, UK, or Egypt) this photo appears on. Auto-set from location if one is chosen."
    )
    location = models.ForeignKey(
        GalleryLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='photos',
        help_text="Which hotspot/collage folder this photo belongs to. Leave blank for a general country photo not tied to any hotspot."
    )
    image = models.ImageField(upload_to='gallery/', storage=MediaCloudinaryStorage())
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['category', 'location', 'order', 'id']

    def save(self, *args, **kwargs):
        # Keep category in sync with whatever location this photo is
        # filed under, so the two fields can never drift apart — this
        # is what lets uploading INTO a location folder skip the
        # category step entirely.
        if self.location_id and self.location.category != self.category:
            self.category = self.location.category
        super().save(*args, **kwargs)

    def __str__(self):
        loc = f" / {self.location.display_name}" if self.location_id else ""
        return f"[{self.get_category_display()}{loc}] {self.title}"


# ---- Per-country proxy models -------------------------------------------
# These don't create new database tables (proxy=True) — they're the same
# GalleryPhoto table, just pre-filtered so each country gets its own entry
# and its own admin screen: Gallery Photos ▸ Egypt / UK / Kenya.
# The 'location' field (collage/hotspot name) is what you use to sort
# photos within each country once you're in one of these admin screens.

class EgyptGalleryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(category=GalleryPhoto.CATEGORY_EGYPT)


class UKGalleryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(category=GalleryPhoto.CATEGORY_UK)


class KenyaGalleryManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(category=GalleryPhoto.CATEGORY_KENYA)


class EgyptGalleryPhoto(GalleryPhoto):
    objects = EgyptGalleryManager()

    class Meta:
        proxy = True
        verbose_name = "Egypt Gallery Photo"
        verbose_name_plural = "Egypt Gallery Photos"


class UKGalleryPhoto(GalleryPhoto):
    objects = UKGalleryManager()

    class Meta:
        proxy = True
        verbose_name = "UK Gallery Photo"
        verbose_name_plural = "UK Gallery Photos"


class KenyaGalleryPhoto(GalleryPhoto):
    objects = KenyaGalleryManager()

    class Meta:
        proxy = True
        verbose_name = "Kenya Gallery Photo"
        verbose_name_plural = "Kenya Gallery Photos"

MUSIC_PREVIEW_MAX_BYTES = 1_300_000  # ~1.301 MB hard cap on the current Cloudinary plan


def validate_music_preview_size(file):
    """
    The current Cloudinary plan rejects audio uploads over ~1.3 MB, so full
    tracks/mixtapes can never be uploaded directly here — only short preview
    clips (each card already links out to Bandcamp for the full listen).
    This fails fast in Django admin with a clear message instead of letting
    Cloudinary silently reject the upload.
    """
    if file.size > MUSIC_PREVIEW_MAX_BYTES:
        raise ValidationError(
            f"This Cloudinary plan caps audio uploads at ~1.3 MB "
            f"(this file is {file.size / 1_048_576:.2f} MB). Upload a short "
            f"preview clip instead of the full track — around 60-70 seconds "
            f"at 128kbps stays safely under the limit."
        )


class MusicTrack(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(
        unique=True,
        blank=True,
        null=True,
        help_text="Auto-generated from the title if left blank. Must match "
                   "the data-track-slug used on the matching card in "
                   "music.html for the play button to find this track."
    )
    artist = models.CharField(max_length=100, blank=True)
    audio_file = models.FileField(
        upload_to='music/',
        storage=VideoMediaCloudinaryStorage(),
        max_length=500,
        validators=[validate_music_preview_size],
        help_text="Short preview clip only (~1.3 MB Cloudinary cap on this "
                   "plan) — not the full track."
    )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
    
class Poem(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    theme_color = models.CharField(max_length=7, default="#FFFFFF")
    top_coord = models.PositiveIntegerField(default=0, help_text="Percentage from top (0-100)")
    left_coord = models.PositiveIntegerField(default=0, help_text="Percentage from left (0-100)")
    width = models.PositiveIntegerField(default=10, help_text="Width in percentage (0-100)")
    height = models.PositiveIntegerField(default=5, help_text="Height in percentage (0-100)")
    title_top_coord = models.PositiveIntegerField(default=0, help_text="Percentage from top (0-100)")
    title_left_coord = models.PositiveIntegerField(default=0, help_text="Percentage from left (0-100)")
    title_width = models.PositiveIntegerField(default=10, help_text="Width in percentage (0-100)")
    title_height = models.PositiveIntegerField(default=5, help_text="Height in percentage (0-100)")
    
    def __str__(self):
        return self.title

class PoemImage(models.Model):
    poem = models.ForeignKey(Poem, related_name='images', on_delete=models.CASCADE)
    image_file = models.ImageField(upload_to='poems/')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order']
    
class EmailSignup(models.Model):
    email = models.EmailField(unique=True)
    date_submitted = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Email Signups"

    def __str__(self): 
        return self.email
    
class DailyTraffic(models.Model):
    date = models.DateField()
    kind = models.CharField(max_length=20)
    count = models.PositiveIntegerField(default=0)
    class Meta:
        unique_together = ('date', 'kind')

class DailyPageView(models.Model):
    date = models.DateField()
    path = models.CharField(max_length=200)
    count = models.PositiveIntegerField(default=0)
    class Meta:
        unique_together = ('date', 'path')

class DailyVisitor(models.Model):
    date = models.DateField()
    visitor_hash = models.CharField(max_length=32)
    class Meta:
        unique_together = ('date', 'visitor_hash')