"""Copied typhoon visualization script (moved from python/).
"""
from pathlib import Path
import shutil

# This file is a lightweight pointer. The authoritative script remains in python/hk_typhoon_viz.py
src = Path(__file__).resolve().parent.parent / 'python' / 'hk_typhoon_viz.py'
if src.exists():
    dst = Path(__file__).resolve()
    shutil.copy2(src, dst)
"""HK Typhoon visualization.

This script tries to fetch the Hong Kong Observatory typhoon GIS page and extract
track points (time, latitude, longitude) and associated wind-radii if present.

If no live data can be parsed, it falls back to generating a synthetic demo track
and produces the following outputs under the same `python/` folder:
 - hk_typhoon_track.csv  (time, lat, lon, r_km)
 - hk_typhoon_anim.gif   (animated visualization)

Usage:
    python python/hk_typhoon_viz.py

Notes:
 - This script is intentionally conservative: robust parsing is difficult because
   the HKO page doesn't expose a documented JSON endpoint in a stable form. The
   script searches the HTML and any referenced JS files for numeric arrays or
   object literals that look like track data, but you should supply an input
   CSV/JSON if you need deterministic behavior.
"""
from __future__ import annotations

import re
import json
import math
import os
from pathlib import Path
from typing import List, Dict, Optional

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.animation as animation

try:
    import requests
except Exception:
    requests = None

try:
    import pandas as pd
except Exception:
    pd = None

OUT_DIR = Path(__file__).resolve().parent
CSV_OUT = OUT_DIR / "hk_typhoon_track.csv"
ANIM_OUT_GIF = OUT_DIR / "hk_typhoon_anim.gif"

HKO_GIS_URL = "https://my.weather.gov.hk/tc/wxinfo/currwx/tc_gis.htm"


def deg_from_km(km: float) -> float:
    # rough conversion: 1 degree latitude ~ 111 km
    return km / 111.0


def fetch_url(url: str) -> Optional[str]:
    if requests is None:
        print("requests not available — cannot fetch remote pages")
        return None
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print(f"Failed to fetch {url}: {e}")
        return None


def find_numeric_arrays(text: str) -> List[List[float]]:
    """Search text for array-like patterns of coordinates/numbers.

    Returns a list of lists of floats parsed from found arrays.
    """
    arrays = []
    # find bracketed lists like [1.2, 3.4, ...] or [[...],[...]]
    for match in re.finditer(r"\[\s*[-0-9.eE+,\s']+\]", text):
        s = match.group(0)
        # remove nested brackets
        if s.count('[') > 1:
            continue
        nums = re.findall(r"[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?", s)
        if nums:
            try:
                f = [float(x) for x in nums]
                arrays.append(f)
            except Exception:
                pass
    return arrays


def try_extract_from_html(html: str) -> Optional[List[Dict]]:
    """Attempt to extract track points from HTML by heuristics.

    Returns a list of dicts: {time: str, lat: float, lon: float, r_km: Optional[float]}
    or None if extraction fails.
    """
    # 1) Search for simple lat/lon textual occurrences like '北緯 20.7 度, 東經 117.0 度'
    simple_pattern = re.search(r"北緯\s*([0-9]+\.?[0-9]*)\s*度\s*,?\s*東經\s*([0-9]+\.?[0-9]*)\s*度", html)
    if simple_pattern:
        lat = float(simple_pattern.group(1))
        lon = float(simple_pattern.group(2))
        print(f"Found simple lat/lon: {lat}, {lon}")
        return [{"time": None, "lat": lat, "lon": lon, "r_km": None}]

    # 2) Find numeric arrays and try to interpret as [lon, lat, ...] or [lat, lon, ...]
    arrays = find_numeric_arrays(html)
    candidates = []
    for a in arrays:
        # look for triplets or pairs
        if len(a) >= 2 and len(a) <= 4:
            # heuristic: lat between -90 and 90, lon between -180 and 180
            if -90 <= a[0] <= 90 and -180 <= a[1] <= 180:
                candidates.append({"lat": a[0], "lon": a[1], "r_km": None})
            elif -90 <= a[1] <= 90 and -180 <= a[0] <= 180:
                candidates.append({"lat": a[1], "lon": a[0], "r_km": None})
    if candidates:
        print(f"Extracted {len(candidates)} coordinate candidates from HTML heuristic")
        # dedupe and return
        unique = []
        seen = set()
        for c in candidates:
            key = (round(c['lat'], 3), round(c['lon'], 3))
            if key in seen:
                continue
            seen.add(key)
            unique.append({"time": None, "lat": c['lat'], "lon": c['lon'], "r_km": None})
        return unique

    # could not find anything useful
    return None


