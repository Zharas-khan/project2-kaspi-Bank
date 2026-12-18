"""Builds memo.pdf and data_note.pdf. Run after analysis.ipynb (needs figures/ and data_clean.csv)."""
from pathlib import Path
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("DV", normal="DV", bold="DVB")

ACC = colors.HexColor("#d9480f")
H = ParagraphStyle("h", fontName="DVB", fontSize=15, leading=19, spaceAfter=2)
SUB = ParagraphStyle("s", fontName="DV", fontSize=8.5, leading=11, textColor=colors.HexColor("#52606d"), spaceAfter=8)
B = ParagraphStyle("b", fontName="DV", fontSize=9.2, leading=12.4)
SM = ParagraphStyle("sm", fontName="DV", fontSize=7.4, leading=9.4, textColor=colors.HexColor("#3e4c59"))
LBL = ParagraphStyle("l", fontName="DVB", fontSize=9.2, leading=12.4, textColor=ACC)
H2 = ParagraphStyle("h2", fontName="DVB", fontSize=10.5, leading=13, spaceBefore=7, spaceAfter=2)

# ---------- numbers from the clean data ----------
d = pd.read_csv(ROOT / "data_clean.csv")
m = d.groupby("year").margin_pct.mean()
u = d[d.order_value_kzt < 15000]
loss = 100 * u.groupby("year").loss_order.mean()

# ================= MEMO =================
rows = [
    ("Problem", "From 1 Jan 2026 Kaspi raised Kaspi Delivery tariffs for sellers (buyers pay the same) and VAT rose "
                "from 12% to 16%. In Feb–Jun 2026 the average seller margin per order fell from "
                f"<b>{m[2025]:.1f}% to {m[2026]:.1f}%</b>."),
    ("Bottleneck", "The delivery-fee step on <b>cheap orders</b>. Orders under 5,000 ₸ were free and now pay 49–199 ₸. "
                   "Orders of 10,000–15,000 ₸ jumped from 699–799 ₸ to 1,099–1,699 ₸ (up to 5 kg; +69% in total). Orders of 15,000 ₸+ pay "
                   "almost the same as before."),
    ("H1", "Sellers whose typical order is under 15,000 ₸ lost more margin than sellers with bigger orders, "
           "and more of their cheap orders now lose money."),
    ("H0", "(1) Average margin per order is the same in 2025 and 2026. (2) The change in seller margin is the "
           "same for sellers with a median order &lt; 15,000 ₸ and ≥ 15,000 ₸. (3) The share of loss-making orders "
           "under 15,000 ₸ is the same in 2025 and 2026."),
    ("Result", f"<b>All three H0 rejected</b> (p &lt; 0.001). Margin: <b>−2.7 pp</b> overall. Sellers with cheap orders: "
               f"<b>−2.8 pp</b> vs −0.9 pp (400 sellers, t-test). Loss-making orders under 15,000 ₸: "
               f"<b>{loss[2025]:.0f}% → {loss[2026]:.0f}%</b> (chi-square). Hardest hit: food (−4.2 pp) and "
               "pharmacy (−4.1 pp). About 4/5 of the fee rise is the new tariff, 1/5 is VAT."),
    ("Advice", "Sellers (exploit, no cost): don't price just above 10,000 ₸ (intercity: 9,990 ₸ pays 799 ₸, 10,000 ₸ pays 1,299 ₸ + VAT); "
               "bundle cheap items into baskets of 15,000 ₸+; ship from a warehouse in the buyer's city (City tariff). "
               "Kaspi: watch churn of food and pharmacy sellers. Test (A/B) a lower fee for 10–15k orders "
               "in these categories before low-margin sellers leave."),
]
tbl = Table([[Paragraph(a, LBL), Paragraph(b, B)] for a, b in rows], colWidths=[24 * mm, 152 * mm])
tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                         ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#d9dee3")),
                         ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                         ("LEFTPADDING", (0, 0), (0, -1), 0)]))
img = Image(str(ROOT / "figures/margin_by_band.png"), width=130 * mm, height=130 * mm * 640 / 1120)
story = [
    Paragraph("Kaspi Magazin: the 2026 delivery tariff hits cheap orders", H),
    Paragraph("Project 2 · Task 2 · Data Analytics · data: simulated order log of 400 sellers, Feb–Jun 2025 vs "
              "Feb–Jun 2026, 28,361 orders, built on Kaspi's real tariff tables", SUB),
    tbl, Spacer(1, 6), img,
    Paragraph("Caveat: the data is simulated on real tariffs, commission, VAT, order value and city population. It assumes "
              "sellers kept prices (beyond 10.3% inflation) and order mix; real sellers may have passed part of the fee "
              "to buyers, so the real drop can be smaller. Evidence: Kaspi partner guide (2026 tariffs); "
              "finratings.kz and digitalbusiness.kz (tariff change, 85 bn ₸ subsidy in 2025); Kaspi 2Q 2026 "
              "results (e-commerce take rate 14.5% → 16.1%, ad &amp; delivery revenue +49%). Full links: data_note.pdf.", SM),
]
SimpleDocTemplate(str(ROOT / "memo.pdf"), pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm,
                  topMargin=14 * mm, bottomMargin=12 * mm, title="Memo: Kaspi delivery tariff 2026").build(story)

