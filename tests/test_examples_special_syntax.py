"""Short expressions for the parts of DAX that are easy to misread, with what PyDAX must read in each of them.

The rules that are not obvious were checked in Power BI Desktop: the characters a name may contain, the forms of a number,
comments inside comments, and where a variable or a parameter hides a table with the same name.
"""
import pytest

from .dax_example import Example, expected, parameters, read

# region Calls

CALLS = [
    Example(
        name="bare measure as the first argument",
        dax="MyFunction([Sales], 2)",
        columns=["[Sales]"],
        functions=["MyFunction"],
    ),
    Example(
        name="table with a measure in brackets right after it is no call",
        dax="SUMX(Sales, Sales [Amount])",
        columns=["Sales[Amount]"],
        tables=["Sales"],
    ),
    Example(
        name="comment between the function and its arguments",
        dax="MyFunction /* why */ ( /* this one */ [Sales] )",
        columns=["[Sales]"],
        functions=["MyFunction"],
    ),
    Example(
        name="function with dots in its name",
        dax="DaxLib.Convert.CelsiusToFahrenheit([Temperature])",
        columns=["[Temperature]"],
        functions=["DaxLib.Convert.CelsiusToFahrenheit"],
    ),
    Example(
        name="parts of the name are DAX functions",
        dax="My.Date.Sum(Sales[Date], Year)",
        columns=["Sales[Date]"],
        tables=["Year"],
        functions=["My.Date.Sum"],
    ),
    Example(
        name="call inside a call",
        dax="Outer.One(Inner_Two([Sales]), Product)",
        columns=["[Sales]"],
        tables=["Product"],
        functions=["Outer.One", "Inner_Two"],
    ),
    Example(
        name="quoted table as the first argument",
        dax="MyFunction('Sales Order')",
        tables=["Sales Order"],
        functions=["MyFunction"],
    ),
    Example(
        name="visual calculation with a field of the visual",
        dax="RUNNINGSUM([Sales Amount])",
        columns=["[Sales Amount]"],
    ),
    Example(
        name="visual calculation with several fields",
        dax="DIVIDE([Sales Amount], COLLAPSE([Sales Amount], 1)) - PREVIOUS([Sales Amount])",
        columns=["[Sales Amount]"],
    ),
]

# endregion

# region Parameters of user-defined functions

PARAMETERS = [
    Example(
        name="no parameter",
        dax="() => [MyMeasure] + 42",
        columns=["[MyMeasure]"],
    ),
    Example(
        name="parameter without a type",
        dax="(x) => x * 2",
    ),
    Example(
        name="a parameter hides the table with the same name",
        dax="(Sales : ANYREF) => COUNTROWS(Sales)",
    ),
    Example(
        name="parameters named like functions",
        dax="(Year, Month = 3) => DATE(Year, Month, 1)",
    ),
    Example(
        name="parameter read in another casing",
        dax="(Amount : NUMERIC) => AMOUNT + amount",
    ),
    Example(
        name="default value with a call, a column and a table",
        dax="(amount : NUMERIC, rate : NUMERIC = MAX(Rates[Rate]), rows = COUNTROWS(Sales)) => amount * rate * rows",
        columns=["Rates[Rate]"],
        tables=["Sales"],
    ),
    Example(
        name="table next to a parameter",
        dax="(t : TABLE EXPR) => COUNTROWS(t) + COUNTROWS(Product)",
        tables=["Product"],
    ),
    Example(
        name="type on its own line, with a comment",
        dax="""
            (
                x // the value
                    : /* a whole number */ INT64,
                y : DOUBLE
            ) =>
                DIVIDE ( x, y )
        """,
    ),
    Example(
        name="lowercase types",
        dax="(x : scalar int64 val, t : anyref) => COUNTROWS(FILTER(t, [Sales] > x))",
        columns=["[Sales]"],
    ),
    Example(
        name="lowercase function keyword in a query",
        dax="define function Twice = (x : numeric) => x * 2 evaluate { Twice([Sales]) }",
        columns=["[Sales]"],
        functions=["Twice"],
    ),
]

