import os
import re
from pathlib import Path

from django.conf import settings
from django.core.wsgi import get_wsgi_application
from whitenoise import WhiteNoise

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "wellspace.config.settings")


def _never_changes(_path: str, url: str) -> bool:
    """Built files carry a fingerprint of their content in their name."""
    return re.search(r"/assets/.+-[\w-]{8}\.\w+$", url) is not None


application = WhiteNoise(
    get_wsgi_application(), autorefresh=settings.DEBUG, immutable_file_test=_never_changes
)
for app in ("survey", "studio"):
    built = Path(settings.WEB, app, "dist")
    if built.exists():
        application.add_files(str(built), prefix=f"static/{app}/")
