import pytest
from src.PyDAX import DAXExpression


def test_no_calendarauto_rule():
    expr = DAXExpression("CALENDAR(DATE(2020, 1, 1), DATE(2025, 12, 31))")

    assert expr.avoid_using_calendarauto_function.violated is False
    assert len(expr.avoid_using_calendarauto_function.violators_tokens) == 0


def test_calendarauto_added_to_objects_saved_before_rule_existed():
    state = DAXExpression("CALENDARAUTO()").__getstate__()
    del state["avoid_using_calendarauto_function"]

    expr = DAXExpression.__new__(DAXExpression)
    expr.__setstate__(state)

    assert expr.avoid_using_calendarauto_function.violated is True
    assert expr.number_of_violations == 1


@pytest.mark.parametrize(
    "dax, expected",
    [
        ("CALENDARAUTO(6)", 1),
        ("CALENDARAUTO ( )", 1),
        ("ADDCOLUMNS(\n    CALENDARAUTO(),\n    \"Year\", YEAR([Date])\n)", 1),
        ("FILTER(CALENDARAUTO(), [Date] >= DATE(2020, 1, 1))", 1),
        ("CALENDARAUTO() // CALENDARAUTO()", 1),
        ("UNION(CALENDARAUTO(), CALENDARAUTO(3), CALENDARAUTO(6))", 3),
        ("", 0),
        ("-- CALENDARAUTO()\nTODAY()", 0),
        ("/* CALENDARAUTO()\n CALENDARAUTO() */ TODAY()", 0),
        ("\"CALENDARAUTO()\"", 0),
        ("SUM('Sales'[CALENDARAUTO])", 0),
        ("COUNTROWS('CALENDARAUTO')", 0),
    ],
)
def test_calendarauto_violation_count(dax, expected):
    expr = DAXExpression(dax)

    assert expr.avoid_using_calendarauto_function.verified is True
    assert expr.avoid_using_calendarauto_function.number_of_violations == expected
    assert len(expr.avoid_using_calendarauto_function.highlight_tokens) == expected


def test_calendarauto_token_position():
    expr = DAXExpression("ADDCOLUMNS(\n    CALENDARAUTO(),\n    \"Year\", YEAR([Date])\n)")
    token = expr.avoid_using_calendarauto_function.violators_tokens[0]

    assert token.text == "CALENDARAUTO"
    assert token.line == 2
    assert token.column == 4


def test_calendarauto_combined_with_other_rule():
    expr = DAXExpression("IFERROR(CALENDARAUTO(), BLANK())")

    assert expr.avoid_using_calendarauto_function.number_of_violations == 1
    assert expr.avoid_using_iferror_function.number_of_violations == 1
    assert expr.number_of_violations == 2


def test_calendarauto_repeated_verification_does_not_duplicate():
    expr = DAXExpression("CALENDARAUTO()")
    expr.verify_best_practices()
    expr.verify_best_practices()

    assert expr.avoid_using_calendarauto_function.number_of_violations == 1


def test_calendarauto_not_verified_when_disabled():
    expr = DAXExpression("CALENDARAUTO()", verify_best_practices=False)

    assert expr.avoid_using_calendarauto_function.verified is False
    assert expr.avoid_using_calendarauto_function.violated is False

