"""What a DAX query defines in its DEFINE section, and the row context of the names it writes without a table.

Every text is hand-written. To add a case, copy one and change it.
"""
import pytest

from src.PyDAX import DAXExpression, DAXQueryDefinition, DAXUnqualifiedReference


def definitions(dax: str) -> list[str]:
    """The definitions of a query as text, in the order they are written: "MEASURE 'Sales'[Total]", "TABLE Big"."""
    return [str(definition) for definition in DAXExpression(dax).query_definitions]


def row_contexts(dax: str) -> list[tuple[str, list[str]]]:
    """Each name without a table with the tables of its row context, in the order the names are written."""
    return [(reference.name, reference.row_context_tables) for reference in DAXExpression(dax).unqualified_references]


# region Definitions

ONE_OF_EACH_KIND = """
DEFINE
    MEASURE Sales[Total] = SUM(Sales[Amount])
    COLUMN Sales[Margin] = Sales[Amount] - Sales[Cost]
    TABLE Big = FILTER(Sales, Sales[Amount] > 100)
    VAR Limit = 100
    FUNCTION Twice = (x : INT64) => x * 2
EVALUATE
    SUMMARIZECOLUMNS(Product[Color], "Total", [Total], "Rows", COUNTROWS(Big), "Twice", Twice(Limit))
"""

DEFINITIONS = [
    (
        "one of each kind",
        ONE_OF_EACH_KIND,
        ["MEASURE 'Sales'[Total]", "COLUMN 'Sales'[Margin]", "TABLE Big", "VAR Limit", "FUNCTION Twice"],
    ),
    ("a single expression is no query", "SUM(Sales[Amount]) + [Total]", []),
    ("a query without DEFINE", "EVALUATE FILTER(Sales, Sales[Amount] > 100)", []),
    ("the variables of an expression are not defined by a query", "VAR Rate = 2 RETURN SUM(Sales[Amount]) * Rate", []),
    (
        "the variables of a measure belong to the measure",
        "DEFINE MEASURE Sales[Total] = VAR Rate = 2 VAR Base = SUM(Sales[Amount]) RETURN Base * Rate EVALUATE {[Total]}",
        ["MEASURE 'Sales'[Total]"],
    ),
    (
        "a variable of the query after a measure with variables",
        "DEFINE MEASURE Sales[Total] = VAR Rate = 2 RETURN SUM(Sales[Amount]) * Rate VAR Limit = 100 EVALUATE {[Total] + Limit}",
        ["MEASURE 'Sales'[Total]", "VAR Limit"],
    ),
    (
        "a variable inside a variable of the query",
        "DEFINE VAR Limit = VAR Base = 10 RETURN Base * 2 VAR Top = 5 EVALUATE {Limit + Top}",
        ["VAR Limit", "VAR Top"],
    ),
    (
        "a variable right after RETURN",
        "DEFINE MEASURE Sales[Total] = VAR a = 1 RETURN VAR b = a + 1 RETURN b VAR Limit = 100 EVALUATE {Limit}",
        ["MEASURE 'Sales'[Total]", "VAR Limit"],
    ),
    (
        "a variable inside parentheses",
        "DEFINE MEASURE Sales[Total] = SUMX(Sales, VAR Quantity = Sales[Qty] RETURN Quantity * 2) EVALUATE {[Total]}",
        ["MEASURE 'Sales'[Total]"],
    ),
    (
        "names in quotes",
        "DEFINE MEASURE 'Fact Sales'[Net Amount] = 1 TABLE 'Big Sales' = FILTER('Fact Sales', TRUE()) EVALUATE 'Big Sales'",
        ["MEASURE 'Fact Sales'[Net Amount]", "TABLE Big Sales"],
    ),
    (
        "lower case",
        "define measure Sales[Total] = 1 column Sales[Twice] = 2 table Big = Sales var Limit = 3 evaluate {[Total]}",
        ["MEASURE 'Sales'[Total]", "COLUMN 'Sales'[Twice]", "TABLE Big", "VAR Limit"],
    ),
    (
        "a table named like a function",
        "DEFINE MEASURE Calendar[Days] = COUNTROWS(Calendar) EVALUATE {[Days]}",
        ["MEASURE 'Calendar'[Days]"],
    ),
    (
        "a table named Measure is no definition",
        "DEFINE MEASURE Sales[Total] = Measure[Amount] + Column[Amount] EVALUATE {[Total]}",
        ["MEASURE 'Sales'[Total]"],
    ),
    (
        "a function with dots in its name",
        "DEFINE FUNCTION Lib.Math.Twice = (x : INT64) => x * 2 EVALUATE {Lib.Math.Twice(2)}",
        ["FUNCTION Lib.Math.Twice"],
    ),
    (
        "comments between the words",
        "DEFINE /* one */ MEASURE /* two */ Sales[Total] /* three */ = 1 -- four\nEVALUATE {[Total]}",
        ["MEASURE 'Sales'[Total]"],
    ),
    ("nothing is defined after EVALUATE", "EVALUATE VAR Limit = 100 RETURN FILTER(Sales, Sales[Amount] > Limit)", []),
    (
        "a variable after EVALUATE is no definition of the query",
        "DEFINE MEASURE Sales[Total] = 1 EVALUATE VAR Limit = 100 RETURN FILTER(Sales, [Total] > Limit)",
        ["MEASURE 'Sales'[Total]"],
    ),
    ("a function in lower case", "define function twice = (x : int64) => x * 2 evaluate {twice(2)}", ["FUNCTION twice"]),
    (
        "two measures with one name in two tables",
        "DEFINE MEASURE Sales[Total] = 1 MEASURE Costs[Total] = 2 EVALUATE {1}",
        ["MEASURE 'Sales'[Total]", "MEASURE 'Costs'[Total]"],
    ),
]


