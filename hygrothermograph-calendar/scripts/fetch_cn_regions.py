#!/usr/bin/env python3
"""Fetch China GB/T 2260 3-level administrative divisions (省 -> 市 -> 区/县)
with GCJ-02 -> WGS-84 coordinates and write compact `cn_regions.txt`.

Source: https://github.com/zhChuXiao/ChinaGeoJson (MIT License, Copyright (c) 2024 ChuXiao)
"""

from __future__ import annotations

import json
import math
import pathlib
import urllib.request

INFO_URL = "https://raw.githubusercontent.com/zhChuXiao/ChinaGeoJson/master/info.json"
OUT_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "esp32-c3"
    / "crates"
    / "hygrothermograph-calendar"
    / "data"
    / "cn_regions.txt"
)

# Taiwan's 6 special municipalities (WGS-84) since info.json has no children for 710000.
TAIWAN_CITIES: list[tuple[str, float, float]] = [
    ("台北市", 25.0330, 121.5654),
    ("新北市", 25.0120, 121.4654),
    ("桃园市", 24.9936, 121.3010),
    ("台中市", 24.1477, 120.6736),
    ("台南市", 22.9999, 120.2269),
    ("高雄市", 22.6273, 120.3014),
]

_A = 6378245.0
_EE = 0.00669342162296594323


def _out_of_china(lat: float, lon: float) -> bool:
    return not (72.004 <= lon <= 137.8347 and 0.8293 <= lat <= 55.8271)


def _transform_lat(x: float, y: float) -> float:
    ret = (
        -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    )
    ret += (
        (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (20.0 * math.sin(y * math.pi) + 40.0 * math.sin(y / 3.0 * math.pi)) * 2.0 / 3.0
    )
    ret += (
        (160.0 * math.sin(y / 12.0 * math.pi) + 320.0 * math.sin(y * math.pi / 30.0))
        * 2.0
        / 3.0
    )
    return ret


def _transform_lon(x: float, y: float) -> float:
    ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    ret += (
        (20.0 * math.sin(6.0 * x * math.pi) + 20.0 * math.sin(2.0 * x * math.pi))
        * 2.0
        / 3.0
    )
    ret += (
        (20.0 * math.sin(x * math.pi) + 40.0 * math.sin(x / 3.0 * math.pi)) * 2.0 / 3.0
    )
    ret += (
        (150.0 * math.sin(x / 12.0 * math.pi) + 300.0 * math.sin(x / 30.0 * math.pi))
        * 2.0
        / 3.0
    )
    return ret


def _gcj02_delta(lat: float, lon: float) -> tuple[float, float]:
    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * math.pi
    magic = math.sin(radlat)
    magic = 1.0 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1.0 - _EE)) / (magic * sqrtmagic) * math.pi)
    dlon = (dlon * 180.0) / (_A / sqrtmagic * math.cos(radlat) * math.pi)
    return dlat, dlon


def gcj02_to_wgs84(lon: float, lat: float) -> tuple[float, float]:
    """Convert GCJ-02 (lon, lat) to WGS-84 (lat, lon) via 1-step inverse."""
    if _out_of_china(lat, lon):
        return lat, lon
    dlat, dlon = _gcj02_delta(lat, lon)
    return lat - dlat, lon - dlon


