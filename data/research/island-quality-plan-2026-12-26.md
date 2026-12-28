# Exploratory second sensor, 26 December 2026

After seeing zero Sentinel support in January–February 2026, we checked catalog availability and one TIFF header. This follow-up was not in the first protocol. Freeze before reading Landsat pixel values. Keep the original failure regardless of this result.

Use Microsoft Planetary Computer STAC landsat-c2-l2 over the same broad box and dates. Require agreement with Earth Search on scene identities (platform, path/row and date). Inventory all 31 items. Take all 16 same-zone items (EPSG:32621) with their actual 30 m grids. Exclude zone 20 to avoid a second projection. This is a subset estimate, not all Landsat coverage. All are Tier 2, with uncertain geolocation. Use QA_PIXEL only. No spectral inference.

Start at the 2,735 original 20 m cell centers in row-major order. Convert UTM south to the same zone’s signed northing by subtracting 10,000,000 m. Take the containing 30 m pixel. Include only bit 6 clear with bits 0–5 and 7 unset (exclude fill, dilated cloud, cirrus, cloud, cloud shadow, high-confidence snow and water). Also require the entire 3 × 3 Landsat neighborhood in a separate sensitivity. Exclude out-of-raster samples. Union per UTC day. Report valid footprint, at least one / two dates and worst two-date count after dropping a single day. Stop unless ≥100 centers still qualify on the neighborhood measure after any one deletion. Different centers can share pixels. No claim that these flags identify vegetation or are equivalent to Sentinel classes.

Keep only unsigned locators, byte hashes and derived masks. Never persist temporary access parameters. Stop on missing required blocks or inconsistent georeferencing.
