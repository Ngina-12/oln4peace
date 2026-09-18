import json
from main.models import Workbook, Chapter

json_data = "title": "Book 2",
    "slug": "guidebook-2",
    "description": "",
    "pdf_path": "workbooks/ORP_Ajura_Book_Two_Guide_Were_Out_Out_Ntw05PQ.pdf",
    "cover_path": "",
    "chapters": [
        {
            "title": "Foreword",
            "header": "The Voice of Eternity",
            "pages": "1-7",
            "start_page": 1,
            "end_page": 7,
            "order": 1
        },
        {
            "title": "Chapter 1",
            "header": "Nothing",
            "pages": "8-29",
            "start_page": 8,
            "end_page": 29,
            "order": 2
        },
        {
            "title": "Chapter 2",
            "header": "We're Out Out",
            "pages": "30-36",
            "start_page": 30,
            "end_page": 36,
            "order": 3
        },
        {
            "title": "Chapter 3",
            "header": "The Cat's Out the Bag",
            "pages": "37-39",
            "start_page": 37,
            "end_page": 39,
            "order": 4
        },
        {
            "title": "Chapter 4",
            "header": "Banania",
            "pages": "40-43",
            "start_page": 40,
            "end_page": 43,
            "order": 5
        },
        {
            "title": "Chapter 5",
            "header": "Come Again",
            "pages": "44-52",
            "start_page": 44,
            "end_page": 52,
            "order": 6
        },
        {
            "title": "Chapter 6",
            "header": "Past, Present & Future Positives",
            "pages": "53-55",
            "start_page": 53,
            "end_page": 55,
            "order": 7
        },
        {
            "title": "Chapter 7",
            "header": "The Misuse of Sexual Energy",
            "pages": "56-67",
            "start_page": 56,
            "end_page": 67,
            "order": 8
        },
        {
            "title": "Chapter 8",
            "header": "We are not Moral - We are legal",
            "pages": "68-70",
            "start_page": 68,
            "end_page": 70,
            "order": 9
        },
        {
            "title": "Chapter 9",
            "header": "Lucifer",
            "pages": "71-78",
            "start_page": 71,
            "end_page": 78,
            "order": 10
        },
        {
            "title": "Chapter 10",
            "header": "The Opposite of Arrested Development",
            "pages": "79-91",
            "start_page": 79,
            "end_page": 91,
            "order": 11
        },
        {
            "title": "Chapter 11",
            "header": "The Touch of a Divine Feminine",
            "pages": "92-105",
            "start_page": 92,
            "end_page": 104,
            "order": 12
        },
        {
            "title": "Chapter 12",
            "header": "Mystical Country",
            "pages": "105-108",
            "start_page": 105,
            "end_page": 108,
            "order": 13
        },
        {
            "title": "Chapter 13",
            "header": "Sit Back & Enjoy the Ride",
            "pages": "109-121",
            "start_page": 109,
            "end_page": 120,
            "order": 14
        },
        {
            "title": "Chapter 14",
            "header": "There Is No Spoon",
            "pages": "121-132",
            "start_page": 121,
            "end_page": 132,
            "order": 15
        },
        {
            "title": "Chapter 15",
            "header": "Without Moving my Lips",
            "pages": "133-150",
            "start_page": 133,
            "end_page": 150,
            "order": 16
        },
        {
            "title": "Chapter 16",
            "header": "A Word to the Wise",
            "pages": "151-156",
            "start_page": 151,
            "end_page": 156,
            "order": 17
        },
        {
            "title": "Chapter 17",
            "header": "A Memorable Lunch with Rameses the Great",
            "pages": "157-178",
            "start_page": 157,
            "end_page": 178,
            "order": 18
        },
        {
            "title": "Chapter 18",
            "header": "Written in the Stars",
            "pages": "179-182",
            "start_page": 179,
            "end_page": 182,
            "order": 19
        },
        {
            "title": "Chapter 19",
            "header": "And Now Have Some Fun",
            "pages": "183-190",
            "start_page": 183,
            "end_page": 190,
            "order": 20
        },
        {
            "title": "Chapter 20",
            "header": "New York New York vs The Beauty of Manor Barn Gardens",
            "pages": "191-209",
            "start_page": 191,
            "end_page": 209,
            "order": 21
        },
        {
            "title": "Chapter 21",
            "header": "Mayan Long Count",
            "pages": "210-218",
            "start_page": 210,
            "end_page": 218,
            "order": 22
        },
        {
            "title": "Chapter 22",
            "header": "\u201cI\u2019m Sorry.\u201d",
            "pages": "219-224",
            "start_page": 219,
            "end_page": 224,
            "order": 23
        }
    ]
}

data = json.loads(json_data)

# 1. Create the Workbook record
wb = Workbook.objects.create(
    title=data['title'],
    slug=data['slug'],
    description=data['description']
)

# 2. Attach the Cloudinary file paths without triggering a re-upload
if data['pdf_path']:
    wb.pdf_file.name = data['pdf_path']
if data['cover_path']:
    wb.cover_image.name = data['cover_path']
wb.save()

# 3. Recreate all related Chapters
chapters_to_create = [
    Chapter(
        workbook=wb,
        title=chap['title'],
        header=chap['header'],
        pages=chap['pages'],
        start_page=chap['start_page'],
        end_page=chap['end_page'],
        order=chap['order']
    )
    for chap in data['chapters']
]

# Bulk create is faster and avoids hitting the database multiple times
Chapter.objects.bulk_create(chapters_to_create)

print(f"Successfully migrated {wb.title} and {len(chapters_to_create)} chapters!")