@pytest.mark.parametrize("dax, expected", [pytest.param(dax, expected, id=name) for name, dax, expected in DEFINITIONS])
def test_definitions(dax, expected):
    assert definitions(dax) == expected


def test_a_definition_names_its_kind_its_table_and_its_tokens():
    dax = "DEFINE MEASURE 'Fact Sales'[Net Amount] = 1 TABLE Big = 'Fact Sales' EVALUATE Big"

    measure, table = DAXExpression(dax).query_definitions

    assert measure.kind == DAXQueryDefinition.MEASURE
    assert measure.table_name == "Fact Sales"
    assert measure.name == "Net Amount"
    assert dax[measure.keyword_token.start:measure.keyword_token.stop + 1] == "MEASURE"
    assert dax[measure.table_token.start:measure.table_token.stop + 1] == "'Fact Sales'"
    assert dax[measure.name_token.start:measure.name_token.stop + 1] == "[Net Amount]"
    assert table.kind == DAXQueryDefinition.TABLE
    assert table.table_name == ""
    assert table.table_token is None
    assert table.name == "Big"
    assert dax[table.name_token.start:table.name_token.stop + 1] == "Big"


def test_the_five_kinds():
    kinds = [definition.kind for definition in DAXExpression(ONE_OF_EACH_KIND).query_definitions]

    assert kinds == [
        DAXQueryDefinition.MEASURE, DAXQueryDefinition.COLUMN, DAXQueryDefinition.TABLE, DAXQueryDefinition.VAR, DAXQueryDefinition.FUNCTION,
    ]
    assert kinds == ["MEASURE", "COLUMN", "TABLE", "VAR", "FUNCTION"]


def test_two_definitions_are_equal_by_kind_table_and_name():
    first = DAXExpression("DEFINE MEASURE Sales[Total] = 1 EVALUATE {1}").query_definitions[0]
    second = DAXExpression("DEFINE\n  MEASURE Sales[Total] = SUM(Sales[Amount])\nEVALUATE {2}").query_definitions[0]
    column = DAXExpression("DEFINE COLUMN Sales[Total] = 1 EVALUATE {1}").query_definitions[0]

    assert first == second
    assert hash(first) == hash(second)
    assert first != column
    assert len({first, second, column}) == 2


def test_the_references_still_hold_what_the_query_defines():
    """The lists of version 1.0.0 do not change: the caller leaves out what 'query_definitions' names."""
    expression = DAXExpression("DEFINE MEASURE Sales[Total] = SUM(Sales[Amount]) TABLE Big = Sales EVALUATE ROW(\"x\", [Total] + COUNTROWS(Big))")

    assert [str(reference) for reference in expression.table_column_references] == ["'Sales'[Total]", "'Sales'[Amount]", "''[Total]"]
    assert [reference.name for reference in expression.table_references] == ["Big", "Sales", "Big"]
    assert [str(definition) for definition in expression.query_definitions] == ["MEASURE 'Sales'[Total]", "TABLE Big"]


# endregion

# region Row context

