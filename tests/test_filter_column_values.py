import pytest
from src.PyDAX import DAXExpression

#! DAX expression that violates the rule
dax_violates = "CALCULATE([Total Sales], FILTER('Sales', 'Sales'[Quantity] > 10))"

#* DAX expression that does not violate the rule (using FILTER on a measure result, not a simple column filter)
dax_does_not_violate = "CALCULATE([Total Sales], FILTER(VALUES('Date'[Year]), [Sales Amount] > 100000))"

#! DAX expression that violates the rule multiple times
dax_violates_multiple = "CALCULATE([Total Sales], FILTER('Sales', 'Sales'[Quantity] > 10), FILTER('Product', 'Product'[Color] = \"Red\"))"

#? DAX with standalone FILTER (should not violate) with CALCULATE and CALCULATETABLE commented out
#* This should not trigger a violation as FILTER is not used within CALCULATE/CALCULATETABLE
dax_standalone_filter = """//CALCULATE( CALCULATETABLE(
FILTER('Sales', 'Sales'[Quantity] > 10)"""

def test_single_violation():
    """Tests that the rule is violated when CALCULATE contains a simple FILTER on a column."""
    expr = DAXExpression(dax_violates)
    
    assert expr.filter_column_values.violated, "The rule should be marked as violated."
    assert len(expr.filter_column_values.violators_tokens) == 1, "There should be exactly one violating token."
    assert expr.filter_column_values.violators_tokens[0].text.upper() == "FILTER", "The violating token should be 'FILTER'."

def test_no_violation_with_complex_filter():
    """Tests that the rule is not violated when FILTER is used on a measure or a more complex expression."""
    expr = DAXExpression(dax_does_not_violate)

    assert not expr.filter_column_values.violated, "The rule should not be marked as violated for complex FILTER scenarios."
    assert len(expr.filter_column_values.violators_tokens) == 0, "There should be no violating tokens."


def test_multiple_violations():
    """Tests that the rule correctly identifies multiple violations in the same expression."""
    expr = DAXExpression(dax_violates_multiple)

    assert expr.filter_column_values.violated, "The rule should be marked as violated."
    assert len(expr.filter_column_values.violators_tokens) == 2, "There should be two violating tokens."
    for token in expr.filter_column_values.violators_tokens:
        assert token.text.upper() == "FILTER", "Each violating token should be 'FILTER'."

def test_no_violation_with_keepfilters():
    """Tests that using KEEPFILTERS instead of FILTER does not trigger a violation."""
    dax_with_keepfilters = "CALCULATE([Total Sales], KEEPFILTERS('Sales'[Quantity] > 10))"
    expr = DAXExpression(dax_with_keepfilters)

    assert not expr.filter_column_values.violated, "Using KEEPFILTERS should not trigger a violation."
    assert len(expr.filter_column_values.violators_tokens) == 0, "There should be no violating tokens with KEEPFILTERS."

def test_no_violation_standalone_filter():
    """Tests that a standalone FILTER function call does not trigger a violation."""
    expr = DAXExpression(dax_standalone_filter)

    assert not expr.filter_column_values.violated, "A standalone FILTER should not trigger a violation."
    assert len(expr.filter_column_values.violators_tokens) == 0, "There should be no violating tokens for a standalone FILTER."