def main() -> None:
    req = urllib.request.Request(
        INFO_URL, headers={"User-Agent": "hygrothermograph-calendar/1.0"}
    )
    raw = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    info = json.loads(raw)

    lines: list[str] = [
        "# China GB/T 2260 3-level administrative divisions (WGS-84, lat*100, lon*100)",
        "# Source: zhChuXiao/ChinaGeoJson (MIT License, Copyright (c) 2024 ChuXiao)",
    ]

    provinces = 0
    cities = 0
    districts = 0
    lookup: dict[tuple[str, str, str], tuple[int, int]] = {}

    def add_dist(
        pname: str, cname: str, dname: str, lat_wgs: float, lon_wgs: float
    ) -> None:
        nonlocal districts
        lat_e2 = round(lat_wgs * 100)
        lon_e2 = round(lon_wgs * 100)
        assert 300 <= lat_e2 <= 5400, (
            f"lat out of range for {pname}/{cname}/{dname}: {lat_e2}"
        )
        assert 7300 <= lon_e2 <= 13600, (
            f"lon out of range for {pname}/{cname}/{dname}: {lon_e2}"
        )
        line = f"{dname},{lat_e2},{lon_e2}"
        for bad in ('"', "\\", "#"):
            assert bad not in line, f"Forbidden char {bad!r} in {line!r}"
        lines.append(line)
        lookup[(pname, cname, dname)] = (lat_e2, lon_e2)
        districts += 1

    for p in info["100000"]["children"]:
        pcode = str(p["adcode"])
        pname = p["name"].strip()
        for bad in ('"', "\\", "#"):
            assert bad not in pname, f"Forbidden char {bad!r} in province {pname!r}"
        lines.append(f">{pname}")
        provinces += 1

        p_children = info.get(pcode, {}).get("children", [])
        if pname == "台湾省" and not p_children:
            lines.append(f":{pname}")
            cities += 1
            for dname, lat_wgs, lon_wgs in TAIWAN_CITIES:
                add_dist(pname, pname, dname, lat_wgs, lon_wgs)
            continue

        if not p_children:
            lon, lat = p["center"]
            lat_wgs, lon_wgs = gcj02_to_wgs84(lon, lat)
            lines.append(f":{pname}")
            cities += 1
            add_dist(pname, pname, pname, lat_wgs, lon_wgs)
            continue

        has_grandchildren = any(
            len(info.get(str(c["adcode"]), {}).get("children", [])) > 0
            for c in p_children
        )
        if not has_grandchildren:
            # Municipalities (Beijing, Tianjin, Shanghai, Chongqing) & SARs (HK, Macao)
            lines.append(f":{pname}")
            cities += 1
            for d in p_children:
                lon, lat = d["center"]
                lat_wgs, lon_wgs = gcj02_to_wgs84(lon, lat)
                add_dist(pname, pname, d["name"].strip(), lat_wgs, lon_wgs)
        else:
            for c in p_children:
                ccode = str(c["adcode"])
                cname = c["name"].strip()
                for bad in ('"', "\\", "#"):
                    assert bad not in cname, f"Forbidden char {bad!r} in city {cname!r}"
                lines.append(f":{cname}")
                cities += 1
                c_children = info.get(ccode, {}).get("children", [])
                if not c_children:
                    lon, lat = c["center"]
                    lat_wgs, lon_wgs = gcj02_to_wgs84(lon, lat)
                    add_dist(pname, cname, cname, lat_wgs, lon_wgs)
                else:
                    for d in c_children:
                        lon, lat = d["center"]
                        lat_wgs, lon_wgs = gcj02_to_wgs84(lon, lat)
                        add_dist(pname, cname, d["name"].strip(), lat_wgs, lon_wgs)

    assert provinces == 34, f"Expected 34 provinces, got {provinces}"
    assert districts >= 2850, f"Expected >= 2850 districts, got {districts}"

    required = [
        ("北京市", "北京市", "海淀区"),
        ("浙江省", "杭州市", "余杭区"),
        ("江苏省", "苏州市", "昆山市"),
        ("福建省", "福州市", "鼓楼区"),
        ("广东省", "深圳市", "南山区"),
        ("广东省", "东莞市", "东莞市"),
        ("台湾省", "台湾省", "台北市"),
    ]
    for key in required:
        assert key in lookup, f"Missing required entry: {key}"

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    size = OUT_PATH.stat().st_size
    print(f"Wrote {OUT_PATH} ({size} bytes, {size / 1024:.1f} KB)")
    print(f"Provinces: {provinces}, Cities: {cities}, Districts: {districts}")
    for key in required:
        lat_e2, lon_e2 = lookup[key]
        print(f"  {'/'.join(key)} -> {lat_e2 / 100:.2f}, {lon_e2 / 100:.2f}")


if __name__ == "__main__":
    main()
