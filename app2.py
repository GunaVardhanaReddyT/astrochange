
import os, sys, subprocess, importlib.util, json, time, warnings, traceback
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

# ----------------------------- CONFIGURATION -------------------------------

OUT = Path("/kaggle/working/GLOBAL_TEMPORAL_CHANGE_RESULTS")
OUT.mkdir(parents=True, exist_ok=True)

TARGET_LOCATIONS = 100
YEAR_EARLIER = 2023
YEAR_LATER = 2025

# Use matched calendar months; 12 means Jan-Dec.
MONTHS = list(range(1, 13))
MAX_SCENES_PER_MONTH = 2       # best 2 acquisitions per month, if available
MAX_SCENE_CLOUD = 35           # catalogue-level prefilter, not AOI cloud %
MIN_CLEAR_AOI = 0.70           # each scene must have >=70% clear AOI pixels
MIN_SHARED_MONTHS = 4          # require at least 4 months in BOTH years
MIN_TEMPORAL_OBSERVATIONS = 2  # per-pixel observations needed in composite
AOI_RADIUS_DEG = 0.035         # roughly 3-4 km radius depending on latitude
GRID_SIZE = 512                # square analysis grid per location
PAUSE_SECONDS = 0.15
RESUME = True

# Candidate locations: name, latitude, longitude, broad region.
# This is a geographically distributed candidate list, NOT a guarantee that
# all points have suitable cloud-free Sentinel-2 observations.
LOCATIONS = [
("Vijayawada, India",16.5062,80.6480,"Asia"),
("Hyderabad, India",17.3850,78.4867,"Asia"),
("Chennai, India",13.0827,80.2707,"Asia"),
("Bengaluru, India",12.9716,77.5946,"Asia"),
("Mumbai, India",19.0760,72.8777,"Asia"),
("Delhi, India",28.6139,77.2090,"Asia"),
("Kolkata, India",22.5726,88.3639,"Asia"),
("Ahmedabad, India",23.0225,72.5714,"Asia"),
("Pune, India",18.5204,73.8567,"Asia"),
("Jaipur, India",26.9124,75.7873,"Asia"),
("Dhaka, Bangladesh",23.8103,90.4125,"Asia"),
("Kathmandu, Nepal",27.7172,85.3240,"Asia"),
("Colombo, Sri Lanka",6.9271,79.8612,"Asia"),
("Karachi, Pakistan",24.8607,67.0011,"Asia"),
("Lahore, Pakistan",31.5204,74.3587,"Asia"),
("Islamabad, Pakistan",33.6844,73.0479,"Asia"),
("Bangkok, Thailand",13.7563,100.5018,"Asia"),
("Chiang Mai, Thailand",18.7883,98.9853,"Asia"),
("Hanoi, Vietnam",21.0278,105.8342,"Asia"),
("Ho Chi Minh City, Vietnam",10.8231,106.6297,"Asia"),
("Phnom Penh, Cambodia",11.5564,104.9282,"Asia"),
("Yangon, Myanmar",16.8409,96.1735,"Asia"),
("Kuala Lumpur, Malaysia",3.1390,101.6869,"Asia"),
("Singapore",1.3521,103.8198,"Asia"),
("Jakarta, Indonesia",-6.2088,106.8456,"Asia"),
("Surabaya, Indonesia",-7.2575,112.7521,"Asia"),
("Manila, Philippines",14.5995,120.9842,"Asia"),
("Cebu, Philippines",10.3157,123.8854,"Asia"),
("Taipei, Taiwan",25.0330,121.5654,"Asia"),
("Seoul, South Korea",37.5665,126.9780,"Asia"),
("Busan, South Korea",35.1796,129.0756,"Asia"),
("Tokyo, Japan",35.6762,139.6503,"Asia"),
("Osaka, Japan",34.6937,135.5023,"Asia"),
("Beijing, China",39.9042,116.4074,"Asia"),
("Shanghai, China",31.2304,121.4737,"Asia"),
("Chengdu, China",30.5728,104.0668,"Asia"),
("Hong Kong",22.3193,114.1694,"Asia"),
("Ulaanbaatar, Mongolia",47.8864,106.9057,"Asia"),
("Dubai, UAE",25.2048,55.2708,"Asia"),
("Abu Dhabi, UAE",24.4539,54.3773,"Asia"),
("Riyadh, Saudi Arabia",24.7136,46.6753,"Asia"),
("Jeddah, Saudi Arabia",21.4858,39.1925,"Asia"),
("Doha, Qatar",25.2854,51.5310,"Asia"),
("Istanbul, Turkey",41.0082,28.9784,"Europe"),
("Ankara, Turkey",39.9334,32.8597,"Europe"),
("Athens, Greece",37.9838,23.7275,"Europe"),
("Rome, Italy",41.9028,12.4964,"Europe"),
("Milan, Italy",45.4642,9.1900,"Europe"),
("Paris, France",48.8566,2.3522,"Europe"),
("Marseille, France",43.2965,5.3698,"Europe"),
("Madrid, Spain",40.4168,-3.7038,"Europe"),
("Barcelona, Spain",41.3874,2.1686,"Europe"),
("Lisbon, Portugal",38.7223,-9.1393,"Europe"),
("London, UK",51.5072,-0.1276,"Europe"),
("Manchester, UK",53.4808,-2.2426,"Europe"),
("Amsterdam, Netherlands",52.3676,4.9041,"Europe"),
("Berlin, Germany",52.5200,13.4050,"Europe"),
("Munich, Germany",48.1351,11.5820,"Europe"),
("Warsaw, Poland",52.2297,21.0122,"Europe"),
("Prague, Czechia",50.0755,14.4378,"Europe"),
("Vienna, Austria",48.2082,16.3738,"Europe"),
("Budapest, Hungary",47.4979,19.0402,"Europe"),
("Bucharest, Romania",44.4268,26.1025,"Europe"),
("Kyiv, Ukraine",50.4501,30.5234,"Europe"),
("Stockholm, Sweden",59.3293,18.0686,"Europe"),
("Oslo, Norway",59.9139,10.7522,"Europe"),
("Helsinki, Finland",60.1699,24.9384,"Europe"),
("Cairo, Egypt",30.0444,31.2357,"Africa"),
("Alexandria, Egypt",31.2001,29.9187,"Africa"),
("Lagos, Nigeria",6.5244,3.3792,"Africa"),
("Abuja, Nigeria",9.0765,7.3986,"Africa"),
("Accra, Ghana",5.6037,-0.1870,"Africa"),
("Nairobi, Kenya",-1.2921,36.8219,"Africa"),
("Mombasa, Kenya",-4.0435,39.6682,"Africa"),
("Addis Ababa, Ethiopia",8.9806,38.7578,"Africa"),
("Kampala, Uganda",0.3476,32.5825,"Africa"),
("Dar es Salaam, Tanzania",-6.7924,39.2083,"Africa"),
("Johannesburg, South Africa",-26.2041,28.0473,"Africa"),
("Cape Town, South Africa",-33.9249,18.4241,"Africa"),
("Durban, South Africa",-29.8587,31.0218,"Africa"),
("Casablanca, Morocco",33.5731,-7.5898,"Africa"),
("Marrakesh, Morocco",31.6295,-7.9811,"Africa"),
("Tunis, Tunisia",36.8065,10.1815,"Africa"),
("Algiers, Algeria",36.7538,3.0588,"Africa"),
("Dakar, Senegal",14.7167,-17.4677,"Africa"),
("Kigali, Rwanda",-1.9441,30.0619,"Africa"),
("New York, USA",40.7128,-74.0060,"North America"),
("Washington DC, USA",38.9072,-77.0369,"North America"),
("Chicago, USA",41.8781,-87.6298,"North America"),
("Los Angeles, USA",34.0522,-118.2437,"North America"),
("San Francisco, USA",37.7749,-122.4194,"North America"),
("Houston, USA",29.7604,-95.3698,"North America"),
("Miami, USA",25.7617,-80.1918,"North America"),
("Seattle, USA",47.6062,-122.3321,"North America"),
("Toronto, Canada",43.6532,-79.3832,"North America"),
("Vancouver, Canada",49.2827,-123.1207,"North America"),
("Mexico City, Mexico",19.4326,-99.1332,"North America"),
("Guadalajara, Mexico",20.6597,-103.3496,"North America"),
("Havana, Cuba",23.1136,-82.3666,"North America"),
("San Jose, Costa Rica",9.9281,-84.0907,"North America"),
("Panama City, Panama",8.9824,-79.5199,"North America"),
("Bogota, Colombia",4.7110,-74.0721,"South America"),
("Medellin, Colombia",6.2442,-75.5812,"South America"),
("Quito, Ecuador",-0.1807,-78.4678,"South America"),
("Lima, Peru",-12.0464,-77.0428,"South America"),
("La Paz, Bolivia",-16.4897,-68.1193,"South America"),
("Santiago, Chile",-33.4489,-70.6693,"South America"),
("Buenos Aires, Argentina",-34.6037,-58.3816,"South America"),
("Cordoba, Argentina",-31.4201,-64.1888,"South America"),
("Montevideo, Uruguay",-34.9011,-56.1645,"South America"),
("Sao Paulo, Brazil",-23.5505,-46.6333,"South America"),
("Rio de Janeiro, Brazil",-22.9068,-43.1729,"South America"),
("Brasilia, Brazil",-15.7939,-47.8828,"South America"),
("Salvador, Brazil",-12.9777,-38.5016,"South America"),
("Recife, Brazil",-8.0476,-34.8770,"South America"),
("Caracas, Venezuela",10.4806,-66.9036,"South America"),
("Sydney, Australia",-33.8688,151.2093,"Oceania"),
("Melbourne, Australia",-37.8136,144.9631,"Oceania"),
("Brisbane, Australia",-27.4698,153.0251,"Oceania"),
("Perth, Australia",-31.9505,115.8605,"Oceania"),
("Auckland, New Zealand",-36.8509,174.7645,"Oceania"),
("Christchurch, New Zealand",-43.5321,172.6362,"Oceania"),
]

