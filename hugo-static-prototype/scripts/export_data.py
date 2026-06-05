#!/usr/bin/env python3
"""
Export PPA test datasets to JSON for Hugo content adapter consumption.

Outputs:
  hugo-static-prototype/data/scifi_works.json
  hugo-static-prototype/data/cookbook_works.json
"""

import ast
import csv
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCIFI_DIR = REPO_ROOT / "test_datasets" / "sci_fi_books"
COOKBOOK_XML = REPO_ROOT / "test_datasets" / "historic_cookbooks" / "cookbook_records.xml"
OUT_DIR = Path(__file__).resolve().parents[1] / "data"


def slugify(text):
    text = str(text).lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = re.sub(r"^-+|-+$", "", text)
    return text[:80]  # cap slug length


def export_scifi():
    works = []
    seen_slugs = {}

    for csv_file in sorted(SCIFI_DIR.glob("sf_*.csv")):
        subgenre = csv_file.stem.replace("sf_", "").replace("_", " ").title()
        with open(csv_file, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                title = row.get("Book_Title", "").strip()
                author = row.get("Author_Name", "").strip()
                if not title:
                    continue

                # Parse genres dict string like "{'Fantasy': 123, 'Sci-Fi': 45}"
                genres = []
                raw_genres = row.get("Genres", "")
                if raw_genres:
                    try:
                        genre_dict = ast.literal_eval(raw_genres)
                        # Sort by count descending, take top 5
                        genres = [
                            g.strip()
                            for g, _ in sorted(
                                genre_dict.items(), key=lambda x: x[1], reverse=True
                            )[:5]
                        ]
                    except (ValueError, SyntaxError):
                        pass

                # Build unique slug
                base_slug = slugify(f"{title}-{author}") or slugify(title)
                slug = base_slug
                if slug in seen_slugs:
                    seen_slugs[slug] += 1
                    slug = f"{base_slug}-{seen_slugs[slug]}"
                else:
                    seen_slugs[slug] = 0

                try:
                    rating = float(row.get("Rating_score", 0) or 0)
                except ValueError:
                    rating = 0.0

                try:
                    rating_votes = int(row.get("Rating_votes", 0) or 0)
                except ValueError:
                    rating_votes = 0

                try:
                    pub_date = int(row.get("Year_published", 0) or 0)
                except ValueError:
                    pub_date = 0

                works.append({
                    "slug": slug,
                    "title": title,
                    "author": author,
                    "adapter": "scifi",
                    "subgenre": subgenre,
                    "genres": genres,
                    "rating": rating,
                    "rating_votes": rating_votes,
                    "description": row.get("Book_Description", "").strip(),
                    "pub_date": pub_date,
                    "source_url": row.get("url", "").strip(),
                    "language": row.get("Edition_Language", "").strip(),
                })

    print(f"Exported {len(works)} scifi works", file=sys.stderr)
    return works


def _marc_text(record, tag, subfield_code=None):
    """Extract text from a MARC21 XML record field."""
    ns = "http://www.loc.gov/MARC21/slim"
    for field in record.findall(f"marc:datafield[@tag='{tag}']", {"marc": ns}):
        if subfield_code:
            sf = field.find(f"marc:subfield[@code='{subfield_code}']", {"marc": ns})
            if sf is not None and sf.text:
                return sf.text.strip()
        else:
            parts = [
                sf.text.strip()
                for sf in field.findall("marc:subfield", {"marc": ns})
                if sf.text
            ]
            return " ".join(parts)
    return ""


def _marc_control(record, tag):
    ns = "http://www.loc.gov/MARC21/slim"
    field = record.find(f"marc:controlfield[@tag='{tag}']", {"marc": ns})
    return field.text.strip() if field is not None and field.text else ""


def export_cookbook():
    works = []
    seen_slugs = {}

    tree = ET.parse(COOKBOOK_XML)
    root = tree.getroot()
    ns = "http://www.loc.gov/MARC21/slim"

    for record in root.findall(f"{{{ns}}}record"):
        control_num = _marc_control(record, "001")
        author = _marc_text(record, "100", "a").rstrip(".,")
        title = _marc_text(record, "245", "a").rstrip(" /:").strip()
        subtitle = _marc_text(record, "245", "b").rstrip(" /:").strip()
        pub_info = _marc_text(record, "260")
        subjects = []
        for field in record.findall(f"marc:datafield[@tag='650']", {"marc": ns}):
            sf = field.find(f"marc:subfield[@code='a']", {"marc": ns})
            if sf is not None and sf.text:
                subjects.append(sf.text.strip().rstrip("."))

        # Extract year from pub_info (look for 4-digit year)
        pub_date = 0
        year_match = re.search(r"\b(1[6-9]\d{2}|20\d{2})\b", pub_info)
        if year_match:
            pub_date = int(year_match.group(1))

        if not title:
            continue

        base_slug = slugify(f"{title}-{author}") if author else slugify(title)
        base_slug = base_slug or f"cookbook-{control_num}"
        slug = base_slug
        if slug in seen_slugs:
            seen_slugs[slug] += 1
            slug = f"{base_slug}-{seen_slugs[slug]}"
        else:
            seen_slugs[slug] = 0

        works.append({
            "slug": slug,
            "title": title,
            "subtitle": subtitle,
            "author": author,
            "adapter": "cookbook",
            "subjects": subjects,
            "pub_date": pub_date,
            "pub_info": pub_info,
            "control_num": control_num,
        })

    print(f"Exported {len(works)} cookbook works", file=sys.stderr)
    return works


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    scifi = export_scifi()
    cookbook = export_cookbook()

    scifi_out = OUT_DIR / "scifi_works.json"
    cookbook_out = OUT_DIR / "cookbook_works.json"

    with open(scifi_out, "w", encoding="utf-8") as f:
        json.dump(scifi, f, ensure_ascii=False, indent=2)
    print(f"Wrote {scifi_out}", file=sys.stderr)

    with open(cookbook_out, "w", encoding="utf-8") as f:
        json.dump(cookbook, f, ensure_ascii=False, indent=2)
    print(f"Wrote {cookbook_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
