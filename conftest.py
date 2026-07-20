import os


def pytest_load_initial_conftests(early_config, parser, args):
    # Set DJANGO_ENV before pytest-django calls django.setup() so that
    # settings/__init__.py loads environments/test.py (FakeWebpackLoader, etc.)
    os.environ.setdefault("DJANGO_ENV", "test")
