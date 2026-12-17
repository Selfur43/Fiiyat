# Purchasing Intelligence | Direct Selection Edition

Streamlit entrypoint: `app.py`. Install with `pip install -r requirements.txt`; run `streamlit run app.py`.

## Workflow
1. **Kaynakları Yükle**: upload monthly purchasing, material price list, sample-tracking XLSX files. Imports are sequential and SHA-256 deduplicated.
2. **Ürün ve Tedarikçi Seç**: select product code, name and supplier directly from imported Excel and MSG records. No canonical-ID form.
3. **Yeni MSG / CBD**: upload MSG, EML, CBD XLSX; review extracted quote candidates.
4. **Fiyat Karşılaştır**: choose two actual price rows, validate EUR/PCS and enter verified 12-month net purchasing quantity.
5. **Dashboard**: inspect sources, product/supplier coverage, currencies and review queue.

## Important deployment limits
- `PURCHASING_DB` defaults to `/tmp/purchasing_unified.sqlite3`. Set this environment variable to a path on a **persistent, IT-approved volume**. Streamlit Community Cloud local files do not guarantee retention across restarts. Do not upload confidential business data to an unapproved host.
- The parser is conservative; complicated forwarded messages, embedded attachments, nested HTML tables and revised quotations can require manual review. Never treat zero extracted candidates as evidence of no quote.
- Annual quantities must be reconciled by year and net purchase basis. Cross-currency comparisons and unconfirmed part-code aliases are intentionally blocked.
- The exact company Excel layouts and MSG chains have not been acceptance-tested in this release.

## Monthly purchasing workbook: Sayfa1
Recognized columns: `Malzeme No`, `Malzeme Kodu`, `Malzeme Sınıfı`, `Firma`, `Net Alım`, `Dönem`, `Yıl`. The detail sheet is used for actual monthly quantities. Pivot summaries are not double counted.

For the current calendar year only, the forecast is `sum(net purchases from January through the last completed calendar month) / (current month - 1) * 12`. In December 2026, the divisor is 11 even if only five or nine months have source records. Missing months are flagged; the method assumes missing-month quantities are zero and may understate the true run rate. Previous years retain actual totals without extrapolation. In January there is no completed month, so no extrapolation is made.

For full persistence, deploy with an approved persistent volume and set `PURCHASING_DB`. The local SQLite default does not guarantee durability on Community Cloud.
