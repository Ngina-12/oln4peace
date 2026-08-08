from django.db.utils import IntegrityError
from django.test import TestCase
from django.utils.text import slugify
from main.models import (
    Audio, Workbook, Chapter, Product, Film, Book,
    GalleryPhoto, MusicTrack, Poem, PoemImage, EmailSignup
)


class ModelSanityTests(TestCase):
    """Basic sanity and creation tests for all models."""

    def test_workbook_creation_and_slug(self):
        workbook = Workbook.objects.create(
            title="Test Workbook",
            description="A test workbook"
        )
        self.assertEqual(workbook.title, "Test Workbook")
        self.assertEqual(workbook.slug, slugify("Test Workbook"))
        self.assertIsNotNone(workbook.pk)

    def test_chapter_relationship(self):
        workbook = Workbook.objects.create(title="Parent Workbook")
        chapter = Chapter.objects.create(
            workbook=workbook,
            title="Chapter 1",
            pages="1-10",
            start_page=1,
            end_page=10
        )
        self.assertEqual(chapter.workbook, workbook)
        self.assertEqual(Chapter.objects.filter(workbook=workbook).count(), 1)
        self.assertEqual(str(chapter), "Parent Workbook - Chapter 1")

    def test_product_slug_and_str(self):
        product = Product.objects.create(
            name="Test Product",
            description="Test desc",
            price=19.99
        )
        self.assertEqual(product.slug, slugify("Test Product"))
        self.assertEqual(str(product), "Test Product")

    def test_poem_and_poemimage_relationship(self):
        poem = Poem.objects.create(title="Test Poem")
        image = PoemImage.objects.create(poem=poem, image_file="test.jpg", order=1)

        self.assertEqual(image.poem, poem)
        self.assertIn(image, poem.images.all())
        self.assertEqual(str(poem), "Test Poem")

    def test_emailsignup_unique_email(self):
        EmailSignup.objects.create(email="test@example.com")
        with self.assertRaises(IntegrityError):
            EmailSignup.objects.create(email="test@example.com")

    def test_audio_creation(self):
        audio = Audio.objects.create(
            title="Test Audio",
            audio_file="audios/test.mp3"
        )
        self.assertEqual(audio.title, "Test Audio")
        self.assertIsNotNone(audio.date)

    def test_film_and_book_slug_generation(self):
        film = Film.objects.create(title="Test Film")
        book = Book.objects.create(title="Test Book")

        self.assertEqual(film.slug, slugify("Test Film"))
        self.assertEqual(book.slug, slugify("Test Book"))

    def test_galleryphoto_str(self):
        photo = GalleryPhoto.objects.create(
            title="Test Photo", 
            category=GalleryPhoto.CATEGORY_EGYPT, 
            image="gallery/test.jpg"
        )
        self.assertEqual(str(photo), "[Egypt] Test Photo")

    def test_musictrack_creation(self):
        track = MusicTrack.objects.create(
            title="Test Track",
            artist="Test Artist",
            audio_file="music/test.mp3"
        )
        self.assertEqual(track.title, "Test Track")