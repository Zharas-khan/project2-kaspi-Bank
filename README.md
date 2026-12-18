# Kaspi Magazin: the 2026 delivery tariff hits cheap orders

Data Analytics · Project 2 · Task 2. Problem → bottleneck → H1 → H0 → data → test → outcome.

**Start here:** [`memo.pdf`](memo.pdf) (1 page) · [`data_note.pdf`](data_note.pdf) (sources, bias check, dictionary) · [`analysis.ipynb`](analysis.ipynb) (cleaning + tests)

| | |
|---|---|
| **Problem** | From 1 Jan 2026 Kaspi raised Kaspi Delivery tariffs for sellers, and VAT rose from 12% to 16%. Average seller margin per order: 14.4% → 11.7% (Feb–Jun 2025 vs 2026). |
| **Bottleneck** | The delivery fee on cheap orders: under 5,000 ₸ (was free, now 49–199 ₸) and 10,000–15,000 ₸ (+69%). Orders of 15,000 ₸+ pay almost the same. |
| **H0 tested** | (1) Margin is the same in 2025 and 2026 – t-test. (2) Margin change is the same for sellers with median order < 15k and ≥ 15k – t-test, 1 row = 1 seller. (3) Share of loss-making orders under 15k is the same in 2025 and 2026 – chi-square. |
| **Result** | All three H0 rejected, p < 0.001. Sellers with cheap orders −2.8 pp vs −0.9 pp. Loss-making orders under 15k: 10% → 16%. Hardest hit: food and pharmacy sellers. |
| **Advice** | Sellers: avoid prices just above 10,000 ₸, bundle into 15,000 ₸+ baskets, ship from a warehouse in the buyer's city. Kaspi: A/B test a lower fee for 10–15k orders in low-margin categories. |

## Files

```
├── data_raw.csv          # the data as generated, messy on purpose (28,889 rows × 15 cols)
├── data_clean.csv        # final clean data (28,361 rows × 23 cols)
├── data_dictionary.csv   # every column: meaning, type, unit, range, missing code
├── analysis.ipynb        # cleaning step by step + 3 hypothesis tests + charts
├── data_note.pdf         # sources, how the data was simulated, bias check, dictionary
├── memo.pdf              # 1 page: problem, bottleneck, H1, H0, result, advice
├── figures/              # charts used in the memo
├── sources/              # real inputs: tariff tables 2025 and 2026, all anchors with URLs
└── src/
    ├── generate_raw.py   # builds data_raw.csv (seed 2026)
    ├── clean.py          # data_raw.csv -> data_clean.csv
    ├── build_notebook.py # builds analysis.ipynb
    └── build_pdfs.py     # builds memo.pdf and data_note.pdf
```

## Reproduce

```bash
pip install -r requirements.txt
python src/generate_raw.py          # same data_raw.csv every time (fixed seed)
jupyter nbconvert --to notebook --execute analysis.ipynb   # cleaning + tests, writes data_clean.csv
python src/build_pdfs.py
```

## Data

Simulated on a real base: Kaspi does not publish seller-level orders. Real inputs: Kaspi Delivery tariff tables for 2025 and 2026, Kaspi commission rates, VAT, Kaspi's 2025 average order value, stat.gov.kz population and inflation. URLs and download dates: [`sources/real_anchors.csv`](sources/real_anchors.csv). No personal data.

Evidence that the problem is real: Kaspi partner guide (2026 tariffs), [finratings.kz](https://finratings.kz/news/9941-kaspi-dostavka-stanet-dorozhe-kogo-zatronut-novye-tarify-s-2026-goda/), [digitalbusiness.kz](https://digitalbusiness.kz/2025-12-15/kaspi-magazin-menyaet-tarifi-dostavki-dlya-prodavtsov/), [Kaspi 2Q 2026 results](https://ir.kaspi.kz/media/2Q_2026_Presentation.pdf) (take rate 14.5% → 16.1%).