# ----------------------------- INSTALL PACKAGES -----------------------------

def ensure_package(import_name, pip_name=None):
    if importlib.util.find_spec(import_name) is None:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-q",
            pip_name or import_name
        ])

for imp, pipn in [
    ("pystac_client","pystac-client"),
    ("planetary_computer","planetary-computer"),
    ("rasterio","rasterio"),
    ("shapely","shapely"),
    ("pyproj","pyproj"),
    ("scipy","scipy"),
    ("skimage","scikit-image"),
    ("matplotlib","matplotlib"),
    ("pandas","pandas"),
    ("tqdm","tqdm"),
]:
    ensure_package(imp, pipn)

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
from shapely.geometry import box, mapping
from pyproj import Transformer
from scipy.ndimage import binary_opening, binary_closing, label
from scipy.stats import bootstrap
from skimage.filters import threshold_otsu
from pystac_client import Client
import planetary_computer as pc
from tqdm.auto import tqdm

warnings.filterwarnings("ignore", category=RuntimeWarning)

# ----------------------------- STAC CONNECTION ------------------------------

print("Connecting to Microsoft Planetary Computer STAC...")
CATALOG = Client.open(
    "https://planetarycomputer.microsoft.com/api/stac/v1",
    modifier=pc.sign_inplace
)
COLLECTION = "sentinel-2-l2a"

