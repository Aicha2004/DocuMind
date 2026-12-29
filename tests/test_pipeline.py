import unittest, io
from pathlib import Path
from engine import process, extract_fields, parse_money
from fastapi.testclient import TestClient
from main import app
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'vendor':'Atlas Studio SARL','invoice_number':'INV-2026-001','date':'29/12/2026','subtotal':'5000.00','tax':'1000.00','total':'6000.00','currency':'MAD'}
class Tests(unittest.TestCase):
    def test_pdf(self):
        r=process((ROOT/'samples/demo_invoice.pdf').read_bytes())
        self.assertEqual(r['pages'][0]['method'],'PDF text')
        self.assertEqual({k:v['value'] for k,v in r['fields'].items()},EXPECTED)
    def test_ocr(self):
        r=process((ROOT/'samples/demo_invoice.png').read_bytes())
        self.assertEqual(r['pages'][0]['method'],'OCR')
        self.assertEqual({k:v['value'] for k,v in r['fields'].items()},EXPECTED)
    def test_money(self):
        self.assertEqual(parse_money('1.234,56'),'1234.56')
        self.assertEqual(parse_money('1,234.56'),'1234.56')
    def test_french_labels(self):
        f,w=extract_fields('Fournisseur: Atelier SARL\nFacture n°: F-123\nDate: 01/12/2026\nTotal HT: 100,00 MAD\nTVA 20%: 20,00 MAD\nTotal TTC: 120,00 MAD')
        self.assertEqual(f['total']['value'],'120.00')
        self.assertEqual(f['invoice_number']['value'],'F-123')
    def test_api(self):
        c=TestClient(app)
        self.assertEqual(c.get('/').status_code,200)
        r=c.post('/api/extract',files={'file':('demo.pdf',(ROOT/'samples/demo_invoice.pdf').read_bytes(),'application/pdf')})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['fields']['total']['value'],'6000.00')
        self.assertEqual(c.post('/api/extract',files={'file':('bad.bin',b'bad','application/octet-stream')}).status_code,400)
if __name__=='__main__':unittest.main()
