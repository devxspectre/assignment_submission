from app.validators.store_validator import validate_store_row


def test_store_requires_natural_key_name_and_title():
    result = validate_store_row({"store_id": "", "name": "", "title": ""}, 2)
    assert not result["is_valid"]
    assert {error["column_name"] for error in result["errors"]} >= {"store_id", "name", "title"}


def test_store_rejects_invalid_coordinates():
    result = validate_store_row({"store_id": "S1", "name": "Store", "title": "Title", "latitude": "91", "longitude": "181"}, 2)
    assert not result["is_valid"]
    assert {error["column_name"] for error in result["errors"]} == {"latitude", "longitude"}

