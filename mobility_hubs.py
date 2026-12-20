import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Where should Graz put 5 new mobility hubs?

    Graz already has **14 tim mobility hubs**: places where public transport,
    car sharing, e-taxis and bikes meet. Where should the city build
    **5 more**, so that as many people as possible live within
    **500 m** of a hub?

    **How do we find the best places?** With
    [spopt](https://pysal.org/spopt/), a free Python library for finding
    good locations.
    We give spopt three things:

    1. where people live
    2. possible sites for a hub (bus and tram stations)
    3. how far is "close enough" (500 m)

    spopt then searches all combinations and picks the 5 sites that bring
    the **most people** close to a hub. This method is called the
    **Maximal Covering Location Problem (MCLP)**.

    | Data | Source |
    | --- | --- |
    | Existing tim hubs | [Stadt Graz Open Data](https://geodaten.graz.at/webshare/OGD/Kategorien/Verkehr/CSV/) |
    | Population (100 m grid, 1.1.2026) | [Statistik Austria (INSPIRE)](https://data.europa.eu/data/datasets/7767c33f-302c-11e3-beb4-0000c1ab0db6?locale=en) |
    | Boundary, bus and tram stops | OpenStreetMap via [OSMnx](https://osmnx.readthedocs.io/) |
    """)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 1. Imports and settings
    """)
    return


@app.cell
def _():
    import re
    import zipfile
    from pathlib import Path

    import geopandas as gpd
    import marimo as mo
    import osmnx as ox
    import pandas as pd
    import pulp
    import requests
    from spopt.locate import MCLP

    return MCLP, Path, gpd, mo, ox, pd, pulp, re, requests, zipfile


@app.cell
def _(Path, ox):
    # All downloads go into data/ next to this notebook (ignored by git).
    DATA_DIR = Path(__file__).parent / "data"
    DATA_DIR.mkdir(exist_ok=True)

    # Save every OSMnx/Overpass answer, so a second run works offline.
    ox.settings.use_cache = True
    ox.settings.cache_folder = DATA_DIR / "osmnx_cache"

    # If overpass-api.de is blocked or busy, try a mirror here, e.g.
    # ox.settings.overpass_url = "https://overpass.kumi.systems/api"

    # Coordinate system in metres for all distances and buffers.
    PROJECTED_CRS = "EPSG:32633"  # UTM zone 33N, metres (Graz is in zone 33)
    return DATA_DIR, PROJECTED_CRS


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 2. Download the data

    Every file is downloaded **only once** and saved in `data/`.
    On the next run the notebook finds the file and skips the download.
    """)
    return


@app.cell
def _(DATA_DIR, requests):
    # tim locations from Stadt Graz (CSV, 7 KB)
    TIM_URL = (
        "https://geodaten.graz.at/webshare/OGD/Kategorien/Verkehr/CSV/"
        "TIM_Standorte_Graz.csv"
    )
    tim_path = DATA_DIR / "TIM_Standorte_Graz.csv"

    if not tim_path.exists():
        tim_response = requests.get(TIM_URL, timeout=120)
        tim_response.raise_for_status()  # stop with an error on 404 etc.
        tim_path.write_bytes(tim_response.content)

    tim_path
    return (tim_path,)


@app.cell
def _(DATA_DIR, requests):
    # Population on a 100 m grid from Statistik Austria (ZIP, 4.6 MB)
    POPULATION_URL = (
        "https://www.statistik.at/gs-inspire/www/inspire2/download/daten/"
        "pd_popreg_100m_7767c33f-302c-11e3-beb4-0000c1ab0db6.zip"
    )
    population_path = DATA_DIR / "population_100m.zip"

    if not population_path.exists():
        population_response = requests.get(POPULATION_URL, timeout=300)
        population_response.raise_for_status()
        population_path.write_bytes(population_response.content)

    population_path
    return (population_path,)


@app.cell
def _(ox):
    # Graz city boundary from OpenStreetMap
    graz_boundary = ox.geocode_to_gdf("Graz, Austria")
    graz_boundary
    return (graz_boundary,)


@app.cell
def _(graz_boundary, ox):
    # Bus and tram stops inside Graz (via Overpass): candidate hub sites
    STOP_TAGS = {"highway": "bus_stop", "railway": "tram_stop"}
    stops_raw = ox.features_from_polygon(
        graz_boundary.geometry.iloc[0], tags=STOP_TAGS
    )
    stops_raw
    return (stops_raw,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 3. Existing tim hubs

    The tim CSV has three quirks:

    - columns are separated by `;` (not `,`)
    - numbers use a **decimal comma**: `15,436` instead of `15.436`
    - the file starts with an invisible character (BOM) → `encoding="utf-8-sig"`

    `LAM` is the longitude and `PHI` the latitude (WGS84, EPSG:4326).
    """)
    return


@app.cell
def _(pd, tim_path):
    tim_all = pd.read_csv(tim_path, sep=";", decimal=",", encoding="utf-8-sig")
    tim_all.head()
    return (tim_all,)


@app.cell
def _(tim_all):
    # Not every tim location is a hub: most are car-sharing spots only.
    tim_all["KATEGORIE"].value_counts()
    return


@app.cell
def _(gpd, tim_all):
    # Keep only the real hubs ("Mobilitätsknoten") and make them points.
    tim_hubs = tim_all[tim_all["KATEGORIE"] == "tim Mobilitätsknoten"]
    tim_hubs = gpd.GeoDataFrame(
        tim_hubs,
        geometry=gpd.points_from_xy(tim_hubs["LAM"], tim_hubs["PHI"]),
        crs="EPSG:4326",
    )

    print(len(tim_hubs), "tim hubs")
    tim_hubs[["STANDORT", "geometry"]]
    return (tim_hubs,)


@app.cell
def _(tim_hubs):
    tim_hubs.explore(color="orange", marker_kwds={"radius": 8}, tooltip="STANDORT")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 4. Population grid

    Statistik Austria counts how many people live in each
    **100 m × 100 m square** of Austria. The file is plain text, with no
    points or shapes, so we build the points ourselves.

    Every square appears in the file like this:

    ```
    <pd:value>12</pd:value>      ← 12 people live in this square
    ...N2599300E4671800          ← where the square is
    ```

    `N2599300E4671800` is the square's address in metres (EPSG:3035):
    **N**orth 2,599,300 and **E**ast 4,671,800. That is the bottom-left
    corner. Adding 50 m in both directions gives the middle of the square.

    What the code does:

    1. find every *number of people + address* pair in the file
    2. put one point in the middle of each square
    3. keep only the points inside Graz
    """)
    return


@app.cell
def _(pd, population_path, re, zipfile):
    # Open the ZIP and read the file inside as one long text
    with zipfile.ZipFile(population_path) as population_zip:
        gml_text = population_zip.read(population_zip.namelist()[0]).decode("utf-8")

    # Step 1: find every "number of people + address" pair.
    #   (\d+) = a number we want to keep, .*? = anything in between
    CELL_PATTERN = r'<pd:value>(\d+)</pd:value>.*?N(\d+)E(\d+)"'
    cells = re.findall(CELL_PATTERN, gml_text, flags=re.DOTALL)

    # Make a table: one row per square, all columns as whole numbers
    population_cells = pd.DataFrame(cells, columns=["population", "north", "east"]).astype(int)
    print(f"{len(population_cells):,} grid cells in Austria")
    population_cells.head()
    return (population_cells,)


@app.cell
def _(PROJECTED_CRS, gpd, graz_boundary, population_cells):
    # Step 2: one point in the middle of each square (+50 m), in EPSG:3035
    population = gpd.GeoDataFrame(
        population_cells[["population"]],
        geometry=gpd.points_from_xy(population_cells["east"] + 50, population_cells["north"] + 50),
        crs="EPSG:3035",
    ).to_crs(PROJECTED_CRS)

    # Step 3: keep only the points inside Graz
    population = population.clip(graz_boundary.to_crs(PROJECTED_CRS)).reset_index(drop=True)

    # Check: Graz had 306,971 residents on 1.1.2026 (Stadt Graz statistics)
    print(f"{population['population'].sum():,} people in {len(population):,} cells in Graz")
    return (population,)


@app.cell
def _(population):
    population.explore(
        column="population",
        cmap="viridis",
        scheme="quantiles",
        marker_kwds={"radius": 3},
        tooltip="population",
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 5. Candidate sites: bus and tram stations

    In OpenStreetMap every **platform** is its own stop: a big station like
    Jakominiplatz has 27 of them. We want **one candidate per station**,
    so we merge all platforms with the same name into one point in their
    middle.

    `dissolve(by="name")` works like `groupby` for geometries: all platforms
    with the same name become one shape. `.centroid` then gives the middle
    of that shape. Stops without a name are dropped automatically.
    """)
    return


@app.cell
def _(PROJECTED_CRS, stops_raw):
    # Convert to metres and keep only the 2 columns we need.
    # (stops_raw has 82 columns of OSM tags: shelter, bench, operator, ...)
    stops = stops_raw.to_crs(PROJECTED_CRS)[["name", "geometry"]]

    # Merge all platforms with the same name into one shape.
    #   before: 27 rows "Jakominiplatz", each a POINT
    #   after:   1 row  "Jakominiplatz", one MULTIPOINT with all 27 points
    # reset_index() turns "name" back into a normal column.
    candidates = stops.dissolve(by="name").reset_index()

    # Replace each MULTIPOINT by its middle point (centroid).
    candidates["geometry"] = candidates.centroid

    print(f"{len(stops):,} platforms → {len(candidates):,} stations")
    candidates.head()
    return (candidates,)


@app.cell
def _(candidates):
    candidates.explore(color="purple", marker_kwds={"radius": 4}, tooltip="name")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 6. MCLP: the 5 best new hubs

    **The two numbers of our question.** Change them here, and the
    rest of the notebook follows.
    """)
    return


@app.cell
def _():
    RADIUS_M = 500  # "close enough": straight-line distance to a hub in metres
    NEW_HUBS = 5  # how many new hubs we want to place
    return NEW_HUBS, RADIUS_M


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **First: who already has a hub?** The new hubs should add to the
    14 tim hubs. People who already live within 500 m of a tim hub do not
    need a new one, so we leave them out: we draw a 500 m circle around
    every tim hub and keep only the people outside the circles (`demand`).
    """)
    return


