"""Where the sun stands, seen from a spot in Switzerland.

The usual short formulas of astronomy (Meeus, as the US weather service NOAA uses them) are good to about a
hundredth of a degree. The sun's own disc is half a degree wide. The nodding of the earth's axis is smaller
than that and left out."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from math import asin, atan2, cos, degrees, radians, sin, tan
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from wellspace.common.geometry import Point

NOON_2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)
DAYS_PER_CENTURY = 36525
SECONDS_PER_DAY = 86400
BERN = (2_600_000, 1_200_000)
BERN_LONGITUDE = 7.4395833
THOUSAND_KM = 1_000_000


@dataclass(frozen=True, slots=True)
class Sun:
    """Angles in degrees. `azimuth` counts clockwise from north of the Swiss grid."""

    height: float
    azimuth: float


def sun_at(spot: Point, moment: datetime) -> Sun:
    longitude, latitude = to_degrees(spot)
    days = (moment - NOON_2000).total_seconds() / SECONDS_PER_DAY
    declination, right_ascension = _place_in_the_sky(days / DAYS_PER_CENTURY)
    # How far the earth has turned, as the angle between the stars and Greenwich.
    turned = 280.46061837 + 360.98564736629 * days
    hour = radians(turned + longitude) - right_ascension
    north = radians(latitude)
    height = asin(sin(north) * sin(declination) + cos(north) * cos(declination) * cos(hour))
    azimuth = atan2(-sin(hour), tan(declination) * cos(north) - sin(north) * cos(hour))
    # Lines of the grid run parallel, meridians do not: east of Bern, grid north lies east of true north.
    apart = (longitude - BERN_LONGITUDE) * sin(north)
    return Sun(degrees(height), (degrees(azimuth) - apart) % 360)


def _place_in_the_sky(centuries: float) -> tuple[float, float]:
    """The sun's declination and right ascension, in radians."""
    mean_longitude = 280.46646 + 36000.76983 * centuries
    anomaly = radians(357.52911 + 35999.05029 * centuries)
    # The earth's path is an ellipse, so the sun runs ahead of its mean place or behind it.
    widest = 1.914602 - 0.004817 * centuries
    ahead = widest * sin(anomaly) + 0.019993 * sin(2 * anomaly) + 0.000289 * sin(3 * anomaly)
    # While its light is on the way, the earth moves on.
    longitude = radians(mean_longitude + ahead - 0.00569)
    tilt = radians(23.439291 - 0.0130042 * centuries)
    return asin(sin(tilt) * sin(longitude)), atan2(cos(tilt) * sin(longitude), cos(longitude))


def to_degrees(spot: Point) -> tuple[float, float]:
    """Longitude and latitude, by swisstopo's approximation, good to a metre or so."""
    e, n = (spot[0] - BERN[0]) / THOUSAND_KM, (spot[1] - BERN[1]) / THOUSAND_KM
    longitude = 2.6779094 + 4.728982 * e + 0.791484 * e * n + 0.1306 * e * n**2 - 0.0436 * e**3
    latitude = (
        16.9023892 + 3.238272 * n - 0.270978 * e**2 - 0.002528 * n**2 - 0.0447 * e**2 * n - 0.0140 * n**3
    )
    return longitude * 100 / 36, latitude * 100 / 36
