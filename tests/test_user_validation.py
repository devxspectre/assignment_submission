from app.validators.user_validator import validate_user_row


def test_user_rejects_invalid_email():
    result = validate_user_row({"username": "u1", "email": "abc@@gmail"}, 2)
    assert not result["is_valid"]
    assert result["errors"][0]["error_code"] == "INVALID_EMAIL"


def test_user_rejects_invalid_type_and_phone():
    result = validate_user_row({"username": "u1", "email": "u1@example.com", "user_type": "5", "phone_number": "abc"}, 2)
    assert not result["is_valid"]
    assert {error["column_name"] for error in result["errors"]} == {"user_type", "phone_number"}

