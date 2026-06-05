# Hugo Static Site Prototype

This directory contains a Hugo static site prototype of the PPA Django archive, built to empirically explore the limitations of static site generation for digital archive platforms.

## Quick Start

```bash
# 1. Export data from test datasets (requires Python 3)
python scripts/export_data.py

# 2. Build the site
hugo build

# 3. (Optional) Build Pagefind search index
npx pagefind --site public

# 4. Serve locally
hugo server
# Visit http://localhost:1313/
```

## What's Built

- **15,050 works** (14,974 sci-fi books + 76 historic cookbooks)
- **17,737 HTML pages** generated
- **310 MB** total output size
- **~14 seconds** build time
- Browse/list pages with pagination (50 items/page)
- Work detail pages with adapter-specific fields
- Adapter filter pages (scifi, cookbook)
- Genre taxonomy pages (347 genres)
- Homepage with stats and limitations summary

## Key Findings

See [STATIC_SITE_LIMITATIONS.md](STATIC_SITE_LIMITATIONS.md) for the full analysis.

**TL;DR:** Static sites can handle simple browsing but break down for:
1. Dynamic faceted search with live counts
2. Full-text search with relevance ranking and snippet highlighting
3. Search within a single work (page-level full-text)
4. Runtime adapter configuration (YAML-driven)
5. Live content management (CMS)
6. Data relationships (clusters, collections, protected fields)
7. Incremental updates (any change requires full rebuild)

## Build Performance

| Metric | Value |
|--------|-------|
| Works | 15,050 |
| Build time (browse + detail only) | 2.5s |
| Build time (+ 2 adapter filter pages) | **14.4s** (5.7× slower) |
| HTML files | 17,737 |
| Output size | 310 MB |
| Source data | 20 MB JSON |

Adding just 2 pre-filtered collection pages caused build time to increase 5.7×. Each additional filter combination multiplies this further.

## Directory Structure

```
hugo-static-prototype/
├── hugo.yaml                    # Site config
├── content/
│   ├── _index.md               # Homepage
│   └── works/
│       ├── _index.md           # Works browse page
│       ├── _content.gotmpl     # Content adapter (reads JSON, creates pages)
│       ├── scifi/_index.md     # Scifi filter page
│       └── cookbook/_index.md  # Cookbook filter page
├── layouts/
│   ├── _default/
│   │   ├── baseof.html         # Base template
│   │   ├── list.html           # Browse/search list
│   │   └── single.html         # Work detail page
│   ├── works/
│   │   └── section.html        # Adapter filter page layout
│   └── index.html              # Homepage layout
├── assets/
│   └── data/
│       ├── scifi_works.json    # 14,974 scifi books
│       └── cookbook_works.json # 76 cookbooks
├── data/                        # (same JSON, for reference)
├── scripts/
│   └── export_data.py          # Export test datasets to JSON
├── public/                      # Generated site (310 MB)
└── STATIC_SITE_LIMITATIONS.md  # Full analysis
```

## Data Sources

- **Scifi books**: `../../test_datasets/sci_fi_books/*.csv` (12 CSV files, ~14,974 records)
- **Cookbooks**: `../../test_datasets/historic_cookbooks/cookbook_records.xml` (76 MARC records)

## Hugo Content Adapter

The `content/works/_content.gotmpl` file uses Hugo's content adapter feature to dynamically create pages from JSON data at build time. This is the feature the tech lead suggested exploring.

**How it works:**
1. `resources.Get "data/scifi_works.json"` loads the JSON from `assets/data/`
2. `transform.Unmarshal` parses it
3. For each work, `.AddPage` creates a page with front matter fields
4. Hugo generates HTML for all pages

**Limitation discovered:** Hugo's `AddPage` in content adapters doesn't support taxonomy terms set dynamically from data — they must be known at template-write time. This required a workaround with manual subsections for adapter filtering.

## Comparison to Django Version

| Feature | Hugo Static | Django + Solr |
|---------|-------------|---------------|
| Browse works | ✅ | ✅ |
| Work detail pages | ✅ | ✅ |
| Keyword search | ⚠️ Pagefind (limited) | ✅ Solr (full) |
| Faceted search | ❌ | ✅ |
| Search within work | ❌ | ✅ |
| Adapter config | ⚠️ Hardcoded | ✅ YAML-driven |
| CMS | ❌ | ✅ Wagtail |
| Incremental updates | ❌ Full rebuild | ✅ |
| Build time | 14s (grows) | N/A |

## Next Steps

To demonstrate Pagefind search (not built by default):

```bash
# After hugo build:
npx pagefind --site public

# Then serve:
hugo server
```

The search widget will appear on the browse page. Note the limitations:
- No relevance ranking across metadata + page content
- No phrase boosting
- No highlighted snippets from page text
- No date range filtering
- Index must be rebuilt on every data change

## For the Paper

This prototype provides empirical evidence that:
1. Static sites **can** replicate basic browsing for small collections
2. They **cannot** replicate the research features that make PPA useful
3. Build time and deployment overhead scale poorly with collection size
4. The Django + Solr architecture is not over-engineering — it's the minimum viable architecture for these requirements

The reviewer's suggestion to "just use a static site" would require either removing the features that make the archive useful for research, or reintroducing a backend (negating the simplicity argument).
