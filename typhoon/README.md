See python/README.md for instructions and usage. This folder contains the typhoon visualization scripts and outputs.
HK Typhoon Visualization — README

This folder contains small scripts for generating typhoon track visualizations.

Key scripts
- `hk_typhoon_viz.py` — fetches or synthesises typhoon track data and creates an animated visualization (GIF/MP4). Supports optional map tiles and a rotating cyclone spiral marker.
- `visualization_project.py` — small demo that generates synthetic tide data and saves CSV/PNG.

Optional: map tiles & projections (recommended for nicer visuals)

To enable map tiles (background basemap using OpenStreetMap), the script can use the following Python packages:

- geopandas
- contextily
- pyproj

Notes about installation on macOS
- geopandas and contextily depend on compiled geospatial libraries (GEOS, PROJ, GDAL). On macOS it's easiest to install these system dependencies with Homebrew first, then install the Python packages into your virtualenv.

Suggested steps (run in a terminal):

```bash
# install system libraries (Homebrew)
brew install gdal proj geos

# activate your venv (example)
source .venv/bin/activate

# install Python packages into the venv
pip install geopandas contextily pyproj
```

If you prefer to avoid system-level installs, you can still use the script without these packages — the script will fall back to drawing the animation without a tiled basemap.

Creating the animation

```bash
# use the project's venv python
/Users/liyuwen/assignment2-for-visualization/.venv/bin/python python/hk_typhoon_viz.py
```

This will produce `hk_typhoon_track.csv` and `hk_typhoon_anim.gif` (and alternate filenames when using the tile option).

Troubleshooting
- If `pip install geopandas` fails, ensure the Homebrew packages (gdal/proj/geos) are installed and the venv's pip has access to the system headers.
- For best performance, create the venv first, then install geospatial libs, then install Python packages into that venv.

If you want, I can attempt to install these optional packages into the repo venv for you and produce an animation with base tiles — say the word and I'll proceed.

Demo notebook
-----------

There is a demo notebook `hk_typhoon_demo.ipynb` in this folder which runs the visualization and saves an output GIF. To run it in-place from the repository root:

```bash
# activate venv first
source .venv/bin/activate
python -m notebook python/hk_typhoon_demo.ipynb
```

After executing the first code cell the file `hk_typhoon_demo_output.gif` will be produced in this folder.
