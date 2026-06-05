# PPA Django Reuse

A generalized Django application for building searchable full-text digital archives. Forked from the [Princeton Prosody Archive](https://prosody.princeton.edu/) and extended with a YAML-driven adapter system so different archival collections can be hosted without modifying core code.

## Quick Start

```bash
# Install Devbox (manages Python 3.12 + Node.js 22)
curl -fsSL https://get.jetify.com/devbox | bash

# Clone and enter the environment
git clone https://github.com/tanhaow/ppa-reuse.git
cd ppa-reuse
devbox shell

# Set up PostgreSQL, run migrations, create superuser
createdb ppa
psql -c "CREATE USER ppa WITH PASSWORD 'ppa';" postgres
psql -c "GRANT ALL PRIVILEGES ON DATABASE ppa TO ppa;" postgres
.venv/bin/python manage.py migrate
.venv/bin/python manage.py setup_site_pages
.venv/bin/python manage.py createsuperuser

# Set up Solr (requires Homebrew)
brew install solr
bash setup_solr.sh

# Start the dev server
devbox run dev
```

Visit http://localhost:8000 — admin at http://localhost:8000/admin (username: `admin`, password: `admin123`).

## What This Is

`ppa-django-reuse` is a reusable archive platform built on Django 5.2, Wagtail 7.0, and Solr 9. The core application handles search, browsing, CMS editorial workflows, and full-text indexing. **Adapters** let you plug in a new collection type — cookbooks, sci-fi books, newspapers, musical scores — by dropping a YAML config file and optional templates into `examples/adapters/<name>/`, then setting `ARCHIVE_ADAPTER` in your local settings.

No core code changes required.

## Adapter System

An adapter is a directory containing an `adapter.yaml` file that declares:

- `field_map` — how model/metadata fields map to Solr fields
- `display_fields` — which fields to show in list and detail views, with labels
- `solr_schema` — any extra Solr fields the adapter needs
- `templates_dir` — optional template overrides
- `frontend` — optional Stimulus.js controllers and CSS/JS assets

Example `adapter.yaml`:

```yaml
name: cookbook
display_name: Historical Cookbook Adapter
field_map:
  title: title
  cookbook_ingredients: metadata.ingredients
  cookbook_cook_time: metadata.cook_time
templates_dir: templates
display_fields:
  list_view:
    - field: cookbook_cook_time
      label: "Cook Time"
    - field: cookbook_ingredients
      label: "Ingredients"
  detail_view:
    - field: cookbook_cook_time
      label: "Cook Time"
      source: "metadata.cook_time"
solr_schema:
  fields:
    - name: cookbook_ingredients_exact
      type: string
      multiValued: true
```

### Included Example Adapters

| Adapter | Description |
|---|---|
| `cookbook` | Historic American Cookbooks — cook time, ingredients |
| `scifi` | Science Fiction Books — subgenre, Goodreads rating, genres |
| `feeding_america` | Feeding America cookbook collection |

### Switching Adapters

1. Edit `ppa/settings/local_settings.py`:
   ```python
   ARCHIVE_ADAPTER = 'cookbook'
   ARCHIVE_TYPE = 'cookbook'
   ```
2. Restart the dev server.
3. Reindex: `.venv/bin/python manage.py index --index work`

### Adapter CLI

```bash
python manage.py adapter list
python manage.py adapter info <name>
python manage.py adapter validate <name>
python manage.py adapter create <name> --interactive
```

## Loading Sample Data

```bash
# Cookbook dataset
.venv/bin/python load_cookbook_data.py

# Sci-fi books (from CSV)
.venv/bin/python import_scifi.py

# Feeding America (from MARC XML)
.venv/bin/python import_feeding_america.py

# Reindex after any import
.venv/bin/python manage.py index --index work
```

## Development

### Requirements

- Python 3.12+
- Node.js 22+
- PostgreSQL 15
- Solr 9 (via Homebrew or Docker)

### Manual Setup (without Devbox)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r dev-requirements.txt
npm install
docker compose -f docker/docker-compose.dev.yml up -d
python manage.py migrate
python manage.py runserver
```

### Running Tests

```bash
# Python tests
pytest

# JavaScript tests
npm test

# Both
devbox run test
```

### Code Formatting

```bash
pre-commit install
pre-commit run --all-files
```

## Architecture

| Component | Role |
|---|---|
| Django 5.2 + Wagtail 7.0 | Web framework and CMS |
| PostgreSQL 15 | Primary database |
| Solr 9 + Parasolr | Full-text search and indexing |
| `ppa/adapters/loader.py` | Loads and caches adapter configs |
| `ppa/solr_factory.py` | Adapter field mapping; `FakeSolrClient` fallback |
| `examples/adapters/` | Example adapter configs and templates |

The site runs without Solr using `FakeSolrClient` — useful for demos and development without a local Solr instance.

## Feature Flags

Runtime toggles via [django-waffle](https://github.com/django-waffle/django-waffle):

```bash
python manage.py shell -c "
from waffle.models import Switch
Switch.objects.update_or_create(name='enable_solr_indexing', defaults={'active': True})
"
```

Available flags: `enable_solr_indexing`, `enable_hathi`, `enable_corppa`, `enable_analytics`, `enable_wagtail_pages`, `enable_import_export`.

## Documentation

Full docs are in [/doc](/doc):

- [Quick Start Guide](/doc/getting-started/quickstart.md)
- [Adapter Guide](/doc/adapters/creating-adapters.md)
- [Adapter CLI Reference](/doc/adapters/adapter-cli.md)
- [Architecture](/doc/architecture/adapter-system.md)
- [Contributing](/doc/development/contributing.md)

## Contributing

```bash
git checkout -b feature/my-feature
pytest
pre-commit run --all-files
git push origin feature/my-feature
# open a pull request on GitHub
```

See [CONTRIBUTING.rst](CONTRIBUTING.rst) for details.

## License

Apache 2.0 — see [LICENSE](LICENSE).

## Credits

Originally developed for the Princeton Prosody Archive by the Center for Digital Humanities at Princeton University. Generalized for reuse by the research community.
