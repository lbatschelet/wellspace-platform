from django.apps import AppConfig
from django.db.models.signals import post_migrate

from wellspace.wording.start import put_in_place


class WordingConfig(AppConfig):
    name = "wellspace.wording"
    label = "wording"

    def ready(self) -> None:
        post_migrate.connect(put_in_place, sender=self)
