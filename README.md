# Where should Graz put 5 new mobility hubs?

Graz already has **14 tim mobility hubs**: places where public transport,
car sharing, e-taxis and bikes meet. If the city builds **5 more**, where
should they go so that as many people as possible live within **500 m**
of a hub?

This repo answers the question with one method, the
**Maximal Covering Location Problem (MCLP)** from
[spopt](https://pysal.org/spopt/), in one
[marimo](https://marimo.io/) notebook.

## Result

| | People within 500 m of a hub | Share of Graz |
| --- | ---: | ---: |
| Today: 14 tim hubs | 73,519 | 23.9 % |
| With 5 new hubs | 108,710 | 35.4 % |

The 5 new hubs (bus/tram stations) and the people each one newly covers:

| Station | Newly covered people |
| --- | ---: |
| Bienengasse | 8,837 |
| Bodenfeldgasse | 7,390 |
| Vinzenz-Muchitsch-Straße | 7,121 |
| Uni/Mozartgasse | 5,961 |
| Trattenweg | 5,882 |
| **Total** | **35,191** |

## How to run

You need [uv](https://docs.astral.sh/uv/getting-started/installation/).
uv installs the right Python version and all packages for you.

```bash
git clone https://github.com/MattGG45/graz-mobility-hubs.git
cd graz-mobility-hubs
uv sync
uv run marimo edit mobility_hubs.py
```

All data is downloaded automatically on the first run and saved in
`data/` (about 5 MB, not part of the repo). The first run takes about
2 minutes, after that the notebook runs offline in about 10 seconds.

To run it without the editor, as a plain script:

```bash
uv run python mobility_hubs.py
```

## Method in 4 steps

1. **Demand:** population on a 100 m grid. Every cell becomes one point
   (its centre), weighted by the number of residents.
2. **Already covered:** people within 500 m of an existing tim hub do not
   need a new one. They are removed with a 500 m buffer.
3. **Candidates:** all bus and tram stops from OpenStreetMap, merged by
   name into 551 stations.
4. **MCLP:** choose the 5 stations that cover the most remaining people
   within 500 m. spopt builds the model, the HiGHS solver solves it.

Notebook sections: 1 imports and settings · 2 downloads · 3 tim hubs ·
4 population grid · 5 candidate stations · 6 MCLP (first removes people
already covered by tim) · 7 result and limitations.

To try other values, change `RADIUS_M` or `NEW_HUBS` at the start of section 6 (MCLP).

## Data

| Data | Source | Licence |
| --- | --- | --- |
| tim locations | [Stadt Graz Open Government Data](https://geodaten.graz.at/webshare/OGD/Kategorien/Verkehr/CSV/) | CC BY 4.0 |
| Population, 100 m grid, 1.1.2026 | [Statistik Austria (INSPIRE)](https://data.europa.eu/data/datasets/7767c33f-302c-11e3-beb4-0000c1ab0db6?locale=en) | CC BY 4.0 |
| City boundary, bus and tram stops | © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, via [OSMnx](https://osmnx.readthedocs.io/) | ODbL |

All distances are calculated in **EPSG:32633** (UTM zone 33N, metres).

## Limitations

- **Straight-line distance.** Real walks are longer (rivers, railway
  lines, blocks), roughly 20–30 %, so the coverage is too optimistic.
  A next step would be walking distance along the street network.
- **Cell centres.** Everyone in a 100 m cell is placed at its centre.
- **Only bus and tram stops** are candidates. Real sites also need
  space, ownership and money.
- **Population only.** Jobs, schools or shops also create demand for
  mobility, but are not included.

## Technical notes

- The solver is **HiGHS** (`highspy`), because the CBC solver bundled
  with pulp does not run on Apple Silicon Macs.
- spopt's `perc_cov` counts covered **cells**, not people. The notebook
  therefore sums the covered population itself.
- If the Overpass server (OpenStreetMap downloads) is busy or blocks
  you, set a mirror in section 1:
  `ox.settings.overpass_url = "https://overpass.kumi.systems/api"`.

## Use of AI

Building a complete, working example on my own was hard: the data
sources each had their own quirks (a 320 MB population file without
geometries, a CSV with decimal commas, OSM platforms instead of
stations), and getting all of them to work together with spopt was
more complicated than I expected. So I used **Claude (Anthropic)** as a
coding assistant: to write and debug code, and to explain how spopt,
GeoPandas and marimo work, step by step.

The research question, the choice of data, the method decisions (for
example straight-line distance instead of a walking network, to keep
the example simple) and the interpretation of the results are my own.
I ran and checked all code myself.

My goal was one clear example that shows the **key idea of spopt**:
give it where people live, possible sites and a distance, and the MCLP
finds the few locations that reach the most people.
