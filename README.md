# Food Composition Database Scrapers

Python scrapers that collect nutrition data for 3,300+ foods from official Malaysian and Singaporean government databases and convert it into clean, standardised JSON and CSV files, for example to feed a dietitian or nutrition-calculation tool.

**Tech stack:** Python, Selenium, Playwright, BeautifulSoup, Requests, pandas

## Sources
| File prefix | Source | Foods | Tool |
|---|---|---|---|
| `myfcd_1997_` | [MyFCD 1997](https://myfcd.moh.gov.my/myfcd97/) (Malaysia MOH) | 1,033 | Selenium |
| `myfcd_current_` | [MyFCD Current](https://myfcd.moh.gov.my/myfcdcurrent/) (Malaysia MOH) | 233 | Selenium |
| `myfcd_industry_` | [MyFCD Industry](https://myfcd.moh.gov.my/myfcdindustri/) (Malaysia MOH) | 503 | Selenium |
| `sg_hpb_` | [Singapore HPB FOCOS](https://focos.hpb.gov.sg/eservices/ENCF/) | 1,599 | Playwright |

## How It Works
- **Discover:** an AJAX call gets all food IDs (MyFCD). For SG HPB, a multi-phase search also finds foods that only appear in nutrient-specific searches.
- **Scrape:** browser automation renders each food page and extracts the exact nutrient values, merging duplicate nutrient categories.
- **Export:** saves one JSON file per food, then combines them into a single JSON and CSV.
- **QA (`*_QA.ipynb`):** checks the data and standardises the four main nutrients (energy, fat, protein, carbohydrate) and their units.

## Run
```bash
pip install -r requirements.txt
python myfcd_1997_scrape_all_foods.py   # or myfcd_current_ / myfcd_industry_
python myfcd_1997_create_csv.py
python myfcd_1997_combine_json.py
```
For SG HPB: `playwright install chromium`, then run `sg_hpb_scraper.py`, `sg_hpb_create_csv.py` and `sg_hpb_combine_json.py`.

Output is saved to `datasets_<source>/`, which is not committed. The MyFCD scrapers require Chrome.
