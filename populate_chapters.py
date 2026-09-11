import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings') 
django.setup()

from main.models import Workbook, Chapter

WORKBOOK_TITLE = "Book 2"  # Set to your workbook title or leave blank to auto-select the latest

CHAPTERS_DATA = [
    {
        "title": "Foreword",
        "header": "The Voice of Eternity",
        "start_page": 1,
        "end_page": 7,
        "pages": "1-7",
        "order": 1,
    },
    {
        "title": "Chapter 1",
        "header": "Nothing",
        "start_page": 8,
        "end_page": 29,
        "pages": "8-29",
        "order": 2,
    },
    {
        "title": "Chapter 2",
        "header": "We're Out Out",
        "start_page": 30,
        "end_page": 36,
        "pages": "30-36",
        "order": 3,
    },
    {
        "title": "Chapter 3",
        "header": "The Cat's Out the Bag",
        "start_page": 37,
        "end_page": 39,
        "pages": "37-39",
        "order": 4,
    },
    {
        "title": "Chapter 4",
        "header": "Banania",
        "start_page": 40,
        "end_page": 43,
        "pages": "40-43",
        "order": 5,
    },
    {
        "title": "Chapter 5",
        "header": "Come Again",
        "start_page": 44,
        "end_page": 52,
        "pages": "44-52",
        "order": 6,
    },
    {
        "title": "Chapter 6",
        "header": "Past, Present & Future Positives",
        "start_page": 53,
        "end_page": 55,
        "pages": "53-55",
        "order": 7,
    },
    {
        "title": "Chapter 7",
        "header": "The Misuse of Sexual Energy",
        "start_page": 56,
        "end_page": 67,
        "pages": "56-67",
        "order": 8,
    },
    {
        "title": "Chapter 8",
        "header": "We are not Moral - We are legal",
        "start_page": 68,
        "end_page": 70,
        "pages": "68-70",
        "order": 9,
    },
    {
        "title": "Chapter 9",
        "header": "Lucifer",
        "start_page": 71,
        "end_page": 77,
        "pages": "71-77",
        "order": 10,
    },
    {
        "title": "Chapter 10",
        "header": "The Opposite of Arrested Development",
        "start_page": 78,
        "end_page": 91,
        "pages": "78-91",
        "order": 11,
    },
    {
        "title": "Chapter 11",
        "header": "The Touch of a Divine Feminine",
        "start_page": 92,
        "end_page": 105,
        "pages": "92-105",
        "order": 12,
    },
    {
        "title": "Chapter 12",
        "header": "Mystical Country",
        "start_page": 106,
        "end_page": 109,
        "pages": "106-109",
        "order": 13,
    },
    {
        "title": "Chapter 13",
        "header": "Sit Back & Enjoy the Ride",
        "start_page": 110,
        "end_page": 121,
        "pages": "110-121",
        "order": 14,
    },
    {
        "title": "Chapter 14",
        "header": "There Is No Spoon",
        "start_page": 122,
        "end_page": 133,
        "pages": "122-133",
        "order": 15,
    },
    {
        "title": "Chapter 15",
        "header": "Without Moving my Lips",
        "start_page": 134,
        "end_page": 151,
        "pages": "134-151",
        "order": 16,
    },
    {
        "title": "Chapter 16",
        "header": "A Word to the Wise",
        "start_page": 152,
        "end_page": 157,
        "pages": "152-157",
        "order": 17,
    },
    {
        "title": "Chapter 17",
        "header": "A Memorable Lunch with Rameses the Great",
        "start_page": 158,
        "end_page": 179,
        "pages": "158-179",
        "order": 18,
    },
    {
        "title": "Chapter 18",
        "header": "Written in the Stars",
        "start_page": 180,
        "end_page": 183,
        "pages": "180-183",
        "order": 19,
    },
    {
        "title": "Chapter 19",
        "header": "And Now Have Some Fun",
        "start_page": 184,
        "end_page": 191,
        "pages": "184-191",
        "order": 20,
    },
    {
        "title": "Chapter 20",
        "header": "New York New York vs The Beauty of Manor Barn Gardens",
        "start_page": 192,
        "end_page": 210,
        "pages": "192-210",
        "order": 21,
    },
    {
        "title": "Chapter 21",
        "header": "Mayan Long Count",
        "start_page": 211,
        "end_page": 219,
        "pages": "211-219",
        "order": 22,
    },
    {
        "title": "Chapter 22",
        "header": "“I’m Sorry.”",
        "start_page": 220,
        "end_page": 224,
        "pages": "220-224",
        "order": 23,
    },
]

def run():
    workbook = Workbook.objects.filter(title__icontains=WORKBOOK_TITLE).first()
    if not workbook:
        workbook = Workbook.objects.last()
        
    if not workbook:
        print("Error: No Workbook found in database. Please save the Workbook in admin first.")
        return

    print(f"Adding chapters to Workbook: '{workbook.title}' (ID: {workbook.id})")

    for item in CHAPTERS_DATA:
        chapter, created = Chapter.objects.update_or_create(
            workbook=workbook,
            title=item["title"],
            defaults={
                "header": item["header"],
                "pages": item["pages"],
                "start_page": item["start_page"],
                "end_page": item["end_page"],
                "order": item["order"],
            }
        )
        status = "Created" if created else "Updated"
        print(f"[{status}] {chapter.title} -> Header: {chapter.header}")

    print("\nAll chapters successfully populated!")

if __name__ == '__main__':
    run()