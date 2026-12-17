"""Expressions that PyDAX still misreads, with what it should read in them.

Each test is expected to fail. A strict xfail turns red as soon as one of them works:
then move its expression to one of the example files.
"""
import pytest

from src.PyDAX import DAXExpression

from .dax_example import Example, expected, read

LIMITS = [
    (
        "The option words of the visual calculations have no token of their own",
        Example(name="axis", dax="RUNNINGSUM([SalesAmount], ROWS)", columns=["[SalesAmount]"]),
    ),
    (
        "The option words of the visual calculations have no token of their own",
        Example(name="reset", dax="INDEX(1, ROWS, HIGHESTPARENT)"),
    ),
    (
        "ENDALIGNED has no token of its own",
        Example(
            name="end aligned",
            dax="DATESINPERIOD('Gregorian Calendar', MAX('Date'[Date]), -6, MONTH, ENDALIGNED)",
            columns=["Date[Date]"],
            tables=["Gregorian Calendar"],
        ),
    ),
    (
        "A variable is known until the end of the text, not until the end of its own VAR ... RETURN",
        Example(
            name="table after the scope of a variable",
            dax="(VAR Sales = {1} RETURN COUNTROWS(Sales)) + COUNTROWS(Sales)",
            tables=["Sales"],
            variables=["Sales"],
        ),
    ),
    (
        "A quoted name is always read as a table",
        Example(
            name="quoted name of a variable",
            dax="VAR Sales = {1} RETURN COUNTROWS('Sales')",
            variables=["Sales"],
        ),
    ),
    (
        "An option is read as the option of the function, also when a table has that name",
        Example(name="table named like an option", dax="INDEX(1, First)", tables=["First"]),
    ),
]


@pytest.mark.parametrize("example", [
    pytest.param(example, id=example.name, marks=pytest.mark.xfail(strict=True, reason=reason)) for reason, example in LIMITS
])
def test_references(example):
    assert read(example.dax) == expected(example)


@pytest.mark.xfail(strict=True, reason="The rule does not tell a variable from a table. This one only holds the column that the rule asks for")
def test_filter_over_a_variable_is_fine():
    dax = "VAR Customers = VALUES(Customer[Id]) RETURN CALCULATE([Sales], FILTER(Customers, [Sales] > 1000))"

    assert not DAXExpression(dax).filter_measure_values_by_columns.violated


@pytest.mark.xfail(strict=True, reason="The lexer takes the quotes off a name and a text, and nothing puts them back")
@pytest.mark.parametrize("dax", [
    "COUNTROWS('Dim Date')",
    '"Red"',
    "'Dim Date'[Color] = \"Red\"",
])
def test_text_without_comments_keeps_the_quotes(dax):
    assert DAXExpression(dax).dax_expression_no_comments == dax
