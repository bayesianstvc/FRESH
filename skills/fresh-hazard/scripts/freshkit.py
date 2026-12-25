# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pandas", "openpyxl"]
# ///
"""freshkit: turns raw data into the tables FRESH reads, and checks them by the rules of FRESH.

As a command:
  python freshkit.py inspect <file or folder> ... [--out profile.json]     what is in the raw data (names, types, ranges, problems)
  python freshkit.py propose <observations.csv> [grid.csv] [--out job.json] a first job file, with every guess explained
  python freshkit.py check   <job.json>                                    would FRESH accept it; what would weaken the result
  python freshkit.py holdout <job.json> [--share 0.2] [--by place|row|block] [--seed 1]    a job that tests the accuracy on data left out

As a library, in a short script written for the data at hand:
  from freshkit import Study
  s = Study("work")                       # everything done to the data is written down in work/steps.json
  t = s.read("raw/floods.xlsx")           # any table: csv, txt, xlsx, xls, ods, dbf; finds the header, the encoding, the separator
  ...
  s.write(obs, "observations.csv")

Exit codes: 0 fine, 1 problems found, 2 wrong use. Needs numpy and pandas; geographic files also need geopandas and rasterio.
"""
from __future__ import annotations
import argparse, csv, difflib, hashlib, io, json, math, os, re, sys, unicodedata, zipfile
from pathlib import Path

import numpy as np
import pandas as pd

MISSING = {"", "NA", "NaN", "nan", "N/A", "n/a", "#N/A", "NULL", "null", "-", "--"}          # read as missing by FRESH
MORE_MISSING = MISSING | {"—", "——", "–", "/", "\\", ".", "..", "...", "…", "无", "缺", "缺失", "暂无", "未知", "none", "None", "nil", "missing", "#REF!", "#DIV/0!", "#VALUE!", "#N/A!"}
NONE = {"无", "none", "None", "nil"}
TYPES = ("occurrence", "count", "proportion", "positive")
TABLES = {".csv", ".txt", ".tsv", ".tab", ".dat", ".xlsx", ".xlsm", ".xls", ".xlsb", ".ods", ".dta", ".sav", ".parquet", ".dbf"}
LAYERS = {".shp", ".geojson", ".json", ".gpkg", ".kml", ".kmz", ".gml", ".fgb"}
RASTERS = {".tif", ".tiff", ".nc", ".asc", ".img", ".vrt", ".hdf", ".grd"}


# ---- words and numbers -----------------------------------------------------------------------------------------------
def _clean(x) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(x)).replace("\ufeff", "").replace("\u200b", "")).strip()


def _name(x) -> str:
    """A name as the user wrote it; only line breaks, doubled spaces and invisible marks go."""
    return re.sub(r"\s+", " ", str(x).replace("\ufeff", "").replace("\u200b", "")).strip()


_NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")


_WAYS = {"n": 1, "north": 1, "nord": 1, "norte": 1, "北纬": 1, "北": 1, "s": -1, "south": -1, "sud": -1, "süd": -1, "sur": -1, "南纬": -1, "南": -1,
         "e": 1, "east": 1, "est": 1, "este": 1, "ost": 1, "东经": 1, "东": 1, "w": -1, "west": -1, "ouest": -1, "oeste": -1, "西经": -1, "西": -1}
_WAY = "|".join(sorted(_WAYS, key=len, reverse=True))
_DEG, _MIN, _SEC = r"(?:°|度|degrees?|deg\.?|d)", r"(?:'|′|’|‘|`|分|minutes?|min\.?|m)", r"(?:''|′′|’’|\"|”|“|秒|seconds?|sec\.?)"
_ANGLE = re.compile(rf"^(?P<a>{_WAY})?[\s:.]*(?P<sign>[+-])?\s*(?P<d>\d+(?:\.\d+)?)\s*(?:{_DEG})?(?:(?:(?<=\d)[\s:-]+|(?<!\d)[\s:-]*)(?P<m>\d+(?:\.\d+)?)\s*(?:{_MIN})?(?:(?:(?<=\d)[\s:-]+|(?<!\d)[\s:-]*)(?P<s>\d+(?:\.\d+)?)\s*(?:{_SEC})?)?)?\s*(?P<b>{_WAY})?$")
_COMPASS = re.compile(rf"^{_DEG}?\s*(?:{_WAY}|o|[ns][ns]?[ew])\.?$", re.I)          # O is east in German and west in French and Spanish
_UNIT = re.compile(r"^(?:[%‰°℃]|°\s?[CFK]|[十百千万亿]+[A-Za-z]+[23]?|(?:sq\.?|square|cubic|cu\.?) ?[A-Za-z]+|[A-Za-z]*/?[A-Za-z]+(?:\^?-?[123²³])?(?:[/·][A-Za-z]+[23²³]?)*|[\u4e00-\u9fff/²³]+)$")
_TWO_YEARS = re.compile(r"^(?:1[89]|20|21)\d\d,(?:1[89]|20|21)\d\d$")
_BIG = {"十": 1e1, "百": 1e2, "千": 1e3, "万": 1e4, "十万": 1e5, "百万": 1e6, "千万": 1e7, "亿": 1e8, "万亿": 1e12}


def _written(x, decimal_comma: bool = False):
    """The value of a number written by a person, how it was read, and the unit that stood behind it."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return math.nan, "missing", ""
    if isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool):
        return float(x), "number", ""
    s = _clean(x).replace("−", "-").replace("﹣", "-")
    if s in MORE_MISSING:
        return math.nan, "missing", ""
    m = re.match(r"^([+-]?[\d.,]*\d\.?(?:[eE][+-]?\d+)?)\s*(.*)$", s)
    if not m:
        return math.nan, "text", ""
    n, unit, how = m.group(1), m.group(2), ""
    if _TWO_YEARS.match(n) or re.match(r"^\d+E\d+$", n):              # a list of years, or a code such as 1E05: no number
        return math.nan, "text", ""
    if decimal_comma:
        if re.match(r"^[+-]?[1-9]\d{0,2}(?:\.\d{3})+$", n):                 # 1.234 is one thousand two hundred thirty-four here
            n, how = n.replace(".", ""), "thousands separator"
        elif "," in n:
            if not re.match(r"^[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+),\d+(?:[eE][+-]?\d+)?$", n):
                return math.nan, "text", ""
            n, how = n.replace(".", "").replace(",", "."), "decimal comma"
    elif re.match(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d*)?$", n):
        n, how = n.replace(",", ""), "thousands separator"
    if not _NUMBER.match(n):
        return math.nan, "text", ""
    if not unit:
        return float(n), how or "number", ""
    if _COMPASS.match(unit):                                          # 27.47S is a latitude: without its letter it would lose its sign
        return math.nan, "text", ""
    if not _UNIT.match(unit):
        return math.nan, "text", ""
    big = None if re.match(r"^(?:千[米克瓦帕伏卡赫焦]|百帕)", unit) else re.match(r"^(十万|百万(?!帕)|千万|万亿|[十百千万亿])", unit)       # 30万 is 300,000, but 5千米 is 5 km
    if big:
        return round(float(n) * _BIG[big.group(1)], 6), "written out: " + unit, unit[big.end():].strip()
    return float(n), "unit removed: " + unit, unit


def parse_number(x, decimal_comma: bool = False):
    """A number written by a person: '1,234.5', '45 %' (45), '12.3 mm', '30万', full-width digits. Returns (value, how) or (nan, 'text')."""
    return _written(x, decimal_comma)[:2]


def parse_degrees(x, decimal_comma: bool = False):
    """Degrees written as 108.52, 108°31'32\"E, 108-31-32, 108.5 East, 东经108度31分, 22.5S. Returns the decimal degrees, or nan for everything that can be read in two ways."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return math.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    s = _clean(re.sub("[º˚]", "°", str(x))).lower().replace("−", "-").replace("–", "-")
    if decimal_comma:
        s = re.sub(r"(?<=\d),(?=\d)", ".", s)
    m = _ANGLE.match(s)
    if not m:
        return math.nan
    d, mi, se = m["d"], m["m"], m["s"]; way = m["a"] or m["b"]
    if (m["a"] and m["b"]) or (mi and "." in d) or (se and "." in mi) or any(float(v) >= 60 for v in (mi, se) if v):
        return math.nan
    v = float(d) + float(mi or 0) / 60 + float(se or 0) / 3600; most = 180 if not way or way[0] in "ewo东西" else 90
    if (way or mi) and v > most or (m["sign"] == "-" and way and _WAYS[way] > 0):
        return math.nan
    return -v if m["sign"] == "-" or (way and _WAYS[way] < 0) else v


_PEOPLES = "壮|回|苗|维吾尔|藏|彝|布依|侗|瑶|白|土家|哈尼|哈萨克|傣|黎|傈僳|佤|畲|高山|拉祜|水|东乡|纳西|景颇|柯尔克孜|土|达斡尔|仫佬|羌|布朗|撒拉|毛南|仡佬|锡伯|阿昌|普米|塔吉克|怒|乌孜别克|俄罗斯|鄂温克|德昂|保安|裕固|京|塔塔尔|独龙|鄂伦春|赫哲|门巴|珞巴|基诺|朝鲜|满|蒙古"
_AUTONOMOUS = re.compile(rf"(?:(?:{_PEOPLES})族|各族|维吾尔|蒙古|哈萨克|柯尔克孜)*(?:自治县|自治州|自治区|自治旗|特别行政区)$")


_ENDINGS = {"autonomous county": "county", "autonomous region": "region", "autonomous prefecture": "prefecture", "county": "county", "co": "county", "co.": "county", "district": "district", "province": "province",
            "prefecture": "prefecture", "municipality": "municipality", "parish": "parish", "borough": "borough", "region": "region"}


def name_parts(name):
    """A place name as its stem and its kind: 恭城瑶族自治县 -> 恭城, 县; Harris County -> harris, county. 'City' stays in the name: Kansas City is not Kansas."""
    w = _clean(name).lower(); kind = ""
    for end in _ENDINGS:
        if re.search(rf"\w\s+{re.escape(end)}$", w) or (end in ("county", "district", "province", "prefecture", "municipality", "autonomous county", "autonomous region", "autonomous prefecture") and w.endswith(end.replace(" ", "")) and len(w) > len(end) + 1):
            w = w[: -len(end if w.endswith(end) else end.replace(" ", ""))]; kind = _ENDINGS[end]; break
    s = re.sub(r"[\s·•\-_'’`.,()（）]", "", w)
    if not kind and re.search(r"[\u4e00-\u9fff]", s):
        m = re.search(r"(?:特别行政区|自治[区州县旗])$", s)
        for t in ([_AUTONOMOUS.sub("", s), s[: m.start()]] if m else [re.sub(r"(?:地区|林区|新区|矿区|[省市县区旗盟州])$", "", s)]):
            if len(t) >= 2 and t != s:
                return t, {"自治州": "州", "自治县": "县", "自治旗": "旗"}.get(m.group(0), m.group(0)) if m else s[len(t):]
    return s, kind


def key_of(name) -> str:
    """The stem of a place name, for comparison."""
    return name_parts(name)[0]


# ---- reading ---------------------------------------------------------------------------------------------------------
def _decode(raw: bytes, encoding=None):
    """The text and its encoding; what is a guess is called one."""
    if encoding:
        return raw.decode(encoding), encoding
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        pass
    # single high bytes, or a pair between two letters, are accents (Köln, Straße, 25 °C); longer runs are Chinese
    accents = chinese = common = 0
    for m in re.finditer(rb"[\x80-\xff]+", raw):
        a, n = m.start(), len(m.group(0)); round_ = raw[a - 1:a].isalpha() and raw[m.end():m.end() + 1].isalpha()
        if n == 1 or (n == 2 and round_):
            accents += 1
        else:
            chinese += 1; common += 0xB0 <= m.group(0)[0] <= 0xD7
    order = ("cp1252", "latin-1") if accents > chinese else ("gb18030", "big5", "cp1252", "latin-1")
    for enc in order:
        try:
            t = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        sure = enc == "gb18030" and common >= 0.5 * chinese
        return t, enc if sure else f"{enc} (a guess: look at the names, and give encoding= if they are wrong)"
    return raw.decode("utf-8", "replace"), "utf-8 (some characters lost)"


def _separator(text: str) -> str:
    lines = [l for l in text.splitlines()[:200] if l.strip()][:60]
    best, score = ",", -1.0
    for sep in ("\t", ",", ";", "|"):
        n = [len(r) for r in csv.reader(lines, delimiter=sep)]
        if not n or max(n) < 2:
            continue
        mode = max(set(n), key=n.count)
        s = n.count(mode) / len(n) * min(mode, 12) if mode > 1 else 0
        if s > score:
            best, score = sep, s
    if score <= 0 and lines and all(len(l.split()) > 1 for l in lines):
        return r"\s+"
    return best


def _excel(path):
    """Old and other workbooks: the reader that is installed with the tools, or whichever pandas finds."""
    try:
        import python_calamine  # noqa: F401
        return pd.read_excel(path, sheet_name=None, header=None, dtype=object, engine="calamine")
    except ImportError:
        return pd.read_excel(path, sheet_name=None, header=None, dtype=object)


def _raw_rows(path: Path, sheet=None, encoding=None):
    """Every table as rows of cells, before any idea of a header. Yields (label, rows, how)."""
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        import openpyxl
        book = openpyxl.load_workbook(path, data_only=True)
        for ws in book.worksheets:
            if sheet is not None and sheet not in (ws.title, book.worksheets.index(ws)):
                continue
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            merged = copied = 0
            for rng in ws.merged_cells.ranges:                      # a merged cell stands for every cell it covers
                v = ws.cell(rng.min_row, rng.min_col).value; copied += rng.max_row > rng.min_row and _written(v)[1] not in ("missing", "text")
                for r in range(rng.min_row, rng.max_row + 1):
                    for c in range(rng.min_col, rng.max_col + 1):
                        if r <= len(rows) and c <= len(rows[r - 1]):
                            rows[r - 1][c - 1] = v
                merged += 1
            yield ws.title, rows, {"kind": "sheet", "merged_cells": merged, "hidden": ws.sheet_state != "visible"} | ({"merged_numbers": f"{copied} numbers stood once for several rows and are now in each of them: if they are sums, they must not be used row by row"} if copied else {})
        return
    if ext in (".xls", ".ods", ".xlsb"):
        for name, d in _excel(path).items():
            if sheet is None or sheet == name:
                yield name, d.where(d.notna(), None).values.tolist(), {"kind": "sheet"}
        return
    text, enc = _decode(path.read_bytes(), encoding)
    sep = _separator(text)
    rows = [l.split() for l in text.splitlines() if l.strip()] if sep == r"\s+" else [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=sep)]
    yield path.name, rows, {"kind": "text", "encoding": enc, "separator": {"\t": "tab", r"\s+": "spaces"}.get(sep, sep)}


def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or _clean(v) == ""


def _as_number(v):
    """(value, unit) of a cell that holds a number, None for a word, () for a word that means missing."""
    q = _written(v); q = q if q[1] not in ("text", "missing") or q[1] == "missing" else _written(v, True)
    return () if q[1] == "missing" else None if q[1] == "text" else (q[0], q[2])


def _shape(v):
    """What a word looks like: County12 and County7 are alike, 平乐县 and 田东县 too."""
    s = re.sub(r"\d+", "9", _clean(v)); return s if "9" in s else s[-1:] if re.search(r"[\u4e00-\u9fff]$", s) and len(s) > 1 else None


