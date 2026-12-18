"""Builds analysis.ipynb (then run: jupyter nbconvert --to notebook --execute --inplace analysis.ipynb)."""
import nbformat as nbf
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
nb = nbf.v4.new_notebook()
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s))
code = lambda s: C.append(nbf.v4.new_code_cell(s))

md("""# Kaspi Magazin sellers: who pays for the 2026 delivery tariff?
**Project 2, Task 2.** Problem → bottleneck → H1 → H0 → data → test → outcome.

* **Problem (what hurts):** from 1 Jan 2026 Kaspi raised Kaspi Delivery tariffs for sellers (buyers pay the same), and VAT rose from 12% to 16%. Each order costs the seller more.
* **Bottleneck (where it gets stuck):** the delivery-fee step of the order. The new table hits two price bands: orders under 5,000 ₸ (were free, now 49–199 ₸) and orders of 10,000–15,000 ₸ (were 699–799 ₸, now 1,099–1,699 ₸). Orders of 15,000 ₸+ up to 5 kg pay almost the same as before.
* **Data:** simulated order log of 400 sellers, Feb–Jun 2025 vs Feb–Jun 2026, built on real tariffs, commissions, VAT, average order value, city population and inflation (see `sources/` and `data_note.pdf`).

### Hypotheses, written down before running any test
| # | H1 (my guess) | H0 (tested) | Test |
|---|---|---|---|
| 1 | Average margin per order fell in 2026 | Average margin per order (`margin_pct`) is the same in Feb–Jun 2025 and Feb–Jun 2026 | Welch t-test |
| 2 | Sellers with cheap orders (median order < 15,000 ₸) lost more margin than sellers with orders ≥ 15,000 ₸ | The 2025→2026 change in seller margin is the same in both seller groups | Welch t-test, 1 row = 1 seller |
| 3 | Among orders under 15,000 ₸, more orders lose money in 2026 | The share of loss-making orders (`loss_order`) under 15,000 ₸ is the same in 2025 and 2026 | Chi-square 2×2 |

Significance level α = 0.05 for all three. No other tests were run.""")

code("""import sys, numpy as np, pandas as pd, matplotlib.pyplot as plt
from scipy import stats
sys.path.insert(0, 'src')
from clean import clean
pd.set_option('display.width', 160); pd.set_option('display.max_columns', 30)""")

md("## 1. Raw data: what is messy")
code("""raw = pd.read_csv('data_raw.csv', dtype=str)
for c in ['items_qty','weight','cogs_kzt','packaging_kzt','commission_kzt','delivery_fee_kzt']:
    raw[c] = pd.to_numeric(raw[c])
print(raw.shape)
print('date formats   :', raw.order_date.sample(6, random_state=1).tolist())
print('categories     :', raw.category.nunique(), 'spellings, e.g.', raw.category.unique()[:6].tolist())
print('delivery types :', sorted(raw.delivery_type.unique()))
print('buyer cities   :', sorted(raw.buyer_city.unique()))
print('value as text  :', raw.order_value_kzt[raw.order_value_kzt.str.contains('₸')].head(3).tolist())
print('weight units   :', raw.weight_unit.value_counts().to_dict())
print('exact duplicates:', raw.duplicated().sum())
raw.isna().sum()[raw.isna().sum() > 0]""")

md("""## 2. Cleaning, step by step
The code is in `src/clean.py` (one function, every step commented). Each line below = one step and how many rows it touched. Choices:
* **Duplicates** – exact copies from a double export → removed.
* **January 2025 rows** – outside the study period and before the 3 Feb 2025 tariff → removed.
* **Order value = 0** – impossible, margin can't be computed → removed (42 rows).
* **Weight in grams** → divided by 1,000. **Missing weight** → category median, flagged (`weight_imputed`). Weight is not used in the target: the fee is already recorded.
* **Missing seller city** → taken from the same seller's other orders (a seller has one home city).
* **COGS with two extra zeros** (cost > 5× price) → divided by 100. **Missing COGS** → seller's median cost share × order value, flagged (`cogs_imputed`).
* **items_qty = –1** → 1 (the most common value); not used in any test.
* **Outliers** – big orders up to ~95,000 ₸ are real purchases, kept.""")
code("""df = clean(raw)
df.to_csv('data_clean.csv', index=False, date_format='%Y-%m-%d')
print(df.shape); df.head()""")
code("""df.dtypes""")

