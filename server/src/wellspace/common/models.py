from django.db import models


class Attempts(models.Model):
    """How often someone did something in a period. Holds no address, only a fingerprint of it."""

    fingerprint = models.CharField(max_length=64)
    period = models.DateTimeField()
    count = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["fingerprint", "period"], name="one_row_per_period")]
        indexes = [models.Index(fields=["period"])]

    def __str__(self) -> str:
        return f"{self.count} since {self.period:%Y-%m-%d %H:%M}"
