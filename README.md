# Universal TPV Connector

Convert item-level point-of-sale exports into predictable JSON for inventory, accounting and research. Runs offline with Python 3.10+ and its standard library. No account, API key or NoFalta installation required.

## Try it

Run from the extracted directory.

```sh
python tpv.py examples/es.csv
python tpv.py examples/pt.csv --locale pt
python tpv.py examples/custom.csv --locale en --map examples/map.json
python -m unittest -v
```

The first Spanish row produces the following record in a JSON array.

```json
{"itemId":"0007","itemName":"Café; doble","qty":"2","unitPrice":"1.80","checkId":"0042","businessDate":"2026-12-23","void":false,"row":3}
```

## Input contract

Supply a single table with a one-line header within the first 25 lines. Comma, semicolon, tab and pipe are detected. Quote fields containing separators. UTF-8 with or without BOM is the default. Use --encoding cp1252 for legacy Windows exports.

Choose the numeric convention explicitly. The default es and pt read 1.234,56 and day/month/year. en reads 1,234.56 and month/day/year. All accept ISO dates. A value like 1.234 can mean 1234 or 1.234 depending on locale. Check the first sale against the source before importing. Convert currency symbols and remove report footers before use.

Headers ignore accents, case and punctuation. See FIELDS in tpv.py for aliases. To handle new formats, map canonical fields to exact source headers in a JSON object as in examples/map.json. Extra columns are ignored. Check optional fields for missing matches.

## Integration

```python
from decimal import Decimal
from pathlib import Path
from tpv import read_sales

sales = read_sales(Path("examples/pt.csv").read_bytes(), locale="pt")
print(sum(Decimal(s["qty"]) for s in sales if not s["void"]))
```

Each record needs qty and at least one of itemId or itemName. IDs stay strings. Quantities and unit prices are exact decimal strings. Missing optional values become null. A missing or blank void flag defaults to false. Returns retain their sign. The row number indicates the last physical line of the record. The reader retains voids and repeated sales. Consumers handle deduplication and business rules.

The CLI writes UTF-8 JSON only after validating the whole file. Invalid input exits with status 2. The library raises ValueError on malformed sales. Files must fit in memory.

## Scope and contributions

This initial release covers delimited sales files. No live terminal access, proprietary binary formats, stock snapshots or vendor certification. Examples are synthetic. To propose another format, contribute an invented example, field mapping and test with expected output. Never include merchant exports, receipts, credentials or customer information. Run the tests before submitting changes.

Initiated by NoFalta (https://nofalta.com). MIT license.