md("## 3. First look: margin and delivery share by order band")
code("""t = df.pivot_table(index='order_band', columns='year',
                   values=['margin_pct','delivery_share_pct','loss_order'], aggfunc='mean')
t = t.reindex(['<5k','5-10k','10-15k','15k+'])
t[('loss_order',2025)] *= 100; t[('loss_order',2026)] *= 100
t.round(1)""")
code("""order = ['<5k','5-10k','10-15k','15k+']
m = df.groupby(['order_band','year']).margin_pct.mean().unstack().reindex(order)
fig, ax = plt.subplots(figsize=(7,4))
x = np.arange(len(order)); w = 0.38
ax.bar(x-w/2, m[2025], w, label='Feb–Jun 2025', color='#9aa5b1')
ax.bar(x+w/2, m[2026], w, label='Feb–Jun 2026', color='#d9480f')
for i,(a,b) in enumerate(zip(m[2025], m[2026])):
    ax.text(i+w/2, b+0.3, f'{b-a:+.1f} pp', ha='center', fontsize=9)
ax.set_xticks(x, ['under 5,000 ₸','5,000–10,000 ₸','10,000–15,000 ₸','15,000 ₸ +'])
ax.set_ylabel('Average margin per order, %'); ax.legend(frameon=False)
ax.set_title('Seller margin per order by order size')
ax.spines[['top','right']].set_visible(False)
plt.tight_layout(); plt.savefig('figures/margin_by_band.png', dpi=160); plt.show()""")

md("## 4. Hypothesis 1 – did the average margin per order fall? (t-test)")
code("""a = df.loc[df.year==2025, 'margin_pct']; b = df.loc[df.year==2026, 'margin_pct']
t1 = stats.ttest_ind(b, a, equal_var=False)
print(f'2025 mean {a.mean():.2f}%  (n={len(a):,})')
print(f'2026 mean {b.mean():.2f}%  (n={len(b):,})')
print(f'difference {b.mean()-a.mean():+.2f} pp,  t = {t1.statistic:.2f},  p = {t1.pvalue:.2g}')
print('H0 rejected' if t1.pvalue < 0.05 else 'H0 not rejected')""")

md("""## 5. Hypothesis 2 – which sellers carry it? (t-test, one row per seller)
Orders of one seller are not independent, so here each seller is one observation: margin = total profit ÷ total sales in each period. Group = the seller's median order value in 2025.""")
code("""g = df.groupby(['seller_id','year'])[['profit_kzt','order_value_kzt']].sum()
sm = (100*g.profit_kzt/g.order_value_kzt).unstack().dropna()
sm.columns = ['m2025','m2026']; sm['delta_pp'] = sm.m2026 - sm.m2025
med25 = df[df.year==2025].groupby('seller_id').order_value_kzt.median()
sm['group'] = np.where(med25.reindex(sm.index) < 15000, 'median order < 15k', 'median order >= 15k')
sm = sm.join(df.groupby('seller_id').category.first())
print(sm.groupby('group').delta_pp.agg(['count','mean','std']).round(2))
lo = sm.loc[sm.group=='median order < 15k','delta_pp']; hi = sm.loc[sm.group=='median order >= 15k','delta_pp']
t2 = stats.ttest_ind(lo, hi, equal_var=False)
print(f'\\ndifference {lo.mean()-hi.mean():+.2f} pp,  t = {t2.statistic:.2f},  p = {t2.pvalue:.2g}')
print('H0 rejected' if t2.pvalue < 0.05 else 'H0 not rejected')""")
code("""fig, ax = plt.subplots(figsize=(7,3.6))
for lab, col in [('median order < 15k','#d9480f'), ('median order >= 15k','#52606d')]:
    ax.hist(sm.loc[sm.group==lab,'delta_pp'], bins=30, alpha=.7, color=col, label=lab.replace('median order','sellers, median order'))
ax.axvline(0, color='k', lw=.8); ax.set_xlabel('Change in seller margin, 2026 vs 2025, pp'); ax.set_ylabel('Sellers')
ax.legend(frameon=False); ax.spines[['top','right']].set_visible(False)
ax.set_title('Sellers with cheap orders lost more margin')
plt.tight_layout(); plt.savefig('figures/seller_margin_change.png', dpi=160); plt.show()""")
code("""# who are they: margin change by category (descriptive, not a test)
sm.groupby('category').agg(sellers=('delta_pp','size'), margin_2025=('m2025','mean'),
                           margin_2026=('m2026','mean'), change_pp=('delta_pp','mean')).sort_values('change_pp').round(1)""")

