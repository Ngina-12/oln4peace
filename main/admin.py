from django.contrib import admin
from django import forms
from .models import (
    Audio, Workbook, Product,
    Book, GalleryPhoto, Film, MusicTrack, Chapter,
    EmailSignup, Poem, PoemImage,
    GalleryLocation, EgyptGalleryPhoto, UKGalleryPhoto, KenyaGalleryPhoto,
)
from .models import Order

class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1
    fields = ('title', 'header', 'pages', 'start_page', 'end_page', 'order')

# 1. Custom form to swap the file input for a text input
class WorkbookAdminForm(forms.ModelForm):
    pdf_file = forms.CharField(
        required=False, 
        help_text="Click the button to upload directly to Cloudinary."
    )

    class Meta:
        model = Workbook
        fields = '__all__'

# 2. Upgraded WorkbookAdmin using the custom form and template
@admin.register(Workbook)
class WorkbookAdmin(admin.ModelAdmin):
    form = WorkbookAdminForm
    inlines = [ChapterInline]
    list_display = ('title',)
    change_form_template = 'admin/workbook_change_form.html'

# 3. Custom form for Products
class ProductAdminForm(forms.ModelForm):
    pdf_file = forms.CharField(
        required=False, 
        help_text="Click the button to upload directly to Cloudinary."
    )
    image = forms.CharField(
        required=False, 
        help_text="Click the button to upload directly to Cloudinary."
    )

    class Meta:
        model = Product
        fields = '__all__'

# 4. Upgraded ProductAdmin
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = ('name', 'price')
    change_form_template = 'admin/product_change_form.html'


# Customizing the layout for Email Signups in the dashboard
@admin.register(EmailSignup)
class EmailSignupAdmin(admin.ModelAdmin):
    list_display = ('email', 'date_submitted')  # Displays columns for email and submission date
    search_fields = ('email',)                 # Adds a search bar specifically for email lookups
    ordering = ('-date_submitted',)            # Shows the newest signups right at the top
    
class PoemImageInline(admin.TabularInline):
    model = PoemImage
    extra = 3 # How many empty slots to show by default

@admin.register(Poem)
class PoemAdmin(admin.ModelAdmin):
    inlines = [PoemImageInline]
    prepopulated_fields = {'slug': ('title',)}    
    list_display = ('title', 'top_coord', 'left_coord', 'width', 'height')

admin.site.register(Audio)
admin.site.register(Book)
admin.site.register(Film)
admin.site.register(MusicTrack)
admin.site.register(Chapter)


# ---------------------------------------------------------------------
# Gallery photos: locations act as "folders" you upload into directly,
# plus per-country and all-countries views of the same photos.
# ---------------------------------------------------------------------

class GalleryPhotoInline(admin.TabularInline):
    """
    Lets you add photos directly on a GalleryLocation's admin page.
    category/location are deliberately NOT shown here — they're implied
    by whichever GalleryLocation you're currently on, and get set
    automatically (location via Django's normal inline behaviour,
    category via GalleryPhoto.save() syncing to location.category).
    """
    model = GalleryPhoto
    extra = 1
    fields = ('title', 'image', 'description', 'order')


@admin.register(GalleryLocation)
class GalleryLocationAdmin(admin.ModelAdmin):
    list_display = ('display_name', 'category', 'slug', 'order', 'photo_count')
    list_filter = ('category',)
    list_editable = ('order',)
    prepopulated_fields = {'slug': ('display_name',)}
    ordering = ('category', 'order', 'display_name')
    inlines = [GalleryPhotoInline]

    def photo_count(self, obj):
        return obj.photos.count()
    photo_count.short_description = "Photos"


class CountryGalleryPhotoAdmin(admin.ModelAdmin):
    country_category = None  # set per subclass below

    list_display = ('title', 'location', 'order')
    list_filter = ('location',)
    list_editable = ('order',)
    search_fields = ('title', 'description')
    ordering = ('location', 'order', 'id')
    fields = ('location', 'title', 'image', 'description', 'order')

    def get_queryset(self, request):
        return super().get_queryset(request).filter(category=self.country_category)

    def save_model(self, request, obj, form, change):
        obj.category = self.country_category
        super().save_model(request, obj, form, change)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Only offer this country's own locations in the dropdown
        if db_field.name == 'location':
            kwargs['queryset'] = GalleryLocation.objects.filter(category=self.country_category)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(EgyptGalleryPhoto)
class EgyptGalleryPhotoAdmin(CountryGalleryPhotoAdmin):
    country_category = GalleryPhoto.CATEGORY_EGYPT


@admin.register(UKGalleryPhoto)
class UKGalleryPhotoAdmin(CountryGalleryPhotoAdmin):
    country_category = GalleryPhoto.CATEGORY_UK


@admin.register(KenyaGalleryPhoto)
class KenyaGalleryPhotoAdmin(CountryGalleryPhotoAdmin):
    country_category = GalleryPhoto.CATEGORY_KENYA


@admin.register(GalleryPhoto)
class GalleryPhotoAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'location', 'order')
    list_filter = ('category', 'location')
    list_editable = ('order',)
    search_fields = ('title', 'description')
    ordering = ('category', 'location', 'order', 'id')

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('product', 'email', 'amount_paid', 'email_sent', 'created_at')
    list_filter = ('email_sent', 'product')
    readonly_fields = ('stripe_session_id',)