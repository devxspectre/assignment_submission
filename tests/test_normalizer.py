from app.utils.csv_safety import escape_csv_cell
from app.utils.normalizer import clean_display_name, normalize_lookup


def test_lookup_normalization_collapses_case_and_spacing():
    assert normalize_lookup("  Big   Bazaar ") == "big bazaar"
    assert clean_display_name("  Big   Bazaar ") == "Big Bazaar"


def test_csv_formula_cells_are_escaped():
    assert escape_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"