md("## 6. Hypothesis 3 – more loss-making orders under 15,000 ₸? (chi-square)")
code("""u = df[df.order_value_kzt < 15000]
ct = pd.crosstab(u.year, u.loss_order); ct.columns = ['profit >= 0','loss']
chi2, p3, dof, exp = stats.chi2_contingency(ct)
print(ct, '\\n')
print((100*ct['loss']/ct.sum(axis=1)).round(1).rename('loss-making, %'))
print(f'\\nchi2 = {chi2:.1f}, dof = {dof}, p = {p3:.2g}')
print('H0 rejected' if p3 < 0.05 else 'H0 not rejected')""")

md("""## 7. How much of the hit is the tariff and how much is VAT?
Recompute 2026 delivery fees with the 2026 VAT (16%) but the **2025 tariff table**. The gap to the real 2026 fee is the tariff effect; the rest is VAT.""")
code("""T25 = pd.read_csv('sources/tariffs_2025.csv'); col = {'City':'city_kzt','Express':'express_kzt','Kazakhstan':'kazakhstan_kzt'}
def fee25(v, w, t):
    if v < 5000: r = T25.iloc[0]
    elif v <= 15000: r = T25.iloc[1]
    else:
        h = T25.iloc[2:]; r = h[w <= h.weight_max_kg].iloc[0]
    return r[col[t]]
d26 = df[df.year==2026].copy()
d26['fee_old_tariff'] = [fee25(v,w,t)*1.16 for v,w,t in zip(d26.order_value_kzt, d26.weight_kg, d26.delivery_type)]
d26['fee_2025_vat'] = d26.fee_old_tariff/1.16*1.12
tot = d26[['delivery_fee_kzt','fee_old_tariff','fee_2025_vat']].sum()
print(f"2026 delivery fees, real          : {tot.delivery_fee_kzt/1e6:,.2f} mln ₸")
print(f"same orders, 2025 tariff, 16% VAT : {tot.fee_old_tariff/1e6:,.2f} mln ₸  -> tariff effect {100*(tot.delivery_fee_kzt/tot.fee_old_tariff-1):+.0f}%")
print(f"same orders, 2025 tariff, 12% VAT : {tot.fee_2025_vat/1e6:,.2f} mln ₸  -> VAT effect {100*(tot.fee_old_tariff/tot.fee_2025_vat-1):+.1f}%")
print('\\nby band, real fee vs 2025 tariff (same VAT):')
band = d26.groupby('order_band')[['delivery_fee_kzt','fee_old_tariff']].sum().reindex(order)
band['change'] = [('was free, now paid' if o == 0 else f'{100*(n/o-1):+.0f} %') for n, o in zip(band.delivery_fee_kzt, band.fee_old_tariff)]
print(band.round(0))""")

md("""## 8. Result
* **H1 test:** H0 rejected — average margin per order fell (see numbers above).
* **H2 test:** H0 rejected — sellers whose typical order is under 15,000 ₸ lost clearly more margin than sellers with bigger orders, whose margin barely moved.
* **H3 test:** H0 rejected — among orders under 15,000 ₸ the share of loss-making orders went up.
* The bottleneck is the delivery fee on cheap orders (< 5,000 ₸ and 10,000–15,000 ₸), mostly the tariff, a smaller part VAT. Low-margin categories with cheap baskets (pharmacy, food) are hit hardest.

**Caveat.** The data is simulated on real tariffs. It assumes sellers did not raise prices beyond inflation and the order mix did not change. Real sellers may have passed part of the fee to buyers, so the real drop can be smaller. See the bias check in `data_note.pdf`.""")

nb.cells = C
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
nbf.write(nb, ROOT / "analysis.ipynb")
print("written")