# ----------------------------- UTILITIES ------------------------------------

def safe_name(s):
    return "".join(c if c.isalnum() else "_" for c in s).strip("_")

def get_item_tile(item):
    return item.properties.get("s2:mgrs_tile")

def search_items(aoi_geom, year):
    start = f"{year}-01-01"
    end = f"{year}-12-31T23:59:59Z"
    search = CATALOG.search(
        collections=[COLLECTION],
        intersects=mapping(aoi_geom),
        datetime=f"{start}/{end}",
        query={"eo:cloud_cover": {"lt": MAX_SCENE_CLOUD}},
        max_items=500
    )
    return list(search.items())

def scene_clear_fraction(item, aoi_geom):
    """Calculate clear SCL fraction within AOI on native SCL grid."""
    try:
        href = item.assets["SCL"].href
        with rasterio.open(href) as src:
            geom = aoi_geom
            if src.crs:
                transformer = Transformer.from_crs(
                    "EPSG:4326", src.crs, always_xy=True
                )
                from shapely.ops import transform as shp_transform
                geom = shp_transform(transformer.transform, geom)

            win = from_bounds(*geom.bounds, transform=src.transform)
            win = win.round_offsets().round_lengths()
            win = win.intersection(
                rasterio.windows.Window(0, 0, src.width, src.height)
            )
            if win.width <= 0 or win.height <= 0:
                return 0.0

            arr = src.read(1, window=win, boundless=False)
            tr = src.window_transform(win)
            inside = geometry_mask(
                [mapping(geom)],
                out_shape=arr.shape,
                transform=tr,
                invert=True
            )
            total = inside.sum()
            if total == 0:
                return 0.0

            clear = ~np.isin(arr, [0, 1, 3, 8, 9, 10, 11])
            clear &= arr != src.nodata if src.nodata is not None else True
            return float((clear & inside).sum() / total)
    except Exception:
        return 0.0

def select_monthly_items(items, aoi_geom):
    """Choose up to N lowest-cloud scenes per month, same tile later."""
    by_month = defaultdict(list)
    for item in items:
        m = item.datetime.month
        if m not in MONTHS:
            continue
        cloud = float(item.properties.get("eo:cloud_cover", 100))
        by_month[m].append((cloud, item))

    selected = {}
    for month, entries in by_month.items():
        entries.sort(key=lambda z: z[0])
        accepted = []
        for cloud, item in entries:
            if len(accepted) >= MAX_SCENES_PER_MONTH:
                break
            clear = scene_clear_fraction(item, aoi_geom)
            if clear >= MIN_CLEAR_AOI:
                accepted.append(item)
        if accepted:
            selected[month] = accepted
    return selected

