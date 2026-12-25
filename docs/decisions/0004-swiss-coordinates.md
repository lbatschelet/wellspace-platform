# 4. Everything is in Swiss coordinates

**Decided 2026-12-25.** Positions are stored in LV95 (east, north) with height in LN02, in metres.

A finished place is drawn in metres from an origin, with x pointing east, y north and z up. A position in the
scene is therefore the Swiss coordinate minus the origin, with no further conversion. Whatever turning,
scaling or shifting an uploaded model needs is done once, by the worker. A replaced model cannot move
old answers.
