#!/usr/bin/env python3
"""
Fetch real OpenStreetMap data around Marib, Yemen (Lat 15.45788, Lon 45.32302)
Coverage: ~3.2 km x 3.2 km bounding box via Overpass API.
License notice: Data © OpenStreetMap contributors (ODbL 1.0).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# 3.2 km x 3.2 km centered on (15.45788, 45.32302)
BBOX = (15.44342, 45.30811, 15.47234, 45.33793)  # (south, west, north, east)

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
]

QUERY = f"""
[out:json][timeout:90][bbox:{BBOX[0]},{BBOX[1]},{BBOX[2]},{BBOX[3]}];
(
  way["highway"];
  way["building"];
  relation["building"];
  node["name"];
  way["name"];
  node["amenity"];
  way["amenity"];
  node["shop"];
  way["shop"];
  node["historic"];
  way["historic"];
  node["tourism"];
  way["tourism"];
  way["landuse"];
  way["leisure"];
);
out body;
>;
out skel qt;
""".strip()

def main() -> int:
    os.makedirs("maps/raw", exist_ok=True)
    out_path = "maps/raw/marib_osm_raw.json"
    payload = urllib.parse.urlencode({"data": QUERY}).encode("utf-8")
    headers = {
        "User-Agent": "MaribOpenWorld-GIS-Pipeline/1.0 (Educational Game Dev)",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    }

    last_err = None
    for endpoint in OVERPASS_ENDPOINTS:
        print(f"Querying Overpass endpoint: {endpoint} ...")
        req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=110) as resp:
                raw_bytes = resp.read()
            data = json.loads(raw_bytes.decode("utf-8"))
            elements = data.get("elements", [])
            if not isinstance(elements, list) or len(elements) == 0:
                raise RuntimeError("Overpass returned empty elements list.")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            size_mb = os.path.getsize(out_path) / (1024 * 1024)
            print(f"Saved {len(elements)} OSM elements to {out_path} ({size_mb:.2f} MB)")
            return 0
        except Exception as e:
            last_err = e
            print(f"[WARN] Failed on {endpoint}: {e}")
            time.sleep(3)

    print(f"[ERROR] All Overpass endpoints failed. Last error: {last_err}", file=sys.stderr)
    return 1

if __name__ == "__main__":
    sys.exit(main())