def try_extract_from_js_references(html: str, base_url: str) -> Optional[List[Dict]]:
    """Find <script src=> references, fetch them, and search for numeric arrays there."""
    srcs = re.findall(r"<script[^>]+src=[\'\"]([^\'\"]+)[\'\"][^>]*>", html)
    if not srcs:
        return None
    for src in srcs:
        # make absolute
        if src.startswith("//"):
            url = "https:" + src
        elif src.startswith("/"):
            url = base_url.rstrip('/') + src
        elif src.startswith('http'):
            url = src
        else:
            url = base_url.rstrip('/') + '/' + src
        js = fetch_url(url)
        if not js:
            continue
        arrs = find_numeric_arrays(js)
        for a in arrs:
            if len(a) >= 2:
                if -90 <= a[0] <= 90 and -180 <= a[1] <= 180:
                    return [{"time": None, "lat": a[0], "lon": a[1], "r_km": None}]
                if -90 <= a[1] <= 90 and -180 <= a[0] <= 180:
                    return [{"time": None, "lat": a[1], "lon": a[0], "r_km": None}]
    return None


def generate_synthetic_track(n=12):
    # center somewhere NE of HKG and move NW
    lats = np.linspace(18.5, 23.0, n)
    lons = np.linspace(115.5, 117.5, n)
    times = [f"T+{i*6}h" for i in range(n)]
    # radius in km (e.g., gale radius) vary
    r = np.linspace(40, 160, n) + 30 * np.sin(np.linspace(0, 3.14, n))
    rows = []
    for t, la, lo, rk in zip(times, lats, lons, r):
        rows.append({"time": t, "lat": float(la), "lon": float(lo), "r_km": float(max(10, rk))})
    return rows


def save_csv(rows: List[Dict], path: Path = CSV_OUT):
    if pd is not None:
        df = pd.DataFrame(rows)
        df.to_csv(path, index=False)
    else:
        # manual CSV write
        with open(path, 'w', encoding='utf8') as f:
            f.write('time,lat,lon,r_km\n')
            for r in rows:
                f.write(f"{r.get('time')},{r['lat']},{r['lon']},{r.get('r_km','')}\n")
    print(f"Wrote track CSV to {path}")


