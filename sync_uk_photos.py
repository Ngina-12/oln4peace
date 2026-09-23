import os
import re
import django
from django.conf import settings
from django.core.files import File

# 1. Setup Django Environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from main.models import GalleryLocation, GalleryPhoto

# The HTML only points at the small on-page thumbnail
# (static/mobile/images/xxN.webp). That path is what previously got reused
# as the "source" file, so the photo saved to the DB pointed at
# mobile/images/xxN.webp instead of a real Cloudinary upload. The full-res
# source photo to actually upload lives in a separate folder with the same
# filename — look it up there instead.
SOURCE_PHOTOS_DIR = os.path.join('static', 'mobile', 'photos')


def find_source_image(filename):
    """Locate the full-resolution source photo on disk by filename alone
    (e.g. 'uk9.webp') — never by the thumbnail path pulled from the HTML."""
    candidates = [
        os.path.join(SOURCE_PHOTOS_DIR, filename),
        os.path.join('main', SOURCE_PHOTOS_DIR, filename),
    ]
    if hasattr(settings, 'BASE_DIR'):
        candidates.append(os.path.join(settings.BASE_DIR, SOURCE_PHOTOS_DIR, filename))
        candidates.append(os.path.join(settings.BASE_DIR, 'main', SOURCE_PHOTOS_DIR, filename))

    for path in candidates:
        if path and os.path.exists(path):
            return path
    return None


# ---------------------------------------------------------------------------
# Step 1: full sync — rebuild UK / Egypt / Kenya gallery locations from
# their HTML files.
# ---------------------------------------------------------------------------

def populate_gallery(category, html_file_path):
    print(f"\n=== {category.upper()} ===")
    print(f"Clearing existing {category} gallery locations and photos...")
    GalleryPhoto.objects.filter(category=category).delete()
    GalleryLocation.objects.filter(category=category).delete()

    try:
        with open(html_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except FileNotFoundError:
        print(f"Error: Could not find {html_file_path}")
        return []

    # 2. Regex to extract data-location, data-title, and the static image path
    pattern = re.compile(
        r'data-location="([^"]+)"[^>]*data-title="([^"]+)"[^>]*>.*?<img[^>]+src="{% static \'([^\']+)\' %}"',
        re.DOTALL
    )

    matches = pattern.findall(content)

    if not matches:
        print("No matches found. Check your HTML formatting.")
        return []

    # 3. Populate Database and upload files to Cloudinary.
    # Every data-location is unique per photo across all three categories,
    # so each match gets its own location (no shared/folder locations to
    # worry about).
    missing = []

    for index, (location_slug, title, img_path) in enumerate(matches):
        filename = os.path.basename(img_path)
        print(f"Processing: {location_slug} - {title} ({filename})")

        location = GalleryLocation.objects.create(
            category=category,
            slug=location_slug,
            display_name=title,
            order=index
        )

        source_path = find_source_image(filename)

        if source_path:
            with open(source_path, 'rb') as img_file:
                photo = GalleryPhoto.objects.create(
                    title=title,
                    category=category,
                    location=location,
                    image=File(img_file, name=filename),  # Triggers Cloudinary upload to gallery/
                    order=0
                )
                print(f"  -> Uploaded to Cloudinary as: {photo.image.name}")
        else:
            missing.append(filename)
            print(f"  -> Warning: source photo '{filename}' not found under {SOURCE_PHOTOS_DIR}/ "
                  f"(location created, but left without an image).")

    print(f"\n{category}: populated {len(matches)} data location(s).")
    return missing


def run_full_sync():
    # (category, path to that category's template) — add more here if a
    # new country page shows up.
    CATEGORIES = [
        ('uk', 'templates/mobile/ukphotos.html'),
        ('egypt', 'templates/mobile/egyptphotos.html'),
        ('kenya', 'templates/mobile/kenyaphotos.html'),
    ]

    all_missing = {}
    for category, html_path in CATEGORIES:
        missing = populate_gallery(category, html_path)
        if missing:
            all_missing[category] = missing

    if all_missing:
        print("\n=== Missing photos summary (full sync) ===")
        for category, files in all_missing.items():
            print(f"\n{category} — {len(files)} missing from {SOURCE_PHOTOS_DIR}/:")
            for name in files:
                print(f"  - {name}")


# ---------------------------------------------------------------------------
# Step 2: manual Kenya photo swap — runs AFTER the full sync above, so it
# overrides the html-driven images for these specific locations with the
# kenya16.webp-kenya28.webp set. 'simba-house' and 'simba-house2' are
# intentionally left out — their photos stay whatever the sync just set.
# ---------------------------------------------------------------------------

LOCATION_TO_NEW_FILENAME = [
    ('wa-tamu',            'kenya16.webp'),
    ('wa-tamu2',           'kenya17.webp'),
    ('wa-tamu3',           'kenya18.webp'),
    ('malindi-football',   'kenya19.webp'),
    ('dongo-kundu',        'kenya20.webp'),
    ('wishing-rock',       'kenya21.webp'),
    ('wihsing rock2',      'kenya22.webp'),  # matches the existing (typo'd) slug in the DB
    ('kenya-turtles',      'kenya23.webp'),
    ('ga-roda',            'kenya24.webp'),
    ('oln-crew',           'kenya25.webp'),
    ('short-beach',        'kenya26.webp'),
    ('short-beach2',       'kenya27.webp'),
    ('nyumba-hatimaye',    'kenya28.webp'),
]


def update_kenya_photos():
    print("\n=== KENYA PHOTO SWAP ===")
    updated = []
    missing_source = []
    missing_location = []
    missing_photo = []

    for slug, filename in LOCATION_TO_NEW_FILENAME:
        print(f"Processing location '{slug}' -> {filename}")

        try:
            location = GalleryLocation.objects.get(category='kenya', slug=slug)
        except GalleryLocation.DoesNotExist:
            print(f"  -> Warning: no Kenya GalleryLocation with slug '{slug}'. Skipped.")
            missing_location.append(slug)
            continue

        photo = location.photos.first()
        if photo is None:
            print(f"  -> Warning: location '{slug}' has no existing photo to replace. Skipped.")
            missing_photo.append(slug)
            continue

        source_path = find_source_image(filename)
        if not source_path:
            print(f"  -> Warning: source photo '{filename}' not found under {SOURCE_PHOTOS_DIR}/. Skipped.")
            missing_source.append(filename)
            continue

        # Remove the old file from Cloudinary before attaching the new one,
        # so replaced photos don't pile up as orphaned uploads.
        photo.image.delete(save=False)

        with open(source_path, 'rb') as img_file:
            photo.image = File(img_file, name=filename)
            photo.save()

        print(f"  -> Replaced. New image: {photo.image.name}")
        updated.append(slug)

    print(f"\nUpdated {len(updated)} of {len(LOCATION_TO_NEW_FILENAME)} location(s).")
    if missing_location:
        print(f"\n{len(missing_location)} location slug(s) not found in the DB:")
        for s in missing_location:
            print(f"  - {s}")
    if missing_photo:
        print(f"\n{len(missing_photo)} location(s) had no existing photo to replace:")
        for s in missing_photo:
            print(f"  - {s}")
    if missing_source:
        print(f"\n{len(missing_source)} source file(s) missing from {SOURCE_PHOTOS_DIR}/:")
        for f in missing_source:
            print(f"  - {f}")


if __name__ == '__main__':
    run_full_sync()
    update_kenya_photos()