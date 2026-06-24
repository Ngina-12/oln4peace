import os
from django.db import migrations

def create_superuser(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    
    # Pull credentials exclusively from the environment with ZERO hardcoded string values
    username = os.environ.get('DJANGO_SUPERUSER_USERNAME')
    email = os.environ.get('DJANGO_SUPERUSER_EMAIL')
    password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')
    
    # Only attempt creation if your required environment secrets are explicitly provided
    if username and password:
        if not User.objects.filter(username=username).exists():
            User.objects.create_superuser(
                username=username,
                email=email or '',
                password=password
            )
            print(f"\n[SUCCESS] Superuser '{username}' created successfully.")
    else:
        print("\n[INFO] Skipping automatic superuser creation: Required environment variables are missing.")

class Migration(migrations.Migration):

    dependencies = [
        ('main', '0003_alter_chapter_options_remove_galleryphoto_date_and_more'),
    ]

    operations = [
        migrations.RunPython(create_superuser),
    ]