"""
Settings module for pytest. Imported directly when DJANGO_SETTINGS_MODULE=ppa.settings.pytest.

Loads the standard settings stack (components + local_settings) and then overrides
WEBPACK_LOADER to use FakeWebpackLoader so template-rendering tests don't need a
compiled webpack bundle.
"""

import os

# Ensure split_settings loads development environment defaults (not CI test env)
os.environ.setdefault("DJANGO_ENV", "development")

from ppa.settings import *  # noqa: F401, F403, E402 — re-export everything

# Override webpack loader for tests — no compiled bundle required
WEBPACK_LOADER = {
    "DEFAULT": {"LOADER_CLASS": "webpack_loader.loaders.FakeWebpackLoader"}
}

# Turn off debug so we see 404s during testing
DEBUG = False

# Required when DEBUG=False
ALLOWED_HOSTS = ["*"]
