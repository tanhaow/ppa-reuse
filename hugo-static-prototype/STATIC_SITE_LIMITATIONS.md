# Static Site Limitations: Why a Database Web App is Necessary

## Overview

This document records the concrete limitations discovered while building a Hugo static site
prototype of the PPA Django archive. The prototype uses the same datasets as the Django/Solr
version: 14,974 sci-fi books and 76 historic cookbooks (15,050 works total).

The goal is to answer the reviewer question: *"Why not just use a static site?"*

---

## Build Measurements (Empirical)

| Metric | Value |
|--------|-------|
| Total works | 15,050 |
| Hugo build time (browse + detail pages only) | **2.5 seconds** |
| Hugo build time (+ 2 adapter filter pages) | **14.4 seconds** |
| Total HTML files generated | **17,737** |
| Total output size | **310 MB** |
| Source JSON data size | 20 MB |
| Paginator pages (50 items/page) | 1,686 |

**Projection at PPA production scale (~22,000 works + page-level content):**
Adding just 2 pre-filtered collection pages caused build time to increase 5.7×
(2.5s → 14.4s). Each additional filter combination multiplies this further.
At 22,000 works with 20 collections × 5 sort orders × date range buckets,
pre-generating all combinations would take hours and produce gigabytes of HTML.

---

## Limitation #1 — No Dynamic Faceted Search

**What the Django version does:**
The archive search page supports simultaneous filtering by collection, publication date range,
keyword, title, and author. Facet counts update live — if a collection has 0 matching works
for the current query, it is hidden. The date range slider shows a histogram of result
distribution. All of this is handled by a single Solr query with facet parameters.

**What the static site can do:**
Pre-generate one HTML page per filter value (e.g. `/works/scifi/`, `/works/cookbook/`).

**Where it breaks:**
- Combining two filters (e.g. scifi + date range 1990–2000) requires pre-generating every
  combination. With 20 collections × ~24 date buckets × 5 sort orders = **2,400 pages minimum**,
  each requiring a full pass over all works.
- Facet counts are frozen at build time. A collection with 0 results for a keyword search
  still shows its count from build time — misleading to users.
- Adding the 2 adapter filter pages alone increased build time from 2.5s to **14.4 seconds**
  (5.7× slower). This scales multiplicatively with each additional filter dimension.
- No date range slider or histogram is possible — these require knowing the distribution of
  results for the *current query*, which is only known at request time.

**Conclusion:** Faceted search is fundamentally a server-side feature. Static pre-generation
is combinatorially infeasible at archive scale.

---

## Limitation #2 — Client-Side Search Quality

**What the Django version does:**
Full-text search via Apache Solr with:
- Relevance ranking across metadata fields (title, author) AND page content simultaneously
- Phrase boosting (exact phrase matches rank higher)
- Highlighted snippets extracted from matching page text
- edismax query parser with configurable field weights
- Graceful handling of non-numeric page numbers (resets to page 1)