# How often the rule is violated in each expression
@pytest.mark.parametrize("dax, violations", [
    # Names
    ("CALCULATE([Sales], FILTER('Länder', 'Länder'[Code] = 1))", 1),
    ("CALCULATE([Sales], FILTER('Dim-Date', 'Dim-Date'[Year] = 2021))", 1),
    ("CALCULATE([Sales], FILTER('It''s (new), really', 'It''s (new), really'[Year] = 2021))", 1),
    ("CALCULATE([Sales], FILTER(Sales, Sales[Qty (pcs)] > 1))", 1),
    ("CALCULATE([Sales], FILTER(Sales, Sales[Price, net [EUR]]] > 1))", 1),
    ("CALCULATE([Sales], FILTER(Product, Product[Color] = \"Red\"))", 1),
    # The place of the FILTER
    ("CALCULATE([Sales], ALL(Product), FILTER(Sales, Sales[Qty] > 1))", 1),
    ("CALCULATE([Sales], Sales[Color] IN {\"Red\", \"Blue\"}, FILTER(Sales, Sales[Qty] > 1))", 1),
    ("CALCULATE(SUMX(Sales, Sales[Amount]), FILTER(Sales, Sales[Qty] > 1))", 1),
    ("CALCULATE(DIVIDE([Sales], [Orders]), FILTER(Sales, Sales[Qty] > 1), USERELATIONSHIP(Sales[Ship], 'Date'[Date]))", 1),
    ("CALCULATETABLE(TOPN(1, Product), FILTER(Sales, Sales[Qty] > 1))", 1),
    ("CALCULATE([Sales], FILTER(Sales, Sales[Qty] > 1), FILTER(Sales, Sales[Qty] < 9), FILTER(Product, Product[Size] = 1))", 3),
    ("CALCULATE([Sales], FILTER(Sales, Sales[Qty] > 1)) + CALCULATE([Sales], FILTER(Product, Product[Size] = 1))", 2),
    ("CALCULATE(CALCULATE([Sales], FILTER(Sales, Sales[Qty] > 1)), FILTER(Product, Product[Size] = 1))", 2),
    # Comments, line breaks and casing
    ("CALCULATE([Sales], /* big ones */ FILTER(Sales, Sales[Qty] > 1))", 1),
    ("CALCULATE([Sales], FILTER(Sales, // a, b\n Sales[Qty] > 1))", 1),
    ("calculate\n(\n    [Sales],\n    filter\n    (\n        Sales,\n        Sales [Qty] > 1\n    )\n)", 1),
])
def test_filter_over_a_table_by_its_column(dax, violations):
    rule = DAXExpression(dax).filter_column_values

    assert rule.violated
    assert [token.text.upper() for token in rule.violators_tokens] == ["FILTER"] * violations


@pytest.mark.parametrize("dax", [
    # The expression of CALCULATE is not a filter
    "CALCULATETABLE(FILTER(Sales, Sales[Qty] > 1), Product[Color] = \"Red\")",
    "CALCULATE(COUNTROWS(FILTER(Sales, Sales[Qty] > 1)), Product[Color] = \"Red\")",
    # The FILTER belongs to another function, inside CALCULATE or after it
    "CALCULATE(SUMX(VALUES(Product[Id]), COUNTROWS(FILTER(Sales, Sales[Qty] > 1))))",
    "CALCULATE(COUNTROWS(EXCEPT(Sales, FILTER(Sales, Sales[Qty] > 1))))",
    "CALCULATE([Sales]) + COUNTROWS(EXCEPT(Sales, FILTER(Sales, Sales[Qty] > 1)))",
    "SUMX(FILTER(Sales, Sales[Qty] > 1), CALCULATE([Sales]))",
    # Not a whole table
    "CALCULATE([Sales], FILTER(ALL(Sales), Sales[Qty] > 1))",
    "CALCULATE([Sales], FILTER(VALUES(Sales[Qty]), Sales[Qty] > 1))",
    # A measure: the job of FILTER_MEASURE_VALUES_BY_COLUMNS
    "CALCULATE([Sales], FILTER(Sales, [Total Sales] > 1))",
    "CALCULATE([Sales], FILTER(Sales,[Total Sales] > 1))",
    # A text and a comment
    "CALCULATE([Sales], Sales[Note] = \", FILTER(Sales, Sales[Qty] > 1)\")",
    "CALCULATE([Sales] /* , FILTER(Sales, Sales[Qty] > 1) */)",
    # Not finished
    "CALCULATE([Sales], FILTER(Sales,",
    "CALCULATE([Sales], FILTER(Sales, Sales",
    "CALCULATE([Sales], FILTER",
])
def test_other_filters_are_fine(dax):
    assert DAXExpression(dax).filter_column_values.violators_tokens == []


def test_highlight_goes_from_filter_to_the_column():
    dax = "CALCULATE([Sales], ALL(Product), FILTER('Länder', 'Länder'[Code (ISO)] = 1))"
    rule = DAXExpression(dax).filter_column_values

    assert [dax[token.start:token.stop + 1] for token in rule.highlight_tokens] == [
        "FILTER", "(", "'Länder'", ",", "'Länder'", "[Code (ISO)]",
    ]
