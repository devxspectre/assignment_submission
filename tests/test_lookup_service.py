from app.utils.normalizer import normalize_lookup


def test_lookup_values_are_not_semantically_merged():
    assert normalize_lookup("Bangalore") != normalize_lookup("Bengaluru")
    assert normalize_lookup("USA") != normalize_lookup("United States")

