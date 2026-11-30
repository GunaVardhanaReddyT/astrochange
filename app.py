import os, sys, subprocess, importlib.util, json, time, warnings, re, zipfile, requests
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict

def _install(import_name, pip_name=None):
    if importlib.util.find_spec(import_name) is None:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pip_name or import_name])

for _imp, _pip in [
    ("pystac_client","pystac-client"), ("planetary_computer","planetary-computer"),
    ("rasterio","rasterio"), ("shapely","shapely"), ("pyproj","pyproj"),
    ("scipy","scipy"), ("skimage","scikit-image"), ("matplotlib","matplotlib"),
    ("pandas","pandas"), ("tqdm","tqdm"), ("PIL","pillow")
]:
    _install(_imp, _pip)

import numpy as np, pandas as pd, matplotlib.pyplot as plt, rasterio
from PIL import Image
from io import BytesIO
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
from shapely.geometry import box, mapping
from shapely.ops import transform as shp_transform
from pyproj import Transformer
from scipy.ndimage import binary_opening, binary_closing
from skimage.filters import threshold_otsu
from pystac_client import Client
import planetary_computer as pc
from tqdm.auto import tqdm

warnings.filterwarnings("ignore", category=RuntimeWarning)

# ------------------------------- SETTINGS ------------------------------------
OUT = Path("/kaggle/working/CLIMATE39_GLOBAL_ENVIRONMENTAL_CHANGE")
OUT.mkdir(parents=True, exist_ok=True)
YEAR_EARLIER, YEAR_LATER = 2023, 2025
TARGET_LOCATIONS = 100                 # first 100 locations from the list below
MONTHS = list(range(1, 13))             # compare the same calendar months
MAX_SCENES_PER_MONTH = 2
MAX_SCENE_CLOUD = 45                   # catalogue cloud pre-filter only
MIN_CLEAR_AOI = 0.60
MIN_SHARED_MONTHS = 4
AOI_RADIUS_DEG = 0.035
GRID_SIZE = 384                         # 512 for higher detail, slower
MAX_DISPLAY_LOCATIONS = 12             # inline paired panels; all panels are saved
PAUSE_SECONDS = 0.10
RESUME = False  # first run after this update must regenerate Gateway astronaut-photo panels
NASA_GATEWAY_SEARCH = True
NASA_GATEWAY_TIMEOUT = 30
NASA_GATEWAY_MAX_DISTANCE_KM = 120.0
NASA_GATEWAY_MAX_RESULTS = 12
NASA_GATEWAY_PAUSE = 0.35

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
("Christchurch, New Zealand",-43.5321,172.6362,"Oceania"),]

# ------------------------------- CONNECT --------------------------------------
print("NASA Gateway astronaut photography: public website search, no API key (verified nearby records only).")
print("Connecting to Microsoft Planetary Computer (public Sentinel-2 catalogue)...")
CATALOG = Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",
                      modifier=pc.sign_inplace)
COLLECTION = "sentinel-2-l2a"

