# -*- coding: utf-8 -*-
"""Approximate district headquarters coordinates for Maharashtra, for "distance from home".

Distances are straight-line (great-circle) between district headquarters: they say roughly how far a
college is, not the road distance, and the UI labels them that way.
"""
from math import asin, cos, radians, sin, sqrt
from typing import Optional

_DISTRICTS = {
    "mumbai": (18.94, 72.83), "mumbai suburban": (19.08, 72.88), "thane": (19.20, 72.97),
    "palghar": (19.70, 72.77), "raigad": (18.64, 72.87), "ratnagiri": (16.99, 73.30),
    "sindhudurg": (16.10, 73.68), "pune": (18.52, 73.86), "satara": (17.68, 74.00),
    "sangli": (16.85, 74.58), "kolhapur": (16.70, 74.24), "solapur": (17.66, 75.91),
    "ahmednagar": (19.09, 74.74), "nashik": (20.00, 73.79), "dhule": (20.90, 74.77),
    "nandurbar": (21.37, 74.24), "jalgaon": (21.01, 75.56), "aurangabad": (19.88, 75.34),
    "jalna": (19.84, 75.88), "beed": (18.99, 75.76), "latur": (18.40, 76.56),
    "osmanabad": (18.18, 76.04), "nanded": (19.15, 77.31), "parbhani": (19.27, 76.77),
    "hingoli": (19.72, 77.15), "buldhana": (20.53, 76.18), "akola": (20.71, 77.00),
    "washim": (20.11, 77.13), "amravati": (20.93, 77.75), "yavatmal": (20.39, 78.12),
    "wardha": (20.74, 78.60), "nagpur": (21.15, 79.09), "bhandara": (21.17, 79.65),
    "gondia": (21.46, 80.19), "chandrapur": (19.96, 79.30), "gadchiroli": (20.18, 79.99),
}
_ALIASES = {
    "mumbai city": "mumbai", "bombay": "mumbai", "navi mumbai": "thane", "kalyan": "thane", "vasai": "palghar",
    "pimpri chinchwad": "pune", "pimpri-chinchwad": "pune", "lonavala": "pune", "baramati": "pune",
    "chhatrapati sambhajinagar": "aurangabad", "sambhajinagar": "aurangabad", "dharashiv": "osmanabad",
    "ahilyanagar": "ahmednagar", "ahmadnagar": "ahmednagar", "alibag": "raigad", "panvel": "raigad",
    "karad": "satara", "ichalkaranji": "kolhapur", "pandharpur": "solapur", "malegaon": "nashik",
    "shegaon": "buldhana", "gondiya": "gondia", "buldana": "buldhana", "bid": "beed",
    "पुणे": "pune", "मुंबई": "mumbai", "नाशिक": "nashik", "नागपूर": "nagpur", "नागपुर": "nagpur",
    "ठाणे": "thane", "कोल्हापूर": "kolhapur", "औरंगाबाद": "aurangabad", "सोलापूर": "solapur",
}


def resolve(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    key = " ".join(str(name).strip().lower().replace(",", " ").split())
    if key in _DISTRICTS:
        return key
    if key in _ALIASES:
        return _ALIASES[key]
    for k in list(_ALIASES) + list(_DISTRICTS):
        if k in key:
            return _ALIASES.get(k, k)
    return None


def distance_km(home: Optional[str], college_district: Optional[str]) -> Optional[int]:
    a, b = resolve(home), resolve(college_district)
    if not a or not b:
        return None
    if a == b:
        return 0
    (la1, lo1), (la2, lo2) = _DISTRICTS[a], _DISTRICTS[b]
    dlat, dlon = radians(la2 - la1), radians(lo2 - lo1)
    h = sin(dlat / 2) ** 2 + cos(radians(la1)) * cos(radians(la2)) * sin(dlon / 2) ** 2
    return int(round(2 * 6371 * asin(sqrt(h))))
