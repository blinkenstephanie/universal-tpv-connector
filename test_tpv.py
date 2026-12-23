import json
import unittest
from pathlib import Path
from tpv import read_sales

examples = Path(__file__).parent / "examples"


class SalesTests(unittest.TestCase):
    def test_es(self):
        sale, refund = read_sales((examples / "es.csv").read_bytes())
        self.assertEqual(sale, dict(itemId="0007", itemName="Café; doble", checkId="0042",
                                    qty="2", unitPrice="1.80", void=False,
                                    businessDate="2026-12-23", row=3))
        self.assertEqual(refund["qty"], "-1")

    def test_pt(self):
        sale, = read_sales((examples / "pt.csv").read_bytes(), "pt")
        self.assertEqual((sale["qty"], sale["unitPrice"]), ("0.250", "12.90"))

    def test_custom(self):
        mapping = json.loads((examples / "map.json").read_text())
        sale, = read_sales((examples / "custom.csv").read_bytes(), "en", mapping)
        self.assertEqual(sale["itemName"], "Bread, rye")

    def test_legacy(self):
        sale, = read_sales("Nome\tQtd\nMaçã\t1.200,50".encode("cp1252"), encoding="cp1252")
        self.assertEqual((sale["itemName"], sale["qty"]), ("Maçã", "1200.50"))

    def test_bom(self):
        self.assertEqual(read_sales("SKU;Qty\n001;1".encode("utf-8-sig"))[0]["itemId"], "001")

    def test_multiline(self):
        sale, = read_sales(b'Item,Qty,Void\n"A\n""B""",1,yes')
        self.assertEqual((sale["itemName"], sale["row"], sale["void"]), ('A\n"B"', 3, True))

    def test_us(self):
        sale, = read_sales(b"Date;SKU;Qty\n12/31/2026;A;1,234.25", "en")
        self.assertEqual((sale["businessDate"], sale["qty"]), ("2026-12-31", "1234.25"))

    def test_override(self):
        sale, = read_sales(b"SKU;Qty;Cantidad\nA;1;2", columns={"qty":"Cantidad"})
        self.assertEqual(sale["qty"], "2")


def rejection(data):
    def test(self):
        with self.assertRaises(ValueError):
            read_sales(data.encode())
    return test


for name, data in {
    "duplicate": "SKU;Qty;Cantidad\nA;1;2",
    "bad_date": "Date;SKU;Qty\n31/02/2026;A;1",
    "wrong_locale": "SKU;Qty\nA;1.25",
    "short": "SKU;Qty\nA",
    "no_item": "SKU;Qty\n;1",
    "no_qty": "SKU;Qty\nA;",
    "empty": "SKU;Qty\n",
    "binary": "SKU;Qty\nA\x00;1",
    "void": "SKU;Qty;Void\nA;1;maybe",
    "unclosed": 'SKU;Qty\n"A;1',
    "unknown": "X;Y\n1;2",
    "partial": "SKU;Qty\nA;1\nB;NaN",
}.items():
    setattr(SalesTests, "test_reject_" + name, rejection(data))
