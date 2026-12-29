# Aurora spot
Shows where to drive from Tromsø tonight to see the northern lights: https://lindlmam.github.io/aurora-spot/

- `site/` is the page. It loads cloud, solar wind, radar, satellite and camera pictures straight from their sources, and ranks the places from where the phone is.
- `pipeline/` runs every 30 minutes in GitHub Actions. It works out the chance of a gap in the cloud, the cloud maps and the road level, and publishes them with the page.
- Places are in `pipeline/places.json` (then run `pipeline/routes.py`), cameras in `pipeline/cams.json`.
- `site/base.json` (coast, lakes, roads, borders) and `site/poi.json` (parking, toilets, fuel, viewpoints) come from `tools/base_map.py`, made from Overture Maps and OpenStreetMap data (ODbL). `site/vendor/` holds Leaflet 1.9.4.
- Places a visitor adds are saved only in their own browser.
- Test: `bash pipeline/run.sh site/data`, then `node tests/page_test.js` and `node tests/map_test.js`.

The page never shows old data as tonight's. GitHub stops the schedule when a repository has had no commits for 60 days. Any commit starts it again.