def choose_common_tile(items_early, items_late):
    counts = {}
    tiles_a = defaultdict(int)
    tiles_b = defaultdict(int)
    for it in items_early:
        if get_item_tile(it):
            tiles_a[get_item_tile(it)] += 1
    for it in items_late:
        if get_item_tile(it):
            tiles_b[get_item_tile(it)] += 1
    common = set(tiles_a) & set(tiles_b)
    if not common:
        return None
    for tile in common:
        counts[tile] = min(tiles_a[tile], tiles_b[tile])
    return max(counts, key=counts.get)

def project_aoi(lat, lon, radius_deg, dst_crs):
    geom_ll = box(
        lon-radius_deg, lat-radius_deg,
        lon+radius_deg, lat+radius_deg
    )
    transformer = Transformer.from_crs(
        "EPSG:4326", dst_crs, always_xy=True
    )
    from shapely.ops import transform as shp_transform
    return geom_ll, shp_transform(transformer.transform, geom_ll)

def read_scene_to_grid(item, geom_ll, grid_crs, grid_transform, size):
    """Read reflectance bands and SCL on one common projected grid."""
    arrays = {}
    for band in ["B02", "B03", "B04", "B08", "SCL"]:
        asset = item.assets.get(band)
        if asset is None:
            raise ValueError(f"Missing {band}")
        with rasterio.open(asset.href) as src:
            resampling = (
                Resampling.nearest if band == "SCL"
                else Resampling.bilinear
            )
            with WarpedVRT(
                src,
                crs=grid_crs,
                transform=grid_transform,
                width=size,
                height=size,
                resampling=resampling
            ) as vrt:
                arr = vrt.read(1).astype(np.float32)
                if band == "SCL":
                    arrays[band] = arr.astype(np.uint8)
                else:
                    # Sentinel-2 L2A reflectance is commonly stored with
                    # scale factor 10000; use a consistent reflectance scale.
                    scale = src.scales[0] if src.scales and src.scales[0] else 0.0001
                    offset = src.offsets[0] if src.offsets and src.offsets[0] else 0.0
                    if scale == 1.0 and np.nanmax(arr) > 2:
                        scale = 0.0001
                    arrays[band] = arr * scale + offset

    scl = arrays["SCL"]
    valid = ~np.isin(scl, [0, 1, 3, 8, 9, 10, 11])
    for b in ["B02", "B03", "B04", "B08"]:
        valid &= np.isfinite(arrays[b]) & (arrays[b] > 0) & (arrays[b] < 2)
    # Restrict to AOI, excluding pixels outside its polygon.
    inside = geometry_mask(
        [mapping(geom_ll)],
        out_shape=(size, size),
        transform=grid_transform,
        invert=True
    )
    valid &= inside
    return arrays, valid

