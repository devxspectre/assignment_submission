from app.validators.pjp_validator import validate_pjp_row


def test_pjp_requires_username_store_and_date():
    result = validate_pjp_row({"username": "", "store_id": "", "date": ""}, 2)
    assert not result["is_valid"]
    assert {error["column_name"] for error in result["errors"]} >= {"username", "store_id", "date"}


def test_pjp_rejects_bad_date():
    result = validate_pjp_row({"username": "u1", "store_id": "S1", "date": "14-05-2026"}, 2)
    assert not result["is_valid"]
    assert any(error["error_code"] == "INVALID_DATE" for error in result["errors"])

