from django.contrib import admin
from .models import (
    Audio, Workbook, Article, Product, About,
    Book, GalleryPhoto, Film, MusicTrack, Chapter,
    EmailSignup, Poem, PoemImage
)

class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1
    fields = ('title', 'pages', 'start_page', 'end_page', 'order')

@admin.register(Workbook)
class WorkbookAdmin(admin.ModelAdmin):
    inlines = [ChapterInline]
    list_display = ('title',)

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
admin.site.register(Article)
admin.site.register(Product)
admin.site.register(About)
admin.site.register(Book)
admin.site.register(GalleryPhoto)
admin.site.register(Film)
admin.site.register(MusicTrack)
admin.site.register(Chapter)