def make_grid(lat, lon, radius_deg, size):
    # Use local UTM zone so pixels have approximately constant ground area.
    zone = int((lon + 180) // 6) + 1
    epsg = (32600 + zone) if lat >= 0 else (32700 + zone)
    crs = f"EPSG:{epsg}"
    geom_ll, geom_projected = project_aoi(lat, lon, radius_deg, crs)
    minx, miny, maxx, maxy = geom_projected.bounds
    # Square grid, preserving a fixed spatial footprint.
    span = max(maxx-minx, maxy-miny)
    cx, cy = (minx+maxx)/2, (miny+maxy)/2
    minx, maxx = cx-span/2, cx+span/2
    miny, maxy = cy-span/2, cy+span/2
    from affine import Affine
    transform = Affine(span/size, 0, minx, 0, -span/size, maxy)
    inside = geometry_mask(
        [mapping(geom_projected)],
        out_shape=(size, size),
        transform=transform,
        invert=True
    )
    return crs, transform, geom_ll, geom_projected, inside, span

def load_period(month_map, tile, geom_ll, grid_crs, grid_transform,
                geom_projected, size):
    """Load selected scenes and calculate per-month median observations."""
    period_months = {}
    scene_log = []
    for month in sorted(month_map):
        chosen = [
            x for x in month_map[month]
            if get_item_tile(x) == tile
        ]
        if not chosen:
            continue
        month_scenes = []
        month_masks = []
        for item in chosen:
            try:
                bands, valid = read_scene_to_grid(
                    item, geom_projected, grid_crs, grid_transform, size
                )
                if valid.mean() < MIN_CLEAR_AOI * 0.50:
                    continue
                month_scenes.append(bands)
                month_masks.append(valid)
                scene_log.append({
                    "month": month,
                    "date": str(item.datetime),
                    "item_id": item.id,
                    "catalogue_cloud_pct": item.properties.get("eo:cloud_cover"),
                    "aoi_clear_fraction": float(valid.mean())
                })
            except Exception as e:
                print("Scene read failed:", item.id, str(e)[:120])

        if not month_scenes:
            continue

        # Combine multiple acquisitions within the same calendar month.
        valid_stack = np.stack(month_masks)
        month_valid = valid_stack.sum(axis=0) >= 1
        month_comp = {}
        for band in ["B02", "B03", "B04", "B08"]:
            stack = np.stack([
                np.where(mask, scene[band], np.nan)
                for scene, mask in zip(month_scenes, month_masks)
            ])
            with np.errstate(all="ignore"):
                med = np.nanmedian(stack, axis=0)
            month_comp[band] = np.nan_to_num(med, nan=0).astype(np.float32)
        period_months[month] = (month_comp, month_valid)

    return period_months, scene_log

def ndvi(comp):
    nir = comp["B08"]
    red = comp["B04"]
    return (nir-red) / (nir+red+1e-8)

def temporal_composite(month_dict, shared_months):
    stack = []
    masks = []
    for m in shared_months:
        comp, mask = month_dict[m]
        stack.append(ndvi(comp))
        masks.append(mask)
    stack = np.stack(stack)
    masks = np.stack(masks)
    valid_count = masks.sum(axis=0)
    masked = np.where(masks, stack, np.nan)
    with np.errstate(all="ignore"):
        med = np.nanmedian(masked, axis=0)
        mean = np.nanmean(masked, axis=0)
        std = np.nanstd(masked, axis=0)
    med = np.nan_to_num(med, nan=np.nan)
    mean = np.nan_to_num(mean, nan=np.nan)
    std = np.nan_to_num(std, nan=np.nan)
    valid = valid_count >= MIN_TEMPORAL_OBSERVATIONS
    return med, mean, std, valid, valid_count, stack, masks

def calculate_change_metrics(early, late, valid, early_stack, late_stack,
                             early_masks, late_masks, pixel_area_m2):
    common = valid & np.isfinite(early) & np.isfinite(late)
    if common.sum() < 100:
        raise ValueError("Too few common valid pixels for analysis.")

    delta = late - early
    values = delta[common]

    # Directional candidate masks; thresholds are explicit and configurable.
    LOSS_THRESHOLD = -0.10
    GAIN_THRESHOLD = 0.10
    loss = common & (delta <= LOSS_THRESHOLD)
    gain = common & (delta >= GAIN_THRESHOLD)

    # Persistence: fraction of matched months showing the same direction.
    monthly_delta = late_stack - early_stack
    monthly_valid = early_masks & late_masks
    nmonths = monthly_valid.sum(axis=0)
    loss_votes = ((monthly_delta <= LOSS_THRESHOLD) & monthly_valid).sum(axis=0)
    gain_votes = ((monthly_delta >= GAIN_THRESHOLD) & monthly_valid).sum(axis=0)
    loss_persistence = np.divide(
        loss_votes, nmonths,
        out=np.zeros_like(loss_votes, dtype=float),
        where=nmonths > 0
    )
    gain_persistence = np.divide(
        gain_votes, nmonths,
        out=np.zeros_like(gain_votes, dtype=float),
        where=nmonths > 0
    )

    persistent_loss = loss & (loss_persistence >= 0.60)
    persistent_gain = gain & (gain_persistence >= 0.60)

    # Otsu threshold on absolute changes is a data-driven exploratory mask.
    abs_delta = np.abs(values)
    try:
        otsu_thr = max(float(threshold_otsu(abs_delta)), 0.10)
    except Exception:
        otsu_thr = 0.10
    high_change = common & (np.abs(delta) >= otsu_thr)

    # Morphological cleanup removes isolated single pixels.
    loss_clean = binary_closing(binary_opening(loss, iterations=1), iterations=1)
    gain_clean = binary_closing(binary_opening(gain, iterations=1), iterations=1)
    loss_clean &= common
    gain_clean &= common

    # Approximate 95% bootstrap CI across matched monthly median changes.
    monthly_medians = []
    for k in range(early_stack.shape[0]):
        mm = monthly_valid[k] & np.isfinite(monthly_delta[k])
        if mm.sum() > 50:
            monthly_medians.append(float(np.median(monthly_delta[k][mm])))
    if len(monthly_medians) >= 4:
        try:
            boot = bootstrap(
                (np.asarray(monthly_medians),),
                np.median,
                confidence_level=0.95,
                n_resamples=2000,
                method="percentile",
                random_state=42
            )
            ci_low, ci_high = float(boot.confidence_interval.low), float(boot.confidence_interval.high)
        except Exception:
            ci_low, ci_high = np.nan, np.nan
    else:
        ci_low, ci_high = np.nan, np.nan

    metrics = {
        "valid_pixel_count": int(common.sum()),
        "valid_area_km2": float(common.sum()*pixel_area_m2/1e6),
        "earlier_ndvi_median": float(np.median(early[common])),
        "later_ndvi_median": float(np.median(late[common])),
        "median_ndvi_change": float(np.median(values)),
        "mean_ndvi_change": float(np.mean(values)),
        "ndvi_change_std": float(np.std(values)),
        "ndvi_change_p10": float(np.percentile(values,10)),
        "ndvi_change_p90": float(np.percentile(values,90)),
        "vegetation_loss_candidate_pct": float(loss.sum()/common.sum()*100),
        "vegetation_gain_candidate_pct": float(gain.sum()/common.sum()*100),
        "persistent_loss_pct": float(persistent_loss.sum()/common.sum()*100),
        "persistent_gain_pct": float(persistent_gain.sum()/common.sum()*100),
        "high_change_otsu_pct": float(high_change.sum()/common.sum()*100),
        "otsu_abs_change_threshold": float(otsu_thr),
        "loss_candidate_area_km2": float(loss.sum()*pixel_area_m2/1e6),
        "gain_candidate_area_km2": float(gain.sum()*pixel_area_m2/1e6),
        "persistent_loss_area_km2": float(persistent_loss.sum()*pixel_area_m2/1e6),
        "persistent_gain_area_km2": float(persistent_gain.sum()*pixel_area_m2/1e6),
        "monthly_median_change_ci95_low": ci_low,
        "monthly_median_change_ci95_high": ci_high,
        "monthly_direction_samples": int(len(monthly_medians))
    }
    maps = {
        "delta": delta,
        "loss": loss_clean,
        "gain": gain_clean,
        "persistent_loss": persistent_loss,
        "persistent_gain": persistent_gain,
        "high_change": high_change,
        "loss_persistence": loss_persistence,
        "gain_persistence": gain_persistence,
        "common": common
    }
    return metrics, maps

def save_location_outputs(name, region, lat, lon, months, early_ndvi,
                          late_ndvi, maps, metrics, scene_log, inside,
                          pixel_size):
    slug = safe_name(name)
    loc_dir = OUT / "locations" / slug
    loc_dir.mkdir(parents=True, exist_ok=True)

    # Save numerical arrays for reproducibility and later GIS/ML work.
    np.savez_compressed(
        loc_dir / "temporal_change_arrays.npz",
        earlier_ndvi=early_ndvi,
        later_ndvi=late_ndvi,
        ndvi_delta=maps["delta"],
        common_valid=maps["common"],
        loss_candidate=maps["loss"],
        gain_candidate=maps["gain"],
        persistent_loss=maps["persistent_loss"],
        persistent_gain=maps["persistent_gain"],
        loss_persistence=maps["loss_persistence"],
        gain_persistence=maps["gain_persistence"]
    )

    pd.DataFrame(scene_log).to_csv(
        loc_dir / "selected_scene_log.csv", index=False
    )

    # Multi-panel change visualisation.
    fig, ax = plt.subplots(2, 3, figsize=(17, 10))
    panels = [
        (early_ndvi, "Earlier NDVI median", "RdYlGn", -1, 1),
        (late_ndvi, "Later NDVI median", "RdYlGn", -1, 1),
        (maps["delta"], "NDVI change (later - earlier)", "RdYlGn", -0.5, 0.5),
        (maps["loss_persistence"], "Vegetation-loss persistence", "magma", 0, 1),
        (maps["gain_persistence"], "Vegetation-gain persistence", "viridis", 0, 1),
        (maps["high_change"], "High-change candidate mask", "gray", 0, 1)
    ]
    for a, (arr, title, cmap, vmin, vmax) in zip(ax.flat, panels):
        im = a.imshow(np.ma.masked_invalid(arr), cmap=cmap, vmin=vmin, vmax=vmax)
        a.set_title(title)
        a.axis("off")
        fig.colorbar(im, ax=a, fraction=0.046, pad=0.03)
    fig.suptitle(
        f"{name} | {YEAR_EARLIER} vs {YEAR_LATER} | months: {months}",
        fontsize=14
    )
    fig.tight_layout()
    fig.savefig(loc_dir / "temporal_change_dashboard.png", dpi=160)
    plt.close(fig)

    # Dedicated loss/gain map.
    fig, ax = plt.subplots(figsize=(9, 8))
    rgb = np.zeros((*maps["common"].shape, 3), dtype=float)
    rgb[maps["loss"]] = [1.0, 0.15, 0.1]
    rgb[maps["gain"]] = [0.1, 0.8, 0.2]
    rgb[~maps["common"]] = [0.15, 0.15, 0.15]
    ax.imshow(rgb)
    ax.set_title("Candidate vegetation loss (red) / gain (green)")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(loc_dir / "loss_gain_candidates.png", dpi=160)
    plt.close(fig)

    row = {
        "location": name, "region": region,
        "latitude": lat, "longitude": lon,
        "matched_months": ",".join(map(str, months)),
        "matched_month_count": len(months),
        "earlier_scene_count": sum(1 for x in scene_log if x.get("year")==YEAR_EARLIER),
        "later_scene_count": sum(1 for x in scene_log if x.get("year")==YEAR_LATER),
        "grid_pixel_size_m": pixel_size,
        **metrics
    }
    with open(loc_dir / "metrics.json", "w") as f:
        json.dump(row, f, indent=2, allow_nan=True)
    return row

# ----------------------------- RESUME STATE ---------------------------------

checkpoint_path = OUT / "completed_locations.json"
if RESUME and checkpoint_path.exists():
    try:
        completed = set(json.loads(checkpoint_path.read_text()))
    except Exception:
        completed = set()
else:
    completed = set()

rows = []
if (OUT / "global_metrics.csv").exists():
    try:
        old = pd.read_csv(OUT / "global_metrics.csv")
        rows = old.to_dict("records")
        completed |= set(old["location"].astype(str))
    except Exception:
        pass

# ----------------------------- MAIN PROCESSING ------------------------------

attempted = 0
for loc in LOCATIONS[:TARGET_LOCATIONS]:
    name, lat, lon, region = loc

    if name in completed:
        print(f"\nSKIP already completed: {name}")
        continue

    attempted += 1
    print("\n" + "="*78)
    print(f"LOCATION {len(completed)+1}/{TARGET_LOCATIONS}: {name}")
    print("="*78)

    try:
        grid_crs, grid_transform, geom_ll, geom_projected, inside, span = make_grid(
            lat, lon, AOI_RADIUS_DEG, GRID_SIZE
        )
        pixel_size = span / GRID_SIZE
        pixel_area_m2 = pixel_size**2

        early_items = search_items(geom_ll, YEAR_EARLIER)
        late_items = search_items(geom_ll, YEAR_LATER)

        print("Catalogue candidates:", len(early_items), "and", len(late_items))
        if not early_items or not late_items:
            raise RuntimeError("No catalogue scenes in one or both years.")

        # Restrict both years to a common Sentinel-2 MGRS tile.
        tile = choose_common_tile(early_items, late_items)
        if tile is None:
            raise RuntimeError("No common MGRS tile across years.")

        early_items = [x for x in early_items if get_item_tile(x) == tile]
        late_items = [x for x in late_items if get_item_tile(x) == tile]

        early_month_map = select_monthly_items(early_items, geom_ll)
        late_month_map = select_monthly_items(late_items, geom_ll)

        shared_months = sorted(
            set(early_month_map) & set(late_month_map)
        )
        print("Common clear months:", shared_months)

        if len(shared_months) < MIN_SHARED_MONTHS:
            raise RuntimeError(
                f"Only {len(shared_months)} matched months; "
                f"need at least {MIN_SHARED_MONTHS}."
            )

        # Keep common months only to make the comparison seasonally matched.
        early_month_map = {m: early_month_map[m] for m in shared_months}
        late_month_map = {m: late_month_map[m] for m in shared_months}

        early_months, early_log = load_period(
            early_month_map, tile, geom_ll, grid_crs,
            grid_transform, geom_projected, GRID_SIZE
        )
        late_months, late_log = load_period(
            late_month_map, tile, geom_ll, grid_crs,
            grid_transform, geom_projected, GRID_SIZE
        )

        shared_months = sorted(
            set(early_months) & set(late_months)
        )
        if len(shared_months) < MIN_SHARED_MONTHS:
            raise RuntimeError(
                "Too few matched months survived raster reading."
            )

        early_ndvi, early_mean, early_std, early_valid, early_count, early_stack, early_masks = temporal_composite(
            early_months, shared_months
        )
        late_ndvi, late_mean, late_std, late_valid, late_count, late_stack, late_masks = temporal_composite(
            late_months, shared_months
        )

        common_valid = (
            early_valid & late_valid & inside
        )

        # Add year to scene logs for traceability.
        for x in early_log:
            x["year"] = YEAR_EARLIER
        for x in late_log:
            x["year"] = YEAR_LATER
        scene_log = early_log + late_log

        metrics, maps = calculate_change_metrics(
            early_ndvi, late_ndvi, common_valid,
            early_stack, late_stack,
            early_masks, late_masks,
            pixel_area_m2
        )

        row = save_location_outputs(
            name, region, lat, lon, shared_months,
            early_ndvi, late_ndvi, maps, metrics,
            scene_log, inside, pixel_size
        )

        rows = [r for r in rows if r.get("location") != name]
        rows.append(row)
        pd.DataFrame(rows).to_csv(
            OUT / "global_metrics.csv", index=False
        )

        completed.add(name)
        checkpoint_path.write_text(json.dumps(sorted(completed), indent=2))

        print("SUCCESS:", name)
        print("Median NDVI change:", round(metrics["median_ndvi_change"], 4))
        print("Persistent loss candidate %:", round(metrics["persistent_loss_pct"], 2))
        print("Persistent gain candidate %:", round(metrics["persistent_gain_pct"], 2))

    except Exception as e:
        print("LOCATION FAILED:", name, "|", repr(e))
        with open(OUT / "failed_locations.csv", "a") as f:
            f.write(
                json.dumps({
                    "location": name,
                    "latitude": lat,
                    "longitude": lon,
                    "error": repr(e)
                }) + "\n"
            )

    time.sleep(PAUSE_SECONDS)

# ----------------------------- GLOBAL REPORTS -------------------------------

if not rows:
    raise RuntimeError(
        "No locations completed. Check network access, STAC availability, "
        "and the failure log."
    )

df = pd.DataFrame(rows)
df.to_csv(OUT / "global_metrics.csv", index=False)

# Region-level summary.
numeric_cols = [
    "median_ndvi_change",
    "mean_ndvi_change",
    "vegetation_loss_candidate_pct",
    "vegetation_gain_candidate_pct",
    "persistent_loss_pct",
    "persistent_gain_pct",
    "high_change_otsu_pct",
    "matched_month_count"
]
region_summary = df.groupby("region")[numeric_cols].agg(
    ["count", "mean", "median", "std"]
)
region_summary.to_csv(OUT / "region_summary.csv")

# Rank locations by largest negative and positive median NDVI change.
df.sort_values("median_ndvi_change").to_csv(
    OUT / "ranked_greatest_ndvi_decline.csv", index=False
)
df.sort_values("median_ndvi_change", ascending=False).to_csv(
    OUT / "ranked_greatest_ndvi_increase.csv", index=False
)

# Global charts.
def save_bar(data, x, y, title, filename, top=25, ascending=True):
    d = data.sort_values(y, ascending=ascending).head(top)
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(13, max(6, len(d)*0.32)))
    ax.barh(d[x].astype(str), d[y].astype(float))
    ax.set_title(title)
    ax.set_xlabel(y.replace("_", " ").title())
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=160)
    plt.close(fig)

