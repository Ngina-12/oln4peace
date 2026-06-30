import time
from django.db import models
from django.utils.timezone import now
from django.utils.text import slugify 
from cloudinary_storage.storage import VideoMediaCloudinaryStorage
from cloudinary.utils import cloudinary_url  # Import added for signed URLs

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
    
    date = models.DateField(default=now)

class Workbook(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    description = models.TextField(blank=True)
    pdf_file = models.FileField(upload_to='workbooks/')
    cover_image = models.ImageField(upload_to='covers/', blank=True)

    def get_signed_url(self):
        """
        Generates a temporary, signed URL for the PDF file.
        Valid for 2 hours. expires_at must be a Unix timestamp, not a duration.
        resource_type='raw' is required for PDFs/non-image files in Cloudinary.
        """
        if not self.pdf_file:
            return None
        url, _options = cloudinary_url(
            self.pdf_file.name,          # .name gives the Cloudinary public_id path
            resource_type="raw",
            sign_url=True,
            expires_at=int(time.time()) + 7200  # Unix timestamp: now + 2 hours
        )
        return url

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self): return self.title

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
    def __str__(self): return f"{self.workbook.title} - {self.title}"


class Product(models.Model):
    name = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to='products/')

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name) 
        super().save(*args, **kwargs)

    def __str__(self): return self.name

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

class GalleryPhoto(models.Model):
    title = models.CharField(max_length=200)
    image = models.ImageField(upload_to='gallery/')
    description = models.TextField(blank=True)
    def __str__(self): return self.title

class MusicTrack(models.Model):
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(unique=True, blank=True, null=True) 
    artist = models.CharField(max_length=100, blank=True)
    audio_file = models.FileField(
        upload_to='music/',
        storage=VideoMediaCloudinaryStorage(),
        max_length=500) 
    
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