import pytest

from src.PyDAX import DAXExpression

# The auto date/time feature of Power BI gives every date column a hierarchy: Sales[Date].[Year]
LEVELS = ["Year", "Quarter", "QuarterNo", "Month", "MonthNo", "Day", "Date"]


@pytest.mark.parametrize("level", LEVELS)
def test_level_is_not_a_table_a_column_or_a_measure(level):
    expr = DAXExpression(f"CALCULATE(SUM(Sales[Amount]), 'Sales'[Date].[{level}] = 1)")

    assert expr.table_references == []
    assert [(ref.table_name, ref.artifact_name) for ref in expr.table_column_references] == [("Sales", "Amount"), ("Sales", "Date")]


def test_measure_next_to_a_level_is_still_found():
    expr = DAXExpression("IF(MAX(Sales[Date].[Year]) = 2021, [Year], [Sales])")

    assert [(ref.table_name, ref.artifact_name) for ref in expr.table_column_references] == [("Sales", "Date"), ("", "Year"), ("", "Sales")]


@pytest.mark.parametrize("dax", [
    "CALCULATE([Total], Sales[Date].[MonthNo] = 1)",
    "TOTALYTD([Total], Calendar[Date] . [Date])",
    "INFO.VIEW.TABLES()",
    "1.5 + .5",
])
def test_text_without_comments_keeps_every_character(dax):
    assert DAXExpression(dax).dax_expression_no_comments == dax
    assert DAXExpression(dax + " // a comment").dax_expression_no_comments == dax + " "


def test_html_shows_the_level():
    expr = DAXExpression("MAX(Sales[Date].[Year])")

    for html in (expr.generate_html(), expr.generate_html_with_violations()):
        assert "[Date]</span>" in html
        assert ">.</span>" in html
        assert "[Year]</span>" in html