@app.cell
def _(PROJECTED_CRS, RADIUS_M, population, tim_hubs):
    # 500 m circles around the tim hubs (in metres!), merged into one area
    tim_hubs_utm = tim_hubs.to_crs(PROJECTED_CRS)
    tim_area = tim_hubs_utm.buffer(RADIUS_M).union_all()

    # Keep only the people outside that area
    demand = population[~population.within(tim_area)].reset_index(drop=True)
    print(f"{len(demand):,} of {len(population):,} cells are not yet covered by tim")
    return demand, tim_area, tim_hubs_utm


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Now the MCLP.**

    **spopt** ("spatial optimisation") is a Python library from
    [PySAL](https://pysal.org/), the Python Spatial Analysis Library.
    Its `locate` module solves classic **location problems**: where to put
    facilities like hospitals, fire stations or, here, mobility hubs.
    It offers several models, for example:

    | Model | Question |
    | --- | --- |
    | `LSCP` | How few sites do I need to cover **everyone**? |
    | `MCLP` | With **p** sites, how many people can I cover? ← our question |
    | `PMedian` | Where are p sites with the **shortest average distance**? |

    spopt works directly with GeoDataFrames: we hand over points, it
    builds the maths model and passes it to a solver (via
    [pulp](https://coin-or.github.io/pulp/)).
    [spopt documentation](https://pysal.org/spopt/)

    The **Maximal Covering Location Problem** asks:

    > Choose exactly **p** sites from a list of candidates so that the
    > **largest possible number of people** is within the service radius
    > of at least one chosen site.

    Our inputs:

    | MCLP term | In our example |
    | --- | --- |
    | demand points | `demand`: population cells not yet covered by tim |
    | weights | `population` column (people per cell) |
    | candidate facilities | `candidates`: 551 bus/tram stations |
    | service radius | 500 m (straight line) |
    | p | 5 new hubs |

    spopt turns this into an optimisation problem, and the **HiGHS**
    solver finds the best combination. Trying all combinations by hand
    would be impossible: there are about 400 billion ways to pick
    5 of 551 stations.
    """)
    return


@app.cell
def _(MCLP, NEW_HUBS, RADIUS_M, candidates, demand, pulp):
    mclp = MCLP.from_geodataframe(
        demand,
        candidates,
        demand_col="geometry",
        facility_col="geometry",
        weights_cols="population",
        service_radius=RADIUS_M,
        p_facilities=NEW_HUBS,
        distance_metric="euclidean",
    )

    # pulp's built-in CBC solver does not run on Apple Silicon → use HiGHS.
    mclp = mclp.solve(pulp.HiGHS(msg=False))
    print(pulp.LpStatus[mclp.problem.status])
    return (mclp,)


@app.cell
def _(candidates, demand, mclp):
    # fac2cli: for every candidate, the list of demand cells it covers
    # (an empty list if the candidate was not chosen).
    chosen = [i for i, cells in enumerate(mclp.fac2cli) if len(cells) > 0]
    new_hubs = candidates.loc[chosen].copy()

    # People each new hub covers (a cell close to 2 hubs counts for both here)
    new_hubs["people_covered"] = [
        demand.loc[mclp.fac2cli[i], "population"].sum() for i in chosen
    ]

    # Total newly covered people, every cell counted only once
    covered_cells = {cell for i in chosen for cell in mclp.fac2cli[i]}
    new_people = demand.loc[list(covered_cells), "population"].sum()

    print(f"{new_people:,} more people get a hub within 500 m")
    new_hubs.sort_values("people_covered", ascending=False)
    return new_hubs, new_people


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## 7. Result and limitations
    """)
    return


@app.cell
def _(new_people, pd, population, tim_area):
    # Before / after in one small table
    people_total = population["population"].sum()
    people_tim = population.loc[population.within(tim_area), "population"].sum()
    people_after = people_tim + new_people

    pd.DataFrame(
        {
            "people within 500 m of a hub": [f"{people_tim:,}", f"{people_after:,}"],
            "share of Graz": [
                f"{people_tim / people_total:.1%}",
                f"{people_after / people_total:.1%}",
            ],
        },
        index=["today: 14 tim hubs", "with 5 new hubs"],
    )
    return


@app.cell
def _(
    PROJECTED_CRS,
    RADIUS_M,
    demand,
    gpd,
    mclp,
    new_hubs,
    tim_area,
    tim_hubs_utm,
):
    # People who are still more than 500 m away from any hub
    newly_covered = {cell for cells in mclp.fac2cli for cell in cells}
    still_uncovered = demand.drop(index=list(newly_covered))

    # Layers from bottom to top: areas first, then points.
    result_map = gpd.GeoSeries([tim_area], crs=PROJECTED_CRS).explore(color="orange")
    new_hubs_area = new_hubs.copy()
    new_hubs_area["geometry"] = new_hubs.buffer(RADIUS_M)
    new_hubs_area.explore(m=result_map, color="purple", tooltip=["name", "people_covered"])
    still_uncovered.explore(m=result_map, color="grey", marker_kwds={"radius": 2})
    tim_hubs_utm.explore(m=result_map, color="red", marker_kwds={"radius": 6}, tooltip="STANDORT")
    new_hubs.explore(
        m=result_map, color="purple", marker_kwds={"radius": 8}, tooltip=["name", "people_covered"]
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    **Map legend:** orange = within 500 m of a tim hub (red dots) ·
    purple = the 5 new hubs and their 500 m circles · grey = people still
    more than 500 m from any hub.

    ### Limitations

    - **Straight-line distance.** Real walks are longer (rivers, railway
      lines, blocks), roughly 20–30 %. So the coverage is too optimistic.
      A next step would be walking distance along the street network.
    - **Cell centres.** Everyone in a 100 m cell is placed at its centre.
    - **Only bus and tram stops** are candidates. Real sites also need
      space, ownership and money.
    - **Population only.** Jobs, schools or shops also create demand
      for mobility, but are not included.
    """)
    return


if __name__ == "__main__":
    app.run()
