# Adding a map source

A new city is a filled-in sheet plus a check, not a change to the platform. New code is needed only for a
file format that Wellspace cannot read yet.

**Only official sources:** the city, the canton where it publishes the city's data, or swisstopo.

1. Copy `swisstopo.toml` to `<id>.toml` and fill in every field. A test refuses an incomplete sheet.
2. Confirm that the licence allows storing a cut-out and showing it publicly. Write down in `permission_by`
   who says so and where. If it is unclear, ask the city.
3. Choose a `reader` for each layer from the table below. Layers can come from different owners: a city's
   buildings on swisstopo's terrain, for example.
4. Find at least three known points in the official survey map, such as house corners. Take their position
   from the map and their height from the official data, never from the 3D files you want to check. Agree on
   `tolerance_m` beforehand.
5. Run `uv run wellspace-worker --check-source <id>`. Every point has to fit.
6. Import a test area of about 500 by 500 m, open it on an ordinary phone and note size and loading time in
   the pull request.
7. Have a second person review the sheet and enter their name in `checked_by`.
8. Once a year: check address, licence and known points again and update `checked`.

| Reader | Reads | Options |
| --- | --- | --- |
| `quantized-mesh` | Terrain in tiles | `zoom` |
| `wmts-photo` | Aerial images in tiles, in Swiss coordinates | `zoom`, `metres_per_dot`, `years` (newest first) |
| `3d-tiles-buildings` | Buildings from a 3D Tiles service | `colors`: which colour of the source becomes which |
| `3d-tiles-trees` | Trees from a 3D Tiles service: position and size, drawn in our own shape | |
| `laser-scan` | Laser scans from a STAC catalogue of tiles of one kilometre (`.copc.laz` or `.las.zip`), named after their corner. Measures the trees of the layers before it, and how high houses and crowns stand for shade. It adds only trees that clearly stand alone: one wide crown looks like many trees in a scan | `metres_per_point`: 0.5 is enough for crowns |

## Traps

- **Heights.** swisstopo's 3D services write heights above sea level (LN02) where the format expects heights
  above the ellipsoid. The difference is 47 m in Zurich. Another source may do it by the book, so a known
  point with a height belongs on every sheet.
- **Moderate use.** The import asks for at most six files at once. Do not raise this.
- **Laser scans.** swisstopo offers many tiles, as in Bern and Basel, only as one packed file of about 130 MB.
  Such a tile passes through as a whole, which takes about ten seconds. Scans are flown in winter, so crowns look a little smaller than in
  summer.
- **Dates.** A date in the address (`/20250101/`) is passed on as the date of the data.
