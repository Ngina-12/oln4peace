import argparse
import os
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Data collected from the PDF (printed page numbers == PDF page indexes)
#   header     -> the "Chapter One" label printed above each chapter title
#   title      -> the chapter title printed beneath it
#   start/end  -> first page of the chapter's Overview through its
#                 "Closing Transmission" page
# ---------------------------------------------------------------------------
CHAPTERS = [
    {"order": 0, "header": "Opening",       "title": "Welcome & How to Use This Workbook", "start_page": 1,   "end_page": 28},
    {"order": 1, "header": "Chapter One",   "title": "The Absolute End of Evil", "start_page": 29,  "end_page": 39},
    {"order": 2, "header": "Chapter Two",   "title": "Ex-Colleagues",            "start_page": 40,  "end_page": 54},
    {"order": 3, "header": "Chapter Three", "title": "Cloak and Dagger",         "start_page": 55,  "end_page": 72},
    {"order": 4, "header": "Chapter Four",  "title": "Time Moved On",            "start_page": 73,  "end_page": 88},
    {"order": 5, "header": "Chapter Five",  "title": "A Picture Beyond",         "start_page": 89,  "end_page": 103},
    {"order": 6, "header": "Chapter Six",   "title": "Riot in the Brain",        "start_page": 104, "end_page": 119},
    {"order": 7, "header": "Chapter Seven", "title": "What Is True or Accurate", "start_page": 120, "end_page": 136},
    {"order": 8, "header": "Closing",       "title": "Closing Note & Consecration", "start_page": 137, "end_page": 141},
]

# Existing workbooks whose title contains any of these are auto-detected.
WORKBOOK_TITLE_HINTS = ("Book Three", "Arjura")


def bootstrap_django():
    """Locate manage.py, read its settings module, and call django.setup()."""
    for base in (Path.cwd(), Path(__file__).resolve().parent):
        manage = base / "manage.py"
        if manage.exists():
            sys.path.insert(0, str(base))
            if not os.environ.get("DJANGO_SETTINGS_MODULE"):
                match = re.search(
                    r"DJANGO_SETTINGS_MODULE['\"]\s*,\s*['\"]([\w.]+)['\"]",
                    manage.read_text(encoding="utf-8"),
                )
                if match:
                    os.environ["DJANGO_SETTINGS_MODULE"] = match.group(1)
            break

    if not os.environ.get("DJANGO_SETTINGS_MODULE"):
        sys.exit(
            "Could not work out DJANGO_SETTINGS_MODULE. Run this from the folder "
            "containing manage.py, or set the variable yourself first."
        )

    import django
    django.setup()


def find_chapter_model():
    from django.apps import apps

    matches = [m for m in apps.get_models() if m.__name__ == "Chapter"]
    if len(matches) != 1:
        sys.exit(f"Expected exactly one 'Chapter' model, found {len(matches)}.")
    return matches[0]


def resolve_workbook(Workbook, identifier):
    """Find an EXISTING workbook. Never creates one and never touches its PDF."""
    from django.db.models import Q

    def listing(qs):
        return "\n".join(f"  id={w.pk}  slug={w.slug}  title={w.title}" for w in qs)

    if identifier:
        lookup = Q(pk=int(identifier)) if identifier.isdigit() else Q(slug=identifier)
        workbook = Workbook.objects.filter(lookup).first()
        if not workbook:
            sys.exit(f"No Workbook found for '{identifier}'. Existing workbooks:\n{listing(Workbook.objects.all())}")
        return workbook

    query = Q()
    for hint in WORKBOOK_TITLE_HINTS:
        query |= Q(title__icontains=hint)
    candidates = list(Workbook.objects.filter(query))

    if len(candidates) == 1:
        return candidates[0]
    if candidates:
        sys.exit(f"Several workbooks match; pick one with --workbook <id or slug>:\n{listing(candidates)}")
    sys.exit(f"No matching workbook found. Pick one with --workbook <id or slug>:\n{listing(Workbook.objects.all())}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workbook", help="Workbook id or slug to attach the chapters to")
    parser.add_argument("--apply", action="store_true", help="Actually write to the database (default is a read-only preview)")
    args = parser.parse_args()

    bootstrap_django()

    from django.conf import settings
    from django.db import transaction

    Chapter = find_chapter_model()
    Workbook = Chapter._meta.get_field("workbook").related_model

    db = settings.DATABASES["default"]
    print(f"Database: {db.get('ENGINE', '').rsplit('.', 1)[-1]} / {db.get('HOST') or 'local'} / {db.get('NAME')}")

    workbook = resolve_workbook(Workbook, args.workbook)
    print(f"Workbook: id={workbook.pk} {workbook.title!r}")

    planned = {c["title"] for c in CHAPTERS}
    others = [c for c in Chapter.objects.filter(workbook=workbook) if c.title not in planned]
    if others:
        print(f"Note: {len(others)} other chapter(s) already in this workbook will be left untouched:")
        for c in others:
            print(f"    order={c.order} {c.title!r}")

    # Preview pass (read-only): work out what would happen to each chapter.
    plan = []
    for data in CHAPTERS:
        existing = Chapter.objects.filter(workbook=workbook, title=data["title"])
        count = existing.count()
        if count > 1:
            sys.exit(f"Aborting: {count} chapters titled {data['title']!r} already exist in this workbook. Resolve that in the admin first.")
        plan.append((data, "update" if count else "create"))

    for data, action in plan:
        print(f"  [{action:>6}] {data['order']}. {data['header']:<14} {data['title']:<30} pp. {data['start_page']}-{data['end_page']}")

    if not args.apply:
        print("\nPreview only - nothing was written. Re-run with --apply to save.")
        return

    with transaction.atomic():
        for data, _ in plan:
            Chapter.objects.update_or_create(
                workbook=workbook,
                title=data["title"],
                defaults={
                    "header": data["header"],
                    "pages": f"{data['start_page']}-{data['end_page']}",
                    "start_page": data["start_page"],
                    "end_page": data["end_page"],
                    "order": data["order"],
                },
            )
    print(f"\nDone. {len(plan)} chapters saved to workbook {workbook.title!r}.")


if __name__ == "__main__":
    main()