# endregion

# region Variables

VARIABLES = [
    Example(
        name="a variable hides the table with the same name",
        dax="VAR Sales = {1} RETURN COUNTROWS(Sales)",
        variables=["Sales"],
    ),
    Example(
        name="the table is meant inside the expression of the variable",
        dax="VAR Sales = FILTER(Sales, [Value] > 1) RETURN COUNTROWS(Sales)",
        columns=["[Value]"],
        tables=["Sales"],
        variables=["Sales"],
    ),
    Example(
        name="the table is meant before the variable exists",
        dax="VAR x = COUNTROWS(Sales) VAR Sales = {1} RETURN x + COUNTROWS(Sales)",
        tables=["Sales"],
        variables=["x", "Sales"],
    ),
    Example(
        name="a column of the table next to a variable with its name",
        dax="VAR Sales = SUM(Sales[Amount]) RETURN Sales + MAX(Sales[Amount])",
        columns=["Sales[Amount]"],
        variables=["Sales"],
    ),
    Example(
        name="variables inside variables",
        dax="""
            VAR outer =
                VAR inner = SUM(Sales[Amount])
                RETURN inner * 2
            RETURN outer + 1
        """,
        columns=["Sales[Amount]"],
        variables=["inner", "outer"],
    ),
    Example(
        name="variable named like an option of DATEADD",
        dax="VAR Month = 3 RETURN CALCULATE([Sales], DATEADD('Date'[Date], Month, DAY))",
        columns=["[Sales]", "Date[Date]"],
        variables=["Month"],
    ),
    Example(
        name="a keyword on its own line right before the bracket of a measure",
        dax="VAR x = 1\nRETURN\n[Sales] + x",
        columns=["[Sales]"],
        variables=["x"],
    ),
    Example(
        name="names with an underscore and a digit",
        dax="VAR __DS0Core = VALUES(Sales[Id]) VAR _1 = 1 RETURN COUNTROWS(__DS0Core) + _1",
        columns=["Sales[Id]"],
        variables=["__DS0Core", "_1"],
    ),
]

# endregion

# region Queries

QUERIES = [
    Example(
        name="variable read after EVALUATE",
        dax="DEFINE VAR x = FILTER(Sales, Sales[Qty] > 1) EVALUATE x",
        columns=["Sales[Qty]"],
        tables=["Sales"],
        variables=["x"],
    ),
    Example(
        name="measure, variable, table and column in one DEFINE",
        dax="""
            DEFINE
                MEASURE Sales[Total] = SUM(Sales[Amount])
                VAR Limit = 10
                TABLE Big = FILTER(Sales, Sales[Amount] > Limit)
                COLUMN Sales[Is Big] = Sales[Amount] > Limit
            EVALUATE
                SUMMARIZECOLUMNS(Sales[Is Big], "Total", [Total])
        """,
        columns=["Sales[Total]", "Sales[Amount]", "Sales[Is Big]", "[Total]"],
        tables=["Big", "Sales"],
        variables=["Limit"],
    ),
    Example(
        name="lowercase query with order by and start at",
        dax="""
            define measure Sales[Total] = sum(Sales[Amount])
            evaluate values(Product[Color])
            order by Product[Color] asc
            start at "Blue"
        """,
        columns=["Sales[Total]", "Sales[Amount]", "Product[Color]"],
    ),
    Example(
        name="two queries in one text",
        dax="EVALUATE Sales EVALUATE TOPN(1, Product)",
        tables=["Sales", "Product"],
    ),
    Example(
        name="parameters of the query",
        dax="EVALUATE FILTER(Sales, Sales[Date] >= @StartDate && Sales[Date] < @Year)",
        columns=["Sales[Date]"],
        tables=["Sales"],
    ),
]

# endregion

# region Names