# ================= DATA NOTE =================
def p(t, s=B): return Paragraph(t, s)
src = [
    ["What", "Used for", "Source (downloaded 2026-12-18)"],
    ["Kaspi Delivery seller tariffs from 1 Jan 2026", "delivery fee 2026", "guide.kaspi.kz/partner/ru/shop/delivery/shipping/q2288"],
    ["Kaspi Delivery seller tariffs from 3 Feb 2025", "delivery fee 2025", "guide.kaspi.kz/cdn/content/pay/product/documents/Magazin/Informatsiya-o-stoimosti-uslug-k-dogovoru-s-Kaspi-Magazinom-Kaspi-Dostavka.pdf"],
    ["Sales commission excl. VAT: 10.9% / 6.4% / 13.5%", "commission", "guide.kaspi.kz/partner/ru/shop/conditions/q4468; konabayev.com/ru/blog/kaspi-commission-2026/"],
    ["VAT 12% (2025), 16% (2026)", "VAT on fee and commission", "Tax Code of RK; konabayev.com/ru/blog/kaspi-commission-2026/"],
    ["GMV per consumer 332,000 ₸ / 24.8 purchases (2025)", "average order ≈ 13,400 ₸", "Kaspi FY2025 results, ml.globenewswire.com (Resource/Download/fc4b450f-…)"],
    ["Population: KZ, Almaty, Astana, Shymkent (1 Jun 2026)", "buyer city shares", "stat.gov.kz/region/"],
    ["Inflation 10.3% YoY (Jun 2026)", "2026 prices and costs ×1.103", "stat.gov.kz/region/"],
    ["Tariff change, 85 bn ₸ subsidy 2025, 150 mn+ orders", "evidence of the problem", "finratings.kz/news/9941-…; digitalbusiness.kz/2025-12-15/kaspi-magazin-menyaet-tarifi-dostavki-dlya-prodavtsov/"],
    ["Take rate 14.5% → 16.1%, ad &amp; delivery revenue +49%", "evidence of the problem", "ir.kaspi.kz/media/2Q_2026_Presentation.pdf"],
]
st = Table([[p(c, SM) for c in r] for r in src], colWidths=[58 * mm, 34 * mm, 84 * mm])
st.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, 0), "DVB"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef1f4")),
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9dee3")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
note = [
    Paragraph("Data note: Kaspi seller order log, Feb–Jun 2025 vs 2026", H),
    Paragraph("Files: data_raw.csv (28,889 rows × 15 columns) → data_clean.csv (28,361 rows × 23 columns). "
              "Dictionary: page 2 and data_dictionary.csv.", SUB),
    Paragraph("Where the data comes from", H2),
    p("<b>Simulated, on a real base.</b> Kaspi does not publish seller-level orders, so I generated an order log with "
      "<i>src/generate_raw.py</i> (numpy, <b>seed 2026</b>: same file every run). <b>Real numbers taken:</b> both tariff "
      "tables (sources/tariffs_2025.csv, tariffs_2026.csv), commission rates, VAT, average order value, buyer city "
      "shares, inflation (table below; full list in sources/real_anchors.csv). <b>Generated:</b> 400 sellers; category "
      "mix (assumption); seller home city (45% Almaty, 25% Astana, 10% Shymkent, 20% other); seller price level "
      "lognormal(σ=0.45), calibrated to the real 13,400 ₸ average order; order value lognormal(σ=0.5); cost of goods "
      "share by category ±5%; packaging 80–300 ₸; weight lognormal by category; 15% of same-city orders are Express; "
      "orders per seller Poisson, +25% in 2026. Fee and commission are computed from the real tables, not guessed. "
      "Typical mess (3 date formats, Russian names, text money, grams, gaps, typos, duplicates, January rows) was "
      "added on purpose and is removed in analysis.ipynb / src/clean.py."),
    st,
    Paragraph("What is missing (bias check)", H2),
    p("Only sellers who use Kaspi Delivery are in the data: sellers with their own couriers, postomat-only or "
      "pickup orders are missing, and so are the largest sellers, who may get custom terms. The period is Feb–Jun only "
      "(no January: the 2025 tariff started on 3 Feb; no autumn peak or Black Friday). The model keeps prices growing only "
      "with inflation and keeps the order mix fixed, so it shows the <b>full</b> cost hit; real sellers may have raised "
      "prices or moved to bigger baskets, which would make the real drop <b>smaller</b>. It ignores returns, ads and "
      "Kaspi Red/installment fees, which would push margins down in both years. Sellers that are VAT payers can offset "
      "VAT, so for them the VAT part (about 1/5 of the rise) is smaller. Oversized items and tyres (special tariffs) are not modelled."),
    Paragraph("Personal data", H2),
    p("None. Seller and order IDs are random codes; no names, phones, IIN or addresses."),
    Paragraph("What it must not be used for", H2),
    p("Not for real Kaspi figures, a seller's real profit, or any claim about a named seller. It shows the <b>direction and "
      "size of the tariff effect</b> under clear assumptions, not Kaspi's actual results. Not for forecasting sales volume."),
    PageBreak(),
    Paragraph("Data dictionary (data_clean.csv)", H2),
]
dd = pd.read_csv(ROOT / "data_dictionary.csv")
dt = Table([[p(c, SM) for c in ["Column", "Meaning", "Type", "Unit", "Allowed range", "Missing"]]] +
           [[p(str(x), SM) for x in r] for r in dd.itertuples(index=False)],
           colWidths=[28 * mm, 52 * mm, 16 * mm, 12 * mm, 36 * mm, 32 * mm], repeatRows=1)
dt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef1f4")),
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9dee3")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
note += [dt, Spacer(1, 6), p("Missing-value code: the clean file has no missing values. Filled values are flagged in "
                             "weight_imputed and cogs_imputed. In data_raw.csv a missing value is an empty cell.", SM)]
SimpleDocTemplate(str(ROOT / "data_note.pdf"), pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm,
                  topMargin=14 * mm, bottomMargin=12 * mm, title="Data note: Kaspi seller order log").build(note)
print("pdfs written")
