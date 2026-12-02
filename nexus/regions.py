"""Sub-regions of the country, one per main city together with the towns around it.

A region is the area that is closer to its main city than to any other main city
(a Voronoi cell), cut to the country outline. Incidents, teams and assets belong to
the region of the nearest main city, so the map and the filters always agree.
Computed with plain Python (no geometry library needed).
"""

from functools import lru_cache
from math import cos, radians

from . import seed

# Outline used to cut the regions (lat, lng), clockwise from Rosh HaNikra.
OUTLINE = [
    (33.093, 35.105), (33.08, 35.30), (33.10, 35.50), (33.28, 35.58), (33.10, 35.63), (32.90, 35.65),
    (32.70, 35.58), (32.40, 35.57), (32.00, 35.55), (31.50, 35.48), (31.00, 35.40), (30.50, 35.17),
    (30.00, 35.07), (29.55, 34.98), (29.49, 34.90), (29.90, 34.77), (30.40, 34.60), (30.90, 34.42),
    (31.22, 34.28), (31.32, 34.36), (31.43, 34.48), (31.53, 34.56), (31.60, 34.50), (31.67, 34.55),
    (31.80, 34.63), (32.08, 34.76), (32.32, 34.84), (32.44, 34.88), (32.70, 34.94), (32.82, 34.96),
    (32.92, 35.07), (33.00, 35.08),
]

# Towns around each main city (English, Hebrew).
PLACES = {
    "kiryat_shmona": [("Metula", "מטולה"), ("Rosh Pina", "ראש פינה"), ("Hatzor HaGlilit", "חצור הגלילית"), ("Upper Galilee", "גליל עליון")],
    "tiberias": [("Safed", "צפת"), ("Nazareth", "נצרת"), ("Afula", "עפולה"), ("Migdal HaEmek", "מגדל העמק")],
    "haifa": [("Kiryat Ata", "קריית אתא"), ("Nesher", "נשר"), ("Tirat Carmel", "טירת כרמל"), ("Acre", "עכו"), ("Nahariya", "נהריה")],
    "netanya": [("Hadera", "חדרה"), ("Kfar Yona", "כפר יונה"), ("Even Yehuda", "אבן יהודה"), ("Pardesiya", "פרדסיה")],
    "petah_tikva": [("Rosh HaAyin", "ראש העין"), ("Kfar Saba", "כפר סבא"), ("Ra'anana", "רעננה"), ("Hod HaSharon", "הוד השרון"), ("Elad", "אלעד")],
    "tel_aviv": [("Ramat Gan", "רמת גן"), ("Givatayim", "גבעתיים"), ("Bnei Brak", "בני ברק"), ("Holon", "חולון"), ("Bat Yam", "בת ים"), ("Herzliya", "הרצליה")],
    "rishon": [("Ness Ziona", "נס ציונה"), ("Be'er Ya'akov", "באר יעקב"), ("Ramla", "רמלה"), ("Lod", "לוד")],
    "rehovot": [("Kiryat Ekron", "קריית עקרון"), ("Gedera", "גדרה"), ("Mazkeret Batya", "מזכרת בתיה")],
    "jerusalem": [("Beit Shemesh", "בית שמש"), ("Mevaseret Zion", "מבשרת ציון"), ("Abu Ghosh", "אבו גוש"), ("Tzur Hadassah", "צור הדסה")],
    "ashdod": [("Yavne", "יבנה"), ("Gan Yavne", "גן יבנה"), ("Bnei Ayish", "בני עי\"ש")],
    "ashkelon": [("Hof Ashkelon", "חוף אשקלון"), ("Zikim", "זיקים")],
    "beer_sheva": [("Omer", "עומר"), ("Meitar", "מיתר"), ("Tel Sheva", "תל שבע"), ("Nevatim", "נבטים"), ("Ramat Hovav", "רמת חובב")],
    "ofakim": [("Patish", "פטיש"), ("Gilat", "גילת"), ("Merhavim", "מרחבים")],
    "netivot": [("Sderot", "שדרות"), ("Tkuma", "תקומה"), ("Sde Nitzan", "שדה ניצן")],
    "rahat": [("Lehavim", "להבים"), ("Lakiya", "לקיה"), ("Hura", "חורה")],
    "dimona": [("Yeruham", "ירוחם"), ("Mitzpe Ramon", "מצפה רמון"), ("Rotem plain", "מישור רותם")],
    "arad": [("Kuseife", "כסייפה"), ("Tel Arad", "תל ערד"), ("Dead Sea works", "מפעלי ים המלח")],
    "kiryat_gat": [("Lachish", "לכיש"), ("Shafir", "שפיר"), ("Kiryat Malakhi", "קריית מלאכי")],
    "eilat": [("Yotvata", "יטבתה"), ("Eilot", "אילות"), ("Be'er Ora", "באר אורה"), ("Arava", "ערבה")],
}

