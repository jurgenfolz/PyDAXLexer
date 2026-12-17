import pytest
from src.PyDAX import DAXExpression


def _extract_first(expr: DAXExpression):
    assert len(expr.relationship_references) >= 1, "Expected at least one USERELATIONSHIP reference"
    return expr.relationship_references[0]


def test_simple_userelationship_reference():
    dax = "CALCULATE(COUNTROWS(trCountries), USERELATIONSHIP(dimCountries[country_code], trCountries[Country]))"
    expr = DAXExpression(dax)

    assert len(expr.relationship_references) == 1
    rel = _extract_first(expr)
    assert rel.table1 == "dimCountries"
    assert rel.column1 == "country_code"
    assert rel.table2 == "trCountries"
    assert rel.column2 == "Country"
    # String display
    assert str(rel) == "dimCountries[country_code] -> trCountries[Country]"


def test_userelationship_reverse_order():
    dax = "USERELATIONSHIP(trCountries[Country], dimCountries[country_code])"
    expr = DAXExpression(dax)

    assert len(expr.relationship_references) == 1
    rel = _extract_first(expr)
    assert rel.table1 == "trCountries"
    assert rel.column1 == "Country"
    assert rel.table2 == "dimCountries"
    assert rel.column2 == "country_code"


def test_userelationship_with_comment():
    dax = "USERELATIONSHIP(trCountries[Country],/*comment here*/ dimCountries[country_code])"
    expr = DAXExpression(dax)

    assert len(expr.relationship_references) == 1
    rel = _extract_first(expr)
    assert rel.table1 == "trCountries"
    assert rel.column1 == "Country"
    assert rel.table2 == "dimCountries"
    assert rel.column2 == "country_code"

def test_multiple_userelationships():
    dax = (
        "CALCULATE("
        " [Some Measure],"
        " USERELATIONSHIP('Dim Date'[Date], 'Fact Sales'[Date]),"
        " USERELATIONSHIP(Inventory[ProductId], 'Dim Product'[ProductId])"
        ")"
    )
    expr = DAXExpression(dax)

    assert len(expr.relationship_references) == 2
    a, b = expr.relationship_references
    assert (a.table1, a.column1, a.table2, a.column2) == ("Dim Date", "Date", "Fact Sales", "Date") or \
           (b.table1, b.column1, b.table2, b.column2) == ("Dim Date", "Date", "Fact Sales", "Date")
    assert (a.table1, a.column1, a.table2, a.column2) == ("Inventory", "ProductId", "Dim Product", "ProductId") or \
           (b.table1, b.column1, b.table2, b.column2) == ("Inventory", "ProductId", "Dim Product", "ProductId")


def test_userelationship_inside_complex_expression():
    dax = (
        "VAR x = CALCULATE("
        "    [Total Sales],"
        "    USERELATIONSHIP('Dim Date'[Date], 'Fact Sales'[OrderDate]),"
        "    FILTER('Fact Sales', 'Fact Sales'[Amount] > 0)"
        ") RETURN x"
    )
    expr = DAXExpression(dax)

    assert len(expr.relationship_references) == 1
    rel = _extract_first(expr)
    assert rel.table1 == "Dim Date"
    assert rel.column1 == "Date"
    assert rel.table2 == "Fact Sales"
    assert rel.column2 == "OrderDate"


def column_pairs(expr: DAXExpression) -> list[tuple[str, str]]:
    return [(ref.table_name, ref.artifact_name) for ref in expr.table_column_references]


@pytest.mark.parametrize("function", ["USERELATIONSHIP", "userelationship", "UseRelationship"])
def test_userelationship_columns_keep_their_table(function):
    expr = DAXExpression(
        f"CALCULATE(SUM(trCountries[Amount]), {function}(dimCountries[country_code], 'tr Countries'[Country]), ALL(dimYear))"
    )

    assert column_pairs(expr) == [("trCountries", "Amount"), ("dimCountries", "country_code"), ("tr Countries", "Country")]
    # The two tables only qualify their columns, as in SUM(trCountries[Amount])
    assert [ref.name for ref in expr.table_references] == ["dimYear"]
    assert len(expr.relationship_references) == 1


def test_two_userelationships_keep_the_tables_of_all_columns():
    expr = DAXExpression("CALCULATE([Sales], USERELATIONSHIP(A[x], B[x]), USERELATIONSHIP(Year[Year], C[y]))")

    assert column_pairs(expr) == [("A", "x"), ("B", "x"), ("Year", "Year"), ("C", "y"), ("", "Sales")]
    assert expr.table_references == []
    assert len(expr.relationship_references) == 2