def _names_of(rows, h, read=_as_number):
    """Does the row name the columns under it? True or False from the columns of numbers, None when there is no such column: words over words tell nothing."""
    under = [r for r in rows[h + 1:h + 40] if any(not _blank(v) for v in r)]; over = named = years = 0; rest = []; words = int(bool(rows[h]) and _blank(rows[h][0])); alike = 0; known = False          # an empty corner stands over the names of the rows
    year = lambda v: 1500 <= v <= 2200 and v == int(v); month = lambda v: 150001 <= v <= 220012 and v == int(v) and 1 <= v % 100 <= 12
    for j, v in enumerate(rows[h]):
        if _blank(v): continue
        me = read(v); c = [read(r[j]) for r in under if j < len(r) and not _blank(r[j])]; c = [q for q in c if q != ()]; num = [q for q in c if q]
        if me is None and (any(ROLE[q].search(_clean(v)) for q in ("name", "id", "lon", "lat", "year", "date")) or re.fullmatch(r"fips|geoid|gid|zip|site|station|place|location|unit|县|市|区|[县市区站地]名|站点|测站|地点|单位|单元|地区|城市|区县|县区|县市区?|市县区?|省份?|国家|流域|河流|[站县地]?[号码]|[编代序]号|编码|states?|province|region|country|basin|watershed|river|县[（(].{1,6}[）)]", _clean(v), re.I)): known = True
        if me is None and c and len(num) < 0.5 * len(c): words += 1; s = _shape(v); alike += s is not None and np.mean([_shape(r[j]) == s for r in under if j < len(r) and not _blank(r[j])]) >= 0.5
        if not c or len(num) < 0.8 * len(c) or me == (): continue
        over += 1
        if me is None: named += 1; continue                   # a word over numbers is a name
        x, u = me; share = lambda f: np.mean([f(q) for q in num])
        if (year(x) and share(lambda q: year(q[0])) < 0.5) or (month(x) and share(lambda q: month(q[0])) < 0.5) or (u and share(lambda q: q[1] == u) < 0.5): named += 1          # 2020 over counts, 24h over amounts
        else: rest.append(x); years += year(x) or month(x)
    if not over: return None
    step = {round(q - p, 9) for p, q in zip(rest, rest[1:])}; whole = all(q == int(q) for q in rest)
    steady = len(step) == 1 and step != {0} and len(rest) > 2; codes = len(rest) > 4 and all(s > 0 for s in step) and max(rest) < 256 or known and len(rest) > 2 and (all(s > 0 for s in step) or all(s < 0 for s in step))
    if whole and (steady or codes) and ((words or named) and not alike or step == {1} and len(rest) > 3): named += len(rest)          # classes 10, 20, 30 beside words that are no data
    elif years and (known or years == len(rest) > 1 and step in ({1}, {-1}) and words and not alike): named += years          # "county, 2020" or "basin, 2019, 2020" over 1,800 mm of rain
    return named >= 0.5 * over


def _find_header(rows):
    """The row that names the columns, or None when the first full row looks like the data under it."""
    width = max((sum(not _blank(v) for v in r) for r in rows[:200]), default=0); seen = []; known = {}
    def read(v):                                                # every cell is read once
        q = (type(v), v)
        if q not in known: known[q] = _as_number(v)
        return known[q]
    for i, r in enumerate(rows[:25]):
        n = sum(not _blank(v) for v in r); n += bool(r) and _blank(r[0]) and any(q and not _blank(q[0]) for q in rows[i + 1:i + 40])          # the corner is often left empty
        kinds = len({_clean(v) for v in r if not _blank(v)})                     # a merged title says the same in every cell
        if n >= max(min(2, width), 0.5 * width) and (width == 1 or kinds >= max(2, n / 2)): seen.append((i, n / max(width, 1), _names_of(rows, i, read)))
    unit_line = lambda i: any(re.match(r"[（(]?\s*(?:计量)?(?:单位|units?)\s*[:：]", _clean(v), re.I) for v in rows[i] if not _blank(v))
    seen = [q for q in seen if not unit_line(q[0])] or seen                      # "单位：万元" beside a title
    digit = lambda i: [bool(re.match(r"\d", _clean(r[0]))) for r in rows[i:i + 40] if r and not _blank(r[0])]
    turn = lambda q: not any(digit(0)[:q[0] + 1]) and np.mean(digit(q[0] + 1) or [0]) >= 0.8 and all(read(v) is None for v in rows[q[0]] if not _blank(v))          # lines "station, 57957" above "date, rain" over dates
    sure = [q for q in seen if q[2] and (turn(q) or not any(p[2] is False and p[1] >= q[1] for p in seen if p[0] < q[0]))]          # under a full row of data no row is a header any more
    top = max((q[1] for q in sure), default=0); sure = [q for q in sure if q[1] >= 0.75 * top]
    if sure: return next(q[0] for q in seen if q[0] == sure[0][0] or q[2] is None and q[1] >= sure[0][1] and all(not (m := read(v)) or 1500 <= m[0] <= 2200 for v in rows[q[0]] if not _blank(v)))          # a row of words just as full, further up, comes first
    if any(q[2] is False for q in seen[:3]): return None
    top = max((q[1] for q in seen), default=0); return next((q[0] for q in seen if q[1] >= 0.6 * top), 0)


def _years_in(names):
    return [n for n in names if re.fullmatch(r"(1[89]|20|21)\d\d", _clean(n)) or re.search(r"(?<!\d)(1[89]|20)\d\d(?!\d)", _clean(n))]


def _table(rows, header=None):
    asked = header
    rows = [r for r in rows if any(not _blank(v) for v in r)]
    if not rows:
        return pd.DataFrame(), {"header_row": None}
    if header is None:
        h = _find_header(rows); header = False if h is None else h; guess = header is False
    else: guess = False
    heads = [] if header is False else [header] if isinstance(header, int) else list(header); first = max(heads) + 1 if heads else 0
    names = []
    width = max(len(r) for r in rows)
    for j in range(width):
        part = []
        for i in heads:
            v = rows[i][j] if j < len(rows[i]) else None
            if not _blank(v):
                w = _name(int(v) if isinstance(v, float) and v.is_integer() else v)
                if w not in part:
                    part.append(w)
        names.append("_".join(part))
    body = [list(r) + [None] * (width - len(r)) for r in rows[first:]]
    d = pd.DataFrame(body, columns=range(width), dtype=object)
    keep = [j for j in range(width) if names[j] or d[j].map(lambda v: not _blank(v)).any()]
    d = d[keep]; names = [names[j] or f"column_{j + 1}" for j in keep]
    seen, out, renamed = {}, [], []
    for n in names:
        seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
        if seen[n] > 1:
            renamed.append(out[-1])
    d.columns = out
    above = rows[:min(heads)] if heads else []; full = [i + 1 for i, r in enumerate(above) if sum(not _blank(v) for v in r) >= max(2, sum(not _blank(v) for v in rows[heads[0]]))]
    info = {"header_row": "none" + (": the first row looks like the data; if it holds the names, give header=0" if guess else "") if not heads else [i + 1 for i in heads] if len(heads) > 1 else heads[0] + 1, "lines_above_header": [" ".join(_clean(v) for v in r if not _blank(v))[:120] for r in above],
            "rows_above_header_as_full_as_it": full,
            "repeated_names_numbered": renamed}
    plain = [n for n in names if re.fullmatch(r"\d+(\.\d+)?", n) and not re.fullmatch(r"(1[5-9]|2[01])\d\d", n)]
    if asked is None and len(plain) > 1: info["names_that_are_plain_numbers"] = ", ".join(plain[:6]) + ": if this row is data, give header=False"
    return d, info


def _marks(col):
    """What the commas and points of one column tell: (decimal comma, decimal point, 8,512 could be either, 8.512 could be either). A column of words or lists tells nothing."""
    c = p = oc = od = n = bad = 0
    for v in col:
        if not isinstance(v, str) or _blank(v) or _clean(v) in MORE_MISSING:
            continue
        n += 1; m = re.match(r"^[+-]?([\d.,]*\d)(?:[eE][+-]?\d+)?\s*(.*)$", _clean(v))
        if not m or _TWO_YEARS.match(m.group(1)) or (m.group(2) and not _UNIT.match(m.group(2))):
            bad += 1; continue
        q = m.group(1); has = lambda r: bool(re.fullmatch(r, q))
        if has(r"0,\d+|\d+,(?:\d{1,2}|\d{4,})|\d{4,},\d+|\d{1,3}(?:\.\d{3})+,\d+|\d{1,3}(?:\.\d{3}){2,}"): c += 1
        elif has(r"0\.\d+|\d+\.(?:\d{1,2}|\d{4,})|\d{4,}\.\d+|\d{1,3}(?:,\d{3})+\.\d+|\d{1,3}(?:,\d{3}){2,}"): p += 1
        elif has(r"[1-9]\d{0,2},\d{3}"): oc += 1
        elif has(r"[1-9]\d{0,2}\.\d{3}"): od += 1
        elif not has(r"\d+|\.\d+|\d+\."): bad += 1
    return (0, 0, 0, 0) if bad > 0.3 * n else (c, p, oc, od)


def _bare(res):
    """Numbers without a unit beside others with one: [] when their size fits the unit of the others (1,640 mm and 1820), else their places."""
    with_ = [abs(v) for v, w, u in res if u and v]; bare = [i for i, (v, w, u) in enumerate(res) if v and not u and w not in ("missing", "text")]
    if not with_ or not bare: return [], 0
    alike = all(min(with_) / 2 <= abs(res[i][0]) <= max(with_) * 2 for i in bare)
    return ([], len(bare)) if alike and len({u for _, _, u in res if u}) == 1 else (bare, 0)


_SAME = [("km2", "km²", "平方公里", "平方千米", "sqkm"), ("m", "米"), ("km", "公里", "千米"), ("mm", "毫米"), ("cm", "厘米"), ("℃", "°c", "度", "摄氏度"), ("%", "％"), ("ha", "公顷", "hm2", "hm²"), ("千公顷", "kha", "千hm2", "千hm²"), ("元", "yuan", "cny"), ("万元",), ("人", "persons", "people"), ("万人",), ("亩",), ("万亩",), ("次", "times"), ("户",), ("°", "deg", "degrees"), ("h", "小时"), ("d", "天", "日", "days")]


def _header_unit(name, how):
    """The unit in brackets of a header against the unit written into the cells: a text when they differ."""
    m = re.search(r"[(（\[]([^()（）\[\]]{1,12})[)）\]]\s*(?:_\d+)?$", _clean(name)); cells = {re.sub(r"^(written out|unit removed): ", "", w).strip() for w in how if re.match(r"written out: |unit removed: ", w)}
    if not m or not cells: return None
    which = lambda u: next((i for i, q in enumerate(_SAME) if u.lower().replace(" ", "") in q), None); own = which(m.group(1)); other = sorted(u for u in cells if which(u) != own and u.lower() != m.group(1).strip().lower())
    if own is None: return None                                   # (2020年) is no unit
    return f"the header says {m.group(1).strip()}, the cells say {', '.join(other[:3])}: convert before the column is used beside others" if other else None


def _typed(d: pd.DataFrame, decimal_comma=False, separator=None):
    """Columns of numbers become numbers when every filled cell is one; what had to be removed for that is reported. Each column says for itself whether its comma marks decimals."""
    notes = {}; marks = {c: _marks(d[c]) for c in d.columns if not pd.api.types.is_numeric_dtype(d[c])}; degrees = {c for c in d.columns if ROLE["lon"].search(str(c)) or ROLE["lat"].search(str(c))}
    commas = any(m[0] and not m[1] for m in marks.values()); points = any(m[1] and not m[0] or (m[3] and c in degrees) for c, m in marks.items())
    for c in list(d.columns):
        col = d[c]
        if pd.api.types.is_numeric_dtype(col) or pd.api.types.is_datetime64_any_dtype(col):
            continue
        k = marks[c]; plain = [v for v in col if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and not _blank(v)]; whole = any(float(v).is_integer() for v in plain) or any(isinstance(v, str) and re.fullmatch(r"[1-9]\d{0,2}", _clean(v)) for v in col); comma = bool(decimal_comma or (k[0] and not k[1])); open_ = not (decimal_comma or k[0] or k[1])
        doubt = "8,512" if open_ and k[2] and (commas or c in degrees or (separator == ";" and not points) or any(not float(v).is_integer() for v in plain)) else "8.512" if open_ and k[3] and c not in degrees and (whole or not points and (commas or separator == ";")) else ""
        res = [_written(v, comma) if not hasattr(v, "year") else (math.nan, "text", "") for v in col]; units = sorted({u for _, _, u in res if u}); bare, taken = _bare(res); res = [r[:2] for r in res]
        how = {}
        for _, w in res:
            how[w] = how.get(w, 0) + 1
        filled = len(res) - how.get("missing", 0); words = {}
        for v, (_, w) in zip(col, res):
            if w == "missing" and isinstance(v, str) and re.search(r"[^\W\d_]", _clean(v)) and _clean(v) not in MISSING: words[_clean(v)] = words.get(_clean(v), 0) + 1
        code = any(isinstance(v, str) and re.match(r"^0\d", v.strip()) for v in col)
        why = f"written in different units ({', '.join(units + (['no unit'] if bare else []))}): Study.numbers(d, '{c}', units={{...}}) turns them into one" if len(units) + bool(bare) > 1 else \
              f"{doubt} may be 8512 or 8.512 here: Study.numbers(d, '{c}') takes the comma for thousands and the point for decimals, with decimal_comma=True the other way round" if doubt else ""
        if why and filled and not how.get("text"):
            d[c] = [None if w == "missing" else _clean(v) for v, (_, w) in zip(col, res)]; notes[c] = {"left_as_text": why}
        elif filled and not how.get("text") and not code:
            d[c] = np.array([v for v, _ in res], dtype=float)
            extra = {k: n for k, n in how.items() if k not in ("number", "missing")} | ({f"no unit, taken as {units[0]}": taken} if taken else {})
            if extra:
                notes[c] = {"read_as_numbers_after": extra}
        else:
            good = how.get("number", 0) + sum(n for k, n in how.items() if k.startswith(("unit", "written", "thous", "decimal"))); none = NONE if good < 0.7 * max(filled, 1) else set()          # among words "none" is an answer (有/无), among numbers a gap
            d[c] = [None if _blank(v) or (isinstance(v, str) and _clean(v) in MORE_MISSING - none) else (v if hasattr(v, "year") else _clean(v)) for v in col]; words = {q: n for q, n in words.items() if q not in none}
            if filled and good / filled >= 0.7 and not code:
                bad = [(i, _clean(v)) for i, (v, (_, w)) in enumerate(zip(col, res)) if w == "text"]
                notes[c] = {"numbers_except": [{"row": i + 1, "value": v[:40]} for i, v in bad[:8]], "how_many": len(bad)}
        if (q := _header_unit(c, how)): notes.setdefault(c, {})["unit_differs_from_the_header"] = q
        if words and how.get("missing") != len(res): notes.setdefault(c, {})["words_read_as_missing"] = words          # "none" may well mean 0
    return d, notes