def safe_name(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")

def make_grid(lat, lon):
    zone = int((lon + 180) // 6) + 1
    crs = f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"
    geom_ll = box(lon-AOI_RADIUS_DEG, lat-AOI_RADIUS_DEG,
                  lon+AOI_RADIUS_DEG, lat+AOI_RADIUS_DEG)
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    geom_proj = shp_transform(tr.transform, geom_ll)
    minx, miny, maxx, maxy = geom_proj.bounds
    span = max(maxx-minx, maxy-miny)
    cx, cy = (minx+maxx)/2, (miny+maxy)/2
    minx, maxx, miny, maxy = cx-span/2, cx+span/2, cy-span/2, cy+span/2
    from affine import Affine
    transform = Affine(span/GRID_SIZE, 0, minx, 0, -span/GRID_SIZE, maxy)
    inside = geometry_mask([mapping(geom_proj)], out_shape=(GRID_SIZE, GRID_SIZE),
                           transform=transform, invert=True)
    return crs, transform, geom_ll, geom_proj, inside, span/GRID_SIZE

def search_items(aoi, year):
    srch = CATALOG.search(collections=[COLLECTION], intersects=mapping(aoi),
        datetime=f"{year}-01-01/{year}-12-31T23:59:59Z",
        query={"eo:cloud_cover": {"lt": MAX_SCENE_CLOUD}}, max_items=500)
    return list(srch.items())

def tile_of(item):
    return item.properties.get("s2:mgrs_tile")

def choose_common_tile(a, b):
    ca, cb = defaultdict(int), defaultdict(int)
    for x in a:
        if tile_of(x): ca[tile_of(x)] += 1
    for x in b:
        if tile_of(x): cb[tile_of(x)] += 1
    common = set(ca) & set(cb)
    return max(common, key=lambda t: min(ca[t], cb[t])) if common else None

def clear_fraction(item, aoi_ll):
    try:
        with rasterio.open(item.assets["SCL"].href) as src:
            geom = aoi_ll
            if src.crs:
                tf = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
                geom = shp_transform(tf.transform, geom)
            win = from_bounds(*geom.bounds, transform=src.transform)
            win = win.round_offsets().round_lengths().intersection(
                rasterio.windows.Window(0, 0, src.width, src.height))
            if win.width <= 0 or win.height <= 0: return 0.0
            a = src.read(1, window=win)
            inside = geometry_mask([mapping(geom)], out_shape=a.shape,
                                   transform=src.window_transform(win), invert=True)
            valid = ~np.isin(a, [0,1,3,8,9,10,11])
            if src.nodata is not None: valid &= a != src.nodata
            return float((valid & inside).sum() / max(inside.sum(), 1))
    except Exception:
        return 0.0

def choose_monthly(items, aoi):
    by = defaultdict(list)
    for item in items:
        if item.datetime.month in MONTHS:
            by[item.datetime.month].append(item)
    chosen = {}
    for month, candidates in by.items():
        candidates.sort(key=lambda x: float(x.properties.get("eo:cloud_cover", 100)))
        keep = []
        for item in candidates:
            if len(keep) >= MAX_SCENES_PER_MONTH: break
            if clear_fraction(item, aoi) >= MIN_CLEAR_AOI:
                keep.append(item)
        if keep: chosen[month] = keep
    return chosen

BANDS = ["B02","B03","B04","B08","B11","B12","SCL"]

def read_scene(item, geom_proj, crs, transform, inside):
    out = {}
    for band in BANDS:
        with rasterio.open(item.assets[band].href) as src:
            rs = Resampling.nearest if band == "SCL" else Resampling.bilinear
            with WarpedVRT(src, crs=crs, transform=transform,
                           width=GRID_SIZE, height=GRID_SIZE, resampling=rs) as vrt:
                a = vrt.read(1).astype(np.float32)
                if band == "SCL":
                    out[band] = a.astype(np.uint8)
                else:
                    scale = src.scales[0] if src.scales and src.scales[0] else 0.0001
                    offset = src.offsets[0] if src.offsets and src.offsets[0] else 0.0
                    if scale == 1 and np.nanmax(a) > 2: scale = 0.0001
                    out[band] = a * scale + offset
    scl = out["SCL"]
    valid = ~np.isin(scl, [0,1,3,8,9,10,11]) & inside
    for b in BANDS[:-1]:
        valid &= np.isfinite(out[b]) & (out[b] > 0) & (out[b] < 2)
    return out, valid

def monthly_composites(month_map, tile, geom_proj, crs, transform, inside, year):
    result, logs = {}, []
    for month, items in sorted(month_map.items()):
        scenes, masks = [], []
        for item in items:
            if tile_of(item) != tile: continue
            try:
                bands, mask = read_scene(item, geom_proj, crs, transform, inside)
                if mask.mean() < 0.15: continue
                scenes.append(bands); masks.append(mask)
                logs.append({"year":year,"month":month,"date":str(item.datetime),
                             "item_id":item.id,
                             "catalogue_cloud_pct":item.properties.get("eo:cloud_cover"),
                             "valid_aoi_fraction":float(mask.mean())})
            except Exception as e:
                print("  Scene skipped:", item.id, str(e)[:100])
        if not scenes: continue
        masks = np.stack(masks)
        comp = {}
        for b in BANDS[:-1]:
            stack = np.stack([np.where(m, s[b], np.nan) for s,m in zip(scenes,masks)])
            with np.errstate(all="ignore"):
                med = np.nanmedian(stack, axis=0)
            comp[b] = np.nan_to_num(med, nan=0).astype(np.float32)
        result[month] = (comp, masks.any(axis=0))
    return result, logs

def safe_index(num, den):
    return np.divide(num-den, num+den+1e-8)

def derive_indices(c):
    blue, green, red, nir, sw1, sw2 = (c[x] for x in ["B02","B03","B04","B08","B11","B12"])
    return {
        "NDVI": safe_index(nir, red),                   # vegetation greenness
        "MNDWI": safe_index(green, sw1),                 # open-water signal
        "NDMI": safe_index(nir, sw1),                   # vegetation/surface moisture
        "NDBI": safe_index(sw1, nir),                   # built-up surface signal
        "BSI": ((sw1+red)-(nir+blue))/((sw1+red)+(nir+blue)+1e-8), # bare soil
        "NBR": safe_index(nir, sw2)                      # burn/disturbance signal
    }

def temporal_period(month_dict, months):
    per_index = defaultdict(list)
    masks = []
    monthly_index = {}
    for m in months:
        comp, mask = month_dict[m]
        idx = derive_indices(comp)
        monthly_index[m] = idx
        masks.append(mask)
        for k,v in idx.items(): per_index[k].append(v)
    masks = np.stack(masks)
    outputs = {}
    for k, stacks in per_index.items():
        stack = np.stack(stacks)
        with np.errstate(all="ignore"):
            med = np.nanmedian(np.where(masks, stack, np.nan), axis=0)
        outputs[k] = np.where(masks.sum(axis=0)>=2, med, np.nan)
    return outputs, monthly_index, masks

def classify_environment(indices):
    ndvi, water, ndbi, bsi = (indices[k] for k in ["NDVI","MNDWI","NDBI","BSI"])
    # Rule-based spectral classes; these are indicative, not a trained land-cover map.
    cls = np.zeros(ndvi.shape, dtype=np.uint8) # 0 unclassified
    cls[np.isfinite(ndvi)] = 1                 # other
    cls[(ndvi > 0.35)] = 2                     # vegetation
    cls[(water > 0.15)] = 3                    # water
    cls[(ndbi > 0.10) & (ndvi < 0.30) & (water <= 0.15)] = 4 # built-up candidate
    cls[(bsi > 0.10) & (ndvi < 0.30) & (water <= 0.15)] = 5 # bare-soil candidate
    return cls

def _haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between a study point and a Gateway photo center."""
    r = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = np.radians(lat2-lat1)
    dl = np.radians(lon2-lon1)
    a = np.sin(dp/2)**2 + np.cos(p1)*np.cos(p2)*np.sin(dl/2)**2
    return float(2*r*np.arcsin(np.sqrt(np.clip(a, 0, 1))))


def _gateway_search_page(term, search_type="feature"):
    """Use the public Gateway HTML search page, not the key-protected API."""
    from bs4 import BeautifulSoup
    base = "https://eol.jsc.nasa.gov/SearchPhotos/Technical.pl"
    # SearchFeatCB/feat is the public technical-search query pattern exposed by
    # Gateway search results; this is the HTML search page, not the API endpoint.
    params = {"SearchFeatCB": "on", "feat": term}
    response = requests.get(base, params=params, timeout=NASA_GATEWAY_TIMEOUT,
                            headers={"User-Agent": "Mozilla/5.0 CLIMATE39 research project"})
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    records = []
    # Gateway's technical results table contains Photo ID, date, center lat/lon,
    # geographic name and identified features. Parse rows by their content rather
    # than assuming a fixed table index or column order.
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) < 5:
            continue
        photo_id = next((x for x in cells if re.match(
            r"^(?:ISS\d{3}|STS\w+|AS\d+|SL\d+|GEM\d+|MA\d+|MR\d+)-[^ ]+-[^ ]+$", x, re.I)), None)
        if not photo_id:
            continue
        # Standard Gateway text table order: ID, date, latitude, longitude,
        # geographic name, manually identified features, ML features, focal length.
        try:
            idx = cells.index(photo_id)
            date = cells[idx+1] if len(cells) > idx+1 else ""
            plat = float(cells[idx+2])
            plon = float(cells[idx+3])
        except Exception:
            continue
        link = None
        for a in tr.find_all("a", href=True):
            href = a["href"]
            if "photo.pl" in href.lower():
                link = requests.compat.urljoin("https://eol.jsc.nasa.gov/", href)
                break
        # Derive the detail URL from the canonical photo ID if the table omits it.
        if not link:
            parts = photo_id.split("-")
            if len(parts) >= 3:
                mission, roll, frame = parts[0], parts[1], "-".join(parts[2:])
                link = "https://eol.jsc.nasa.gov/SearchPhotos/photo.pl?" + requests.compat.urlencode(
                    {"mission": mission, "roll": roll, "frame": frame})
        records.append({
            "photo_id": photo_id, "photo_date": date,
            "photo_latitude": plat, "photo_longitude": plon,
            "geographic_name": cells[idx+4] if len(cells) > idx+4 else "",
            "features_manual": cells[idx+5] if len(cells) > idx+5 else "",
            "features_machine_learning": cells[idx+6] if len(cells) > idx+6 else "",
            "focal_length_mm": cells[idx+7] if len(cells) > idx+7 else "",
            "gateway_photo_page": link
        })
    return records


def _gateway_image_url(photo_page):
    """Find a real Gateway DatabaseImages URL from the official photo page."""
    from bs4 import BeautifulSoup
    response = requests.get(photo_page, timeout=NASA_GATEWAY_TIMEOUT,
                            headers={"User-Agent": "Mozilla/5.0 CLIMATE39 research project"})
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    candidates = []
    for tag in soup.find_all(["img", "a"]):
        raw = tag.get("src") or tag.get("href")
        if not raw:
            continue
        url = requests.compat.urljoin(photo_page, raw)
        low = url.lower()
        if "databaseimages" in low and re.search(r"\.(?:jpe?g|png)$", low):
            # Prefer the original large image over thumbnails/previews.
            score = 3 if "/large/" in low else (2 if "large" in low else 1)
            candidates.append((score, url))
    if not candidates:
        raise RuntimeError("Gateway photo page did not expose a downloadable DatabaseImages file")
    candidates.sort(reverse=True)
    return candidates[0][1]


def get_astronaut_photo(location, lat, lon, save_path):
    """Retrieve a geographically screened, genuine NASA Gateway astronaut photo.

    This uses the public Gateway HTML search interface and photo pages. It does
    NOT call PhotosDatabaseAPI.pl and does NOT require an API key. A result is
    accepted only if Gateway provides a catalogued photo center within the
    configured distance threshold. There is deliberately no generic fallback.
    """
    if not NASA_GATEWAY_SEARCH:
        return None, "NASA Gateway search disabled", None
    city = location.split(",")[0].strip()
    # The public search page supports geographical-feature search. Try the city
    # and full place label through the public HTML form; deduplicate by photo ID.
    queries = [(city, "feature"), (location, "feature")]
    found = {}
    errors = []
    for term, mode in queries:
        try:
            for rec in _gateway_search_page(term, mode):
                found[rec["photo_id"]] = rec
        except Exception as exc:
            errors.append(f"{mode}:{str(exc)[:90]}")
        time.sleep(NASA_GATEWAY_PAUSE)
    if not found:
        note = "No catalogued Gateway records returned for this place"
        if errors: note += " | " + "; ".join(errors[:2])
        return None, note, None

    ranked = []
    for rec in found.values():
        distance = _haversine_km(lat, lon, rec["photo_latitude"], rec["photo_longitude"])
        rec["distance_from_study_center_km"] = round(distance, 2)
        if distance <= NASA_GATEWAY_MAX_DISTANCE_KM:
            ranked.append(rec)
    if not ranked:
        nearest = min(found.values(), key=lambda x: _haversine_km(
            lat, lon, x["photo_latitude"], x["photo_longitude"]))
        d = _haversine_km(lat, lon, nearest["photo_latitude"], nearest["photo_longitude"])
        return None, (f"Gateway returned {len(found)} record(s), but nearest catalogued photo "
                      f"is {d:.1f} km away (limit {NASA_GATEWAY_MAX_DISTANCE_KM:.0f} km); rejected"), None

    ranked.sort(key=lambda x: x["distance_from_study_center_km"])
    # Try nearest records until a genuine downloadable image is obtained.
    for rec in ranked[:NASA_GATEWAY_MAX_RESULTS]:
        try:
            image_url = _gateway_image_url(rec["gateway_photo_page"])
            img_response = requests.get(image_url, timeout=NASA_GATEWAY_TIMEOUT,
                                        headers={"User-Agent": "Mozilla/5.0 CLIMATE39 research project"})
            img_response.raise_for_status()
            im = Image.open(BytesIO(img_response.content)).convert("RGB")
            im.thumbnail((1400, 1100))
            im.save(save_path, quality=93)
            rec["image_url"] = image_url
            rec["source"] = "NASA Gateway to Astronaut Photography of Earth"
            rec["attribution"] = "Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center"
            meta_path = Path(save_path).with_suffix(".json")
            meta_path.write_text(json.dumps(rec, indent=2))
            note = (f"Gateway photo {rec['photo_id']} | {rec['photo_date']} | "
                    f"{rec['distance_from_study_center_km']:.1f} km from study center")
            return str(save_path), note, rec
        except Exception as exc:
            errors.append(f"{rec['photo_id']}:{str(exc)[:100]}")
    return None, "Nearby Gateway records found, but image download failed | " + "; ".join(errors[-3:]), None

def rgb_preview(indices):
    # True-colour satellite image is generated from Sentinel-2 B04/B03/B02 reflectance.
    return None

def save_location_result(name, region, lat, lon, months, early, late,
                         early_monthly, late_monthly, inside, scene_log, pixel_size):
    slug = safe_name(name); folder = OUT/"locations"/slug
    folder.mkdir(parents=True, exist_ok=True)
    valid = np.isfinite(early["NDVI"]) & np.isfinite(late["NDVI"]) & inside
    astro_path, astro_note, astro_metadata = get_astronaut_photo(name, lat, lon, folder/"astronaut_gateway.jpg")
    if valid.sum() < 80: raise RuntimeError("Too few common valid pixels after compositing.")
    deltas = {k: late[k]-early[k] for k in early}
    metrics = {"location":name,"region":region,"latitude":lat,"longitude":lon,
               "matched_month_count":len(months),"matched_months":",".join(map(str,months)),
               "valid_pixels":int(valid.sum()),"valid_area_km2":float(valid.sum()*pixel_size**2/1e6),
               "nasa_gateway_photo_id":(astro_metadata or {}).get("photo_id", ""),
               "nasa_gateway_photo_date":(astro_metadata or {}).get("photo_date", ""),
               "nasa_gateway_distance_km":(astro_metadata or {}).get("distance_from_study_center_km", np.nan),
               "nasa_gateway_photo_page":(astro_metadata or {}).get("gateway_photo_page", ""),
               "nasa_gateway_image_url":(astro_metadata or {}).get("image_url", "")}
    for k,d in deltas.items():
        v=d[valid & np.isfinite(d)]
        metrics[f"{k.lower()}_median_change"] = float(np.median(v))
        metrics[f"{k.lower()}_mean_change"] = float(np.mean(v))
        metrics[f"{k.lower()}_positive_change_pct"] = float((v>0.10).mean()*100)
        metrics[f"{k.lower()}_negative_change_pct"] = float((v<-0.10).mean()*100)
    # Matched-month persistence of directional NDVI change.
    month_deltas=[]
    for m in months:
        a=derive_indices(early_monthly[m][0])["NDVI"]
        b=derive_indices(late_monthly[m][0])["NDVI"]
        month_deltas.append(b-a)
    md=np.stack(month_deltas)
    common_month_mask=np.stack([early_monthly[m][1] & late_monthly[m][1] for m in months])
    n=common_month_mask.sum(axis=0)
    loss_votes=((md<=-0.10)&common_month_mask).sum(axis=0)
    gain_votes=((md>=0.10)&common_month_mask).sum(axis=0)
    loss_persist=np.divide(loss_votes,n,out=np.zeros_like(loss_votes,dtype=float),where=n>0)
    gain_persist=np.divide(gain_votes,n,out=np.zeros_like(gain_votes,dtype=float),where=n>0)
    persistent_loss=valid & (deltas["NDVI"]<=-0.10) & (loss_persist>=0.60)
    persistent_gain=valid & (deltas["NDVI"]>=0.10) & (gain_persist>=0.60)
    metrics["persistent_vegetation_loss_candidate_pct"]=float(persistent_loss.sum()/valid.sum()*100)
    metrics["persistent_vegetation_gain_candidate_pct"]=float(persistent_gain.sum()/valid.sum()*100)
    # Spectral class transition counts.
    ca=classify_environment(early); cb=classify_environment(late)
    transition=np.zeros(ca.shape,dtype=np.uint8)
    transition[valid & (ca!=cb)] = 1
    metrics["environmental_class_transition_candidate_pct"]=float(transition[valid].mean()*100)
    class_names={0:"unclassified",1:"other",2:"vegetation",3:"water",4:"built_up_candidate",5:"bare_soil_candidate"}
    transitions={}
    for x in range(1,6):
        for y in range(1,6):
            count=int(((ca==x)&(cb==y)&valid).sum())
            if count and x!=y: transitions[f"{class_names[x]}_to_{class_names[y]}"]=count
    metrics["largest_spectral_class_transitions"]=dict(sorted(transitions.items(),key=lambda z:z[1],reverse=True)[:10])

    np.savez_compressed(folder/"environmental_change_arrays.npz",
        **{f"early_{k}":v for k,v in early.items()},
        **{f"late_{k}":v for k,v in late.items()},
        **{f"delta_{k}":v for k,v in deltas.items()},
        earlier_class=ca,later_class=cb,valid=valid,
        persistent_loss=persistent_loss,persistent_gain=persistent_gain)
    pd.DataFrame(scene_log).to_csv(folder/"selected_scenes.csv",index=False)
    (folder/"metrics.json").write_text(json.dumps(metrics,indent=2,allow_nan=True))

    # Satellite true-colour composites from same matched-month observations.
    def composite_rgb(month_dict):
        stacks=[]
        for m in months:
            c,mask=month_dict[m]
            rgb=np.stack([c["B04"],c["B03"],c["B02"]],axis=-1)
            stacks.append(np.where(mask[...,None],rgb,np.nan))
        with np.errstate(all="ignore"): arr=np.nanmedian(np.stack(stacks),axis=0)
        arr=np.nan_to_num(arr,nan=0)
        # percentile stretch for display only
        lo,hi=np.percentile(arr[arr>0],[2,98]) if np.any(arr>0) else (0,1)
        return np.clip((arr-lo)/(hi-lo+1e-8),0,1)
    rgb0, rgb1 = composite_rgb(early_monthly), composite_rgb(late_monthly)
    Image.fromarray((rgb0*255).astype("uint8")).save(folder/f"satellite_{YEAR_EARLIER}.jpg",quality=92)
    Image.fromarray((rgb1*255).astype("uint8")).save(folder/f"satellite_{YEAR_LATER}.jpg",quality=92)

    # Main paired panel: astronaut photograph at left, satellite comparison at right.
    fig=plt.figure(figsize=(16,8))
    gs=fig.add_gridspec(2,3,height_ratios=[1.2,1],width_ratios=[1,1,1])
    ax0=fig.add_subplot(gs[:,0])
    if astro_path:
        ax0.imshow(Image.open(astro_path)); ax0.set_title("NASA Gateway astronaut photograph\n"+astro_note,fontsize=9)
    else:
        ax0.text(.5,.5,"No verified nearby Gateway astronaut photograph\nwas available for this location\n\n"+astro_note,
                 ha="center",va="center",wrap=True)
        ax0.set_title("NASA Gateway astronaut photography")
    ax0.axis("off")
    for ax,arr,title in [
        (fig.add_subplot(gs[0,1]),rgb0,f"Sentinel-2 satellite | {YEAR_EARLIER}"),
        (fig.add_subplot(gs[0,2]),rgb1,f"Sentinel-2 satellite | {YEAR_LATER}")
    ]:
        ax.imshow(arr); ax.set_title(title); ax.axis("off")
    ax=fig.add_subplot(gs[1,1])
    im=ax.imshow(deltas["NDVI"],cmap="RdYlGn",vmin=-.5,vmax=.5); ax.set_title("NDVI change")
    ax.axis("off"); fig.colorbar(im,ax=ax,fraction=.046)
    ax=fig.add_subplot(gs[1,2])
    ax.imshow(transition,cmap="magma",vmin=0,vmax=1); ax.set_title("Spectral class transition candidates")
    ax.axis("off")
    fig.suptitle(f"{name} | {YEAR_EARLIER} vs {YEAR_LATER} | matched months: {months}",fontsize=14)
    fig.tight_layout()
    fig.savefig(folder/"astronaut_vs_satellite_environment_dashboard.png",dpi=150)
    plt.close(fig)

    # Six-indicator environmental change dashboard.
    fig,axs=plt.subplots(2,3,figsize=(16,9))
    for ax,k in zip(axs.flat,["NDVI","MNDWI","NDMI","NDBI","BSI","NBR"]):
        d=np.where(valid,deltas[k],np.nan)
        im=ax.imshow(d,cmap="RdYlGn" if k in ["NDVI","NDMI"] else "coolwarm",vmin=-.5,vmax=.5)
        ax.set_title(f"{k} change (later - earlier)"); ax.axis("off")
        fig.colorbar(im,ax=ax,fraction=.046)
    fig.suptitle(f"Environmental change indicators | {name}",fontsize=14)
    fig.tight_layout(); fig.savefig(folder/"six_indicator_change_dashboard.png",dpi=150); plt.close(fig)
    return metrics

# ------------------------------- MAIN LOOP ------------------------------------
checkpoint=OUT/"completed_locations.json"
completed=set()
if RESUME and checkpoint.exists():
    try: completed=set(json.loads(checkpoint.read_text()))
    except Exception: completed=set()
rows=[]
csv_path=OUT/"global_environmental_metrics.csv"
if RESUME and csv_path.exists():
    try:
        old=pd.read_csv(csv_path); rows=old.to_dict("records")
        completed |= set(old["location"].astype(str))
    except Exception: pass

failed=[]
for name,lat,lon,region in tqdm(LOCATIONS[:TARGET_LOCATIONS],desc="Global locations"):
    if name in completed: continue
    print(f"\n{'='*70}\n{name}\n{'='*70}")
    try:
        crs,transform,aoi_ll,aoi_proj,inside,pixel_size=make_grid(lat,lon)
        a=search_items(aoi_ll,YEAR_EARLIER); b=search_items(aoi_ll,YEAR_LATER)
        if not a or not b: raise RuntimeError("No Sentinel-2 scenes in one or both years.")
        tile=choose_common_tile(a,b)
        if not tile: raise RuntimeError("No common Sentinel-2 tile across years.")
        a=[x for x in a if tile_of(x)==tile]; b=[x for x in b if tile_of(x)==tile]
        ma=choose_monthly(a,aoi_ll); mb=choose_monthly(b,aoi_ll)
        shared=sorted(set(ma)&set(mb))
        if len(shared)<MIN_SHARED_MONTHS:
            raise RuntimeError(f"Only {len(shared)} common clear months; need {MIN_SHARED_MONTHS}.")
        ma={m:ma[m] for m in shared}; mb={m:mb[m] for m in shared}
        ca,loga=monthly_composites(ma,tile,aoi_proj,crs,transform,inside,YEAR_EARLIER)
        cb,logb=monthly_composites(mb,tile,aoi_proj,crs,transform,inside,YEAR_LATER)
        shared=sorted(set(ca)&set(cb))
        if len(shared)<MIN_SHARED_MONTHS:
            raise RuntimeError("Too few matched months survived raster loading.")
        ea,_,_=temporal_period(ca,shared)
        la,_,_=temporal_period(cb,shared)
        # Require comparable valid coverage in both years.
        common=np.stack([ca[m][1]&cb[m][1] for m in shared]).sum(axis=0)>=2
        common &= inside
        for k in ea:
            ea[k]=np.where(common,ea[k],np.nan)
            la[k]=np.where(common,la[k],np.nan)
        result=save_location_result(name,region,lat,lon,shared,ea,la,ca,cb,
                                     inside,loga+logb,pixel_size)
        rows=[r for r in rows if r.get("location")!=name]+[result]
        pd.DataFrame(rows).to_csv(csv_path,index=False)
        completed.add(name); checkpoint.write_text(json.dumps(sorted(completed),indent=2))
        print("Completed:",name,
              "| NDVI Δ:",round(result["ndvi_median_change"],4),
              "| MNDWI Δ:",round(result["mndwi_median_change"],4),
              "| NDBI Δ:",round(result["ndbi_median_change"],4))
    except Exception as e:
        print("FAILED:",name,"|",repr(e))
        failed.append({"location":name,"error":repr(e)})
    time.sleep(PAUSE_SECONDS)

if not rows:
    raise RuntimeError("No locations completed. Check Kaggle internet access and the failure log.")

df=pd.DataFrame(rows)
df.to_csv(csv_path,index=False)
pd.DataFrame(failed).to_csv(OUT/"failed_locations.csv",index=False)

# Global rankings, regional summaries and plots.
numeric=[c for c in df.columns if c.endswith("_median_change") or c.endswith("_candidate_pct")]
df.groupby("region")[numeric].agg(["count","mean","median","std"]).to_csv(OUT/"regional_environmental_summary.csv")
for metric,title,filename in [
    ("ndvi_median_change","Median NDVI change by location","rank_ndvi_change.png"),
    ("mndwi_median_change","Median water-index change by location","rank_mndwi_change.png"),
    ("ndbi_median_change","Median built-up-index change by location","rank_ndbi_change.png"),
    ("bsi_median_change","Median bare-soil-index change by location","rank_bsi_change.png"),
    ("persistent_vegetation_loss_candidate_pct","Persistent vegetation-loss candidates","rank_persistent_loss.png")
]:
    if metric in df:
        d=df.sort_values(metric).head(30)
        fig,ax=plt.subplots(figsize=(12, max(6,len(d)*.28)))
        ax.barh(d["location"],d[metric]); ax.set_title(title); ax.grid(axis="x",alpha=.25)
        fig.tight_layout(); fig.savefig(OUT/filename,dpi=150); plt.close(fig)

# Display paired panels for a manageable number of locations; every location is saved.
display_rows=df.head(MAX_DISPLAY_LOCATIONS)
for _,r in display_rows.iterrows():
    panel=OUT/"locations"/safe_name(r["location"])/"astronaut_vs_satellite_environment_dashboard.png"
    if panel.exists():
        from IPython.display import display, Image as IPyImage
        print(r["location"])
        display(IPyImage(filename=str(panel)))

print("\nGLOBAL ENVIRONMENTAL CHANGE SUMMARY")
display(df.sort_values("ndvi_median_change").head(15))
display(df.sort_values("ndbi_median_change",ascending=False).head(15))
display(df.sort_values("mndwi_median_change").head(15))

summary={
    "run_utc":datetime.now(timezone.utc).isoformat(),
    "earlier_year":YEAR_EARLIER,"later_year":YEAR_LATER,
    "locations_targeted":min(TARGET_LOCATIONS,len(LOCATIONS)),
    "locations_completed":int(df["location"].nunique()),
    "months_requested":MONTHS,"grid_size":GRID_SIZE,
    "indices":["NDVI","MNDWI","NDMI","NDBI","BSI","NBR"]
}
(OUT/"run_summary.json").write_text(json.dumps(summary,indent=2))
zip_path=Path("/kaggle/working/CLIMATE39_GLOBAL_ENVIRONMENTAL_CHANGE.zip")
with zipfile.ZipFile(zip_path,"w",zipfile.ZIP_DEFLATED) as z:
    for f in OUT.rglob("*"):
        if f.is_file(): z.write(f,f.relative_to(OUT))
print("\nFINISHED")
print("Results folder:",OUT)
print("Download archive:",zip_path)
print("Completed locations:",df["location"].nunique(),"/",min(TARGET_LOCATIONS,len(LOCATIONS)))
