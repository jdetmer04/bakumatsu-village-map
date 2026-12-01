"""Styled regional render: village holdings in one province, neighbours as muted context.

Layers (bottom→top): sea + coastal glow, parchment land, holder fills (focus province), split-village hatching,
hillshade (multiply-style overlay), village / holder-block / district / province edges, castle towns, labels.
Usage: 08_render_region.py <layers.gpkg> <dem_3857.tif> <out_stem>
"""
import re, sys
import geopandas as gpd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import to_rgb
from matplotlib.patches import Patch
from rasterio.warp import Resampling, calculate_default_transform, reproject

gpkg, dem_path, out = sys.argv[1:4]
L = {n: gpd.read_file(gpkg, layer=n) for n in ["villages", "land", "unassigned_land", "provinces", "districts", "holder_blocks", "castles"]}
crs = L["villages"].crs
plt.rcParams.update({"font.family": ["Noto Serif", "Noto Serif CJK JP"], "hatch.linewidth": 0.45, "svg.fonttype": "none"})

# ---- palette (muted, parchment-friendly) -------------------------------------------------------------
INK, SEA, SEA_GLOW, LAND, CONTEXT = "#4a3b2a", "#aebfbd", "#d3dcd5", "#ece2c8", "#e4d8bb"
TYPE_COL = {"shogunal": "#a996bf", "hatamoto": "#dcae94", "religious": "#a9c09a", "gosankyo": "#e3c57e",
            "domain": "#cdbf9b", "kotai_yoriai": "#d9a3b4", "imperial": "#e8d77a", "court_noble": "#e8d77a",
            "other": "#bdb6a6", "unknown": "#bdb6a6"}
# Distinct hues for the five domains holding the most kokudaka (as largest holder) in the focus province;
# English names from data/processed/names_en.csv (16_names_en.py).
DOMAIN_HUES = ["#8fb0c9", "#86b8ad", "#b9bd7c", "#cf9aa6", "#b8956c"]
NAMES = pd.read_csv("data/processed/names_en.csv")
DOM_EN = NAMES[NAMES.kind == "domain"].set_index("ja").short
_f = L["villages"][L["villages"].focus & (L["villages"].type1 == "domain")]
DOMAIN_COL = {h: (c, DOM_EN.get(h, h)) for h, c in zip(_f.groupby("holder1").koku_total.sum().nlargest(5).index, DOMAIN_HUES)}
SPLIT_MIN = 0.15   # hatch only when the 2nd holder has >= this share of the village's kokudaka
TYPE_LABEL = {"shogunal": "Shogunal land (bakuryō)", "hatamoto": "Hatamoto fiefs", "religious": "Temple & shrine land",
              "gosankyo": "Hitotsubashi house", "domain": "Other domains"}
PROV_EN = {"武蔵": "MUSASHI", "相模": "SAGAMI", "甲斐": "KAI", "上野": "KŌZUKE", "下野": "SHIMOTSUKE",
           "下総": "SHIMŌSA", "上総": "KAZUSA", "常陸": "HITACHI", "信濃": "SHINANO", "駿河": "SURUGA", "伊豆": "IZU", "安房": "AWA"}
CASTLE_EN = NAMES[NAMES.kind == "domain"].set_index("key").short   # castle label = domain name, by 藩ID

def holder_col(holder, htype):
    if holder in DOMAIN_COL: return DOMAIN_COL[holder][0]
    return TYPE_COL.get(htype, TYPE_COL["other"]) if isinstance(htype, str) else TYPE_COL["unknown"]
def darker(c, k=0.62): return tuple(x * k for x in to_rgb(c))

v = L["villages"]; foc = v[v.focus].copy()
foc["col"] = [holder_col(h, t) for h, t in zip(foc.holder1, foc.type1)]
foc["col2"] = [darker(holder_col(h, t), 0.78) if isinstance(h, str) else None for h, t in zip(foc.holder2, foc.type2)]

# ---- frame --------------------------------------------------------------------------------------------
x0, y0, x1, y1 = foc.total_bounds; pad = 9000
x0, y0, x1, y1 = x0 - pad, y0 - pad, x1 + pad, y1 + pad * 1.6   # extra top room for title
W = 15.0; fig = plt.figure(figsize=(W, W * (y1 - y0) / (x1 - x0)))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect("equal"); ax.set_axis_off()
ax.set_facecolor(SEA); fig.patch.set_facecolor(SEA)

land = L["land"].geometry.iloc[0]
for d, a in [(4500, 0.25), (2800, 0.3), (1500, 0.4), (600, 0.55)]:          # inner coastal glow, in the sea
    gpd.GeoSeries([land.buffer(d)], crs=crs).plot(ax=ax, color=SEA_GLOW, alpha=a, linewidth=0, zorder=1)
gpd.GeoSeries([land], crs=crs).plot(ax=ax, color=CONTEXT, linewidth=0, zorder=2)
L["unassigned_land"].plot(ax=ax, color="#ddd4c0", linewidth=0, zorder=2.5)
gpd.GeoSeries([land], crs=crs).boundary.plot(ax=ax, color="#7d8e8a", linewidth=0.5, zorder=8)

