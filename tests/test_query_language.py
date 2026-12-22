"""Telling a DAX query from an MDX query. Every text is hand-written."""
import pytest

from src.PyDAX import query_language

QUERIES = [
    ("EVALUATE", "EVALUATE Sales", "DAX"),
    ("DEFINE", "DEFINE MEASURE Sales[Total] = 1 EVALUATE {[Total]}", "DAX"),
    ("lower case", "evaluate 'Sales'", "DAX"),
    ("EVALUATE and a parenthesis", "EVALUATE(Sales)", "DAX"),
    ("EVALUATE and a curly brace", "EVALUATE{1}", "DAX"),
    ("DAX after comments", "-- first\n// second\n/* third */ EVALUATE Sales", "DAX"),
    ("DAX that orders by a column", "EVALUATE Sales ORDER BY Sales[Amount]", "DAX"),
    ("WITH MEMBER", "WITH MEMBER [Measures].[Margin] AS 1 SELECT [Measures].[Margin] ON 0 FROM [Sales]", "MDX"),
    ("WITH SET", "with set [Cities] as {} select [Cities] on 0 from [Sales]", "MDX"),
    ("WITH MEMBER and no axis", "WITH MEMBER [Measures].[Margin] AS 1 SELECT FROM [Sales] WHERE [Measures].[Margin]", "MDX"),
    ("WITH SET and no axis", "WITH SET [Cities] AS {} SELECT FROM [Sales]", "MDX"),
    ("ON COLUMNS", "SELECT [Measures].[Sales Amount] ON COLUMNS FROM [Sales]", "MDX"),
    ("ON ROWS", "SELECT [Customer].[City].Members ON ROWS FROM [Sales]", "MDX"),
    ("ON 0", "SELECT [Measures].[Sales Amount] ON 0 FROM [Sales]", "MDX"),
    ("ON 1", "SELECT [Customer].[City].Members ON 1 FROM [Sales]", "MDX"),
    ("MDX after a comment", "/* monthly sales */\nSELECT [Measures].[Sales Amount] ON 0 FROM [Sales]", "MDX"),
    ("a single DAX expression", "SUM(Sales[Amount])", None),
    ("SQL", "SELECT Amount FROM Sales WHERE Year = 2024", None),
    ("SQL that joins", "SELECT s.Amount FROM Sales s JOIN Customer c ON s.CustomerId = c.Id", None),
    ("an axis named in a comment", "SELECT Amount FROM Sales -- ON COLUMNS", None),
    ("an axis named in a text", 'SELECT "ON ROWS" FROM Sales', None),
    ("an axis named in brackets", "SELECT [On] [Rows] FROM Flags", None),
    ("a column named EVALUATE", "[EVALUATE] + 1", None),
    ("a table named Define", "'Define'[Amount] * 2", None),
    ("a text that says EVALUATE", '"EVALUATE" & Sales[Name]', None),
    ("names in brackets that say WITH MEMBER", "[With] [Member]", None),
    ("ON and another number", "SELECT [Measures].[A] ON 10 FROM [Sales]", None),
    ("DEFINE later in the text", "SELECT [DEFINE] FROM Sales", None),
    ("an empty text", "", None),
    ("only a comment", "-- EVALUATE Sales", None),
]


@pytest.mark.parametrize("text, expected", [pytest.param(text, expected, id=name) for name, text, expected in QUERIES])
def test_query_language(text, expected):
    assert query_language(text) == expected


@pytest.mark.parametrize("text", [None, 12, ["EVALUATE Sales"]])
def test_a_value_that_is_no_text_has_no_language(text):
    assert query_language(text) is None