**What the static site can do:**
[Pagefind](https://pagefind.app/) — a WASM-based client-side search index built from
the generated HTML.

**Where it breaks:**
- Pagefind indexes HTML text content only. It cannot rank results by relevance across
  multiple weighted fields simultaneously.
- No phrase boosting — searching "American cookery" does not rank exact-phrase matches
  higher than documents containing both words separately.
- No highlighted snippets from *page content* — Pagefind can only highlight text that
  appears in the HTML of the detail page. The Django version highlights matching passages
  from the full text of digitized pages (which are not embedded in the HTML at all).
- The Pagefind index must be rebuilt after every `hugo build`. Any data change
  (new record, metadata edit) requires: rebuild Hugo → rebuild Pagefind → redeploy.
- At 15,050 works, the Pagefind index would be ~50–100 MB loaded into the browser.
  At PPA production scale with page-level content, this becomes impractical.
- No date range filtering within search results — Pagefind has no range query support.

**Conclusion:** Client-side search is adequate for simple keyword lookup on small collections.
It cannot replicate the relevance, faceting, or snippet-highlighting capabilities of Solr.

---

## Limitation #3 — No Page-Level Full-Text Search ("Search Within a Work")

**What the Django version does:**
On each work's detail page, users can search the full text of that individual work
(e.g. search for "cinnamon" within a 300-page cookbook). Results show matching pages
with highlighted snippets. This uses a Solr join query: find all `item_type=page`
documents whose `group_id_s` matches the current work, filtered by the keyword.

**What the static site can do:**
Nothing. Page content is not embedded in the HTML (it would make each detail page
enormous). There is no server to execute a query at request time.

**Where it breaks:**
This feature is architecturally impossible in a static site. It requires:
1. A separate index of page-level documents (not work-level)
2. A join query linking pages to their parent work
3. A server to execute that query at request time

Embedding all page text in the HTML would make each detail page potentially megabytes
in size, and would still not support highlighted snippet extraction.

**Conclusion:** Search-within-a-work is a hard requirement for a research archive and
is impossible without a server-side search engine.

---

## Limitation #4 — Adapter System Requires Build-Time Knowledge

**What the Django version does:**
The adapter system is YAML-driven and runtime-configurable. A new adapter can be added
by dropping an `adapter.yaml` file and restarting the server — no code changes required.
Collections can be assigned to adapters via the Django admin UI. Field display
(which fields appear in list vs. detail view, with what labels) is configured per-collection
in the database and takes effect immediately.

**What the static site can do:**
Adapter-specific display is hardcoded in Go templates using `{{ if eq .Params.adapter "scifi" }}`.

**Where it breaks:**
- Adding a third adapter (e.g. `musical`) requires editing Go templates and rebuilding.
  There is no equivalent of dropping a YAML file.
- Field display configuration (which fields to show, in what order, with what labels)
  is hardcoded in templates. Changing it requires a code edit + rebuild + redeploy.
- The Hugo content adapter (`_content.gotmpl`) does not support taxonomy terms set
  dynamically from data — they must be known at template-write time. This was discovered
  during prototype development: attempting to set taxonomy terms via `AddPage` produced
  no taxonomy pages, requiring a workaround with manual subsections.
- There is no admin UI for non-technical users to configure collections.

**Conclusion:** The YAML-driven, runtime-configurable adapter system is fundamentally
incompatible with static generation. Every configuration change requires a developer,
a code edit, and a full rebuild.

---

## Limitation #5 — No Live Content Management

**What the Django version does:**
Wagtail CMS provides a full editorial workflow: draft/publish, rich text editing,
tag-based filtering of editorial essays, author profiles, DOI assignment, and
PDF generation. Content editors can publish new essays, update metadata, and
manage collections without developer involvement.

**What the static site can do:**
Static HTML pages. Any content change requires editing Markdown files, committing
to git, and triggering a rebuild + redeploy.

**Where it breaks:**
- No draft/publish workflow — all content is either in the repo (published) or not.
- No non-technical editor interface. Content editors must use git and Markdown.
- Replicating Wagtail's editorial features would require a headless CMS
  (e.g. Contentful, Sanity) — which reintroduces a backend service, negating
  the "simplicity" argument for static sites.
- Tag-based filtering of editorial essays requires either pre-generating all tag
  pages (combinatorial explosion) or a client-side filter (limited functionality).

**Conclusion:** A research archive with active editorial content requires a CMS.
A static site either loses this capability entirely or reintroduces a backend.

---

## Limitation #6 — Data Relationships Require a Database

**What the Django version does:**
- Works are grouped into **clusters** (reprints, editions) via database foreign keys.
  Search results collapse clusters, showing "3 related editions" expandable inline.
- Works belong to **collections** via a many-to-many relationship. Collections can
  be excluded from public search, have custom adapters, and custom field display.
- **Protected fields**: individual metadata fields can be locked per-work to prevent
  bulk overwrites (e.g. a manually corrected title is protected from re-import).
- **Status management**: works can be suppressed (returns HTTP 410 Gone) without deletion.
- **Timestamps**: `added` and `updated` fields enable sorting by recency and cache control.

**What the static site can do:**
None of the above. Hugo has no concept of relational data, foreign keys, or
per-record state management.

**Where it breaks:**
- Cluster grouping requires a database join at query time. Pre-generating all cluster
  pages is possible but loses the dynamic "expand cluster" interaction.
- Collection membership changes (adding a work to a collection) require a full rebuild.
- Protected fields, suppression status, and timestamps have no static equivalent.
- The `HTTP 410 Gone` response for suppressed works cannot be served by a static host
  (which serves 404 for missing files, not 410).

**Conclusion:** The relational data model of a research archive — collections, clusters,
status, protected fields — requires a database. These are not incidental features;
they are core to how archivists manage and curate the collection.

---

## Limitation #7 — Deployment and Maintenance Overhead

**What the Django version does:**
- A metadata edit takes effect immediately after saving in the admin UI.
- A new import (e.g. adding 1,000 new works) runs as a management command and
  indexes to Solr incrementally — no full rebuild required.
- Solr indexing can be disabled during bulk imports for performance, then re-enabled.

**What the static site requires for any data change:**
1. Re-run `scripts/export_data.py` to regenerate JSON
2. Run `hugo build` (~14+ seconds for 15k works, scales with collection size)
3. Run `npx pagefind --site public` to rebuild the search index
4. Deploy the entire `public/` directory (310 MB for 15k works)

**At production scale (22k+ works, page-level content):**
- Build time would be minutes to hours
- Output size would be gigabytes
- Every metadata correction triggers a full rebuild and full redeploy
- CDN cache invalidation for 17,000+ files on every update

**Conclusion:** The operational overhead of static site maintenance grows with
collection size and update frequency. For an actively curated research archive,
this is not a viable workflow.

---

## Summary: What Static Sites Can and Cannot Do

| Feature | Static Site (Hugo) | Django + Solr |
|---------|-------------------|---------------|
| Browse works with pagination | ✅ Yes | ✅ Yes |
| Work detail pages | ✅ Yes | ✅ Yes |
| Simple keyword search | ✅ Pagefind (limited) | ✅ Solr (full) |
| Faceted search with live counts | ❌ No | ✅ Yes |
| Date range slider + histogram | ❌ No | ✅ Yes |
| Relevance ranking | ❌ No | ✅ Yes |
| Highlighted snippets from page text | ❌ No | ✅ Yes |
| Search within a single work | ❌ No | ✅ Yes |
| Adapter-specific field display | ⚠️ Hardcoded in templates | ✅ YAML-driven, runtime |
| Runtime adapter configuration | ❌ No | ✅ Yes |
| Collection management via admin UI | ❌ No | ✅ Yes |
| Draft/publish editorial workflow | ❌ No | ✅ Wagtail CMS |
| Cluster/edition grouping | ❌ No | ✅ Yes |
| Suppressed works (HTTP 410) | ❌ No | ✅ Yes |
| Incremental data updates | ❌ Full rebuild required | ✅ Yes |
| Build time for 15k works | ⚠️ 14+ seconds (grows) | N/A (no build) |
| Deployment size for 15k works | ⚠️ 310 MB | ~20 MB DB + app |

---

## Conclusion

A static site can replicate the *browsing* experience of a small archive — detail pages
and basic pagination work well. However, the core research features of the PPA archive —
faceted search, full-text search with relevance ranking, search within a work, runtime
adapter configuration, and live content management — are architecturally incompatible
with static generation.

The reviewer's suggestion to "just use a static site" would require either:
1. **Removing** the features that make the archive useful for research (faceted search,
   search-within, relevance ranking), or
2. **Reintroducing a backend** (headless CMS + search API), which negates the simplicity
   argument and adds operational complexity without the benefits of a unified Django stack.

The Django + Solr architecture is not over-engineering. It is the minimum viable
architecture for a research archive with these requirements.

---

## Prototype

The Hugo prototype is in `hugo-static-prototype/`. To run it:

```bash
cd hugo-static-prototype

# Export data (requires Python 3)
python scripts/export_data.py

# Copy JSON to assets (required for Hugo content adapter)
cp data/scifi_works.json assets/data/
cp data/cookbook_works.json assets/data/

# Build and measure
time hugo build

# (Optional) Build Pagefind search index
npx pagefind --site public

# Serve locally
hugo server
```
