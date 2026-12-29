import fitz
from engine import process

doc = fitz.open()

p1 = doc.new_page()
p1.insert_text((60, 70), "INVOICE")
p1.insert_text((60, 120), "Vendor: Alpine Digital GmbH")
p1.insert_text((60, 150), "Invoice number: AD-2026-055")
p1.insert_text((60, 180), "Invoice date: 29/12/2026")
p1.insert_text((60, 210), "Currency: EUR")
p1.insert_text((60, 250), "Subtotal: 1250.50 EUR")

p2 = doc.new_page()
p2.insert_text((60, 70), "INVOICE - PAGE 2")
p2.insert_text((60, 120), "Tax: 237.60 EUR")
p2.insert_text((60, 150), "Grand Total: 1488.10 EUR")

raw = doc.tobytes()
doc.close()

result = process(raw)

assert len(result["pages"]) == 2
assert result["fields"]["vendor"]["value"] == "Alpine Digital GmbH"
assert result["fields"]["subtotal"]["value"] == "1250.50"
assert result["fields"]["tax"]["value"] == "237.60"
assert result["fields"]["total"]["value"] == "1488.10"

print("MULTI-PAGE REGRESSION TEST PASSED")