def animate_rows(rows: List[Dict], out_path: Path = ANIM_OUT_GIF, fps: int = 2, use_tiles: bool = False):
    lats = [r['lat'] for r in rows]
    lons = [r['lon'] for r in rows]
    radii_km = [r.get('r_km') or 0 for r in rows]
    times = [r.get('time') for r in rows]

    fig, ax = plt.subplots(figsize=(6, 6))
    margin = 1.0
    lat_min, lat_max = min(lats) - margin, max(lats) + margin
    lon_min, lon_max = min(lons) - margin, max(lons) + margin
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_xlabel('Longitude')
    ax.set_ylabel('Latitude')
    # optionally add web map tiles using geopandas/contextily by reprojecting
    if use_tiles:
        try:
            import geopandas as gpd
            import contextily as ctx

            # create GeoDataFrame of points in EPSG:4326
            gdf = gpd.GeoDataFrame({'lat': lats, 'lon': lons}, geometry=gpd.points_from_xy(lons, lats), crs='EPSG:4326')
            # compute a data-driven bbox (with padding) from the track points
            pad_deg = 0.5  # degrees padding when not projected
            lon_min_d, lon_max_d = min(lons) - pad_deg, max(lons) + pad_deg
            lat_min_d, lat_max_d = min(lats) - pad_deg, max(lats) + pad_deg

            # project bbox to WebMercator for tiles
            import pyproj
            proj = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:3857', always_xy=True)
            minx, miny = proj.transform(lon_min_d, lat_min_d)
            maxx, maxy = proj.transform(lon_max_d, lat_max_d)

            # clear axis and set labels for projected coords
            ax.cla()
            ax.set_xlabel('Longitude (WebMercator)')
            ax.set_ylabel('Latitude (WebMercator)')
            # set limits using projected bbox
            ax.set_xlim(minx, maxx)
            ax.set_ylim(miny, maxy)
            # add basemap tiles for the computed extent
            ctx.add_basemap(ax, source=ctx.providers.OpenStreetMap.Mapnik, crs='EPSG:3857')
            # ensure equal aspect in projected meters so circles appear circular
            try:
                ax.set_aspect('equal', adjustable='datalim')
            except Exception:
                pass

            use_projected = True
            print(f"Tiles enabled: projected bbox set from data extents ({lon_min_d},{lat_min_d}) -> ({lon_max_d},{lat_max_d})")
        except Exception as e:
            print(f"Could not enable tiles (missing geopandas/contextily or other error): {e}")
            use_projected = False
    else:
        use_projected = False
    # use a cold-toned sequential colormap (Blues) to map radius -> color
    cmap = plt.get_cmap('Blues')
    norm = plt.Normalize(vmin=min(radii_km) if radii_km else 0, vmax=max(radii_km) if radii_km else 1)
    # initial scatter and visual marker; colors will be updated per-frame
    scat = ax.scatter([], [], s=80, c=[cmap(norm(radii_km[0]))] if radii_km else ['#2b8cbe'])

    from matplotlib.patches import Circle
    # initial radius in plot units (degrees) or meters when projected
    init_r = deg_from_km(radii_km[0]) if radii_km else 0.5
    # cyclone circle marker
    cyclone = Circle((0, 0), radius=init_r, facecolor='none', edgecolor=cmap(norm(radii_km[0])) if radii_km else '#9ecae1', linewidth=2, alpha=0.9)
    ax.add_patch(cyclone)
    title = ax.text(0.5, 1.02, '', transform=ax.transAxes, ha='center')

    def init():
        # set_offsets expects an (N, 2) array; supply an empty 2D array for init
        scat.set_offsets(np.empty((0, 2)))
        # initialize cyclone circle at origin with tiny radius
        cyclone.set_center((0, 0))
        cyclone.set_radius(init_r)
        title.set_text('')
        return scat, cyclone, title

    def update(i):
        x, y = lons[i], lats[i]
        if use_projected:
            # transform lon/lat to WebMercator for plotting on tiles
            import pyproj
            proj = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:3857', always_xy=True)
            x_proj, y_proj = proj.transform(x, y)
            scat.set_offsets([[x_proj, y_proj]])
            cx, cy = x_proj, y_proj
        else:
            scat.set_offsets([[x, y]])
            cx, cy = x, y

        # convert km to degrees lat for spiral radius (approx)
        r_deg = deg_from_km(radii_km[i]) if radii_km[i] is not None else 0
        # update cyclone (circle) geometry: set center and radius
        if use_projected:
            # convert km to meters for WebMercator circle radius (direct)
            radius_m = radii_km[i] * 1000.0
            cyclone.set_radius(radius_m)
            cyclone.set_center((cx, cy))
        else:
            cyclone.set_radius(r_deg)
            cyclone.set_center((cx, cy))

        # color update
        color = cmap(norm(radii_km[i])) if radii_km else cmap(0.5)
        scat.set_facecolor(color)
        cyclone.set_edgecolor(color)
        # simulate rotation by pulsing the alpha slightly
        cyclone.set_alpha(0.6 + 0.3 * math.sin(i * 0.6))
        # format time label friendly: handle 'T+12h' or ISO datetimes
        raw_t = times[i]
        label = ''
        if raw_t is None or raw_t == '':
            label = ''
        elif isinstance(raw_t, str) and raw_t.startswith('T+') and raw_t.endswith('h'):
            label = f"in {raw_t[2:-1]} hours"
        else:
            # try parsing ISO-like datetime
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(raw_t)
                label = dt.strftime('%Y-%m-%d %H:%M')
            except Exception:
                label = str(raw_t)
        title.set_text(label)
        return scat, cyclone, title

    ani = animation.FuncAnimation(fig, update, frames=len(rows), init_func=init, blit=True, interval=1000//fps)

    # try saving as GIF (more portable), fallback to MP4 if GIF writer not available
    try:
        ani.save(out_path, writer='pillow', fps=fps)
        print(f"Saved animation to {out_path}")
    except Exception as e:
        mp4_path = out_path.with_suffix('.mp4')
        try:
            Writer = animation.writers['ffmpeg']
            writer = Writer(fps=fps, metadata=dict(artist='hko-viz'))
            ani.save(mp4_path, writer=writer)
            print(f"Saved animation to {mp4_path}")
        except Exception as e2:
            print(f"Failed to save animation as GIF and MP4: {e} | {e2}")


def main():
    html = fetch_url(HKO_GIS_URL) if requests is not None else None
    rows = None
    if html:
        rows = try_extract_from_html(html)
        if not rows:
            print("No track found in HTML; scanning referenced scripts...")
            rows = try_extract_from_js_references(html, 'https://my.weather.gov.hk')
    if not rows:
        print("Could not extract live data automatically. Falling back to synthetic demo.")
        rows = generate_synthetic_track(16)

    # rows may be list of dicts with None times; normalize to have time, lat, lon, r_km
    normalized = []
    for r in rows:
        normalized.append({
            'time': r.get('time') or '',
            'lat': float(r.get('lat')),
            'lon': float(r.get('lon')),
            'r_km': float(r.get('r_km')) if r.get('r_km') is not None else 0.0
        })

    save_csv(normalized)
    animate_rows(normalized)


if __name__ == '__main__':
    main()
