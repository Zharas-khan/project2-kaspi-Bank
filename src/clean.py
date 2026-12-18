"""
Cleaning: data_raw.csv -> data_clean.csv. Every step is printed with the number of rows it touched.
Run:  python src/clean.py
The same code is shown step by step in analysis.ipynb.
"""
import re
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = []


def log(step, n):
    LOG.append((step, n))
    print(f"{step:<70} {n:>7,}")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    log("0. Raw rows", len(df))

    # 1. exact duplicate rows (double export)
    d = df.duplicated().sum()
    df = df.drop_duplicates().reset_index(drop=True)
    log("1. Exact duplicate rows removed", d)
    assert df.order_id.is_unique, "order_id must be unique after removing exact duplicates"

    # 2. dates: three formats -> one datetime
    s = df.order_date.astype(str).str.strip()
    iso = pd.to_datetime(s.where(s.str.match(r"^\d{4}-\d{2}-\d{2}$")), format="%Y-%m-%d", errors="coerce")
    ru = pd.to_datetime(s.where(s.str.match(r"^\d{2}\.\d{2}\.\d{4}$")), format="%d.%m.%Y", errors="coerce")
    txt = pd.to_datetime(s.where(s.str.match(r"^\d{1,2} [A-Za-z]{3} \d{4}$")), format="%d %b %Y", errors="coerce")
    df["order_date"] = iso.fillna(ru).fillna(txt)
    log("2. Dates parsed from 3 formats; unparsed left", df.order_date.isna().sum())

    # 3. study period only: Feb-Jun of 2025 and 2026 (2025 tariff valid from 3 Feb 2025)
    in_period = df.order_date.dt.month.between(2, 6) & df.order_date.dt.year.isin([2025, 2026])
    log("3. Rows outside Feb-Jun 2025/2026 removed (January export)", (~in_period).sum())
    df = df[in_period].reset_index(drop=True)

    # 4. category: Russian / lower case / spaces -> one English name
    ru_cat = {"электроника": "Electronics", "дом и сад": "Home & garden", "одежда и обувь": "Clothing & shoes",
              "красота и здоровье": "Beauty & health", "детские товары": "Kids", "автозапчасти": "Auto parts",
              "спорт и туризм": "Sports & outdoor", "продукты": "Food & grocery", "аптека": "Pharmacy",
              "украшения и аксессуары": "Jewelry & accessories"}
    en = {c.lower(): c for c in ru_cat.values()}
    key = df.category.astype(str).str.strip().str.lower()
    new = key.map(en).fillna(key.map(ru_cat))
    log("4. Category names unified (RU/case/spaces)", (new != df.category).sum())
    assert new.notna().all()
    df["category"] = new

    # 5. delivery type
    dmap = {"city": "City", "город": "City", "kazakhstan": "Kazakhstan", "казахстан": "Kazakhstan",
            "kz": "Kazakhstan", "по казахстану": "Kazakhstan", "express": "Express", "экспресс": "Express"}
    new = df.delivery_type.astype(str).str.strip().str.lower().map(dmap)
    log("5. Delivery type unified (8 spellings -> 3)", (new != df.delivery_type).sum())
    assert new.notna().all()
    df["delivery_type"] = new

    # 6. cities
    cmap = {"алматы": "Almaty", "астана": "Astana", "шымкент": "Shymkent", "другой": "Other",
            "almaty": "Almaty", "astana": "Astana", "shymkent": "Shymkent", "other": "Other"}
    new = df.buyer_city.astype(str).str.strip().str.lower().map(cmap)
    log("6a. Buyer city unified (RU -> EN)", (new != df.buyer_city).sum())
    df["buyer_city"] = new
    # seller city is fixed per seller -> fill a gap from the same seller's other orders
    miss = df.seller_city.isna().sum()
    mode = df.dropna(subset=["seller_city"]).groupby("seller_id").seller_city.agg(lambda x: x.mode()[0])
    df["seller_city"] = df.seller_city.fillna(df.seller_id.map(mode))
    log("6b. Seller city missing -> filled from same seller's other orders", miss)
    assert df.seller_city.notna().all()

    # 7. money stored as text ("12 340 ₸")
    v = df.order_value_kzt.astype(str)
    txt = v.str.contains("₸").sum()
    df["order_value_kzt"] = pd.to_numeric(v.str.replace("₸", "").str.replace(r"\s", "", regex=True))
    log("7. Order value text '12 340 ₸' -> number", txt)

    # 8. impossible: order value 0 -> margin cannot be computed, remove
    z = (df.order_value_kzt <= 0).sum()
    df = df[df.order_value_kzt > 0].reset_index(drop=True)
    log("8. Order value = 0 removed (impossible)", z)

    # 9. weight: grams -> kg, then fill missing with category median (flagged)
    g = df.weight_unit.eq("g")
    df.loc[g, "weight"] = df.loc[g, "weight"] / 1000
    log("9a. Weight in grams converted to kg", g.sum())
    df = df.rename(columns={"weight": "weight_kg"}).drop(columns="weight_unit")
    df["weight_imputed"] = df.weight_kg.isna().astype(int)
    df["weight_kg"] = df.weight_kg.fillna(df.groupby("category").weight_kg.transform("median"))
    log("9b. Weight missing -> category median (flag weight_imputed=1)", df.weight_imputed.sum())

    # 10. items_qty = -1 is impossible -> treat as missing -> 1 (the most common value)
    bad = (df.items_qty < 1).sum()
    df.loc[df.items_qty < 1, "items_qty"] = 1
    log("10. items_qty < 1 set to 1 (mode); not used in the target", bad)

    # 11. COGS typo: extra two zeros (cost 100x the price) -> divide by 100
    share = df.cogs_kzt / df.order_value_kzt
    typo = share > 5          # no real product costs 5x its price
    df.loc[typo, "cogs_kzt"] = df.loc[typo, "cogs_kzt"] / 100
    log("11a. COGS with extra '00' (cost > 5x price) divided by 100", typo.sum())
    # COGS missing -> seller's median cost share x order value (flagged)
    df["cogs_imputed"] = df.cogs_kzt.isna().astype(int)
    seller_share = (df.cogs_kzt / df.order_value_kzt).groupby(df.seller_id).transform("median")
    df["cogs_kzt"] = df.cogs_kzt.fillna((seller_share * df.order_value_kzt).round(0))
    log("11b. COGS missing -> seller median cost share x value (flag cogs_imputed=1)", df.cogs_imputed.sum())

    # 12. packaging missing -> seller median in that year
    miss = df.packaging_kzt.isna().sum()
    yr = df.order_date.dt.year
    df["packaging_kzt"] = df.packaging_kzt.fillna(df.groupby(["seller_id", yr]).packaging_kzt.transform("median"))
    log("12. Packaging missing -> seller median in the same year", miss)

    # 13. derived columns (target)
    df["year"] = yr
    df["month"] = df.order_date.dt.month
    df["order_band"] = pd.cut(df.order_value_kzt, [0, 5000, 10000, 15000, np.inf], right=False,
                              labels=["<5k", "5-10k", "10-15k", "15k+"]).astype(str)
    df["profit_kzt"] = (df.order_value_kzt - df.cogs_kzt - df.packaging_kzt
                        - df.commission_kzt - df.delivery_fee_kzt).round(2)
    df["margin_pct"] = (100 * df.profit_kzt / df.order_value_kzt).round(3)
    df["delivery_share_pct"] = (100 * df.delivery_fee_kzt / df.order_value_kzt).round(3)
    df["loss_order"] = (df.profit_kzt < 0).astype(int)

    # 14. outlier check (kept: real big orders, no typos left)
    q = df.order_value_kzt.quantile([0.001, 0.999]).round(0).tolist()
    log(f"14. Outlier check: order value 0.1%-99.9% = {q[0]:,.0f}-{q[1]:,.0f}; kept all", 0)

    cols = ["order_id", "seller_id", "order_date", "year", "month", "category", "seller_city", "buyer_city",
            "delivery_type", "order_band", "order_value_kzt", "items_qty", "weight_kg", "weight_imputed",
            "cogs_kzt", "cogs_imputed", "packaging_kzt", "commission_kzt", "delivery_fee_kzt",
            "profit_kzt", "margin_pct", "delivery_share_pct", "loss_order"]
    df = df[cols].sort_values(["order_date", "order_id"]).reset_index(drop=True)
    assert not df.isna().any().any()
    log("15. Clean rows", len(df))
    return df


if __name__ == "__main__":
    raw = pd.read_csv(ROOT / "data_raw.csv", dtype=str)
    for c in ["items_qty", "weight", "cogs_kzt", "packaging_kzt", "commission_kzt", "delivery_fee_kzt"]:
        raw[c] = pd.to_numeric(raw[c])
    out = clean(raw)
    out.to_csv(ROOT / "data_clean.csv", index=False, date_format="%Y-%m-%d")
    print(out.shape)
