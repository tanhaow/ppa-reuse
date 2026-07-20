#!/usr/bin/env python
"""
Import sample EEBO-TCP works from the test dataset CSV.

Reads test_datasets/eebo_tcp/eebo_sample.csv and creates DigitizedWork entries
with source=EEBO. Does NOT require MARC files or SCRIPT_USERNAME — suitable for
local development and CI.

Run from project root:
    python test_datasets/import_eebo_sample.py

Requires EEBO_DATA to be set in local_settings.py (points to test_datasets/eebo_tcp/).
"""

import os
import sys
import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ppa.settings")

import django
django.setup()

# Disconnect signal-based indexing — we'll index manually at the end
from django.db.models.signals import post_save, pre_delete, m2m_changed
from parasolr.django.signals import IndexableSignalHandler
IndexableSignalHandler.disconnect()

from ppa.archive.models import DigitizedWork, Collection
from ppa.archive import eebo_tcp

DATASET_CSV = Path(__file__).parent / "eebo_tcp" / "eebo_sample.csv"


def main():
    imported = skipped = errors = 0

    # Ensure a visible collection exists so works appear in search results
    collection, _ = Collection.objects.get_or_create(name="EEBO-TCP Samples")

    with DATASET_CSV.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        works = []
        for row in reader:
            source_id = row["id"].strip()

            if DigitizedWork.objects.filter(source_id=source_id).exists():
                print(f"  skip (already exists): {source_id}")
                skipped += 1
                continue

            try:
                page_count = eebo_tcp.page_count(source_id)
            except Exception as e:
                print(f"  error loading XML for {source_id}: {e}")
                errors += 1
                continue

            pub_date = row.get("pub_date", "").strip()
            w = DigitizedWork(
                source=DigitizedWork.EEBO,
                source_id=source_id,
                title=row.get("title", source_id).strip(),
                author=row.get("author", "").strip(),
                pub_date=int(pub_date) if pub_date.isdigit() else None,
                pub_place=row.get("pub_place", "").strip(),
                source_url=row.get("source_url", "").strip(),
                page_count=page_count,
            )
            w.save()
            w.collections.add(collection)
            works.append(w)
            imported += 1
            print(f"  imported: {source_id} ({page_count} pages)")

    if works:
        # Index works into Solr
        print(f"\nIndexing {len(works)} works into Solr...")
        DigitizedWork.index_items(works)
        print("Done. Now index pages with:")
        ids = " ".join(w.source_id for w in works)
        print(f"  python manage.py index_pages {ids}")

    print(f"\nResult: {imported} imported, {skipped} skipped, {errors} errors")


if __name__ == "__main__":
    main()
