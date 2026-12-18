"""
Generate data_raw.csv: a simulated order log of Kaspi Magazin sellers who use Kaspi Delivery,
Feb-Jun 2025 vs Feb-Jun 2026.

REAL inputs (see sources/real_anchors.csv):
  - Kaspi Delivery seller tariffs: from 3 Feb 2025 and from 1 Jan 2026 (sources/tariffs_*.csv)
  - Kaspi sales commission excl. VAT by category: 10.9% / 6.4% / 13.5% (unchanged in 2026)
  - VAT: 12% in 2025, 16% in 2026
  - Average e-commerce order 2025 ~ 13,400 KZT (GMV per consumer 332,000 / 24.8 purchases)
  - Buyer city shares from stat.gov.kz population (Almaty, Astana, Shymkent, rest)
  - Inflation 10.3% (Jun 2026 YoY, stat.gov.kz): 2026 prices and costs = 2025 x 1.103
SIMULATED (assumptions, documented in data_note.pdf):
  - number of sellers, category mix, seller home city, price level per seller,
    cost of goods share, packaging cost, parcel weight, share of Express orders,
    order counts per seller.
The script also injects realistic mess (formats, languages, duplicates, typos) on purpose,
so that the cleaning in analysis.ipynb can be shown.

Run:  python src/generate_raw.py      ->  data_raw.csv   (seed fixed = same file every time)
"""
import numpy as np
import pandas as pd
from pathlib import Path

SEED = 2026
rng = np.random.default_rng(SEED)
ROOT = Path(__file__).resolve().parents[1]

# ---------------- real anchors ----------------
VAT = {2025: 0.12, 2026: 0.16}
INFLATION_2026 = 0.103
TARGET_AOV_2025 = 332_000 / 24.8          # ~13,387 KZT
POP = {"Almaty": 2_366_525, "Astana": 1_674_699, "Shymkent": 1_308_120}
POP_TOTAL = 20_575_979
POP["Other"] = POP_TOTAL - sum(POP.values())
BUYER_CITY_P = {k: v / POP_TOTAL for k, v in POP.items()}

# category: (share of sellers, commission excl VAT, median order KZT 2025, median weight kg, cogs share)
CATS = {
    "Electronics":          (0.20, 0.109, 15000, 1.0, 0.78),
    "Home & garden":        (0.18, 0.109,  9000, 3.0, 0.62),
    "Clothing & shoes":     (0.14, 0.109,  9500, 0.8, 0.55),
    "Beauty & health":      (0.10, 0.109,  5500, 0.5, 0.58),
    "Kids":                 (0.08, 0.109,  8000, 1.5, 0.63),
    "Auto parts":           (0.08, 0.109, 13000, 4.0, 0.66),
    "Sports & outdoor":     (0.06, 0.109, 12000, 3.0, 0.62),
    "Food & grocery":       (0.07, 0.064,  5000, 2.5, 0.74),
    "Pharmacy":             (0.03, 0.064,  4000, 0.3, 0.72),
    "Jewelry & accessories":(0.06, 0.135,  9000, 0.2, 0.48),
}
SELLER_CITY_P = {"Almaty": 0.45, "Astana": 0.25, "Shymkent": 0.10, "Other": 0.20}  # assumption
EXPRESS_SHARE_OF_SAME_CITY = 0.15                                                   # assumption

T25 = pd.read_csv(ROOT / "sources/tariffs_2025.csv")
T26 = pd.read_csv(ROOT / "sources/tariffs_2026.csv")
COL = {"City": "city_kzt", "Express": "express_kzt", "Kazakhstan": "kazakhstan_kzt"}