NAMES = [
    Example(
        name="escaped quote and escaped bracket",
        dax="SUM('It''s'[a]]b])",
        columns=["It's[a]b]"],
    ),
    Example(
        name="escaped quote and escaped bracket at the end of the names",
        dax="SUM('The boss'''[Sales [EUR]]]) + [[x]]] + COUNTROWS('''The'' boss''')",
        columns=["The boss'[Sales [EUR]]", "[[x]]"],
        tables=["'The' boss'"],
    ),
    Example(
        name="double quote in a name, the sign for inches",
        dax="""SUM('Pipes 10"'[Size "]) + [Screen 27"] + [Sales]""",
        columns=["""Pipes 10"[Size "]""", """[Screen 27"]""", "[Sales]"],
    ),
    Example(
        name="line break in a name, as in the header of an Excel table",
        dax="SUM('Sales\nOrder'[Net\r\nAmount]) + [Sales]",
        columns=["Sales\nOrder[Net\r\nAmount]", "[Sales]"],
    ),
    Example(
        name="brackets, quotes, slashes and dashes inside a measure name",
        dax="""[Sales (EUR) / "net" -- it's // 'x'] + 1""",
        columns=["""[Sales (EUR) / "net" -- it's // 'x']"""],
    ),
    Example(
        name="comment signs inside a table name and inside a text",
        dax="""COUNTROWS('Sales // 2021 /* old */') & "-- // /* text */" """,
        tables=["Sales // 2021 /* old */"],
    ),
    Example(
        name="table names with other scripts",
        dax="SUM('Länder'[Fläche]) + SUM('Країни'[Площа]) + SUM('国'[人口])",
        columns=["Länder[Fläche]", "Країни[Площа]", "国[人口]"],
    ),
    Example(
        name="quoted names of keywords",
        dax="COUNTROWS('Order') + SUM('Order'[Return]) + SUM('Return'[Var]) + COUNTROWS('SUM')",
        columns=["Order[Return]", "Return[Var]"],
        tables=["Order", "SUM"],
    ),
    Example(
        name="keywords inside a text and a comment",
        dax="""IF([Sales] > 0, "VAR x = Sales RETURN IFERROR(", "1 / 2") // INTERSECT(Sales, Product)""",
        columns=["[Sales]"],
    ),
    Example(
        name="quotes inside a text",
        dax='''"He said ""SUM(Sales[Amount])"" to me" & [Sales]''',
        columns=["[Sales]"],
    ),
    Example(
        name="line break between the table and its column",
        dax="SUM(Sales\n[Amount]) + SUM('Sales Order' /* note */ [Amount])",
        columns=["Sales[Amount]", "Sales Order[Amount]"],
    ),
]

# endregion

# region Numbers, operators and comments

NUMBERS = [
    Example(name="exponents", dax="1.5E2 + 1e3 + 2E-1 + 1.5e+2 + 1.E2"),
    Example(name="numbers without digits on one side of the dot", dax=".5 + 5. + 0.5"),
    Example(
        name="numbers next to names",
        dax="Sales2021[Amount2]*1e3+COUNTROWS(E2)",
        columns=["Sales2021[Amount2]"],
        tables=["E2"],
    ),
    Example(
        name="operators without spaces",
        dax='[a]<>[b]||[c]>=1&&NOT[d]==2&"x"&-[e]^2',
        columns=["[a]", "[b]", "[c]", "[d]", "[e]"],
    ),
    Example(
        name="IN with a list of rows",
        dax="""CALCULATE([Sales], (Product[Color], Product[Size]) in {("Red", 1), ("Blue", 2)})""",
        columns=["[Sales]", "Product[Color]", "Product[Size]"],
    ),
    Example(
        name="comment inside a comment",
        dax="1 /* a /* Sales[b] */ Sales[c] */ + [Sales]",
        columns=["[Sales]"],
    ),
    Example(
        name="the three kinds of comments",
        dax="[a] // Sales[x]\n+ [b] -- Sales[y]\n+ [c] /* Sales[z]\n */ + [d]",
        columns=["[a]", "[b]", "[c]", "[d]"],
    ),
]

# endregion

EXAMPLES = CALLS + PARAMETERS + VARIABLES + QUERIES + NAMES + NUMBERS


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_references_and_rules(example):
    assert read(example.dax) == expected(example)
