from django.contrib import admin, messages
from django import forms
from .models import (
    Audio, Workbook, Product,
    Book, GalleryPhoto, Film, MusicTrack, Chapter,
    EmailSignup, Poem, PoemImage,
    GalleryLocation, EgyptGalleryPhoto, UKGalleryPhoto, KenyaGalleryPhoto,
)
from .models import Order
from .models import DailyTraffic, DailyPageView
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
    list_display = (
        'product', 'email', 'amount_paid', 'email_sent',
        'admin_confirmed_not_delivered', 'refund_status', 'created_at',
    )
    list_filter = ('email_sent', 'refund_status', 'admin_confirmed_not_delivered', 'product')
    search_fields = ('email', 'stripe_session_id', 'payment_intent_id')
    readonly_fields = (
        'stripe_session_id', 'payment_intent_id',
        'refund_status', 'stripe_refund_id', 'refunded_at',
    )
    actions = [
        'check_product_availability',
        'resend_purchase_email',
        'confirm_not_delivered',
        'refund_confirmed_orders',
    ]

    # views.py helpers are imported inside each action to avoid a circular import.

    @admin.action(description="1) Check product availability")
    def check_product_availability(self, request, queryset):
        from .views import verify_product_available

        for order in queryset.select_related('product'):
            ok, msg = verify_product_available(order.product)
            line = f"Order #{order.id} ({order.email}) — {order.product.name}: {msg}"
            if ok and not order.email_sent:
                line += " Product is fine, so try 'Resend purchase email' before refunding."
            self.message_user(request, line, messages.SUCCESS if ok else messages.ERROR)

    @admin.action(description="2) Resend purchase email")
    def resend_purchase_email(self, request, queryset):
        from .views import send_purchase_email

        for order in queryset.select_related('product'):
            if order.refund_status == 'refunded':
                self.message_user(request, f"Order #{order.id} is already refunded — not resending.", messages.WARNING)
                continue
            if send_purchase_email(order):
                order.email_sent = True
                order.admin_confirmed_not_delivered = False
                order.save(update_fields=['email_sent', 'admin_confirmed_not_delivered'])
                self.message_user(request, f"Order #{order.id}: email resent to {order.email}.", messages.SUCCESS)
            else:
                self.message_user(
                    request,
                    f"Order #{order.id}: resend FAILED (see server log). "
                    f"Check product availability, then confirm non-delivery to refund.",
                    messages.ERROR,
                )

    @admin.action(description="3) Confirm buyer did NOT receive the product")
    def confirm_not_delivered(self, request, queryset):
        # Deliberate, separate step: the admin's sign-off that the email never arrived
        # (e.g. after checking the Resend dashboard). Refunds are blocked until it's set.
        updated = queryset.exclude(refund_status='refunded').update(admin_confirmed_not_delivered=True)
        self.message_user(
            request,
            f"{updated} order(s) marked as not delivered. You can now run 'Refund confirmed orders'.",
            messages.SUCCESS,
        )

    @admin.action(description="4) Refund confirmed orders (verifies payment with Stripe)")
    def refund_confirmed_orders(self, request, queryset):
        from .views import refund_order, verify_product_available

        for order in queryset.select_related('product'):
            available, avail_msg = verify_product_available(order.product)
            ok, msg = refund_order(order)
            note = "" if available else f" (Product check: {avail_msg})"
            self.message_user(
                request,
                f"Order #{order.id}: {msg}{note}",
                messages.SUCCESS if ok else messages.ERROR,
            )

    @admin.register(DailyTraffic)
    class DailyTrafficAdmin(admin.ModelAdmin):
         list_display = ('date', 'kind', 'count')
         list_filter = ('kind', 'date')
         ordering = ('-date', 'kind')

    @admin.register(DailyPageView)
    class DailyPageViewAdmin(admin.ModelAdmin):
         list_display = ('date', 'path', 'count')
         list_filter = ('date',)
         ordering = ('-date', '-count')