# ---- holder fills + split hatching ----------------------------------------------------------------------
foc.plot(ax=ax, color=foc.col, linewidth=0, zorder=3)
split = foc[(foc.n_holders > 1) & (foc.share2.fillna(0) >= SPLIT_MIN)]
print("hatched split villages:", len(split), "of", (foc.n_holders > 1).sum(), "multi-holder units")
for c2, g in split.groupby(split.col2.astype(str)):
    g.plot(ax=ax, facecolor="none", edgecolor=g.col2.iloc[0], hatch="////", linewidth=0, zorder=3.5)

# ---- hillshade (multiply-like: dark overlay where shaded, faint light where lit) -------------------------
with rasterio.open(dem_path) as src:
    res = 40.0
    tr, w, h = calculate_default_transform(src.crs, crs, src.width, src.height, *src.bounds, resolution=res)
    dem = np.full((h, w), np.nan, "float32")
    reproject(rasterio.band(src, 1), dem, dst_transform=tr, dst_crs=crs, resampling=Resampling.bilinear)
z = np.nan_to_num(dem, nan=0.0) * 1.8
gy, gx = np.gradient(z, res)
slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
az, alt = np.radians(315), np.radians(42)
hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
hs = np.clip(hs, 0, 1); flat = np.sin(alt)
shade = np.zeros((h, w, 4)); shade[..., :3] = to_rgb("#3d2f22")
shade[..., 3] = np.clip((flat - hs) / flat, 0, 1) ** 1.15 * 0.42
shade[np.isnan(dem), 3] = 0
light = np.zeros((h, w, 4)); light[..., :3] = 1.0
light[..., 3] = np.clip((hs - flat) / (1 - flat), 0, 1) * 0.22; light[np.isnan(dem), 3] = 0
ext = (tr.c, tr.c + tr.a * w, tr.f + tr.e * h, tr.f)
for img, zo in [(shade, 4), (light, 4.1)]:
    im = ax.imshow(img, extent=ext, zorder=zo, interpolation="bilinear")
    im.set_clip_path(matplotlib.patches.PathPatch(matplotlib.path.Path.make_compound_path(
        *[matplotlib.path.Path(np.asarray(p.exterior.coords)) for p in getattr(land, "geoms", [land])]),
        transform=ax.transData))

# ---- edges ------------------------------------------------------------------------------------------------
foc.boundary.plot(ax=ax, color="white", linewidth=0.12, alpha=0.8, zorder=5)
L["holder_blocks"].boundary.plot(ax=ax, color="white", linewidth=0.7, zorder=5.2)
L["districts"].boundary.plot(ax=ax, color="#8a7656", linewidth=0.4, linestyle=(0, (3, 2)), alpha=0.55, zorder=5.4)
prov = L["provinces"]
prov.boundary.plot(ax=ax, color="#9c8a6c", linewidth=0.7, zorder=5.5)
prov[prov.国名 == "武蔵"].boundary.plot(ax=ax, color=INK, linewidth=1.5, zorder=5.6)

# ---- labels -----------------------------------------------------------------------------------------------
halo = [pe.withStroke(linewidth=2.4, foreground=LAND, alpha=0.85)]
for _, r in L["districts"].iterrows():
    p = r.geometry.representative_point()
    ax.text(p.x, p.y, r.郡名, fontsize=7.5, color="#6e5c40", ha="center", va="center", alpha=0.9, path_effects=halo, zorder=9)
for _, r in prov[prov.国名 != "武蔵"].iterrows():
    g = r.geometry.intersection(gpd.GeoSeries.from_xy([x0, x1], [y0, y1]).union_all().envelope.buffer(-6000))
    if g.is_empty or g.area < 2e8 or r.国名 not in PROV_EN: continue
    p = g.representative_point()
    if (p.x - x0) / (x1 - x0) < 0.42 and (p.y - y0) / (y1 - y0) > 0.86: continue   # under the title block
    print("province label", r.国名)
    ax.text(p.x, p.y, " ".join(PROV_EN[r.国名]), fontsize=11, color="#6b5a40", ha="center", va="center", zorder=9,
            path_effects=[pe.withStroke(linewidth=3, foreground=CONTEXT, alpha=0.9)])