K = cos(radians(31.5))  # longitude degrees are shorter than latitude degrees at this latitude


def _xy(lat, lng):
    return lng * K, lat


def _clip(poly, a, b):
    """Keep the part of the polygon closer to point a than to point b (Sutherland–Hodgman)."""
    nx, ny = b[0] - a[0], b[1] - a[1]
    c = (b[0] ** 2 + b[1] ** 2 - a[0] ** 2 - a[1] ** 2) / 2

    def inside(p):
        return p[0] * nx + p[1] * ny <= c

    def cross(p, q):
        dp, dq = p[0] * nx + p[1] * ny - c, q[0] * nx + q[1] * ny - c
        t = dp / (dp - dq)
        return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

    out = []
    for i, cur in enumerate(poly):
        prev = poly[i - 1]
        if inside(cur):
            if not inside(prev):
                out.append(cross(prev, cur))
            out.append(cur)
        elif inside(prev):
            out.append(cross(prev, cur))
    return out


@lru_cache(maxsize=1)
def all_():
    """Every region: code, names, centre, nearby places and its polygon (lat, lng)."""
    cities = seed.geo()["cities"]
    shape = [_xy(lat, lng) for lat, lng in OUTLINE]
    out = []
    for city in cities:
        mine = _xy(city["lat"], city["lng"])
        poly = shape
        for other in cities:
            if other is not city:
                poly = _clip(poly, mine, _xy(other["lat"], other["lng"]))
        out.append({
            "code": city["code"], "en": city["en"], "he": city["he"], "lat": city["lat"], "lng": city["lng"],
            "places": PLACES.get(city["code"], []),
            "polygon": [(round(y, 4), round(x / K, 4)) for x, y in poly],
        })
    return tuple(out)


def centre(region):
    """Where the region's label goes: the middle of its area (keeps labels in the dense centre apart)."""
    pts = [(lng * K, lat) for lat, lng in region["polygon"]]
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        f = x1 * y2 - x2 * y1
        a += f
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    if abs(a) < 1e-12:
        return region["lat"], region["lng"]
    return round(cy / (3 * a), 4), round(cx / (3 * a) / K, 4)


def get(code):
    return next((r for r in all_() if r["code"] == code), None)


def of(lat, lng):
    """Region code of a point: the nearest main city."""
    if lat is None or lng is None:
        return None
    x, y = _xy(lat, lng)
    best = min(all_(), key=lambda r: (_xy(r["lat"], r["lng"])[0] - x) ** 2 + (_xy(r["lat"], r["lng"])[1] - y) ** 2)
    return best["code"]


def name(region, lang):
    return region["he"] if lang == "he" else region["en"]


def places(region, lang):
    return [he if lang == "he" else en for en, he in region["places"]]


def bounds(region):
    lats = [p[0] for p in region["polygon"]] or [region["lat"]]
    lngs = [p[1] for p in region["polygon"]] or [region["lng"]]
    return [[min(lats), min(lngs)], [max(lats), max(lngs)]]
