from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from wellspace.common.lock import admit_server


class Command(BaseCommand):
    help = (
        "Lets the application sign in to the database with an account that owns nothing. Runs at every start."
    )

    def handle(self, *_args: Any, **_options: Any) -> None:
        # A secret that the application has anyway. So it never learns the password of the owner.
        admit_server(settings.SECRET_KEY)