def tariff_excl_vat(year, value, weight, dtype):
    """Kaspi Delivery fee for the seller, KZT excl. VAT, by the real tariff table of that year."""
    if year == 2025:
        if value < 5000:
            row = T25.iloc[0]
        elif value <= 15000:
            row = T25.iloc[1]
        else:
            heavy = T25.iloc[2:]
            row = heavy[(weight > heavy.weight_min_kg) | (heavy.weight_min_kg == 0)]
            row = row[weight <= row.weight_max_kg].iloc[0]
    else:
        if value >= 10000:
            heavy = T26.iloc[4:]
            row = heavy[(weight > heavy.weight_min_kg) | (heavy.weight_min_kg == 0)]
            row = row[weight <= row.weight_max_kg].iloc[0]
        else:
            light = T26.iloc[:4]
            row = light[(value >= light.value_min_kzt) & (value < light.value_max_kzt)].iloc[0]
    return float(row[COL[dtype]])


# ---------------- sellers ----------------
N_SELLERS = 400
cat_names = list(CATS)
cat_p = np.array([CATS[c][0] for c in cat_names]); cat_p /= cat_p.sum()
sellers = pd.DataFrame({
    "seller_id": [f"S{i:04d}" for i in range(1, N_SELLERS + 1)],
    "category": rng.choice(cat_names, N_SELLERS, p=cat_p),
    "seller_city": rng.choice(list(SELLER_CITY_P), N_SELLERS, p=list(SELLER_CITY_P.values())),
})
sellers["price_level"] = [CATS[c][2] for c in sellers.category] * rng.lognormal(0, 0.45, N_SELLERS)
sellers["cogs_share"] = np.clip([CATS[c][4] for c in sellers.category] + rng.normal(0, 0.05, N_SELLERS), 0.35, 0.88)
sellers["base_orders"] = rng.integers(15, 50, N_SELLERS)

# calibrate price level so that the 2025 average order is ~13,400 KZT (real anchor)
sim = sellers.price_level.values[:, None] * rng.lognormal(0, 0.5, (N_SELLERS, 200))
sellers["price_level"] *= TARGET_AOV_2025 / sim.mean()


def random_dates(year, n):
    start = pd.Timestamp(f"{year}-02-01")
    days = (pd.Timestamp(f"{year}-06-30") - start).days + 1
    return start + pd.to_timedelta(rng.integers(0, days, n), unit="D")


rows = []
for s in sellers.itertuples():
    for year in (2025, 2026):
        n = rng.poisson(s.base_orders * (1.25 if year == 2026 else 1.0))   # Kaspi purchases grew
        infl = 1 + INFLATION_2026 if year == 2026 else 1.0
        values = np.round(s.price_level * rng.lognormal(0, 0.5, n) * infl, -1)
        values = np.maximum(values, 300)
        med_w = CATS[s.category][3]
        weights = np.round(med_w * rng.lognormal(0, 0.7, n) * (values / (s.price_level * infl)) ** 0.3, 2)
        weights = np.clip(weights, 0.05, 150)
        qty = 1 + rng.poisson(0.3, n)
        buyer_city = rng.choice(list(BUYER_CITY_P), n, p=list(BUYER_CITY_P.values()))
        dates = random_dates(year, n)
        comm_rate = CATS[s.category][1]
        for i in range(n):
            same = buyer_city[i] == s.seller_city and s.seller_city != "Other"
            if same:
                dtype = "Express" if rng.random() < EXPRESS_SHARE_OF_SAME_CITY else "City"
            else:
                dtype = "Kazakhstan"
            v = float(values[i])
            fee = tariff_excl_vat(year, v, weights[i], dtype) * (1 + VAT[year])
            commission = v * comm_rate * (1 + VAT[year])
            cogs = round(v * float(np.clip(s.cogs_share + rng.normal(0, 0.04), 0.3, 0.95)), 0)
            packaging = float(rng.integers(80, 300)) * infl
            rows.append({
                "seller_id": s.seller_id,
                "order_date": dates[i],
                "category": s.category,
                "seller_city": s.seller_city,
                "buyer_city": buyer_city[i],
                "delivery_type": dtype,
                "order_value_kzt": v,
                "items_qty": int(qty[i]),
                "weight_kg": float(weights[i]),
                "cogs_kzt": cogs,
                "packaging_kzt": round(packaging, 0),
                "commission_kzt": round(commission, 2),
                "delivery_fee_kzt": round(fee, 2),
            })

