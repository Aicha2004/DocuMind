from decimal import Decimal, InvalidOperation

def assess_fields(fields):
    result = {}
    for key, item in fields.items():
        value = str(item.get("value", "")).strip()
        evidence = str(item.get("evidence", "")).strip()

        if not value:
            level = "Low"
            reason = "Missing value"
        elif evidence:
            level = "Medium"
            reason = "Value has supporting document evidence"
        else:
            level = "Low"
            reason = "Value has no supporting evidence"

        result[key] = {
            **item,
            "validation_level": level,
            "validation_reason": reason
        }

    try:
        subtotal = Decimal(str(fields["subtotal"]["value"]))
        tax = Decimal(str(fields["tax"]["value"]))
        total = Decimal(str(fields["total"]["value"]))

        if abs(subtotal + tax - total) <= Decimal("0.02"):
            for key in ("subtotal", "tax", "total"):
                if result[key]["validation_level"] == "Medium":
                    result[key]["validation_level"] = "High"
                    result[key]["validation_reason"] = (
                        "Document evidence and arithmetic check passed"
                    )
    except (KeyError, InvalidOperation, ValueError):
        pass

    return result
