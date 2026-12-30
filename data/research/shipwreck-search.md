# Searching public sonar for shipwrecks

The first search screened 29.70 km² of NOAA bathymetry near the Golden Gate and off Rocky Point, New York. Targeted checks recovered the documented *Fernstream* and the unnamed charted Rocky Point wreck. One isolated Golden Gate feature remains unidentified. The screen ranked raised shapes. Its hits include natural topography and survey artifacts.

[Investigation page](../../docs/shipwreck-search.html) · [Source and hash manifest](../evidence/shipwreck-search.json) · [Search script](../../scripts/shipwreck_search.py)

## Search methods from Shackleton’s wrecks

Cleo Abram’s [*The Shipwreck No One Could Find*](https://www.youtube.com/watch?v=mcLOZrgNmsw) follows the search for *Quest*. The Royal Canadian Geographical Society expedition located *Quest* in June 2024 using side-scan sonar in the Labrador Sea, at a reported depth of 390 m. The July 2026 expedition with Woods Hole Oceanographic Institution obtained close-up imagery using *Alvin*. Establish a search area from historical evidence, compare sonar shapes on more than one pass, and look for distinctive structures before assigning an identity. [2024 expedition](https://rcgs.org/about/news-releases/rcgs-finds-wreck-of-quest/) · [2026 expedition](https://rcgs.org/about/news-releases/expedition-captures-first-images-of-ernest-shackletons-last-ship-quest-in-labrador-sea-using-cutting-edge-technology/)

*Endurance* was located by Endurance22 in the Weddell Sea in 2022. Its under-ice search was a separate expedition. The NOAA pilot uses accessible coastal data with surveyed positives to test the method before interpreting unknown features. [Endurance22 account](https://fmht.co.uk/news/on-this-day-in-history-5th-march-2022-shackletons-endurance-found/)

## Results and source checks

| Area | Searchable area | Raised patches | After shape and relief filters |
| --- | ---: | ---: | ---: |
| Golden Gate | 8.824 km² | 1,483 | 245 |
| Rocky Point | 20.880 km² | 515 | 72 |

- **Fernstream.** The chart point traces to NOAA survey D00182. Sensor-specific 2010 and 2013 grids show a matching elongated raised hull. The strongest broad-screen component near the documented site was centered 63 m from the chart’s least-depth point. The profile around the wreck merged with broader seabed relief and a nearby patch also crossed the filter. This is a targeted re-identification, with a weak broad-screen localization. [NOAA H11640](https://www.ngdc.noaa.gov/nos/H10001-H12000/H11640.html) · [NOAA D00182](https://www.ngdc.noaa.gov/nos/D00001-D02000/D00182.html) · [Wreck record](https://sanctuaries.noaa.gov/shipwrecks/fernstream/)
- **Rocky Point charted wreck.** The NOAA ENC approach wreck point cites H11251 and shows an 8.8 m least depth. The chart position has a compact peak in the bathymetry and a bright return with a dark adjacent shadow in the 1 m side-scan mosaic. The two channels come from the same survey. At the chart location the smoothed relief was 1.50 m, with a local maximum of 1.90 m. Its connected patch measured about 20.7 by 16.8 m, giving a ratio near 1.23. The blind shape filter required 1.7, so it missed this control. The USGS interpretation describes a wreck in this survey, and the checked sources give no vessel name. [ENC wreck layer](https://encdirect.noaa.gov/arcgis/rest/services/encdirect/enc_approach/MapServer/39) · [H11251 survey and side-scan mosaic](https://www.ngdc.noaa.gov/nos/H10001-H12000/H11251.html) · [USGS interpretation](https://pubs.usgs.gov/of/2010/1007/html/fig19.html)
- **Golden Gate lead, rank 1.** The raised footprint measures 36.1 by 18.4 m at the filter threshold. Its 95th-percentile relief is 6.2 m and its median depth is 88.4 m below the dataset datum. The return is present in the H12112-specific 4 m survey layer, so it is not solely a feature of the service’s combined mosaic. That layer and the combined image can use the same soundings. None of the queried ENC wreck, point obstruction, obstruction area, underwater-rock and pipeline layers provided a match nearby. NOAA’s historical map labels nearby wrecks separately. Attempts to extract additional dated grids returned unusable coverage at the site. Natural relief, survey artifacts and an object of unknown origin remain possible. [H12112 survey](https://www.ngdc.noaa.gov/nos/H12001-H14000/H12112.html) · [ENC data scope](https://nauticalcharts.noaa.gov/data/wrecks-and-obstructions.html) · [NOAA’s local wreck map](https://sanctuaries.noaa.gov/shipwrecks/city-of-rio-de-janeiro/)
- **Rejected or deferred targets.** Rocky Point’s second- and fourth-ranked forms follow repeated bands in the side-scan image. Several other high-ranked returns appear attached to ridges or lie outside usable side-scan coverage. The third-ranked Golden Gate return was close to a gap and joined an adjacent larger form. These reviews kept the shortlist to one unresolved return. This is a review of selected patches, with neither a population false-positive rate nor a claim that all remaining patches have been classified.

## Reproduction

The manifest pins the float32 Web Mercator survey exports and their SHA-256 hashes. To replay the original run, save the two `regions` source URLs under their indicated filenames. To reproduce the comparison graphic, also obtain the two Fernstream crops at the manifest’s export URLs. They use the same 258 m square in Web Mercator centered on the chart point, with raster IDs 1188 and 59 locked in separate requests at 201 by 201 pixels. The site’s relative elevation panel uses the median of each view as its reference. The raw search receipt is written locally so exploratory coordinates are available with their search scores.

```sh
python3 -B scripts/shipwreck_search.py --data-dir data/raw > data/raw/shipwreck-search-results.json
python3 -B scripts/shipwreck_search.py --data-dir data/raw --figure docs/assets/shipwreck-search.png
```

The scanner uses the existing NumPy, SciPy and Pillow packages. Matplotlib is used only for the optional figure. In these windows the depth is filtered to −180 to −3 m. After accounting for the local Web Mercator scale, the script subtracts a 15 m Gaussian-smoothed background from a 2 m-smoothed surface, using water-only weighted averages. It groups adjacent cells above 0.55 m of relief and screens for 12–600 cells, length of 15–150 m, width of 3–48 m, length-to-width ratio of at least 1.7, and 95th-percentile relief of at least 0.9 m. Shape is measured along the component’s principal axes. These are search filters, with the Rocky Point control documenting a miss. [NOAA raster service](https://gis.ngdc.noaa.gov/arcgis/rest/services/bag_bathymetry/ImageServer) · [NOAA survey products](https://www.ncei.noaa.gov/products/nos-hydrographic-survey)
