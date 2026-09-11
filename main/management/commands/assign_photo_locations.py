import re
from django.core.management.base import BaseCommand
from main.models import GalleryPhoto, GalleryLocation, GALLERY_CATEGORY_CHOICES

class Command(BaseCommand):
    help = 'Assigns locations to GalleryPhotos based on numeric sequence ranges'

    def extract_index(self, photo):
        """Extracts the numeric sequence number from the image filename or title."""
        name = photo.image.name if photo.image else photo.title
        match = re.search(r'(\d+)', name)
        if match:
            return int(match.group(1))
        return None

    def handle(self, *args, **kwargs):
        categories = [c[0] for c in GALLERY_CATEGORY_CHOICES]

        for category in categories:
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n--- Processing Category: {category.upper()} ---"))

            # Fetch all locations for this category
            locations = GalleryLocation.objects.filter(category=category)

            # Map each location to its lowest existing photo index (the sequence anchor)
            location_anchors = []
            for loc in locations:
                indices = [
                    self.extract_index(p) 
                    for p in loc.photos.all() 
                    if self.extract_index(p) is not None
                ]
                if indices:
                    min_index = min(indices)
                    location_anchors.append((min_index, loc))
                else:
                    self.stdout.write(self.style.WARNING(f"Location '{loc.display_name}' has no anchor photos with numbers."))

            if not location_anchors:
                self.stdout.write(self.style.WARNING(f"No photo anchors found for category '{category}'. Skipping."))
                continue

            # Sort locations by their starting index (e.g., 1 for Egypt1, 4 for Egypt4)
            location_anchors.sort(key=lambda x: x[0])

            # Build numerical ranges [(start_idx, end_idx, location_object)]
            ranges = []
            for i in range(len(location_anchors)):
                start_idx, loc = location_anchors[i]
                if i + 1 < len(location_anchors):
                    end_idx = location_anchors[i + 1][0]
                else:
                    end_idx = float('inf')  # Captures all photos from this index onwards
                
                ranges.append((start_idx, end_idx, loc))
                end_label = "end" if end_idx == float('inf') else end_idx - 1
                self.stdout.write(f" Range set: '{loc.display_name}' = photos {start_idx} to {end_label}")

            # Assign matching locations to all photos in this category
            photos = GalleryPhoto.objects.filter(category=category)
            updated_count = 0

            for photo in photos:
                p_index = self.extract_index(photo)
                if p_index is None:
                    continue

                # Find which range bracket the photo falls into
                target_location = None
                for start_idx, end_idx, loc in ranges:
                    if start_idx <= p_index < end_idx:
                        target_location = loc
                        break

                if target_location and photo.location != target_location:
                    photo.location = target_location
                    photo.save()
                    updated_count += 1
                    self.stdout.write(self.style.SUCCESS(f" Assigned: {photo.title} (#{p_index}) -> {target_location.display_name}"))

            self.stdout.write(self.style.SUCCESS(f"Finished {category.upper()}: {updated_count} photos updated."))