save_bar(
    df, "location", "median_ndvi_change",
    "Locations ranked by median NDVI change",
    "global_ndvi_change_ranking.png", top=30, ascending=True
)
save_bar(
    df, "location", "persistent_loss_pct",
    "Persistent vegetation-loss candidates by location",
    "global_persistent_loss_ranking.png", top=30, ascending=False
)
save_bar(
    df, "location", "persistent_gain_pct",
    "Persistent vegetation-gain candidates by location",
    "global_persistent_gain_ranking.png", top=30, ascending=False
)

for metric, title, filename in [
    ("median_ndvi_change", "Distribution of location median NDVI change", "ndvi_change_distribution.png"),
    ("persistent_loss_pct", "Distribution of persistent loss candidates", "persistent_loss_distribution.png"),
    ("matched_month_count", "Number of matched months per location", "matched_months_distribution.png")
]:
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(df[metric].dropna(), bins=20)
    ax.set_title(title)
    ax.set_xlabel(metric.replace("_", " ").title())
    ax.set_ylabel("Number of locations")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=160)
    plt.close(fig)

# Compact final summary.
summary = {
    "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "target_locations": TARGET_LOCATIONS,
    "completed_locations": int(df["location"].nunique()),
    "earlier_year": YEAR_EARLIER,
    "later_year": YEAR_LATER,
    "months_requested": MONTHS,
    "max_scenes_per_month_per_year": MAX_SCENES_PER_MONTH,
    "minimum_clear_AOI_fraction_per_scene": MIN_CLEAR_AOI,
    "minimum_matched_months": MIN_SHARED_MONTHS,
    "grid_size": GRID_SIZE,
    "important_interpretation": (
        "NDVI loss/gain masks are candidate indicators, not proof of "
        "deforestation, construction, or human causation. Validate important "
        "hotspots using high-resolution imagery, land-cover data, and/or "
        "independent reference labels."
    )
}
(OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))

print("\n" + "="*78)
print("GLOBAL MULTI-TEMPORAL ANALYSIS FINISHED")
print("="*78)
print("Completed locations:", df["location"].nunique(), "/", TARGET_LOCATIONS)
print("Results folder:", OUT)
print("\nTop NDVI declines:")
display(df.sort_values("median_ndvi_change").head(10))
print("\nTop persistent vegetation-loss candidates:")
display(df.sort_values("persistent_loss_pct", ascending=False).head(10))
print("\nFiles generated:")
for p in sorted(OUT.rglob("*")):
    if p.is_file():
        print(p.relative_to(OUT))
