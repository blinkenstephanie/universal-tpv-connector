"""Offline sales export reader for Iberian point-of-sale systems."""
import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from datetime import datetime
from decimal import Decimal
from pathlib import Path

FIELDS = {
    "itemId": "sku|codigo|cod artigo|referencia|item id|product id|ean",
    "itemName": "nombre|nombre del articulo|producto|articulo|artigo|nome|descricao|nome do artigo|item|product|item name",
    "qty": "cantidad|uds vendidas|uds|unidades|quantidade|qtd|qt|qty|quantity",
    "unitPrice": "precio|precio unitario|precio por unidad|preco unitario|preco|p unit|unit price",
    "checkId": "ticket|n ticket|no ticket|numero ticket|documento|talao|receipt|receipt id",
    "businessDate": "fecha|data|date",
    "void": "anulado|anulada|cancelado|void|voided",
}


def key(value):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", value.casefold()))


def number(value, decimal):
    whole = "," if decimal == "." else "."
    group = re.escape(whole)
    pattern = rf"[+-]?(?:[0-9]+|[0-9]{{1,3}}(?:{group}[0-9]{{3}})+)(?:{re.escape(decimal)}[0-9]+)?"
    if not re.fullmatch(pattern, value):
        raise ValueError("invalid number or locale")
    return format(Decimal(value.replace(whole, "").replace(decimal, ".")), "f")


def read_sales(data, locale="es", columns=None, encoding="utf-8-sig"):
    """Return all rows or raise ValueError. Input is bytes, mapping is field -> header."""
    if locale not in ("es", "pt", "en"):
        raise ValueError("unsupported locale")
    columns = {} if columns is None else columns
    if not isinstance(columns, dict) or set(columns) - FIELDS.keys():
        raise ValueError("invalid column mapping")
    if any(not isinstance(v, str) or not key(v) for v in columns.values()):
        raise ValueError("empty or invalid column name")
    names = {f: {key(columns[f])} if f in columns else set(map(key, a.split("|")))
             for f, a in FIELDS.items()}
    text = data.decode(encoding)
    if "\x00" in text:
        raise ValueError("binary or unsupported encoding")
    lines = text.splitlines(keepends=True)
    for start, line in enumerate(lines[:25]):
        for sep in (";", "\t", "|", ","):
            try:
                header = next(csv.reader([line], delimiter=sep, strict=True))
            except csv.Error:
                continue
            hits = {f: [i for i, h in enumerate(header) if key(h) in aliases]
                    for f, aliases in names.items()}
            if not (hits["qty"] and (hits["itemId"] or hits["itemName"])):
                continue
            if any(not hits[f] for f in columns):
                raise ValueError("mapped header missing")
            indices = [i for match in hits.values() for i in match]
            if any(len(m) > 1 for m in hits.values()) or len(set(indices)) != len(indices):
                raise ValueError("ambiguous headers, supply explicit column names")
            reader = csv.reader(io.StringIO("".join(lines[start+1:]), newline=""),
                                delimiter=sep, strict=True)
            out = []
            try:
                for cells in reader:
                    if not cells:
                        continue
                    if len(cells) != len(header):
                        raise ValueError("wrong column count")
                    row = {f: (cells[m[0]].strip() or None) if m else None for f, m in hits.items()}
                    if not (row["itemName"] or row["itemId"]):
                        raise ValueError("missing item")
                    if not row["qty"]:
                        raise ValueError("missing quantity")
                    for field in ("qty", "unitPrice"):
                        if row[field]:
                            row[field] = number(row[field], "." if locale == "en" else ",")
                    if row["businessDate"]:
                        date = row["businessDate"]
                        fmt = "%m/%d/%Y" if locale == "en" else "%d/%m/%Y"
                        try:
                            row["businessDate"] = datetime.strptime(date, fmt if "/" in date else "%Y-%m-%d").date().isoformat()
                        except ValueError:
                            raise ValueError("invalid business date") from None
                    flag = (row["void"] or "").casefold()
                    if flag not in ("", "no", "não", "nao", "0", "false", "si", "sí", "sim", "yes", "1", "true"):
                        raise ValueError("unknown void flag")
                    row["void"] = flag in ("si", "sí", "sim", "yes", "1", "true")
                    row["row"] = start + 1 + reader.line_num
                    out.append(row)
            except (csv.Error, ValueError) as exc:
                raise ValueError(f"line {start+1+reader.line_num}: {exc}") from None
            if not out:
                raise ValueError("no sales rows")
            return out
    raise ValueError("no sales header in first 25 lines")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--locale", choices=["es", "pt", "en"], default="es")
    parser.add_argument("--encoding", choices=["utf-8-sig", "cp1252"], default="utf-8-sig")
    parser.add_argument("--map", type=Path, help="JSON file of field-to-header overrides")
    args = parser.parse_args()
    try:
        mapping = json.loads(args.map.read_text(encoding="utf-8-sig")) if args.map else {}
        rows = read_sales(args.file.read_bytes(), args.locale, mapping, args.encoding)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write((json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()

