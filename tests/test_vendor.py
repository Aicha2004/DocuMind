from engine import extract_fields


def test_vendor_without_company_suffix():
    text = "INVOICE\nNorthstar Creative Studio"
    fields, _ = extract_fields(text)
    assert fields["vendor"]["value"] == "Northstar Creative Studio"


def test_vendor_inline_customer():
    text = "INVOICE\nNorthstar Creative Studio\nBill to: Atlas Technologies SARL"
    fields, _ = extract_fields(text)
    assert fields["vendor"]["value"] == "Northstar Creative Studio"


def test_vendor_multiline_customer():
    text = "INVOICE\nNorthstar Creative Studio\nBill to:\nAtlas Technologies SARL"
    fields, _ = extract_fields(text)
    assert fields["vendor"]["value"] == "Northstar Creative Studio"
