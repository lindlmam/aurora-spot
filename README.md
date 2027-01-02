# Aurora spot
Shows where to drive from Tromsø tonight to see the northern lights: https://lindlmam.github.io/aurora-spot/

- `site/` is the page. It loads solar wind, radar, satellite and camera pictures straight from their sources, and ranks the places from where the phone is.
- `pipeline/` runs every 30 minutes in GitHub Actions. It loads the MET Norway forecast of all places once for everyone, works out the chance of a gap in the cloud, the cloud maps and the road level, and publishes them with the page.
- Places are in `pipeline/places.json` (then run `pipeline/routes.py`), cameras in `pipeline/cams.json` (`url` shows the picture, `link` only links to it. Norsk Luftambulanse, `yr.no/webcams/1/`, refused other use on 31 December 2026, so never load those pictures). Each place has a group in `dir`; `HUB` in `site/index.html` says which groups each direction leads to, seen from each junction.
- `site/base.json` (coast, lakes, roads, borders) and `site/poi.json` (parking, toilets, fuel, viewpoints) come from `tools/base_map.py`, made from Overture Maps and OpenStreetMap data (ODbL). `site/vendor/` holds Leaflet 1.9.4.
- MET Norway allows 20 requests a second for the whole app, and the drive time service 1. So a phone asks MET only for its own position, its own places and, when the shared copy is over an hour old, the 2 best places and the open one. Stored drive times are used within 3 km of a known place.
- The first tab has two modes: Plan the night, and On the hunt for when you are out. The hunt works out the forecast for the exact spot (`points_`, `here`), says stay, wait or move (`CLR` and `MOVE` in `site/index.html` are own rules of thumb), and saves sky reports on the phone. Nothing is shared by itself: Send opens WhatsApp with the text filled in.
- Groups (`database/groups.sql`, Supabase, Stockholm): co-workers share their position and sky reports. No accounts: joining gives the phone a secret, the database keeps only its hash, and phones can only call the functions `hunt_*`. The Supabase advisor warns that these can be called without signing in. That is on purpose, because each one checks the secret. The publishable key in the page is meant to be public. Never put the secret key of the project here.
- Places a visitor adds are saved only in their own browser.
- The SOS page is plain HTML in `site/index.html` with its own small script, so it opens even when the forecast cannot load. Numbers were checked on 29 December 2026; check them again now and then.
- Test: `bash pipeline/run.sh site/data`, then `node tests/page_test.js` and `node tests/map_test.js` and `node tests/sos_test.js`, `node tests/ways_test.js`, `node tests/shared_test.js` (requests per phone), `node tests/hunt_test.js` (hunt mode), `node tests/group_test.js` (groups, see its first lines) (which way to drive, from different places).

The page never shows old data as tonight's. GitHub stops the schedule when a repository has had no commits for 60 days. Any commit starts it again.

## Starting an update from the phone

With a fine-grained GitHub key (repository aurora-spot only, permission Actions: read and write), Refresh also starts the workflow when the gap chance is more than 15 minutes old, and opening the page does so after an hour. The key is typed into the page, stays in that phone's storage under `ghkey` and is sent only to api.github.com. Never put a key into this repository. Without a key the page works as before. `tests/key_test.js` checks all of this against a pretend GitHub.

## Copyright

© 2026 lindlmam. All rights reserved, except for data, maps and software of others. See [COPYRIGHT.md](COPYRIGHT.md).
