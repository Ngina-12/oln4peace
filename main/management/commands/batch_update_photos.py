import os
from django.core.management.base import BaseCommand
from django.core.files import File
from main.models import GalleryPhoto

class Command(BaseCommand):
    help = 'Batch updates existing GalleryPhotos and creates new records for non-existent photos'

    def handle(self, *args, **kwargs):
        folder_path = r'C:\Users\Administrator\oln4peace\static\mobile\photogallerynewdata'
        
        if not os.path.exists(folder_path):
            self.stderr.write(self.style.ERROR(f"Directory not found: {folder_path}"))
            return

        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            
            if not os.path.isfile(file_path):
                continue

            # Extract base name (e.g., 'egypt10' from 'egypt10.webp')
            base_name = os.path.splitext(filename)[0]
            lower_name = base_name.lower()
            
            # Determine gallery category from filename prefix
            if lower_name.startswith('egypt'):
                category = GalleryPhoto.CATEGORY_EGYPT
            elif lower_name.startswith('kenya'):
                category = GalleryPhoto.CATEGORY_KENYA
            elif lower_name.startswith('uk'):
                category = GalleryPhoto.CATEGORY_UK
            else:
                self.stdout.write(self.style.WARNING(f"Could not determine category for: {filename}"))
                continue

            # Check for existing database match
            photos = GalleryPhoto.objects.filter(image__icontains=base_name)
            
            if photos.exists():
                # Update existing record
                photo = sorted(photos, key=lambda p: len(p.image.name))[0]
                with open(file_path, 'rb') as f:
                    photo.image.save(filename, File(f), save=True)
                self.stdout.write(self.style.SUCCESS(f"Successfully updated existing: {filename}"))
            else:
                # Create new database record and upload to Cloudinary
                clean_title = base_name.replace('_', ' ').replace('-', ' ').title()
                photo = GalleryPhoto(
                    title=clean_title,
                    category=category,
                )
                with open(file_path, 'rb') as f:
                    photo.image.save(filename, File(f), save=True)
                self.stdout.write(self.style.SUCCESS(f"Successfully created new photo: {filename} (Category: {category})"))