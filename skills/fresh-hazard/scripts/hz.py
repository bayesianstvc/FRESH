"""Reads a window of a remote GeoTIFF without downloading the file: only the blocks it needs, several at a time.
  from hz import cog; values, transform, crs = cog(url, (west, south, east, north))      needs requests and rasterio
  from hz import rocks; layer = rocks((west, south, east, north))                        the rocks of the region, as a layer; needs geopandas too
"""
import io, math, time, requests, rasterio; from rasterio import warp, windows
from concurrent.futures import ThreadPoolExecutor
class Remote(io.RawIOBase):
    def __init__(self, url, block=2**15, threads=8):
        self.url, self.block, self.threads, self.cache, self.pos = url, block, threads, {}, 0
        self.size = int(self._get(0, 0).headers["Content-Range"].split("/")[1])
    def _get(self, a, b):
        for k in range(5):
            try: r = requests.get(self.url, headers={"Range": f"bytes={a}-{b}"}, timeout=40); r.raise_for_status(); return r
            except requests.RequestException: time.sleep(1 + k)
        raise OSError("no range response")
    def tell(self): return self.pos
    def seek(self, off, whence=0): self.pos = off + (0, self.pos, self.size)[whence]; return self.pos
    def read(self, n=-1):
        B, a, b = self.block, self.pos, self.size if n < 0 else min(self.size, self.pos + n)
        if b <= a: return b""
        ks = range(a//B, (b-1)//B + 1); need = [k for k in ks if k not in self.cache]; self.pos = b
        with ThreadPoolExecutor(self.threads) as ex:
            self.cache.update(zip(need, ex.map(lambda k: self._get(k*B, min(k*B+B, self.size)-1).content, need)))
        return b"".join(self.cache[k] for k in ks)[a-ks[0]*B:b-ks[0]*B]
def cog(url, bbox, **kw):                                   # returns masked array, transform, crs
    def opener(path, mode="rb", **_):
        if path != "remote.tif": raise FileNotFoundError(path)
        return Remote(url, **kw)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open("remote.tif", opener=opener) as r:
        w = windows.from_bounds(*warp.transform_bounds("EPSG:4326", r.crs, *bbox), r.transform).round_offsets().round_lengths()
        try: w = w.intersection(windows.Window(0, 0, r.width, r.height))          # the part of the box that this file holds
        except windows.WindowError: raise ValueError("the box lies outside this file") from None
        return r.read(1, window=w, masked=True), r.window_transform(w), r.crs
def rocks(bbox):
    """The map of rocks of a region (Macrostrat) as a layer in degrees: name, age, lith_class1, lith_type1, ref_*. attrs["scale"] says how detailed it is: large parts of Asia have only a world map."""
    import geopandas as gpd, shapely
    w, s, e, n = bbox; tx = lambda lon, z: (lon + 180) / 360 * 2**z; ty = lambda lat, z: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2**z
    best = next((z for z in range(11, 5, -1) if (tx(e, z) - tx(w, z) + 1) * (ty(s, z) - ty(n, z) + 1) <= 30), 5); world = _rocks(bbox, 5, tx, ty)
    if world is None: raise ValueError("no map of rocks for this region")
    whole = shapely.union_all(world.geometry.values).area; z, g = 5, world
    for z_ in range(best, 5, -1):                           # the finest map that covers the region
        q = _rocks(bbox, z_, tx, ty)
        if q is not None and shapely.union_all(q.geometry.values).area > 0.95 * whole: z, g = z_, q; break
    g.attrs["scale"] = "a world map at about 1:50 million: only broad belts, too coarse for slopes or points" if z == 5 else f"regional maps, tiles of zoom {z}"; return g
def _rocks(bbox, zoom, tx, ty):
    import geopandas as gpd, pandas as pd, pyogrio, shapely
    w, s, e, n = bbox; parts = []; tiles = [(x, y) for x in range(int(tx(w, zoom)), int(tx(e, zoom)) + 1) for y in range(int(ty(n, zoom)), int(ty(s, zoom)) + 1)]
    def get(q):
        for k in range(5):
            try:
                r = requests.get(f"https://tiles.macrostrat.org/carto/{zoom}/{q[0]}/{q[1]}.mvt", timeout=60)
                if r.status_code in (204, 404): return b""
                r.raise_for_status(); return r.content
            except requests.RequestException: time.sleep(1 + k)
        raise OSError("the map of rocks does not answer")
    with ThreadPoolExecutor(6) as ex: data = list(ex.map(get, tiles))
    for (x, y), b in zip(tiles, data):
        if not b or not any(l[0] == "units" for l in pyogrio.list_layers(b)): continue
        g = gpd.read_file(io.BytesIO(b), layer="units", engine="pyogrio"); g["geometry"] = shapely.intersection(shapely.make_valid(g.geometry.values), shapely.box(0, 0, 4096, 4096))          # tiles overlap a little; in a tile y runs upwards from 0 to 4096
        def deg(p, x=x, y=y): q = p.copy(); q[:, 0] = (x + p[:, 0] / 4096) / 2**zoom * 360 - 180; q[:, 1] = [math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - v / 4096) / 2**zoom)))) for v in p[:, 1]]; return q
        g["geometry"] = shapely.make_valid(shapely.transform(g.geometry.values, deg)); parts.append(g)
    if not parts: return None
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry="geometry", crs=4326); g = g[g.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])]
    keep = [c for c in ("map_id", "name", "age", "lith", "lith_class1", "lith_type1", "ref_title", "ref_authors", "ref_year") if c in g.columns]; g = g.dissolve(by="map_id", as_index=False)[keep + ["geometry"]].clip(shapely.box(*bbox)).reset_index(drop=True); return g if len(g) else None
