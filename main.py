import os
import sys

import django
from django.core.management import call_command


def main():
    """Run migrations, seed initial EDILGASS data if empty, and start Django server."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()

    call_command("migrate", interactive=False, verbosity=1)
    call_command("seed_edilgass", verbosity=1)

    host = os.getenv("EDILGASS_HOST", "127.0.0.1")
    port = os.getenv("EDILGASS_PORT", "8000")
    call_command("runserver", f"{host}:{port}", use_reloader=False)


if __name__ == "__main__":
    sys.exit(main())