def read_table(path, sheet=None, header=None, decimal_comma=False, encoding=None):
    """One table of a file as a DataFrame plus a description of how it was read. The largest sheet when none is named."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".parquet":
        return pd.read_parquet(path), {"kind": "parquet"}
    if ext == ".dta":
        return pd.read_stata(path), {"kind": "dta"}
    if ext == ".sav":
        return pd.read_spss(path), {"kind": "sav"}
    if ext == ".dbf":
        import geopandas as gpd
        g = gpd.read_file(path); return pd.DataFrame(g.drop(columns="geometry", errors="ignore")), {"kind": "dbf"}
    got = [(name, rows, how) for name, rows, how in _raw_rows(path, sheet, encoding)]
    if not got:
        raise ValueError(f"{path.name} has no sheet {sheet!r}")
    name, rows, how = max(got, key=lambda g: sum(any(not _blank(v) for v in r) for r in g[1]) * max((len(r) for r in g[1]), default=0))
    d, info = _table(rows, header)
    d, notes = _typed(d, decimal_comma, how.get("separator"))
    return d, {**how, "sheet": name if how["kind"] == "sheet" else None, "sheets": [g[0] for g in got], **info, "columns_noted": notes}


# ---- what a column may be --------------------------------------------------------------------------------------------
_W = lambda *w: re.compile(r"^(?:" + "|".join(w) + r")(?:$|[^a-z])", re.I)
ROLE = {
    "lon": re.compile(r"^(?:lon|lng|longitude|东经|x_?lon|centroid_?lon(?:gitude)?)(?:$|[^a-z])|^(?:lon|long)[^a-z]+(?:n|s|e|w|x|y|cent(?:er|re|roid)?|mid|point|pt)$|^long(?:$|[^a-z]+$|[^a-z]+(?:deg|dd|dec|wgs|gcj|bd))|经度", re.I),
    "lat": re.compile(r"^(?:latitude|北纬|y_?lat|centroid_?lat(?:itude)?)(?:$|[^a-z])|^lat[^a-z]+(?:n|s|e|w|x|y|cent(?:er|re|roid)?|mid|point|pt)$|^lat(?:$|[^a-z]+$|[^a-z]+(?:deg|dd|dec|wgs|gcj|bd|centroid))|纬度", re.I),
    "x": _W("x", "easting", "east", "x坐标", "横坐标", "point_x", "xcoord", "utm_?x", "utm_?e"),
    "y": _W("y", "northing", "north", "y坐标", "纵坐标", "point_y", "ycoord", "utm_?y", "utm_?n"),
    "year": re.compile(r"^(year|yr|年份|年度|年)$|(?:^|_)(year|年份)$", re.I),
    "date": re.compile(r"date|日期|时间|发生时间|^time$", re.I),
    "area": re.compile(r"(?:^|_)area(?:$|_|[^a-z])|面积|^shape_area$|km2|km²", re.I),
    "id": re.compile(r"(?:^|_)(id|code|fid|objectid|gid|adcode|pac|no)$|代码|编码|编号|区划", re.I),
    "name": re.compile(r"name|名称|^(省|市|县|区|乡镇|地区|county|city|district|province|region)$", re.I),
    "response": re.compile(r"flood|landslide|event|occur|count(?!y|r)|damage|loss|casualt|burn|fire|heat|drought|hazard|disaster|death|affected|灾|洪|涝|滑坡|泥石流|火|旱|次数|频次|发生|受灾|损失|死亡|面积占比", re.I),
}


NOT_THE_UNIT = re.compile(r"受灾|成灾|绝收|灾|淹|过火|烧|滑坡|损|作物|播种|耕地|林地|建筑|flood|inundat|burn|fire|slide|affected|damag|loss|crop|sown|farm|forest|built|water|水域|水体|roof|floor", re.I)


def place_column(d):
    """The column that names the places: of several (province, city, county) the one with most names."""
    text = [c for c in d.columns if ROLE["name"].search(str(c)) and not pd.api.types.is_numeric_dtype(d[c])]; some = text or [c for c in d.columns if ROLE["name"].search(str(c)) or ROLE["id"].search(str(c))]
    return max(some, key=lambda c: d[c].nunique()) if some else None


def _kinds(z: pd.Series):
    v = z.dropna().astype(float)
    if not len(v):
        return []
    whole = bool((v == v.round()).all())
    out = []
    if set(v.unique()) == {0.0, 1.0}:
        out.append("occurrence")
    if whole and (v >= 0).all() and v.max() > 1:
        out.append("count")
    if (v >= 0).all() and (v <= 1).all() and not out:
        out.append("proportion")
    if (v > 0).all() and not whole:
        out.append("positive")
    return out


def describe(d: pd.DataFrame, examples=3):
    rows = []
    for c in d.columns:
        z = d[c]; r = {"name": str(c), "missing": int(z.isna().sum()), "distinct": int(z.nunique(dropna=True))}
        roles = [k for k, p in ROLE.items() if p.search(str(c))]
        if pd.api.types.is_numeric_dtype(z) and z.notna().any():
            v = z.dropna().astype(float); r |= {"type": "number"}; private = not examples and ("id" in roles or (v.abs().min() >= 1e6 and (v == v.round()).all()))          # numbers of persons, telephones, cards
            if not private:
                r |= {"min": float(v.min()), "median": float(v.median()), "max": float(v.max())}
            k = _kinds(z)
            if k:
                r["could_answer"] = k
            if "lon" in roles and v.abs().max() > 180 or "lat" in roles and v.abs().max() > 90:
                r["note"] = "not degrees of longitude or latitude as named"
        elif pd.api.types.is_datetime64_any_dtype(z) or z.dropna().map(lambda v: hasattr(v, "year")).all() and z.notna().any():
            y = z.dropna().map(lambda v: v.year); r |= {"type": "date", "first_year": int(y.min()), "last_year": int(y.max())}
        else:
            r["type"] = "text"
            deg = z.dropna().astype(str).head(200).map(parse_degrees)
            if z.notna().any() and deg.notna().mean() > 0.9 and any(k in roles for k in ("lon", "lat", "x", "y")):
                r["note"] = "degrees written with minutes or letters: use Study.degrees"
            r["examples"] = [str(v)[:40] for v in z.dropna().unique()[:examples]] if examples else []
        if roles:
            r["name_suggests"] = roles
        rows.append({k: v for k, v in r.items() if not (k == "missing" and v == 0)})
    return rows


def _table_notes(d: pd.DataFrame):
    notes, cols = [], list(map(str, d.columns))
    wide = _years_in(cols)
    if len(wide) >= 3:
        notes.append(f"{len(wide)} columns are named by year ({', '.join(wide[:4])}, ...): a wide table; use Study.years_to_rows")
    dup = int(d.duplicated().sum())
    if dup:
        notes.append(f"{dup} rows are exact copies of others")
    serial = [c for c in d.columns if ROLE["id"].search(str(c)) or re.search(r"序号|备注|remark|note", str(c), re.I) or (d[c].nunique() == len(d) and len(d) > 20)]; rest = [c for c in d.columns if c not in serial]
    if rest and len(rest) < len(d.columns):
        twice = int(d.duplicated(subset=rest).sum())
        if twice > dup:
            notes.append(f"{twice} rows repeat another one in everything but {', '.join(map(str, serial))}: recorded twice?")
    for c in d.columns:
        if d[c].dtype == object or pd.api.types.is_string_dtype(d[c]):
            t = d[c].dropna().astype(str).map(_clean)
            tot = t[t.str.fullmatch(r"(合计|总计|小计|全省|全市|全国|全区|平均|total|sum|average|mean|subtotal|all)", case=False)]
            if len(tot):
                notes.append(f"{len(tot)} rows look like totals or averages in '{c}' (data rows {', '.join(str(i + 1) for i in tot.index[:6])}): leave them out with Study.drop_rows")
            raw = d[c].dropna().astype(str); same = raw.str.normalize("NFKC").str.casefold().str.replace(r"[\s_-]+", " ", regex=True).str.strip(); ways = raw.groupby(same).nunique(); odd = int((ways > 1).sum())
            if odd and same.nunique() < len(same) / 2:
                notes.append(f"{odd} words in '{c}' are written in several ways (capitals, blanks, hyphens): make them one before you group or select by them")
    lon = [c for c in d.columns if ROLE["lon"].search(str(c)) and pd.api.types.is_numeric_dtype(d[c])]; lat = [c for c in d.columns if ROLE["lat"].search(str(c)) and pd.api.types.is_numeric_dtype(d[c])]
    if lon and lat:
        a, b = d[lon[0]].dropna(), d[lat[0]].dropna()
        if len(b) and b.abs().max() > 90 and len(a) and a.abs().max() <= 90:
            notes.append(f"'{lon[0]}' and '{lat[0]}' seem to be exchanged (latitudes beyond 90)")
        zero = int(((d[lon[0]] == 0) & (d[lat[0]] == 0)).sum())
        if zero:
            notes.append(f"{zero} rows have the coordinates 0, 0: most likely missing places")
    return notes


def _plain_notes(notes):
    """Notes on columns without anything that stood in a cell: only counts."""
    out = {}
    for c, n in notes.items():
        o = out[c] = {}
        if "numbers_except" in n: o["numbers_except"] = n["how_many"] if "how_many" in n else len(n["numbers_except"])
        if "left_as_text" in n: o["left_as_text"] = "different units" if "different units" in n["left_as_text"] else "the comma or point may mark thousands or decimals"
        if "words_read_as_missing" in n: o["words_read_as_missing"] = sum(n["words_read_as_missing"].values())
        if "read_as_numbers_after" in n:
            e = {}
            for k, v in n["read_as_numbers_after"].items(): k = k.split(":")[0].split(",")[0]; e[k] = e.get(k, 0) + v
            o["read_as_numbers_after"] = e
    return out


def _quiet(info, examples):
    """Without examples nothing that stood in a cell is shown, only counts."""
    if examples:
        return info
    info = {k: v for k, v in info.items() if k != "lines_above_header"}
    if "columns_noted" in info:
        info["columns_noted"] = _plain_notes(info["columns_noted"])
    return info


def inspect(paths, examples=3):
    out = []
    files = []
    for p in map(Path, paths):
        files += sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else [p]
    for f in files:
        ext = f.suffix.lower(); item = {"file": str(f), "bytes": f.stat().st_size if f.exists() else None}
        try:
            if ext == ".zip":
                item["kind"] = "archive"; item["holds"] = zipfile.ZipFile(f).namelist()[:60]; item["note"] = "unpack it into the work folder and inspect again"
            elif ext in LAYERS and not (ext == ".json" and b'"Feature' not in f.read_bytes()[:20000]):
                import geopandas as gpd
                g = gpd.read_file(f); item |= {"kind": "map", "shapes": sorted(set(g.geom_type.dropna())), "rows": len(g), "crs": str(g.crs) if g.crs else "none stated",
                                               "extent": [round(float(v), 5) for v in g.total_bounds], "columns": describe(pd.DataFrame(g.drop(columns=g.geometry.name)), examples)}
                bad = int((~g.geometry.is_valid).sum())
                if bad:
                    item["notes"] = [f"{bad} shapes are not valid; Study.layer repairs them"]
            elif ext in RASTERS:
                import rasterio
                with rasterio.open(f) as r:
                    if r.count == 0 and r.subdatasets:
                        item |= {"kind": "raster with several variables", "variables": r.subdatasets[:20]}
                    else:
                        item |= {"kind": "raster", "bands": r.count, "size": [r.width, r.height], "cell": [abs(r.transform.a), abs(r.transform.e)], "crs": str(r.crs) if r.crs else "none stated",
                                 "extent": [round(float(v), 5) for v in r.bounds], "no_data": r.nodata, **({"stored_scale": f"value = {r.scales[0]:g} * stored + {r.offsets[0]:g}; applied by Study"} if (r.scales[0], r.offsets[0]) != (1, 0) else {}), "band_names": [b for b in r.descriptions if b][:8] + ([f"... {r.count} in all"] if r.count > 8 else [])}
            elif ext in TABLES:
                if ext in (".xlsx", ".xlsm", ".xls", ".xlsb", ".ods"):
                    item["kind"] = "workbook"; item["sheets"] = []
                    for name, rows, how in _raw_rows(f):
                        d, info = _table(rows); d, notes = _typed(d)
                        item["sheets"].append({"sheet": name, "rows": len(d), **how, **_quiet({**info, "columns_noted": notes}, examples), "columns": describe(d, examples), "notes": _table_notes(d)} if len(d.columns) else {"sheet": name, "rows": 0})
                else:
                    d, info = read_table(f); info = {k: v for k, v in _quiet(info, examples).items() if v not in (None, [], {}) and k != "sheets"}; item |= {"rows": len(d), **info, "columns": describe(d, examples), "notes": _table_notes(d)}
            elif ext in {".shx", ".prj", ".cpg", ".sbn", ".sbx", ".qpj", ".xml", ".aux"}:
                continue
            else:
                item["kind"] = "other"
        except Exception as e:                                       # one unreadable file must not hide the others
            item["error"] = f"{type(e).__name__}: {e}"
        out.append(item)
    return out


# ---- a study: helpers that write down what they do -------------------------------------------------------------------
class Study:
    """Everything done through a Study is recorded in <folder>/steps.json, for the report and for the user."""

    _open = {}                                                          # the steps of this process, by folder

    def __init__(self, folder=".", fresh=False, show=True):
        """fresh=True forgets the steps written down before. show=False prints and writes counts only, never what stood in a cell (names, words, telephone numbers)."""
        self.folder = Path(folder); self.folder.mkdir(parents=True, exist_ok=True); self.show = show
        for f in (sys.stdout, sys.stderr):                            # a console of another code page must not stop the work at a "²"
            try: f.reconfigure(encoding="utf-8", errors="replace")
            except Exception: pass
        me = Path(sys.argv[0]).name if sys.argv and sys.argv[0] not in ("", "-", "-c") else ""; self.by = "" if me.lower().startswith(("ipykernel", "ipython", "pytest", "__main__")) else me; key = str(self.folder.resolve())
        if fresh or key not in Study._open:
            try: old = [] if fresh else json.loads((self.folder / "steps.json").read_text(encoding="utf-8"))
            except (OSError, ValueError): old = []
            old = [s for s in old if isinstance(s, dict) and "step" in s]; mine = [i for i, s in enumerate(old) if self.by and s.get("by") == self.by]          # a script that runs again replaces its own steps, in their place
            at = mine[0] if mine else len(old); others = lambda q: [s for s in q if not self.by or s.get("by") != self.by]; Study._open[key] = {"before": others(old[:at]), "own": [], "after": others(old[at:])}
        self._all = Study._open[key]; self.steps = self._all["own"]

    def _facts(self, facts):
        """Without show: how many instead of which."""
        out = {}
        for k, v in facts.items():
            if k in ("taken_as", "unmatched"): v = len(v or {})
            elif k == "examples": continue
            elif k == "not_numbers": v = {c: n if isinstance(n, int) else len(n) for c, n in v.items()}
            elif k == "left_as_text": v = {c: n["left_as_text"] for c, n in _plain_notes({c: {"left_as_text": n} for c, n in v.items()}).items()}
            elif k == "without_a_unit_taken_as": v = "the unit of the others"
            elif k == "read_as_missing": v = {c: n["words_read_as_missing"] for c, n in _plain_notes({c: {"words_read_as_missing": n} for c, n in v.items()}).items()}
            elif k == "unit_factors": v = len(v or {})
            elif k == "cleaned": v = {c: n["read_as_numbers_after"] for c, n in _plain_notes({c: {"read_as_numbers_after": n} for c, n in v.items()}).items()}
            out[k] = v
        return out

    def note(self, what: str, **facts):
        """Write a step down; also for steps done without a helper."""
        facts = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in (facts if self.show else self._facts(facts)).items() if v not in (None, [], {}, "")}
        s = json.loads(json.dumps({"step": what, **facts, **({"by": self.by} if self.by else {})}, ensure_ascii=False, default=str))
        if self.by or s not in self._all["before"]: self.steps.append(s)          # typed in line by line: the same step again is the same step
        (self.folder / "steps.json").write_text(json.dumps(self._all["before"] + self.steps + self._all["after"], ensure_ascii=False, indent=1), encoding="utf-8")
        print("- " + what + ("; " + "; ".join(f"{k}: {str(v)[:160]}" for k, v in facts.items()) if facts else ""))

    def _quietly(self, work):
        """Runs a helper inside another one: only the outer step is written down."""
        note, self.note = self.note, lambda *a, **b: None
        try: return work()
        finally: self.note = note

    # -- reading
    def read(self, path, sheet=None, header=None, decimal_comma=False, encoding=None):
        d, info = read_table(path, sheet, header, decimal_comma, encoding)
        self.note(f"read {Path(path).name}" + (f", sheet {info.get('sheet')}" if info.get("sheet") else ""), rows=len(d), columns=len(d.columns), encoding=info.get("encoding"), header_row=info.get("header_row"), rows_above_header_as_full_as_it=info.get("rows_above_header_as_full_as_it"), read_as_missing={k: v["words_read_as_missing"] for k, v in info.get("columns_noted", {}).items() if "words_read_as_missing" in v}, merged_numbers=info.get("merged_numbers"),
                  cleaned={k: v["read_as_numbers_after"] for k, v in info.get("columns_noted", {}).items() if "read_as_numbers_after" in v},
                  not_numbers={k: v["numbers_except"] for k, v in info.get("columns_noted", {}).items() if "numbers_except" in v}, left_as_text={k: v["left_as_text"] for k, v in info.get("columns_noted", {}).items() if "left_as_text" in v}, unit_differs_from_the_header={k: v["unit_differs_from_the_header"] for k, v in info.get("columns_noted", {}).items() if "unit_differs_from_the_header" in v})
        return d

    def layer(self, path, crs=None):
        """A map layer in longitude and latitude (WGS 84), with invalid shapes repaired."""
        import geopandas as gpd
        g = gpd.read_file(path)
        if g.crs is None:
            if crs is None:
                b = g.total_bounds
                if not (abs(b[0]) <= 180 and abs(b[2]) <= 180 and abs(b[1]) <= 90 and abs(b[3]) <= 90):
                    raise ValueError(f"{Path(path).name} states no coordinate system and is not in degrees: give crs=")
                crs = 4326
            g = g.set_crs(crs)
        was = (f"EPSG:{g.crs.to_epsg()}" if g.crs.to_epsg() else g.crs.name if g.crs.name not in ("unknown", "") else "a projection of its own"); g = g.to_crs(4326); bad = ~g.geometry.is_valid; g.loc[bad, g.geometry.name] = g.geometry[bad].make_valid()
        self.note(f"read the map {Path(path).name}", shapes=len(g), crs=was, repaired=int(bad.sum())); g.attrs["file"] = Path(path).name; return g

    # -- cleaning
    def numbers(self, d, columns, force=False, units=None, decimal_comma=False):
        """Turn columns into numbers. Cells that are not numbers stop the work unless force=True (they become missing, and are counted). units={"m": 1, "km": 1000} brings values written in several units to one."""
        d = d.copy()
        for c in [columns] if isinstance(columns, str) else columns:
            w = [_written(v, decimal_comma) for v in d[c]]; found = sorted({u for _, h, u in w if u}); bare, taken = _bare(w)
            if units:
                odd = [u for u in found if u not in units]
                if odd: raise ValueError(f"'{c}' is also written in {odd if self.show else str(len(odd)) + ' other units'}: name them in units=")
                if bare and "" not in units: raise ValueError(f"'{c}' has {len(bare)} numbers without a unit (first in data row {bare[0] + 1}): say what they are in units=, for example units={{'': 1, ...}}")
                w = [(v * units[u or ("" if "" in units else found[0] if taken else "")] if v and h not in ("missing", "text") and (u or taken or "" in units) else v, h, u) for v, h, u in w]
            elif len(found) + bool(bare) > 1: raise ValueError(f"'{c}' is written in several units ({', '.join(found + (['no unit'] if bare else [])) if self.show else len(found) + bool(bare)}): give units= with the factor of each, for example units={{{repr(found[0]) if self.show else "'km'"}: 1, {repr(found[1] if len(found) > 1 else '') if self.show else "'m'"}: 1000}}")
            r = [(v if h != "text" and h != "missing" else math.nan, h) for v, h, _ in w]; bad = [(i + 1, str(d[c].iloc[i])[:40]) for i, (_, w) in enumerate(r) if w == "text"]
            if bad and not force:
                raise ValueError(f"'{c}' has {len(bad)} cells that are not numbers" + (f", first {bad[:5]}" if self.show else f", first in data rows {[i for i, _ in bad[:5]]}") + "; correct them, or use force=True to treat them as missing")
            d[c] = [v for v, _ in r]; self.note(f"'{c}' read as numbers", unit_factors=units, without_a_unit_taken_as=f"{found[0]} ({taken})" if taken and "" not in (units or {}) else None, made_missing=len(bad), examples=bad[:5])
        return d

    def degrees(self, d, columns, decimal_comma=False):
        """Degrees, minutes, letters and words become decimal degrees. What can be read in two ways (78.4 O, 47,31) is left empty and counted."""
        d = d.copy()
        for c in [columns] if isinstance(columns, str) else columns:
            v = d[c].map(lambda q: parse_degrees(q, decimal_comma)); m = v.isna() & ~d[c].map(_blank); d[c], old = v.astype(float), d[c]; self.note(f"'{c}' turned into decimal degrees", not_understood=int(m.sum()), examples=[(i + 1, str(q)[:40]) for i, q in zip(np.flatnonzero(m)[:5], old[m])], range=f"{v.min():.5g} to {v.max():.5g}" if v.notna().any() else "none")
        return d

    def exchange(self, d, a, b):
        d = d.copy(); d[a], d[b] = d[b].copy(), d[a].copy(); self.note(f"'{a}' and '{b}' were exchanged and are put right"); return d

    def rename(self, d, names: dict):
        miss = [k for k in names if k not in d.columns]
        if miss:
            raise KeyError(f"no such columns: {miss}")
        self.note("columns renamed", names=names); return d.rename(columns=names)

    def drop_rows(self, d, mask, why: str):
        mask = np.array([False if m is None or m is pd.NA or m != m else bool(m) for m in mask]); self.note(f"left out: {why}", rows=int(mask.sum()), kept=int((~mask).sum())); return d.loc[~mask].reset_index(drop=True)

    def drop_copies(self, d, keys=None):
        m = d.duplicated(subset=keys); return self.drop_rows(d, m, "repeated rows" + (f" of {keys}" if keys else ""))

    def year_of(self, d, column, to="year"):
        """The year of a column of dates (2015-07-03, 2015/7/3, 20150703, 2015年7月, a date of a spreadsheet)."""
        serial = []
        def one(v):
            if v is None or (isinstance(v, float) and math.isnan(v)):
                return math.nan
            if hasattr(v, "year"):
                return float(v.year)
            s = _clean(int(v) if isinstance(v, (float, np.floating)) and float(v).is_integer() else v)
            if re.fullmatch(r"\d{5}(\.\d+)?", s) and 22000 <= float(s) < 73051 or re.fullmatch(r"\d{5}\.\d+", s) and 15000 < float(s) < 22000:          # days since 1900, as a spreadsheet keeps its dates
                serial.append(s); return float((pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(float(s)))).year)
            if re.match(r"\d{8}[ T]\d", s): s = s[:8]
            if re.fullmatch(r"\d{8}", s):                                # 20150703, or 03072015 where that is the only way to read it
                ok = lambda y, a, b: 1800 <= int(y) < 2200 and 1 <= int(a) <= 12 and 1 <= int(b) <= 31
                return float(s[:4]) if ok(s[:4], s[4:6], s[6:]) or re.fullmatch(r"(?:1[89]|20|21)\d\d(?:0[0-9]|1[0-2])00", s) else float(s[4:]) if ok(s[4:], s[2:4], s[:2]) or ok(s[4:], s[:2], s[2:4]) else math.nan
            m = re.match(r"^(1[89]\d\d|20\d\d|21\d\d)(?:(?!\d{1,3}$)|(?=(?:0[1-9]|1[0-2])$))", s) or re.search(r"(?<!\d)(1[89]\d\d|20\d\d)(?!\d)", s)
            return float(m.group(1)) if m else math.nan
        d = d.copy(); d[to] = d[column].map(one); self.note(f"year taken from '{column}'", without_a_year=int(d[to].isna().sum()), day_numbers_of_a_spreadsheet=len(serial), years=f"{d[to].min():.0f} to {d[to].max():.0f}" if d[to].notna().any() else "none"); return d

    def years_to_rows(self, d, keys, value=None, pattern=None, year="year"):
        """A wide table (one column per year) becomes one row per place and year. Columns like rain_2001 and temp_2001 become the columns rain and temp."""
        groups = {}; keys = [keys] if isinstance(keys, str) else list(keys); left = []
        for c in d.columns:
            if c in keys:
                continue
            m = re.search(pattern or r"(?<!\d)((?:1[89]|20|21)\d\d)(?!\d)", _clean(c))
            if m:
                stem = re.sub(r"[_\s\-.年]+$|^[_\s\-.年]+", "", _clean(c).replace(m.group(1), "", 1)) or (value or "value"); g = groups.setdefault(stem, {}); y = int(m.group(1))
                if y in g: raise ValueError(f"'{g[y]}' and '{c}' are both '{stem}' of {y}: leave one out or rename it")
                g[y] = c
            else: left.append(str(c))
        if not groups:
            raise ValueError("no columns are named by year")
        years = sorted({y for g in groups.values() for y in g}); parts = []
        for y in years:
            p = d[list(keys)].copy(); p[year] = y
            for stem, g in groups.items():
                p[stem] = d[g[y]].values if y in g else np.nan
            parts.append(p)
        out = pd.concat(parts, ignore_index=True); self.note("one column per year turned into one row per year", columns={k: f"{min(g)} to {max(g)} ({len(g)})" for k, g in groups.items()}, columns_left_out=left, rows=len(out)); return out

    # -- matching
    def match(self, left, right, left_on, right_on, take=None, fuzzy=False, need_all=False):
        """Join by a key. Exact first, then place names that differ only in writing or where one list leaves out the ending (融水 and 融水苗族自治县).
        A city is never taken for a county of the same name; what is left is listed with its nearest name and stays open (unless fuzzy=True)."""
        same = right[right_on].map(lambda v: None if _blank(v) else re.sub(r"\.0$", "", str(v).strip())); same = same.duplicated(keep=False) & same.notna()          # also names that differ by a space only
        if same.any():
            dup = right.loc[same, right_on].astype(str).unique()[:6]
            raise ValueError(f"'{right_on}' is not unique in the second table ({', '.join(dup) if self.show else len(dup)} ...): join by a code, or by more than the name (counties of different cities share names)")
        right = right.reset_index(drop=True); R = {re.sub(r"\.0$", "", str(k).strip()): i for i, k in zip(right.index, right[right_on]) if not _blank(k)}; stems = {}
        for k in R:
            stem, kind = name_parts(k); stems.setdefault(stem, []).append((kind, k))
        idx, how, open_, taken = [], {"exact": 0, "by reduced name": 0, "by nearest name": 0}, {}, {}
        for v in left[left_on]:
            s = re.sub(r"\.0$", "", str(v).strip()) if not _blank(v) else ""
            if s in R:
                idx.append(R[s]); how["exact"] += 1; continue
            stem, kind = name_parts(s) if s else ("", ""); same = stems.get(stem, []) if s else []; c = [k for q, k in same if q == kind] or [k for q, k in same if not q or not kind]
            town = [k for _, k in stems.get(stem + "city", [])] + [k for k in R if k.startswith(s) and "族" in k and k not in c and k not in [q for _, q in same]] if s and not kind else []          # Baltimore may be the county or the city when the list has both
            if len(c) == 1 and not town:
                idx.append(R[c[0]]); how["by reduced name"] += 1; taken[s] = c[0]; continue
            near = ([k for _, k in same] + town)[:3] or difflib.get_close_matches(s, list(R), n=1, cutoff=0.6)
            if fuzzy and len(near) == 1:
                idx.append(R[near[0]]); how["by nearest name"] += 1; taken[s] = near[0]; continue
            idx.append(None); open_[s] = ("one of " if len(near) > 1 else "") + ", ".join(near) + "?" if near else ""
        got = pd.Series(idx, index=left.index, dtype=object); n = int(got.isna().sum())
        self.note(f"matched '{left_on}' to '{right_on}'", rows=len(left), **{k.replace(" ", "_"): v for k, v in how.items() if v}, taken_as=taken, unmatched_rows=n, unmatched=open_,
                  unused_in_second=int(len(set(R.values()) - set(got.dropna()))))
        if n and need_all:
            raise ValueError(f"{n} rows have no match" + (f": {list(open_.items())[:10]}" if self.show else ""))
        cols = [c for c in (take or right.columns) if c != right_on or right_on not in left.columns]; out = left.copy()
        for c in cols:
            new = c if c not in out.columns else c + "_2"; vals = right[c]; out[new] = [vals.loc[i] if i is not None and i == i else None for i in idx]
            if pd.api.types.is_numeric_dtype(vals):
                out[new] = pd.to_numeric(out[new])
        return out

    # -- places and areas (geopandas, rasterio)
    def _equal_area(self, g):
        b = g.total_bounds; return g.to_crs(f"+proj=laea +lat_0={(b[1] + b[3]) / 2} +lon_0={(b[0] + b[2]) / 2} +datum=WGS84 +units=m")

    def points(self, d, x, y, crs=4326):
        import geopandas as gpd
        g = gpd.GeoDataFrame(d.copy(), geometry=gpd.points_from_xy(d[x], d[y]), crs=crs).to_crs(4326); return g

    @staticmethod
    def _numbers_of(units, new=False):
        """The numbers of the units, by which rows and units find each other: their own column unit_no, which stays with them when units are sorted or left out."""
        if "unit_no" in units.columns:
            n = pd.to_numeric(units["unit_no"], errors="coerce")
            if n.notna().all() and n.is_unique and (n == n.round()).all(): return n.astype(int).to_numpy()
            if not new: raise ValueError("the units do not have a number each (column unit_no is repeated or empty, as after joining two layers): run Study.unit_facts on the whole layer first")
        elif not new: raise ValueError("the units have no column unit_no: run Study.unit_facts on the whole layer first, and use its result everywhere")
        return np.arange(1, len(units) + 1)

    def unit_facts(self, units, area="area_km2", lon="lon", lat="lat"):
        """The area of every unit (km2, equal-area projection) and a point inside it."""
        u = units.copy(); u["unit_no"] = self._numbers_of(u, new=True); u[area] = self._equal_area(u).area / 1e6; p = u.geometry.representative_point(); u[lon] = p.x.round(6); u[lat] = p.y.round(6)
        self.note("area and an inside point of every unit", units=len(u), area_km2=f"{u[area].min():.4g} to {u[area].max():.4g}"); return u

    def count_in(self, units, points, year=None, years=None, name="events", occurred=None):
        """Events counted per unit (and year). With years, one row per unit and year, zeros included. occurred='flood' adds a 0/1 column."""
        import geopandas as gpd
        if year is not None: points, more = self._years_of(points, year, years)
        else: more = {}
        points = points.reset_index(drop=True); u = units.reset_index(drop=True); j = gpd.sjoin(points, u[[u.geometry.name]], how="left", predicate="intersects"); j = j[~j.index.duplicated()]; out_side = int(j["index_right"].isna().sum()); j = j.dropna(subset=["index_right"])
        if year is None:
            r = u.copy(); r[name] = j.groupby("index_right").size().reindex(r.index, fill_value=0).astype(int)
        else:
            ys = list(years) if years is not None else list(range(int(points[year].min()), int(points[year].max()) + 1)); n = j.groupby([j["index_right"].astype(int), j[year].astype(int)]).size()
            r = u.loc[u.index.repeat(len(ys))].copy(); r["_u"] = r.index; r["year"] = np.tile(ys, len(u)); r[name] = [int(n.get((a, b), 0)) for a, b in zip(r["_u"], r["year"])]; r = r.drop(columns="_u").reset_index(drop=True)
        if occurred:
            r[occurred] = (r[name] > 0).astype(int)
        no = self._numbers_of(u, new="unit_no" not in u.columns); r["unit_no"] = no if year is None else np.repeat(no, len(ys))
        self.note("events counted in the units", events=len(points) + sum(more.values()), **more, outside_all_units=out_side, counted=int(r[name].sum()), rows=len(r), with_events=int((r[name] > 0).sum())); return r

    @staticmethod
    def _years_of(events, year, years):
        """The events with a year of the period, and how many were left out for want of one."""
        y = pd.to_numeric(events[year], errors="coerce"); ok = y.isin(list(years)) if years is not None else y.notna(); return events[ok], {"without_a_year": int(y.isna().sum()), "outside_the_years": int((~ok & y.notna()).sum())}

    def count_rows(self, units, events, key="unit_no", year=None, years=None, name="events", occurred=None):
        """As count_in, for events that name their unit instead of a place: match them to the units first, taking 'unit_no' along."""
        if key not in units.columns: raise ValueError(f"the units have no column '{key}'" + (": run Study.unit_facts on the whole layer first" if key == "unit_no" else ""))
        if units[key].isna().any() or units[key].duplicated().any(): raise ValueError(f"'{key}' does not name every unit once" + (": run Study.unit_facts on the whole layer again" if key == "unit_no" else ""))
        code = lambda s: s.map(lambda v: re.sub(r"\.0+$", "", _clean(f"{v:.0f}" if isinstance(v, (float, np.floating)) and v == round(v) else v)))
        n_all, none = len(events), int(events[key].isna().sum()); e = events[events[key].notna()].copy(); e["_k"] = code(e[key]); more = {}; ids = code(units[key]); lost = ~e["_k"].isin(set(ids))
        if len(e) and lost.all(): raise ValueError(f"no event names a unit of the list: '{key}' of the events and of the units do not hold the same codes" + (f" (for example {e['_k'].iloc[0]} and {ids.iloc[0]})" if self.show else ""))
        if lost.any(): more_ = {"in_units_not_in_the_list": int(lost.sum())} | ({"unknown_units": ", ".join(e.loc[lost, "_k"].unique()[:8])} if self.show else {})
        else: more_ = {}
        if year is not None: e, more = self._years_of(e, year, years)
        more = {**more, **more_}; u = units.reset_index(drop=True); no = u[key]; kk = code(no)
        if year is None: r = u.copy(); n = e.groupby("_k").size(); r["unit_no"] = no; r[name] = kk.map(n).fillna(0).astype(int)
        else:
            ys = list(years) if years is not None else list(range(int(e[year].min()), int(e[year].max()) + 1)); n = e.groupby([e["_k"], e[year].astype(int)]).size(); r = u.loc[u.index.repeat(len(ys))].copy(); r["unit_no"] = no.loc[r.index].to_numpy(); r["year"] = np.tile(ys, len(u)); r[name] = [int(n.get((a, b), 0)) for a, b in zip(kk.loc[r.index], r["year"])]; r = r.reset_index(drop=True)
        if occurred: r[occurred] = (r[name] > 0).astype(int)
        self.note("events counted in the units they name", events=n_all, without_a_unit=none, **more, counted=int(r[name].sum()), rows=len(r), with_events=int((r[name] > 0).sum())); return r

    @staticmethod
    def _stored(r, band):
        """The scale and offset a raster file states for a band: value = scale * stored + offset."""
        return float(r.scales[band - 1]), float(r.offsets[band - 1])

    def zonal(self, units, raster, band=1, scale=1.0, stat="mean", fine=8):
        """A raster summarized over every unit, each cell weighted by the share of it inside the unit. stat: mean, sum, min, max, std or share (of cells equal to value: stat=('share', value))."""
        import rasterio
        from rasterio.features import rasterize
        from rasterio.windows import Window
        out = []
        with rasterio.open(raster) as r:
            g = units.to_crs(r.crs) if r.crs else units; by, plus = self._stored(r, band) if isinstance(stat, str) else (1.0, 0.0)          # classes are compared as they are stored
            for geom in g.geometry:
                if geom is None or geom.is_empty:
                    out.append(math.nan); continue
                q = [~r.transform * p for p in ((geom.bounds[i], geom.bounds[j]) for i in (0, 2) for j in (1, 3))]; c0, r0 = math.floor(min(p[0] for p in q) + 1e-9), math.floor(min(p[1] for p in q) + 1e-9)
                c1, r1 = max(math.ceil(max(p[0] for p in q) - 1e-9), c0 + 1), max(math.ceil(max(p[1] for p in q) - 1e-9), r0 + 1); x0, x1, y0, y1 = max(c0, 0), min(c1, r.width), max(r0, 0), min(r1, r.height)
                if x0 >= x1 or y0 >= y1:
                    out.append(math.nan); continue
                a = np.full((r1 - r0, c1 - c0), np.nan); a[y0 - r0:y1 - r0, x0 - c0:x1 - c0] = np.ma.filled(r.read(band, window=Window(x0, y0, x1 - x0, y1 - y0), masked=True).astype("float64"), np.nan)          # outside the raster there is no value
                k = max(1, min(fine, int(4000 / max(a.shape)) or 1)); t = r.transform * rasterio.Affine.translation(c0, r0) * rasterio.Affine.scale(1 / k, 1 / k)
                m = rasterize([geom], out_shape=(a.shape[0] * k, a.shape[1] * k), transform=t, fill=0, default_value=1, dtype="uint8", all_touched=False)
                share = m.reshape(a.shape[0], k, a.shape[1], k).mean(axis=(1, 3))
                if share.sum() == 0:                                  # a unit far smaller than a cell takes the cell it lies in
                    p = geom.representative_point(); i, j = r.index(p.x, p.y); i -= r0; j -= c0; share[min(max(i, 0), share.shape[0] - 1), min(max(j, 0), share.shape[1] - 1)] = min(1.0, geom.area / abs(r.transform.a * r.transform.e))
                v = a; ok = np.isfinite(v) & (share > 0); s = share[ok]; v = v[ok] * by + plus
                if not len(v):
                    out.append(math.nan); continue
                if isinstance(stat, tuple):
                    out.append(float((s * (v == stat[1])).sum() / s.sum()))
                else:
                    mean = (s * v).sum() / s.sum(); out.append(float({"mean": mean, "sum": (s * v).sum(), "min": v.min(), "max": v.max(), "std": math.sqrt((s * (v - mean) ** 2).sum() / s.sum())}[stat] * scale))
        out = np.array(out); self.note(f"{Path(str(raster)).name} band {band} summarized over the units ({stat if isinstance(stat, str) else f'share of class {stat[1]}'})", stored_scale=f"{by:g}, {plus:g}" if (by, plus) != (1, 0) else None, units=len(out), without_value=int(np.isnan(out).sum()),
                                       range=f"{np.nanmin(out):.5g} to {np.nanmax(out):.5g}" if np.isfinite(out).any() else "none"); return out

    def sample(self, points, raster, band=1, scale=1.0):
        """The value of a raster at every point (the cell the point lies in)."""
        import rasterio
        with rasterio.open(raster) as r:
            g = points.to_crs(r.crs) if r.crs else points; v = np.array([s[0] for s in r.sample([(p.x, p.y) for p in g.geometry], indexes=band, masked=True)], dtype=object); by, plus = self._stored(r, band)
        v = (np.array([math.nan if np.ma.is_masked(a) else float(a) for a in v]) * by + plus) * scale; self.note(f"{Path(str(raster)).name} band {band} read at the points", stored_scale=f"{by:g}, {plus:g}" if (by, plus) != (1, 0) else None, points=len(v), without_value=int(np.isnan(v).sum()), range=f"{np.nanmin(v):.5g} to {np.nanmax(v):.5g}" if np.isfinite(v).any() else "none"); return v

    @staticmethod
    def _row_of_cell(grid, x, y):
        """The row of the grid whose cell holds every point; -1 where there is none."""
        A = grid.attrs
        if "dx" not in A: raise ValueError("the grid was not made by Study.grid (or lost its description): use Study.sample on the rasters")
        at = lambda u, v: pd.MultiIndex.from_arrays([np.floor(np.asarray(u, float) / A["dx"] + 1e-7), np.floor(np.asarray(v, float) / A["dy"] + 1e-7)]); cells = at(grid[A["lon"]], grid[A["lat"]])
        if not cells.is_unique: raise ValueError("the grid has several rows per cell (years?): take the values before the years are added, or one year at a time")
        return cells.get_indexer(at(x, y))

    def at_cells(self, points, grid, columns, lon="lon", lat="lat"):
        """Gives every point the values of the grid cell it lies in, so that the points and the map are measured with one yardstick. The grid is one of Study.grid; a point in no cell stays without a value."""
        columns = [columns] if isinstance(columns, str) else list(columns); at = (points[lon], points[lat]) if lon in points.columns and lat in points.columns else (points.geometry.x, points.geometry.y); i = self._row_of_cell(grid, *at); d = points.copy()
        if len(d) and (i < 0).all(): raise ValueError("no point lies in a cell of the grid" + (": the points are in meters (or another system), the grid is in degrees; Study.points or to_crs(4326) first" if np.nanmax(np.abs(np.asarray(at[0], float))) > 360 else ""))
        for c in columns: v = grid[c].to_numpy(); d[c] = np.where(i >= 0, v[np.maximum(i, 0)].astype(float), np.nan) if pd.api.types.is_numeric_dtype(grid[c]) else [v[q] if q >= 0 else None for q in i]
        self.note(f"{', '.join(columns)}: value of the grid cell the point lies in", points=len(d), without_value=int(d[columns].isna().any(axis=1).sum())); return d

    def terrain(self, dem, relief_km=1.0, crs=None):
        """Slope (degrees) and relief (highest minus lowest within relief_km, in m) from an elevation model in m, at its own resolution, as two GeoTIFFs in the folder of the study. dem: a file, or a list of neighbouring tiles. Returns their paths {"slope": ..., "relief": ...} for zonal, cell_means and sample: a slope is taken before it is averaged, not from averaged heights."""
        import rasterio
        from rasterio.merge import merge
        from rasterio.io import MemoryFile
        files = [dem] if isinstance(dem, (str, Path)) else list(dem); src = [rasterio.open(f) for f in files]; own = {str(r.crs) for r in src}; given = rasterio.crs.CRS.from_user_input(crs) if crs else None; crs = given or src[0].crs; parts, hold = [], []
        try:
            if given and src[0].crs and given != src[0].crs: raise ValueError(f"{Path(str(files[0])).name} states its own coordinate system ({src[0].crs}): leave crs= out")
            if len(own) > 1: raise ValueError(f"the tiles have different coordinate systems ({', '.join(sorted(own))}): bring them into one first")
            if crs is None and (max(abs(src[0].bounds.left), abs(src[0].bounds.right)) > 180.01 or max(abs(src[0].bounds.top), abs(src[0].bounds.bottom)) > 90.01): raise ValueError(f"{Path(str(files[0])).name} has no coordinate system, and its coordinates are no degrees: give crs=\"EPSG:...\"")
            for r in src: by, plus = self._stored(r, 1); parts.append((np.ma.filled(r.read(1, masked=True).astype("float64"), np.nan) * by + plus, r.transform)); parts[-1] = parts[-1] if r.transform.e < 0 or r.transform.b or r.transform.d else (parts[-1][0][::-1], rasterio.Affine(r.transform.a, 0, r.transform.c, 0, -r.transform.e, r.transform.f + r.transform.e * r.height))          # north up; every tile with its own scale and its own cells without a value: a height of 0 stays a height
            z, t = parts[0]
            if len(parts) > 1:
                for a, q in parts:
                    f = MemoryFile(); hold.append(f)
                    with f.open(driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float64", crs=crs or "EPSG:4326", transform=q, nodata=np.nan) as r: r.write(a, 1)
                tiles = [f.open() for f in hold]; z, t = merge(tiles, nodata=np.nan); z = z[0]; [r.close() for r in tiles]
        finally: [r.close() for r in src]; [f.close() for f in hold]
        if t.b or t.d: raise ValueError(f"{Path(str(files[0])).name} is turned against the north: bring it to a grid that runs north and east first")
        h, w = z.shape
        if crs is None or crs.is_geographic: lat = np.radians(t.f + t.e * (np.arange(h) + 0.5)); dy = np.full(h, abs(t.e) * 110574.0); dx = abs(t.a) * 111320.0 * np.cos(lat)
        else: m = crs.linear_units_factor[1]; dy = np.full(h, abs(t.e) * m); dx = np.full(h, abs(t.a) * m)
        if crs is not None and crs.to_epsg() == 3857: c = 1 / np.cosh((t.f + t.e * (np.arange(h) + 0.5)) / 6378137.0); dx, dy = dx * c, dy * c          # the web map stretches its cells away from the equator
        slope = np.degrees(np.arctan(np.hypot(np.gradient(z, axis=1) / dx[:, None], np.gradient(z, axis=0) / dy[:, None]))); slope[np.isnan(z)] = np.nan
        def far(v, k, axis, best):                                          # the highest (lowest) value within k cells to both sides
            p = np.pad(v, [(k, k) if q == axis else (0, 0) for q in (0, 1)], constant_values=np.nan); s = np.lib.stride_tricks.sliding_window_view(p, 2 * k + 1, axis=axis); return best.reduce(s, axis=-1)
        k1, k2 = (max(1, int(round(relief_km * 500 / q))) for q in (float(np.median(dx)), float(dy[0]))); relief = far(far(z, k1, 1, np.fmax), k2, 0, np.fmax) - far(far(z, k1, 1, np.fmin), k2, 0, np.fmin); relief[np.isnan(z)] = np.nan; out = {}
        for name, v in (("slope", slope), ("relief", relief)):
            f = self.folder / (f"{Path(files[0]).stem}-{name}" + (f"-{relief_km:g}km" if name == "relief" else "") + ".tif"); me = [str(Path(str(q)).resolve()) for q in files]; made = self._all.setdefault("made", {}); n = 2
            while made.get(str(f), me) != me: f = f.with_name(re.sub(r"(-\d+)?\.tif$", f"-{n}.tif", f.name) if n > 2 else f.stem + "-2.tif"); n += 1          # another elevation model of the same name
            made[str(f)] = me; out[name] = f
            with rasterio.open(f, "w", driver="GTiff", height=h, width=w, count=1, dtype="float32", crs=crs or "EPSG:4326", transform=t, nodata=-9999.0, compress="deflate") as r: r.write(np.where(np.isfinite(v), v, -9999.0).astype("float32"), 1)
        self.note(f"slope and relief from {Path(files[0]).name}" + (f" and {len(files) - 1} more" if len(files) > 1 else ""), cell_m=f"{float(np.median(dx)):.4g} x {float(dy[0]):.4g}", slope_degrees=f"{np.nanmin(slope):.3g} to {np.nanmax(slope):.3g}", relief_m=f"{np.nanmin(relief):.4g} to {np.nanmax(relief):.4g}", window_km=f"{(2 * k1 + 1) * float(np.median(dx)) / 1000:.2g}", look_at=(f"{int((slope > 65).sum())} cells are steeper than 65 degrees and {int((relief > 2000 * max(1.0, relief_km)).sum())} have more than {2000 * max(1.0, relief_km):,.0f} m of relief: holes or spikes in the heights? Leave such cells of the elevation model without a value first" if (slope > 65).sum() > 1e-4 * h * w or (relief > 2000 * max(1.0, relief_km)).any() else None)); return out

    def distance(self, places, features):
        """The distance from every place to the nearest line, polygon or point of a layer, in km. The layer may be as large as the world: it is cut to the surroundings, and the plane lies at the places."""
        import geopandas as gpd, shapely
        P = gpd.GeoSeries(places.geometry.values, crs=getattr(places, "crs", None) or 4326).to_crs(4326); f = features.geometry; f = (f if f.crs else f.set_crs(4326)).to_crs(4326); f = f[f.notna() & ~f.is_empty].reset_index(drop=True)
        there = np.array([g is not None and not g.is_empty and bool(np.isfinite(g.bounds).all()) for g in P]); d = np.full(len(P), np.nan); at = np.flatnonzero(there); P = P[there].reset_index(drop=True); c = P.representative_point()
        block = pd.Series(list(zip(np.floor(c.x / 5), np.floor(c.y / 5)))) if len(P) and max(np.ptp(c.x), np.ptp(c.y)) > 8 else pd.Series([(0, 0)] * len(P))          # one plane for every 5 degrees
        for _, w in block.groupby(block):
            i = w.index.to_numpy(); p = P.iloc[i]; x0, y0, x1, y1 = p.total_bounds; lon, lat = (x0 + x1) / 2, (y0 + y1) / 2; crs = f"+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m"; a = gpd.GeoDataFrame(geometry=p.values, crs=4326).to_crs(crs); left = np.arange(len(i))
            for m in (2, 6, 18, 45, 75):
                s, n = max(y0 - m, -89.9), min(y1 + m, 89.9); pole = max(abs(y0), abs(y1)) + m
                wide = 180.0 if pole > 84 and (s > 5 - lat if lat > 0 else n < -5 - lat) else min(m / max(math.cos(math.radians(min(pole, 89))), 1e-9), 150.0)          # near a pole all longitudes are near; the other side of the earth stays out
                g = []
                for turn in (0, 360, -360):                             # the longitudes beyond 180 are those on the other side of the line
                    if turn and not (x1 + wide > 180 if turn > 0 else x0 - wide < -180): continue
                    box = shapely.segmentize(shapely.box(x0 - wide - turn, s, x1 + wide - turn, n), 1.0); hit = f.iloc[f.sindex.query(box, predicate="intersects")]
                    if len(hit): q = shapely.intersection(shapely.make_valid(np.asarray(hit.values, dtype=object)), box); g += list(shapely.transform(q[~shapely.is_empty(q)], lambda z: z + [turn, 0]))
                if not g: continue
                g = gpd.GeoDataFrame(geometry=shapely.segmentize(np.array(g, dtype=object), 1.0), crs=4326).to_crs(crs)          # a long edge along a parallel bends in the plane
                q = gpd.sjoin_nearest(a.iloc[left], g, distance_col="d"); q = q.groupby(level=0)["d"].min().reindex(left).to_numpy() / 1000; near = q <= 0.8 * m * 110; d[at[i[left[near]]]] = q[near]; left = left[~near]
                if not len(left): break
        self.note("distance to the nearest feature" + (f" of {features.attrs['file']}" if features.attrs.get("file") else ""), places=len(d), without_value=int(np.isnan(d).sum()), km=f"{np.nanmin(d):.4g} to {np.nanmax(d):.4g}" if np.isfinite(d).any() else "none"); return d

    def grid(self, area, cell, unit="deg", lon="lon", lat="lat", max_cells=400000):
        """Cells of one size whose centre lies inside the area (a layer). cell in degrees, or in km (unit='km')."""
        import geopandas as gpd, shapely
        shape = area.geometry.union_all() if hasattr(area.geometry, "union_all") else area.geometry.unary_union
        if unit == "km":
            c = shape.centroid; dy = cell / 110.574; dx = cell / (111.320 * math.cos(math.radians(c.y)))
        else:
            dx = dy = float(cell)
        x0, y0, x1, y1 = shape.bounds; n = ((x1 - x0) / dx) * ((y1 - y0) / dy)
        if n > max_cells * 4:
            raise ValueError(f"about {n:,.0f} cells in the frame: choose a larger cell, or raise max_cells")
        xs = (np.arange(math.floor(x0 / dx), math.ceil(x1 / dx)) + 0.5) * dx; ys = (np.arange(math.floor(y0 / dy), math.ceil(y1 / dy)) + 0.5) * dy; X, Y = np.meshgrid(xs, ys); keep = shapely.contains_xy(shape, X.ravel(), Y.ravel())
        d = pd.DataFrame({lon: X.ravel()[keep].round(8), lat: Y.ravel()[keep].round(8)}); km2 = dx * dy * 110.574 * 111.320 * math.cos(math.radians((y0 + y1) / 2)); self.note("grid laid over the area", cells=len(d), cell=f"{cell} {unit}", cell_km2=round(km2, 4))
        d.attrs.update(cell_km2=km2, dx=dx, dy=dy, lon=lon, lat=lat); return d

    def squares(self, area, size, unit="km"):
        """Squares over the region as units, when there are none (those whose centre lies inside), with area and inside point."""
        import geopandas as gpd, shapely
        g = self.grid(area, size, unit); a, b = g.attrs["dx"] / 2, g.attrs["dy"] / 2; u = gpd.GeoDataFrame({"square": np.arange(1, len(g) + 1)}, geometry=shapely.box(g["lon"] - a, g["lat"] - b, g["lon"] + a, g["lat"] + b), crs=4326); return self.unit_facts(u)

    def random_points(self, area, n, away_from=None, km=0.0, seed=1, lon="lon", lat="lat", on=None):
        """Places without an event, spread evenly over the region, at least km away from the places given. on: a grid of Study.grid; only its rows are used (leave out the cells of water before)."""
        import shapely
        shape = area.geometry.union_all() if hasattr(area.geometry, "union_all") else area.geometry.unary_union; rng = np.random.default_rng(seed); x0, y0, x1, y1 = shape.bounds; got = []; tries = 0
        while sum(map(len, got)) < n and tries < 400:
            tries += 1; m = max(1000, 3 * n); X = rng.uniform(x0, x1, m).round(6); Y = np.degrees(np.arcsin(rng.uniform(math.sin(math.radians(y0)), math.sin(math.radians(y1)), m))).round(6); k = shapely.contains_xy(shape, X, Y); k &= True if on is None else self._row_of_cell(on, X, Y) >= 0; p = pd.DataFrame({lon: X[k].round(6), lat: Y[k].round(6)})
            if away_from is not None and km > 0 and len(p): p = p[self._quietly(lambda: self.distance(self.points(p, lon, lat), away_from)) >= km]
            got.append(p)
        d = pd.concat(got, ignore_index=True).iloc[:n]
        if len(d) < n: raise ValueError(f"only {len(d)} of {n} points fit into the region at this distance")
        f = self.folder / "places-drawn.csv"; f.write_text(pd.concat([q for q in (pd.read_csv(f) if f.is_file() else None, d.set_axis(["x", "y"], axis=1)) if q is not None]).drop_duplicates().to_csv(index=False), encoding="utf-8")          # by it the check and the report know such rows again
        self.note("random places without an event", places=len(d), at_least_km_from_events=km, seed=seed); return d.reset_index(drop=True)

    def cell_means(self, grid, raster, band=1, scale=1.0, stat="mean"):
        """The mean of a raster over every cell of a grid made by Study.grid (stat=('share', value): the share of the cell under a class)."""
        import rasterio
        from rasterio.warp import reproject, Resampling
        A = grid.attrs
        if "dx" not in A: raise ValueError("the grid was not made by Study.grid (or lost its description): use Study.sample")
        X, Y, dx, dy = grid[A["lon"]].to_numpy(float), grid[A["lat"]].to_numpy(float), A["dx"], A["dy"]; x0, y1 = X.min() - dx / 2, Y.max() + dy / 2; j = np.rint((X - x0) / dx - 0.5).astype(int); i = np.rint((y1 - Y) / dy - 0.5).astype(int)
        with rasterio.open(raster) as r:
            by, plus = self._stored(r, band) if isinstance(stat, str) else (1.0, 0.0)
            out = np.full((i.max() + 1, j.max() + 1), np.nan); src = r.read(band, masked=True).astype(float) if isinstance(stat, tuple) or not r.crs else None
            if src is not None: src = np.where(np.ma.getmaskarray(src), np.nan, (src.data == stat[1]).astype(float) if isinstance(stat, tuple) else src.data)
            reproject(rasterio.band(r, band) if src is None else src, out, src_transform=r.transform, src_crs=r.crs or "EPSG:4326", src_nodata=r.nodata if src is None else np.nan, dst_transform=rasterio.Affine(dx, 0, x0, 0, -dy, y1), dst_crs="EPSG:4326", dst_nodata=np.nan, resampling=Resampling.average)
        v = (out[i, j] * by + plus) * scale; self.note(f"{Path(str(raster)).name} band {band} averaged over the cells" + (f" (share of class {stat[1]})" if isinstance(stat, tuple) else ""), stored_scale=f"{by:g}, {plus:g}" if (by, plus) != (1, 0) else None, cells=len(v), without_value=int(np.isnan(v).sum()), range=f"{np.nanmin(v):.5g} to {np.nanmax(v):.5g}" if np.isfinite(v).any() else "none"); return v

    @staticmethod
    def _of_year(source): return source if isinstance(source, tuple) else (source, 1)

    @classmethod
    def _files(cls, rasters):
        n = sorted({Path(str(cls._of_year(v)[0])).name for v in rasters.values()}); return n[0] if len(n) == 1 else f"{n[0]} ... {n[-1]} ({len(n)})"

    def yearly(self, obs, units, rasters, name, year="year", scale=1.0, stat="mean"):
        """A factor of every year onto the rows of unit and year (made by count_in). rasters: {year: path} or {year: (path, band)}."""
        if "unit_no" not in obs.columns: raise ValueError("the rows do not say which unit they are (column unit_no of Study.count_in)")
        d = obs.copy(); d[name] = np.nan; at = pd.Series(np.arange(len(units)), index=self._numbers_of(units)).reindex(d["unit_no"]).to_numpy(float); lost = int(np.isnan(at).sum())
        if lost: raise ValueError(f"{lost} rows belong to units that are not in the layer (column unit_no): give the units the rows were made from")
        at = at.astype(int)
        for y, src in rasters.items():
            f, b = self._of_year(src); z = self._quietly(lambda: self.zonal(units, f, band=b, scale=scale, stat=stat)); m = (d[year] == y).to_numpy(); d.loc[m, name] = z[at[m]]
        self.note(f"'{name}': mean of the raster of every year over the units", years=f"{min(rasters)} to {max(rasters)}", files=self._files(rasters), without_value=int(d[name].isna().sum()), range=f"{d[name].min():.5g} to {d[name].max():.5g}"); return d

    def yearly_cells(self, grid, rasters, name, year="year", scale=1.0, stat="mean"):
        """A factor of every year onto the cells: one row per cell and year."""
        A = dict(grid.attrs); key = [A["lon"], A["lat"]]; cells = grid.drop_duplicates(key).reset_index(drop=True); cells.attrs.update(A); d = grid if year in grid.columns else self.for_years(grid, sorted(rasters), year); d = d.copy(); d[name] = np.nan; at = pd.Series(np.arange(len(cells)), index=pd.MultiIndex.from_frame(cells[key])).reindex(pd.MultiIndex.from_frame(d[key])).to_numpy()
        for y, src in rasters.items():
            f, b = self._of_year(src); z = self._quietly(lambda: self.cell_means(cells, f, band=b, scale=scale, stat=stat)); m = (d[year] == y).to_numpy(); d.loc[m, name] = z[at[m]]
        d.attrs.update(A); self.note(f"'{name}': mean of the raster of every year over the grid cells", years=f"{min(rasters)} to {max(rasters)}", without_value=int(d[name].isna().sum()), range=f"{d[name].min():.5g} to {d[name].max():.5g}"); return d

    def for_years(self, d, years, name="year"):
        """The same places once for every year (for factors that do not change in time)."""
        ys = list(years); r = d.loc[d.index.repeat(len(ys))].reset_index(drop=True); r[name] = np.tile(ys, len(d)); self.note("places repeated for every year", years=f"{min(ys)} to {max(ys)}", rows=len(r)); return r

    # -- writing
    def write(self, d, name):
        """A CSV as FRESH reads it: UTF-8, a comma, full precision, empty fields for missing values. Geometry is left out."""
        if hasattr(d, "geometry") and "geometry" in getattr(d, "columns", []):
            d = pd.DataFrame(d.drop(columns="geometry"))
        d = d.copy(); d.columns = [_name(c) for c in d.columns]
        if d.columns.duplicated().any():
            raise ValueError(f"two columns have the same name: {list(d.columns[d.columns.duplicated()])}")
        for c in d.columns:
            if pd.api.types.is_bool_dtype(d[c]):
                d[c] = d[c].astype(int)
            elif pd.api.types.is_float_dtype(d[c]):
                d[c] = d[c].replace([np.inf, -np.inf], np.nan)
                v = d[c].dropna()
                if len(v) and (v == v.round()).all() and v.abs().max() < 1e15:
                    d[c] = d[c].astype("Int64")
        f = self.folder / name; d.to_csv(f, index=False, encoding="utf-8", lineterminator="\n"); self.note(f"wrote {name}", rows=len(d), columns=list(d.columns)); return f


# ---- the rules of FRESH ----------------------------------------------------------------------------------------------
def read_as_fresh(path, least=4):
    """The table as FRESH reads it, or the reason it would be refused."""
    raw = Path(path).read_bytes(); text = None
    for enc in ("utf-8-sig", "gb18030"):
        try:
            text = raw.decode(enc); break
        except UnicodeDecodeError:
            pass
    if text is None:
        return None, "the file is neither UTF-8 nor GB18030"
    rows = [r for r in csv.reader(io.StringIO(text, newline="")) if r]
    if len(rows) < 2 or len(rows[0]) < least:
        return None, f"not a CSV file with a header and at least {least} columns"
    n = len(rows[0]); odd = [i for i, r in enumerate(rows) if len(r) != n]
    if odd:
        return None, f"line {odd[0] + 1} has {len(rows[odd[0]])} fields, the header has {n}"
    names = [c.strip() for c in rows[0]]
    if any(not c for c in names):
        return None, f"column {[i + 1 for i, c in enumerate(names) if not c]} has no name"
    twice = sorted({c for c in names if names.count(c) > 1})
    if twice:
        return None, f"two columns have the same name: {', '.join(twice)}"
    d = pd.DataFrame(rows[1:], columns=names, dtype=object)
    for c in names:
        v = d[c].str.strip(); v = v.where(~v.isin(MISSING), None); z = pd.to_numeric(v, errors="coerce")
        code = v.str.match(r"^0[0-9]").fillna(False).any()
        d[c] = np.array([math.nan if q is None else float(q) for q in v.where(v.notna(), None)]) if (z.isna() == v.isna()).all() and not code and z.notna().any() else v
    return d, None


def _km(u, v, kind, origin=None):
    u, v = np.asarray(u, float), np.asarray(v, float)
    if kind == "km":
        return u, v, origin
    if kind == "m":
        return u / 1000, v / 1000, origin
    if origin is None:
        m = math.degrees(math.atan2(np.nanmean(np.sin(np.radians(u))), np.nanmean(np.cos(np.radians(u))))); w = (u - m + 180) % 360 - 180; origin = (m + (np.nanmin(w) + np.nanmax(w)) / 2, (np.nanmin(v) + np.nanmax(v)) / 2)
    return math.cos(math.radians(origin[1])) * 111.320 * ((u - origin[0] + 180) % 360 - 180), 110.574 * (v - origin[1]), origin


def _hull(p):
    p = sorted(set(map(tuple, p)))
    if len(p) < 3:
        return p
    def half(q):
        h = []
        for a in q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (a[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (a[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(a)
        return h
    a, b = half(p), half(p[::-1]); return a[:-1] + b[:-1]


def _away(px, py, h):
    """Distance outside a convex hull (0 inside)."""
    h = np.array(h); a = h; b = np.roll(h, -1, axis=0); inside = np.ones(len(px), bool); best = np.full(len(px), np.inf)
    for (ax, ay), (bx, by) in zip(a, b):
        ex, ey = bx - ax, by - ay; inside &= ex * (py - ay) - ey * (px - ax) >= -1e-9; L = ex * ex + ey * ey; t = np.clip(((px - ax) * ex + (py - ay) * ey) / L, 0, 1) if L > 0 else 0
        best = np.minimum(best, np.hypot(px - ax - t * ex, py - ay - t * ey))
    return np.where(inside, 0.0, best)


def zeros_drawn(job, base, table=None):
    """Were the rows without an event drawn as random places? Then the predicted level ranks places and is no probability. True, False; None: nobody has said, and the rows are not those of Study.random_points."""
    said = (job.get("about") or {}).get("zeros_drawn")
    if said is not None: return said if isinstance(said, bool) else str(said).strip().lower() in ("true", "yes", "1")
    c = next((r["column"] for r in job.get("responses", []) if r.get("type") == "occurrence"), None); f = [p for p in [base / "places-drawn.csv", *base.glob("*/places-drawn.csv")] if p.is_file()]
    if c is None or table is None or not f: return None
    at = lambda d: set(zip(*(pd.to_numeric(d.iloc[:, i], errors="coerce").round(5) for i in (0, 1)))); zero = at(table.loc[pd.to_numeric(table[c], errors="coerce") == 0, [job["x"], job["y"]]]); drawn = set().union(*(at(pd.read_csv(p)) for p in f))
    return True if zero and len(zero & drawn) >= 0.5 * len(zero) else None


def check(job_file):
    """Would FRESH accept this job, and what in the data would weaken the answer. Returns a dict with errors, warnings and facts."""
    E, W, F = [], [], {}
    job_file = Path(job_file); job = json.loads(job_file.read_text(encoding="utf-8-sig")); base = job_file.parent
    done = lambda: {"ok": not E, "errors": E, "warnings": W, "facts": F}
    if job.get("builtin"):
        if job["builtin"] not in ("wenchuan", "yangtze"): E.append("builtin is wenchuan or yangtze")
        if job.get("mode") not in ("saved", "quick", "paper"): E.append("mode is saved, quick or paper")
        return done()
    known = {"table", "grid", "x", "y", "coordinates", "time", "responses", "area", "occurrence_area", "factors", "deviation", "threads", "years", "about", "holdout"}
    odd = sorted(set(job) - known)
    if odd: W.append(f"the job file has entries nobody reads: {', '.join(odd)}")
    for k in ("table", "x", "y", "coordinates", "responses", "factors"):
        if not job.get(k): E.append(f"the job file does not say: {k}")
    if E: return done()
    path = base / job["table"]
    if not path.exists(): E.append(f"the table is not there: {path}"); return done()
    d, why = read_as_fresh(path)
    if why: E.append(f"FRESH would refuse the table: {why}"); return done()
    num = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c])]; x, y, t = job["x"], job["y"], job.get("time") or None; fac = list(job["factors"]); area = job.get("area") or None; resp = job["responses"]; dev = list(job.get("deviation") or [])
    F["observations"] = len(d)
    if len(num) < 4: E.append("the table needs at least four columns of numbers")
    for role, c in [("x", x), ("y", y), ("time", t), ("area", area)] + [("response", r.get("column")) for r in resp] + [("factor", f) for f in fac]:
        if c is None: continue
        if c not in d.columns:
            near = difflib.get_close_matches(str(c), list(map(str, d.columns)), 1); E.append(f"{role}: the table has no column '{c}'" + (f" (did you mean '{near[0]}'?)" if near else ""))
        elif c not in num:
            bad = [(i + 1, v) for i, v in enumerate(d[c]) if v is not None and math.isnan(parse_number(v)[0])][:3]; E.append(f"{role}: '{c}' is not a column of numbers for FRESH" + (f"; first cells that are not: {bad}" if bad else "; its values are written with separators, units or leading zeros"))
    if not 1 <= len(resp) <= 3: E.append("one to three responses are possible")
    if len({r.get("column") for r in resp}) < len(resp): E.append("a column is chosen for two responses")
    if x == y: E.append("the two coordinates are the same column")
    if job["coordinates"] not in ("lonlat", "m", "km"): E.append("coordinates is lonlat, m or km")
    if len(set(fac)) < len(fac): E.append("a factor is listed twice")
    clash = [f for f in fac if f in {x, y, t, area, *[r.get("column") for r in resp]}]
    if clash: E.append(f"these columns already have another role and cannot be factors too: {', '.join(clash)}")
    if [v for v in dev if v not in fac]: E.append(f"year deviations need the factor itself in the model: {', '.join(v for v in dev if v not in fac)}")
    if dev and not t: E.append("year deviations need a column of years")
    if E: return done()
    u, v = d[x], d[y]
    if job["coordinates"] == "lonlat":
        bad = d.index[(u.abs() > 180) | (v.abs() > 90)]
        if len(bad): E.append(f"not longitude and latitude: data row {bad[0] + 1} has {x} = {u[bad[0]]}, {y} = {v[bad[0]]}" + (" (the two columns seem to be exchanged)" if (v.abs() > 90).any() and (u.abs() <= 90).all() else "")); return done()
        z = int(((u == 0) & (v == 0)).sum())
        if z: W.append(f"{z} rows have the coordinates 0, 0 (a place in the sea off Africa): most likely missing places")
        if u.max() - u.min() > 300: W.append(f"the longitudes run from {u.min():g} to {u.max():g}: if the region lies across the 180° meridian, places on its two sides are far apart for FRESH; add 360 to the negative longitudes and use coordinates in km or m of a projection, or analyse one side")
    elif u.abs().max() <= 180 and v.abs().max() <= 90 and job["coordinates"] == "m":
        W.append("the coordinates look like degrees but are said to be meters")
    ok = u.notna() & v.notna()
    if t:
        ok &= d[t].notna(); bad = d.index[d[t].notna() & ((d[t] - d[t].round()).abs() > 1e-8)]
        if len(bad): E.append(f"years must be whole numbers: data row {bad[0] + 1} has {d[t][bad[0]]}"); return done()
        if d[t].abs().max() > 999999: E.append("a year is not a year (more than six digits)"); return done()
        F["years"] = sorted(int(q) for q in d.loc[ok, t].unique())
        if len(F["years"]) < 2:
            (E if dev else W).append("only one year is present" + ("; year deviations need at least two" if dev else ": leave out the column of years"))
        elif F["years"][-1] - F["years"][0] > 300 or F["years"][0] < 1500: W.append(f"'{t}' runs from {F['years'][0]} to {F['years'][-1]}: is it a column of years?")
    if (~ok).sum(): W.append(f"{int((~ok).sum())} rows without coordinates{' or a year' if t else ''} are left out")
    X, Y, origin = _km(u[ok], v[ok], job["coordinates"]); places = np.unique(np.column_stack([X, Y]), axis=0); F["places"] = len(places)
    if len(places) < 3: E.append("at least three observations at different places are needed"); return done()
    s = np.linalg.svd(places - places.mean(0), compute_uv=False)
    if not s[1] > s[0] * 1e-6: E.append("the places lie on one line; they must spread in two directions"); return done()
    ext = max(np.ptp(X), np.ptp(Y)); F["extent_km"] = [round(float(np.ptp(X)), 3), round(float(np.ptp(Y)), 3)]; edge = ext / 20
    if edge / 4 < 1e-4: E.append(f"the places lie within {ext * 1000:.3g} m: check the unit of the coordinates"); return done()
    if ext > 21000: W.append(f"the places span {ext:,.0f} km: one plane does not fit such an area well")
    if area:
        a = d[area]; F["area_km2"] = [float(a.min()), float(a.median()), float(a.max())]; box = float(np.ptp(X) * np.ptp(Y)); none = int((a.isna() | (a <= 0)).sum())
        if none: W.append(f"{none} rows have no area or an area of 0 or less: left out of the responses 'occurrence' and 'count'")
        n1 = F["places"]
        if a.median() * n1 > 50 * max(box, 1e-9): W.append(f"the areas add up to far more than the region ({a.median() * n1:.3g} against {box:.3g} km2): they are probably not in km2 (square meters: divide by 1,000,000; hectares: by 100)")
        elif a.median() * n1 < box / 1e5: W.append(f"the areas are tiny against the region ({a.median() * n1:.3g} against {box:.3g} km2): are they in km2?")
    elif any(r.get("type") in ("occurrence", "count") for r in resp):
        F["note_area"] = "no column of areas: every row counts as one unit; give an area when the rows are units of unequal size"
    F["responses"] = []
    fr = d.loc[ok, fac]; full = fr.notna().all(axis=1)
    lost = {f: int(fr[f].isna().sum()) for f in fac if fr[f].isna().any()}
    if lost: W.append(f"rows without a value of a factor are left out: {lost}")
    for r in resp:
        c, k = r["column"], r.get("type"); z = d.loc[ok, c]
        if k not in TYPES: E.append(f"the type of '{c}' is occurrence, count, proportion or positive, not {k!r}"); continue
        use = z.notna() & full
        if area and k in ("occurrence", "count"): use &= d.loc[ok, area].gt(0)
        w = z[use]; m = len(w); item = {"column": c, "type": k, "rows_in_model": m, "min": float(w.min()) if m else None, "max": float(w.max()) if m else None}
        if m < 3: E.append(f"'{c}' has fewer than three complete rows"); continue
        if k == "occurrence":
            if not w.isin([0, 1]).all(): E.append(f"'{c}' must be 0 or 1 (it has {sorted(w[~w.isin([0, 1])].unique())[:4]})" + ("; for counts use type count, or make a 0/1 column" if (w >= 0).all() else ""))
            elif w.nunique() < 2: E.append(f"'{c}' has a single value ({w.iloc[0]:g}): both answers must be there" + ("; a list of events alone has no zeros: add the units or years without an event" if w.iloc[0] == 1 else ""))
            else: item["ones"] = int(w.sum())
        if k == "count":
            if (w < 0).any() or ((w - w.round()).abs() > 1e-8).any(): E.append(f"'{c}' must hold whole numbers from 0 (first that does not: {w[(w < 0) | ((w - w.round()).abs() > 1e-8)].iloc[0]:g})")
            elif w.max() > 2147483647: E.append(f"'{c}' has a count above 2,147,483,647")
            else:
                item["zeros"] = int((w == 0).sum())
                if not (w == 0).any(): W.append(f"'{c}' has no zero: are units without an event missing from the table?")
        if k == "proportion":
            if (w < 0).any() or (w > 1).any(): E.append(f"'{c}' must lie between 0 and 1" + ("; it looks like percent: divide by 100" if w.max() <= 100 and w.min() >= 0 else ""))
        if k == "positive" and (w <= 0).any(): E.append(f"'{c}' must be greater than 0 ({int((w <= 0).sum())} rows are not): zeros belong to a response 'occurrence'; leave the field empty here")
        F["responses"].append(item)
        for f in fac:
            q = fr.loc[use, f]
            if q.nunique() < 2: E.append(f"the factor '{f}' does not vary in the rows of '{c}'")
            elif c != f and w.nunique() > 2 and abs(np.corrcoef(q, w)[0, 1]) > 0.98: W.append(f"the factor '{f}' is almost the same as the response '{c}' (r = {np.corrcoef(q, w)[0, 1]:.3f}): is it another form of the response?")
    for f in fac:
        if t and pd.api.types.is_numeric_dtype(fr[f]) and fr[f].notna().sum() > 20:          # an anomaly has the same mean everywhere
            q = fr[f].groupby([d.loc[ok, x], d.loc[ok, y]]); v = float(fr[f].var())
            if v > 0 and q.ngroups >= 10 and len(fr) >= 3 * q.ngroups and q.var().mean() > 0.5 * v and float(q.mean().var()) < 0.03 * v: W.append(f"'{f}' has nearly the same mean at every place, like an anomaly: it holds no differences between places, and other factors that differ between places take their part. Use the amount itself, or add the long-term mean of the place as a second factor")
        if ROLE["id"].search(f) or f.lower() in ("lon", "lat", "x", "y", "year"): W.append(f"'{f}' looks like an identifier, a coordinate or a year, not an influencing factor")
    if len(fac) > 1:
        C = fr.corr(); pairs = [(a, b, round(float(C.loc[a, b]), 3)) for i, a in enumerate(fac) for b in fac[i + 1:] if abs(C.loc[a, b]) > 0.7]; F["correlated_factors"] = [{"a": a, "b": b, "r": r} for a, b, r in pairs]
        if pairs: W.append("strongly related factors share one effect between them, so their coefficients cannot be told apart: " + "; ".join(f"{a} and {b}, r = {r}" for a, b, r in pairs) + " (keep the one that answers the question)")
    want = job.get("years"); want = [want] if isinstance(want, (int, float)) else list(want or [])
    if want and not t: W.append("the job names years to show, but no column of years")
    elif want:
        off = [v for v in want if not (isinstance(v, (int, float)) and not isinstance(v, bool) and v == int(v) and F["years"][0] <= v <= F["years"][-1])]
        if off: E.append(f"years: {', '.join(map(str, off))} not within the years of the observations ({F['years'][0]} to {F['years'][-1]})")
    n_ = job.get("threads")
    if n_ is not None and not (isinstance(n_, int) and not isinstance(n_, bool) and n_ >= 2 and n_ % 2 == 0): E.append("threads is an even number from 2 (leave it out to let FRESH choose)")
    if job.get("occurrence_area") is not None and not (isinstance(job["occurrence_area"], (int, float)) and job["occurrence_area"] > 0): E.append("occurrence_area must be a positive number of km2")
    dup = d.loc[ok].duplicated(subset=[x, y] + ([t] if t else [])).sum()
    if dup: W.append(f"{int(dup)} rows repeat a place{' and year' if t else ''}: right for several events at one place; otherwise repeated rows")
    drawn = zeros_drawn(job, base, d) if any(r.get("type") == "occurrence" for r in resp) and not area else None
    if drawn: F["zeros_drawn"] = "the rows without an event are random places: the predicted level ranks places, it is no probability"
    elif drawn is None and not area and (not t or any(base.glob("places-drawn.csv")) or any(base.glob("*/places-drawn.csv"))) and any(r.get("type") == "occurrence" for r in resp): W.append("were the rows without an event drawn at random (points where nothing is recorded)? Say so in the job file, about: {\"zeros_drawn\": true}; the report then calls the prediction a susceptibility that ranks places. If they were observed, write false")
    # the grid of factors
    if job.get("grid"):
        gp = base / job["grid"]
        if not gp.exists(): E.append(f"the grid table is not there: {gp}"); return done()
        g, why = read_as_fresh(gp, 2)
        if why: E.append(f"FRESH would refuse the grid table: {why}"); return done()
        miss = [c for c in (x, y) if c not in g.columns]; have = [f for f in fac if f in g.columns]; G = {"rows": len(g)}; F["grid"] = G
        if miss: E.append(f"the grid table has no column {', '.join(miss)}: its coordinates need the names of the table of observations"); return done()
        if t and t not in g.columns: W.append(f"the grid table has no column '{t}': no hazard is predicted (Fine 2), only the coefficient maps"); usable = False
        else: usable = True
        if have and len(have) < len(fac) and usable: E.append(f"the grid table lacks factors of the model: {', '.join(f for f in fac if f not in have)}"); return done()
        if not have: W.append("the grid table has no factor: no hazard is predicted (Fine 2), only the coefficient maps")
        cols = [x, y] + (fac if have and usable else []) + ([t] if t and usable else []); text = [c for c in cols if not pd.api.types.is_numeric_dtype(g[c])]
        if text: E.append(f"these columns of the grid table are not numbers for FRESH: {', '.join(text)}"); return done()
        keep = g[x].notna() & g[y].notna() & (g[t].notna() if t and usable else True); q = g[keep]
        if not len(q): E.append("no row of the grid table has complete coordinates"); return done()
        sig = lambda s: s.map(lambda a: f"{a:.10g}"); twice = pd.DataFrame({"a": sig(q[x]), "b": sig(q[y]), "c": q[t] if t and usable else 0}).duplicated(keep=False)
        if twice.any(): i = list(q.index[twice][:2]); E.append(f"the grid table gives the same place{' and year' if t and usable else ''} more than once: data rows {i[0] + 1} and {i[1] + 1}"); return done()
        if job["coordinates"] == "lonlat" and ((q[x].abs() > 180).any() or (q[y].abs() > 90).any()): E.append("the grid table has coordinates that are not degrees"); return done()
        gx, gy, _ = _km(q[x], q[y], job["coordinates"], origin); off = _away(gx, gy, _hull(places)); near = off <= edge; G["cells"] = int(len(q.drop_duplicates([x, y]))); G["rows_in_area_of_observations"] = int(near.sum())
        if not near.any(): E.append("no cell of the grid lies in the area of the observations: check the coordinates and their unit"); return done()
        if near.mean() < 0.5: W.append(f"{(~near).mean():.0%} of the grid rows lie outside the area of the observations and get no value")
        ux = np.unique(q[x].round(8)); step = float(np.median(np.diff(ux))) if len(ux) > 1 else None; uy = np.unique(q[y].round(8)); stepy = float(np.median(np.diff(uy))) if len(uy) > 1 else None
        if step and stepy:
            a = step * stepy * {"lonlat": 111.320 * math.cos(math.radians(float(q[y].mean()))) * 110.574, "m": 1e-6, "km": 1.0}[job["coordinates"]]; G["cell_km2"] = round(a, 6)
            if area and any(r.get("type") == "occurrence" for r in resp):
                if job.get("occurrence_area") is None: W.append(f"occurrence_area is not given (1 km2 is used): the probability of one grid cell needs about {a:.4g} km2")
                elif not 0.5 < job["occurrence_area"] / a < 2: W.append(f"occurrence_area is {job['occurrence_area']} km2, one grid cell is about {a:.4g} km2: the map then shows the probability on another area than a cell")
        if t and usable:
            gy_ = sorted(int(v) for v in q[t].unique()); G["years"] = gy_
            if not any(F["years"][0] <= v <= F["years"][-1] for v in gy_): E.append(f"the grid covers the years {gy_[0]} to {gy_[-1]}, the observations {F['years'][0]} to {F['years'][-1]}"); return done()
            beyond = [v for v in gy_ if not F["years"][0] <= v <= F["years"][-1]]
            off = [v for v in want if v not in gy_ and v not in F["years"]]
            if off: E.append(f"years: the grid has no rows for {', '.join(map(str, off))} (it has {gy_[0]} to {gy_[-1]})")
            if beyond: W.append(f"years outside those of the observations get no value: {beyond[:8]}")
        if have and usable:
            G["factors"] = {}
            for f in fac:
                a, b = fr[f].dropna(), q.loc[near, f].dropna()
                if not len(b): E.append(f"the factor '{f}' is empty in the grid table"); continue
                out = float(((b < a.min()) | (b > a.max())).mean()); G["factors"][f] = {"missing": int(q[f].isna().sum()), "outside_range_of_observations": round(out, 4)}
                if q[f].isna().any(): W.append(f"{int(q[f].isna().sum())} grid rows have no value of '{f}' and get no prediction")
                sd = a.std() or 1
                if b.median() > a.max() + 2 * sd or b.median() < a.min() - 2 * sd: W.append(f"'{f}' has other values in the grid (median {b.median():.4g}) than in the observations ({a.min():.4g} to {a.max():.4g}): another unit or another variable?")
                elif out > 0.2: W.append(f"{out:.0%} of the grid rows have '{f}' outside the range of the observations: the prediction extrapolates there")
        G["finer_than_units"] = bool(G["cells"] > F["places"])
    else:
        F["grid"] = "none: FRESH lays out a grid itself and draws the coefficient maps (Fine 1); without a grid table with factors no hazard is predicted (Fine 2)"
    return done()


# ---- a first proposal ------------------------------------------------------------------------------------------------
def propose(table, grid=None):
    d, why = read_as_fresh(table)
    if why: raise SystemExit(f"FRESH would refuse the table: {why}")
    num = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c])]; said = []
    exact = {"lon": ("lon", "longitude", "lng", "long", "经度"), "lat": ("lat", "latitude", "纬度"), "x": ("x",), "y": ("y",)}; pick = lambda role: next((c for n in exact[role] for c in num if _clean(c).lower() == n), None) or next((c for c in num if ROLE[role].search(c)), None)
    x, y = pick("lon"), pick("lat"); kind = "lonlat"
    if not (x and y):
        x, y = pick("x"), pick("y"); kind = "m" if x and y and (d[x].abs().max() > 180 or d[y].abs().max() > 90) else "lonlat"
        if x and y: said.append(f"coordinates {x}, {y} taken as {'meters' if kind == 'm' else 'degrees'} from the size of the numbers: confirm")
    if x and y and kind == "lonlat" and not said: said.append(f"coordinates: {x} (longitude), {y} (latitude)")
    t = next((c for c in num if ROLE["year"].search(c) and d[c].dropna().between(1500, 2200).all()), None); hit = [c for c in num if ROLE["area"].search(c) and c not in (x, y, t)]; own = [c for c in hit if not NOT_THE_UNIT.search(c)]; area = next((c for c in own if re.search(r"km2|km²|平方公里|平方千米", c, re.I)), own[0] if own else None)
    if area: said.append(f"'{area}' taken as the area of the units in km2 (from {d[area].min():.4g} to {d[area].max():.4g}): confirm, also the unit")
    if set(hit) - set(own): said.append(f"not taken as the area of the units: {', '.join(c for c in hit if c not in own)}")
    ids = [c for c in num if ROLE["id"].search(c) or ROLE["name"].search(c) or (c not in (x, y, t, area) and d[c].nunique() == len(d) and (d[c].dropna() == d[c].dropna().round()).all())]; left = [c for c in num if c not in (x, y, t, area, *ids)]
    resp = [c for c in left if ROLE["response"].search(c) and _kinds(d[c])][:3] or [c for c in left if _kinds(d[c])[:1] == ["occurrence"]][:1]
    alike = [c for c in left if c not in resp and (ROLE["response"].search(c) or c in hit)]                  # damage explained by loss would explain nothing
    if alike: said.append(f"not taken as factors, because the names speak of the event itself or of an area: {', '.join(alike)}; add those that are influences")
    job = {"table": Path(table).name, "x": x, "y": y, "coordinates": kind, "responses": [{"column": c, "type": _kinds(d[c])[0]} for c in resp], "factors": [c for c in left if c not in resp and c not in alike and d[c].nunique() > 1]}
    if t and d[t].nunique() > 1: job["time"] = t
    if area: job["area"] = area
    if grid:
        job["grid"] = Path(grid).name; g, why = read_as_fresh(grid, 2)
        if why is None:
            job["factors"] = [f for f in job["factors"] if f in g.columns] or job["factors"]
            if "time" in job: job["years"] = [int(d[t].max())]
            if area and any(r["type"] == "occurrence" for r in job["responses"]) and x in g.columns and y in g.columns:
                a, b = (np.median(np.diff(np.unique(g[c].dropna().round(8)))) if g[c].nunique() > 1 else 0 for c in (x, y)); km2 = a * b * {"lonlat": 111.320 * math.cos(math.radians(float(g[y].mean()))) * 110.574, "m": 1e-6, "km": 1.0}[kind]
                if km2 > 0: job["occurrence_area"] = float(f"{km2:.3g}"); said.append(f"the probability is asked for {job['occurrence_area']} km2, the size of one grid cell")
    for k, w in (("x", "no column of longitudes or eastings found"), ("responses", "no response found"), ("factors", "no factor found")):
        if not job[k]: said.append(w)
    said += [f"response {r['column']}: {r['type']}, from its values" for r in job["responses"]] + ([f"identifiers left out: {', '.join(ids)}"] if ids else []) + (["no year deviations are set: add the factors whose effect may change from year to year under 'deviation'"] if "time" in job else [])
    return job, said


# ---- accuracy on data left out ---------------------------------------------------------------------------------------
def holdout(job_file, share=0.2, by="place", seed=1):
    """Leaves out a share of the observations and gives them to FRESH as the grid, so that it predicts them without having seen them."""
    job_file = Path(job_file); job = json.loads(job_file.read_text(encoding="utf-8-sig")); base = job_file.parent; d, why = read_as_fresh(base / job["table"])
    if why: raise SystemExit(why)
    x, y, t, fac = job["x"], job["y"], job.get("time"), job["factors"]; rng = np.random.default_rng(seed); place = d[x].map("{:.10g}".format) + "|" + d[y].map("{:.10g}".format)
    whole = d[[x, y] + ([t] if t else []) + fac].notna().all(axis=1)
    if by == "row": out = pd.Series(rng.random(len(d)) < share, index=d.index)
    elif by == "place": p = place.unique(); out = place.isin(rng.choice(p, max(1, round(share * len(p))), replace=False))
    else:                                                         # blocks: squares of about a fifth of the region, whole squares are left out
        X, Y, _ = _km(d[x], d[y], job["coordinates"]); e = max(np.nanmax(X) - np.nanmin(X), np.nanmax(Y) - np.nanmin(Y)) / 5; b = pd.Series([f"{i}_{j}" if a == a else "" for i, j, a in zip(np.floor(X / e), np.floor(Y / e), X)]); u = [q for q in b.unique() if q]; rng.shuffle(u); take, n = [], 0
        for q in u:
            if n >= share * len(d): break
            take.append(q); n += int((b == q).sum())
        out = b.isin(take)
    out &= whole; test = d[out]; key = [x, y] + ([t] if t else []); g = test[key + fac].drop_duplicates(key).reset_index(drop=True)
    name = job_file.stem + "-holdout" + ("" if by == "place" else "-" + by); d[~out].to_csv(base / f"{name}-train.csv", index=False, encoding="utf-8", lineterminator="\n"); g.to_csv(base / f"{name}-places.csv", index=False, encoding="utf-8", lineterminator="\n"); test.to_csv(base / f"{name}-truth.csv", index=False, encoding="utf-8", lineterminator="\n")
    new = {**job, "table": f"{name}-train.csv", "grid": f"{name}-places.csv", "holdout": {"truth": f"{name}-truth.csv", "by": by, "share": share, "seed": seed, "rows_left_out": int(out.sum()), "rows_used": int((~out).sum()), "of_table": hashlib.sha256((base / job["table"]).read_bytes()).hexdigest()}}
    if t: new["years"] = [int(v) for v in sorted(g[t].unique())][-1:]
    f = base / f"{name}.json"; f.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8"); return f, new["holdout"]


def _json(o, indent=1):
    """JSON for reading: a list of plain values stays on one line, a long run of years is written as a range."""
    def short(v):
        if isinstance(v, dict): return {k: short(q) for k, q in v.items()}
        if isinstance(v, list):
            if len(v) > 6 and all(isinstance(q, int) for q in v) and v == list(range(v[0], v[0] + len(v))): return f"{v[0]} to {v[-1]}, {len(v)} in a row"
            return [short(q) for q in v]
        return v
    t = json.dumps(short(o), ensure_ascii=False, indent=indent, default=str)
    t = re.sub(r"\[\s*([^\[\]{}]*?)\s*\]", lambda m: "[" + re.sub(r"\s*\n\s*", " ", m.group(1)) + "]", t)
    return re.sub(r"\{\s*([^\[\]{}]*(?:\[[^\[\]{}]*\][^\[\]{}]*)*)\s*\}", lambda m: "{" + re.sub(r"\s*\n\s*", " ", m.group(1)).strip() + "}" if len(m.group(0)) < 900 else m.group(0), t)


def _print_check(r):
    print("ACCEPTED by the rules of FRESH" if r["ok"] else "WOULD BE REFUSED")
    for k, title in (("errors", "must be corrected"), ("warnings", "look at these")):
        if r[k]: print(f"\n{title}:"); [print("  - " + e) for e in r[k]]
    print("\nfacts:"); print(_json(r["facts"]))


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding="utf-8")
        except Exception: pass
    p = argparse.ArgumentParser(prog="freshkit.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("inspect"); a.add_argument("paths", nargs="+"); a.add_argument("--out"); a.add_argument("--examples", type=int, default=3)
    a = s.add_parser("propose"); a.add_argument("table"); a.add_argument("grid", nargs="?"); a.add_argument("--out")
    a = s.add_parser("check"); a.add_argument("job"); a.add_argument("--json", action="store_true")
    a = s.add_parser("holdout"); a.add_argument("job"); a.add_argument("--share", type=float, default=0.2); a.add_argument("--by", choices=["place", "row", "block"], default="place"); a.add_argument("--seed", type=int, default=1)
    q = p.parse_args(argv)
    if q.cmd == "inspect":
        r = inspect(q.paths, q.examples); t = _json(r)
        if q.out: Path(q.out).write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8"); print(f"{len(r)} files described in {q.out}")
        else: print(t)
        return 0
    if q.cmd == "propose":
        job, said = propose(q.table, q.grid); f = Path(q.out) if q.out else Path(q.table).parent / "job.json"; f.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(job, ensure_ascii=False, indent=1)); print("\nwritten to", f, "\nguesses to confirm:"); [print("  - " + w) for w in said]; return 0
    if q.cmd == "check":
        r = check(q.job); f = Path(q.job); f.with_name(f.stem + "-check.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str)) if q.json else _print_check(r); return 0 if r["ok"] else 1
    f, h = holdout(q.job, q.share, q.by, q.seed); print("written:", f); print(json.dumps(h)); return 0


if __name__ == "__main__":
    sys.exit(main())