df = pd.DataFrame(rows).sample(frac=1, random_state=SEED).reset_index(drop=True)
df.insert(0, "order_id", [f"O{h:08x}" for h in rng.choice(16**8, len(df), replace=False)])

# ---------------- inject realistic mess ----------------
n = len(df)
pick = lambda share: rng.choice(n, int(n * share), replace=False)

# 1) dates in 3 formats
d = df.order_date
fmt = rng.choice(["iso", "ru", "txt"], n, p=[0.6, 0.3, 0.1])
df["order_date"] = np.where(fmt == "iso", d.dt.strftime("%Y-%m-%d"),
                   np.where(fmt == "ru", d.dt.strftime("%d.%m.%Y"), d.dt.strftime("%d %b %Y")))
# 2) category names in Russian / lower case / spaces
ru = {"Electronics": "Электроника", "Home & garden": "Дом и сад", "Clothing & shoes": "Одежда и обувь",
      "Beauty & health": "Красота и здоровье", "Kids": "Детские товары", "Auto parts": "Автозапчасти",
      "Sports & outdoor": "Спорт и туризм", "Food & grocery": "Продукты", "Pharmacy": "Аптека",
      "Jewelry & accessories": "Украшения и аксессуары"}
i = pick(0.15); df.loc[i, "category"] = df.loc[i, "category"].map(ru)
i = pick(0.05); df.loc[i, "category"] = df.loc[i, "category"].str.lower() + " "
# 3) delivery type spelled many ways
alt = {"City": ["город", "Город", "city"], "Kazakhstan": ["Казахстан", "KZ", "по Казахстану"], "Express": ["express", "Экспресс"]}
i = pick(0.2)
df.loc[i, "delivery_type"] = [rng.choice(alt[x]) for x in df.loc[i, "delivery_type"]]
# 4) cities in Russian
cru = {"Almaty": "Алматы", "Astana": "Астана", "Shymkent": "Шымкент", "Other": "другой"}
i = pick(0.1); df.loc[i, "buyer_city"] = df.loc[i, "buyer_city"].map(cru)
# 5) money as text with spaces and currency sign
df["order_value_kzt"] = df["order_value_kzt"].astype(object)
i = pick(0.08)
df.loc[i, "order_value_kzt"] = [f"{int(x):,}".replace(",", " ") + " ₸" for x in df.loc[i, "order_value_kzt"]]
# 6) weight in grams for part of rows (unit column)
df["weight_unit"] = "kg"
i = pick(0.07); df.loc[i, "weight_kg"] = (df.loc[i, "weight_kg"] * 1000).round(0); df.loc[i, "weight_unit"] = "g"
df = df.rename(columns={"weight_kg": "weight"})
# 7) missing values
for col, share in [("weight", 0.02), ("seller_city", 0.01), ("cogs_kzt", 0.012), ("packaging_kzt", 0.02)]:
    i = pick(share); df.loc[i, col] = np.nan
# 8) impossible numbers (typos)
i = pick(0.002); df.loc[i, "items_qty"] = -1
i = pick(0.002); df.loc[i, "cogs_kzt"] = df.loc[i, "cogs_kzt"] * 100           # extra zeros
i = pick(0.0015); df.loc[i, "order_value_kzt"] = 0
# 9) out-of-period rows (exported by mistake: January, before the 3 Feb 2025 tariff)
extra = df.sample(60, random_state=1).copy()
extra["order_date"] = [f"2025-01-{rng.integers(10, 31):02d}" for _ in range(60)]
extra["order_id"] = [f"O{h:08x}" for h in rng.choice(16**8, 60, replace=False)]
# 10) exact duplicate rows (double export)
dups = df.sample(int(n * 0.015), random_state=2)
df = pd.concat([df, extra, dups]).sample(frac=1, random_state=3).reset_index(drop=True)

df.to_csv(ROOT / "data_raw.csv", index=False)
print(len(df), "rows,", df.shape[1], "columns ->", ROOT / "data_raw.csv")