holders_1868 = set(pd.read_csv("data/interim/holders.csv").holder_id)
cs = L["castles"][L["castles"].藩ID.isin(holders_1868)]
cs = cs[(cs.geometry.x > x0) & (cs.geometry.x < x1) & (cs.geometry.y > y0) & (cs.geometry.y < y1)]
TITLE_BOX = (0.315, 0.895)   # right / bottom edge (axes fraction) of the title cartouche; castles under it are skipped
fx, fy = (cs.geometry.x - x0) / (x1 - x0), (cs.geometry.y - y0) / (y1 - y0)
cs = cs[~((fx < TITLE_BOX[0]) & (fy > TITLE_BOX[1] - 0.02))]
ax.scatter(cs.geometry.x, cs.geometry.y, s=26, marker="s", facecolor="white", edgecolor=INK, linewidth=1.0, zorder=10)
lords = pd.read_csv("data/interim/han_lords.csv").set_index("holder_id")
STATUS_JA = {"fudai": "譜代", "tozama": "外様", "shinpan": "親藩"}
for _, r in cs.iterrows():
    ax.text(r.geometry.x + 1300, r.geometry.y + 900, CASTLE_EN.get(r.藩ID, r.藩名), fontsize=8.5, color=INK,
            fontweight="bold", path_effects=halo, zorder=10)
    lo = lords.loc[r.藩ID] if r.藩ID in lords.index else None
    if lo is not None and lo.parse in ("ok", "reviewed", "reviewed_partial") and isinstance(lo.house, str):
        # castle holder: house · status · 表高, omitting whatever the sources leave unknown
        bits = [re.sub(r'〔[^〕]*〕|（再[^）]*）|\(再[^)]*\)', '', lo.house), STATUS_JA.get(lo.status, ""),
                f"{lo.omotedaka / 1e4:g}万石" if pd.notna(lo.omotedaka) else ""]
        sub = " · ".join(b for b in bits if b)
        ax.text(r.geometry.x + 1300, r.geometry.y - 1300, sub, fontsize=6.3, color="#5c4c38", path_effects=halo, zorder=10)
ex, ey = gpd.GeoSeries.from_xy([139.7528], [35.6852], crs="EPSG:6668").to_crs(crs).iloc[0].coords[0]   # Edo Castle
ax.scatter([ex], [ey], s=90, marker="*", color=INK, zorder=10)
ax.text(ex + 1800, ey, "E D O", fontsize=13, color=INK, fontweight="bold", va="center", path_effects=halo, zorder=10)

# ---- title, legend, credit -----------------------------------------------------------------------------------
from matplotlib.patches import FancyBboxPatch   # title cartouche sits above labels so nothing collides with it
ax.add_patch(FancyBboxPatch((0.018, 0.905), TITLE_BOX[0] - 0.018, 0.085, transform=ax.transAxes, boxstyle="round,pad=0.006,rounding_size=0.006",
                            facecolor=LAND, edgecolor="#9c8a6c", linewidth=0.8, alpha=0.93, zorder=12))
ax.text(0.03, 0.975, "M U S A S H I", transform=ax.transAxes, fontsize=30, color=INK, va="top", fontweight="bold", zorder=13)
ax.text(0.03, 0.925, "武蔵国 · who held each village at the start of Keiō 4 (1868)", transform=ax.transAxes, fontsize=10.5, color=INK, va="top", zorder=13)
items = [Patch(facecolor=c, edgecolor="none", label=f"{en} domain") for _, (c, en) in DOMAIN_COL.items()]
items += [Patch(facecolor=TYPE_COL[t], edgecolor="none", label=lab) for t, lab in TYPE_LABEL.items()]
items += [Patch(facecolor="#dddddd", edgecolor="#777777", hatch="////", linewidth=0, label=f"Split village (相給): hatch = 2nd holder (≥{SPLIT_MIN:.0%})"),
          Patch(facecolor="#ddd4c0", edgecolor="none", label="No village record (mostly modern reclamation)")]
lg = ax.legend(handles=items, loc="lower right", bbox_to_anchor=(0.995, 0.045), frameon=True, fontsize=8.5, title="Largest holder by kokudaka", title_fontsize=9.5,
               borderpad=0.9, labelspacing=0.55, handlelength=2.2, handleheight=1.3)
lg.set_zorder(20); lg.get_frame().set_facecolor(LAND); lg.get_frame().set_edgecolor("#9c8a6c"); lg.get_frame().set_alpha(0.95)
credit = ("Village extents approximated from 2015 MAFF agricultural-settlement boundaries; rivers and coasts are modern.  "
          "Data: 『幕末期近世村領域データセット』（CODH作成）「幕末期近世村領域データ」（本田謙一氏）を加工 · 国立歴史民俗博物館「旧高旧領取調帳DB」 · "
          "農林水産省 農業集落境界データ(2015)を加工 · 『藩IDデータセット』『藩代表点データセット』(CODH) · 国土地理院 標高タイル.  "
          "Village outlines CC BY-SA 4.0; holders and kokudaka non-commercial use only (Rekihaku database rules)")
credit = credit.replace("modern.  ", "modern.\n").replace("タイル.  ", "タイル.\n").replace("を加工 · 国立", "を加工\n国立").replace("を加工 · 『藩", "を加工\n『藩")
ax.text(0.012, 0.008, credit, transform=ax.transAxes, fontsize=6, color="#5c4c38", va="bottom", linespacing=1.5)

fig.savefig(out + ".png", dpi=220, facecolor=SEA)
fig.savefig(out + ".svg", facecolor=SEA)
print("saved", out)