ROW_CONTEXTS = [
    ("the table of an iterator", "SUMX(Sales, [Amount] * [Quantity])", [("Amount", ["Sales"]), ("Quantity", ["Sales"])]),
    ("the table of a filter", 'FILTER(Product, [Color] = "Red")', [("Color", ["Product"])]),
    ("a table in quotes", "COUNTROWS(FILTER('Dim Product', [Color] = \"Red\"))", [("Color", ["Dim Product"])]),
    ("a table inside ALL", 'FILTER(ALL(Product), [Color] = "Red")', [("Color", ["Product"])]),
    (
        "the filter of a filter",
        "SUMX(FILTER(Sales, [Quantity] > 1), [Amount])",
        [("Quantity", ["Sales"]), ("Amount", ["Sales"])],
    ),
    ("the table is not the first argument", "TOPN(10, Customer, [Total Sales])", [("Total Sales", ["Customer"])]),
    (
        "the nearest table first",
        "SUMX(Sales, SUMX(RELATEDTABLE(Returns), [Quantity] * [Price]))",
        [("Quantity", ["Returns", "Sales"]), ("Price", ["Returns", "Sales"])],
    ),
    (
        "a table is named once, whatever its case",
        "SUMX(Sales, SUMX(FILTER(sales, sales[Open]), [Amount]))",
        [("Amount", ["sales"])],
    ),
    ("no iterator around the name", "[Price] * [Quantity]", [("Price", []), ("Quantity", [])]),
    ("the table comes after the name", "CALCULATE([Total Sales], Sales)", [("Total Sales", [])]),
    ("a column is no table", 'ADDCOLUMNS(VALUES(Product[Color]), "Total", [Total Sales])', [("Total Sales", [])]),
    (
        "SUMMARIZECOLUMNS takes its tables as filters",
        'SUMMARIZECOLUMNS(Product[Color], FILTER(Customer, [Country] = "CH"), Sales, "Total", [Total Sales])',
        [("Country", ["Customer"]), ("Total Sales", [])],
    ),
    (
        "an iterator around SUMMARIZECOLUMNS",
        'ADDCOLUMNS(Sales, "Colors", COUNTROWS(SUMMARIZECOLUMNS(Product[Color], "Total", [Total Sales])))',
        [("Total Sales", ["Sales"])],
    ),
    (
        "a variable is no table",
        "VAR Big = FILTER(Sales, Sales[Quantity] > 1) RETURN SUMX(Big, [Amount])",
        [("Amount", [])],
    ),
    (
        "a table of the query is no table of the model",
        "DEFINE TABLE Big = FILTER(Sales, Sales[Quantity] > 1) EVALUATE FILTER(Big, [Amount] > 100)",
        [("Amount", [])],
    ),
    (
        "values in curly braces are no arguments",
        'SUMX(Sales, IF([Color] IN {"Red", "Blue"}, [Amount]))',
        [("Color", ["Sales"]), ("Amount", ["Sales"])],
    ),
    ("names in curly braces", "SUMX(Sales, MAXX({[Amount], [Cost]}, [Value]))", [("Amount", ["Sales"]), ("Cost", ["Sales"]), ("Value", ["Sales"])]),
    ("a user-defined function is read like an iterator", "MyLibrary.SumOver(Sales, [Amount])", [("Amount", ["Sales"])]),
    (
        "the group of GROUPBY",
        'GROUPBY(Sales, Sales[Color], "Total", SUMX(CURRENTGROUP(), [Amount]))',
        [("Amount", ["Sales"])],
    ),
    ("the level of a date hierarchy is no reference", "SUMX(Sales, YEAR(Sales[Date].[Date]) + Sales[Date].[Year])", []),
    ("a text that ends too early", "SUMX(Sales, [Amount]", [("Amount", ["Sales"])]),
    ("lower case", "sumx(Sales, [Amount])", [("Amount", ["Sales"])]),
]


@pytest.mark.parametrize("dax, expected", [pytest.param(dax, expected, id=name) for name, dax, expected in ROW_CONTEXTS])
def test_row_contexts(dax, expected):
    assert row_contexts(dax) == expected


@pytest.mark.parametrize("dax", [pytest.param(dax, id=name) for name, dax, _ in ROW_CONTEXTS + DEFINITIONS])
def test_the_names_without_a_table_are_those_of_the_column_references(dax):
    expression = DAXExpression(dax)

    unqualified = [(reference.name, reference.token) for reference in expression.unqualified_references]

    assert unqualified == [(reference.artifact_name, reference.artifact_token) for reference in expression.table_column_references if not reference.table_name]


def test_an_unqualified_reference_points_at_its_text():
    dax = "SUMX('Fact Sales', [Net Amount])"

    reference = DAXExpression(dax).unqualified_references[0]

    assert isinstance(reference, DAXUnqualifiedReference)
    assert reference.name == "Net Amount"
    assert dax[reference.token.start:reference.token.stop + 1] == "[Net Amount]"
    assert reference.row_context_tables == ["Fact Sales"]


def test_two_unqualified_references_are_equal_by_name_and_tables():
    in_sales, in_sales_again, in_costs, alone = DAXExpression("SUMX(Sales, [Amount]) + SUMX(Sales, [Amount]) + SUMX(Costs, [Amount]) + [Amount]").unqualified_references

    assert in_sales == in_sales_again
    assert hash(in_sales) == hash(in_sales_again)
    assert in_sales != in_costs
    assert in_sales != alone
    assert len({in_sales, in_sales_again, in_costs, alone}) == 3


@pytest.mark.xfail(strict=True, reason="The table behind a variable is not followed")
def test_the_table_behind_a_variable():
    assert row_contexts("VAR Big = FILTER(Sales, Sales[Quantity] > 1) RETURN SUMX(Big, [Amount])") == [("Amount", ["Sales"])]


@pytest.mark.xfail(strict=True, reason="Only the first argument of a call inside an argument is followed")
def test_the_table_inside_a_call_that_takes_a_number_first():
    assert row_contexts("SUMX(TOPN(10, Sales, Sales[Amount]), [Amount])") == [("Amount", ["Sales"])]


# endregion
