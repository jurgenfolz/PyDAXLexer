import pytest
from antlr4 import InputStream, Token

from src.PyDAX import DAXExpression
from src.PyDAX.PyDAXLexer import PyDAXLexer


def lex(dax: str) -> list[tuple[str, str]]:
    """(token name, text) of every token that is not whitespace or a comment."""
    lexer = PyDAXLexer(InputStream(dax))
    lexer.removeErrorListeners()
    return [
        (lexer.symbolicNames[token.type], token.text)
        for token in lexer.getAllTokens()
        if token.channel in (Token.DEFAULT_CHANNEL, PyDAXLexer.KEYWORD_CHANNEL)
    ]


def token_names(dax: str) -> list[str]:
    return [name for name, _ in lex(dax)]


# region Keywords in any casing

@pytest.mark.parametrize("dax", [
    "calculate(sum(Sales[Amount]), filter(Sales, Sales[Qty] > 1))",
    "Calculate(Sum(Sales[Amount]), Filter(Sales, Sales[Qty] > 1))",
    "cALCULATE(sUM(Sales[Amount]), fILTER(Sales, Sales[Qty] > 1))",
])
def test_keywords_are_recognized_in_any_casing(dax):
    assert token_names(dax) == token_names("CALCULATE(SUM(Sales[Amount]), FILTER(Sales, Sales[Qty] > 1))")
    assert token_names(dax)[0] == "CALCULATE"


def test_token_text_keeps_the_casing_of_the_input():
    assert lex("Calculate([Sales])")[0] == ("CALCULATE", "Calculate")


def test_statement_keywords_in_lowercase():
    assert token_names("var x = 1 return x") == ["VAR", "TABLE_OR_VARIABLE", "ASSIGNMENT", "INTEGER_LITERAL", "RETURN", "TABLE_OR_VARIABLE"]


def test_function_names_with_dots_in_lowercase():
    assert token_names("norm.s.dist(1, true)") == ["NORMSDIST", "OPEN_PARENS", "INTEGER_LITERAL", "COMMA", "TRUE", "CLOSE_PARENS"]


def test_date_literal_prefix_in_lowercase():
    assert lex('dt"2024-01-31"') == [("DATE_LITERAL", "2024-01-31")]


def test_lowercase_function_is_not_a_table_or_a_udf(make_artifact_ref):
    expr = DAXExpression("calculate([Total Sales], all(Sales))")

    assert expr.table_column_references == [make_artifact_ref(table_name="", artifact_name="Total Sales")]
    assert [t.name for t in expr.table_references] == ["Sales"]
    assert expr.function_references == []


def test_lowercase_var_and_return():
    expr = DAXExpression("var x = COUNTROWS(Sales) return x + 1")

    assert [v.name for v in expr.variables] == ["x"]
    assert [v.name for v in expr.variable_references] == ["x"]
    assert [t.name for t in expr.table_references] == ["Sales"]


def test_variable_referenced_in_another_casing():
    expr = DAXExpression("VAR Total = 1 RETURN total")

    assert [v.name for v in expr.variables] == ["Total"]
    assert [v.name for v in expr.variable_references] == ["total"]
    assert expr.table_references == []


@pytest.mark.parametrize("dax, rule_attribute", [
    ("iferror(1, 0)", "avoid_using_iferror_function"),
    ("IfError(1, 0)", "avoid_using_iferror_function"),
    ("intersect(Table1, Table2)", "use_the_treatas_function_instead_of_intersect"),
    ("evaluateandlog([Sales])", "evaluateandlog_should_not_be_used_in_production_models"),
    ("calculate([Sales], filter(Sales, Sales[Qty] > 1))", "filter_column_values"),
    ("calculate([Sales], filter(Sales, [Total] > 1))", "filter_measure_values_by_columns"),
    ("var unused = 1 return 2", "unused_variables"),
])
def test_rules_catch_keywords_in_any_casing(dax, rule_attribute):
    rule = getattr(DAXExpression(dax), rule_attribute)

    assert rule.violated is True
    assert rule.number_of_violations == 1

# endregion

# region Names that are spelled like a keyword

@pytest.mark.parametrize("dax, table, column", [
    ("TOTALYTD([Sales], Calendar[Date])", "Calendar", "Date"),
    ("CALCULATE([Sales], Product[Color] = \"Red\")", "Product", "Color"),
    ("SELECTEDVALUE(Year[Year])", "Year", "Year"),
    ("MAX(DATE[Date])", "DATE", "Date"),
    ("MAX(Calendar [Date])", "Calendar", "Date"),
])
def test_table_named_like_a_function_qualifies_its_column(dax, table, column, make_artifact_ref):
    expr = DAXExpression(dax)

    assert make_artifact_ref(table_name=table, artifact_name=column) in expr.table_column_references
    assert expr.function_references == []


def test_table_named_like_a_function_on_its_own():
    assert token_names("COUNTROWS(Product)") == ["COUNTROWS", "OPEN_PARENS", "TABLE_OR_VARIABLE", "CLOSE_PARENS"]
    assert [t.name for t in DAXExpression("COUNTROWS(Product)").table_references] == ["Product"]


def test_variable_named_like_a_function():
    expr = DAXExpression("VAR Rank = RANKX(ALL(Sales), [Total]) RETURN Rank")

    assert [v.name for v in expr.variables] == ["Rank"]
    assert [v.name for v in expr.variable_references] == ["Rank"]
    assert expr.unused_variables.violated is False


def test_variable_named_like_an_argument_keyword():
    dax = "VAR Year = YEAR(TODAY()) RETURN Year + 1"
    expr = DAXExpression(dax)

    assert [v.name for v in expr.variables] == ["Year"]
    assert [v.name for v in expr.variable_references] == ["Year"]
    # Only the call is still the YEAR function
    assert lex(dax).count(("YEAR", "YEAR")) == 1
    assert ("YEAR", "Year") not in lex(dax)


# Power BI Desktop runs COUNTROWS(<word>) for each of these tables without quotes
@pytest.mark.parametrize("table", [
    "Year", "Quarter", "Month", "Week", "Day", "Hour", "Minute", "Second", "Currency", "Abs", "Text", "Integer", "Double",
    "String", "Boolean", "Datetime", "Variant", "Int64", "Decimal", "Numeric", "First", "Last", "Blanks", "Keep", "Rel",
    "Both", "None", "OneWay", "Alphabetical", "Expr", "Val", "Scalar", "AnyVal", "AnyRef",
])
def test_table_named_like_an_option_on_its_own(table):
    for name in (table, table.lower(), table.upper()):
        expr = DAXExpression(f"COUNTROWS({name})")

        assert [t.name for t in expr.table_references] == [name]
        assert expr.function_references == []


# Power BI Desktop reads the table Year in each of these places
@pytest.mark.parametrize("dax", [
    "Year",
    "EVALUATE Year",
    "CROSSJOIN(Sales, Year)",
    "CALCULATE([Total], Year)",
    "UNION(Sales, Year)",
    "TOPN(1, Year)",
    "1 IN Year",
    "COUNTROWS((Year))",
    "VAR t = Year RETURN COUNTROWS(t)",
    "VAR x = 1 RETURN Year",
    "MyFunction(1, Year)",
    "DATEADD(Calendar[Date], COUNTROWS(Year), YEAR)",
    "DATEADD(Calendar[Date], -1, YEAR) + SUMX(Sales, COUNTROWS(CROSSJOIN(Sales, Year)))",
])
def test_table_named_like_an_option_in_any_place(dax):
    assert "Year" in [t.name for t in DAXExpression(dax).table_references]
    assert "YEAR" not in [t.name for t in DAXExpression(dax).table_references]


@pytest.mark.parametrize("word", ["ORDER", "START", "ASC", "DESC", "SKIP", "DENSE", "AND", "OR", "TRUE", "FALSE", "AT", "BY", "DEFINE"])
def test_reserved_word_is_never_a_table(word):
    assert DAXExpression(f"COUNTROWS({word})").table_references == []


@pytest.mark.parametrize("dax", [
    "VAR x = 1 RETURN [Sales]",
    "IF(NOT [Sales], 1, 0)",
    "IF(not[Sales], 1, 0)",
])
def test_keyword_before_a_measure_does_not_become_its_table(dax, make_artifact_ref):
    assert DAXExpression(dax).table_column_references == [make_artifact_ref(table_name="", artifact_name="Sales")]


@pytest.mark.parametrize("dax", [
    "DATEADD(Calendar[Date], -1, YEAR)",
    "DATEADD(Calendar[Date], -1, year)",
    "DATEADD(Calendar[Date], -1, /* back */ YEAR)",
    "DATEADD(Calendar[Date], IF([x] > 0, 1, 2), MONTH)",
    "DATEDIFF([Start], [End], Day)",
    "DATESINPERIOD(Calendar[Date], MAX(Calendar[Date]), -1, week)",
    "PARALLELPERIOD(Calendar[Date], -1, Quarter)",
    "WINDOW(1, ABS, -1, ABS)",
    "WINDOW(-1, rel, 0, REL, ORDERBY(Sales[Date], ASC BLANKS LAST), FIRST, PARTITIONBY(Sales[Id]))",
    "RANK(DENSE, ORDERBY(Sales[Date], DESC BLANKS FIRST), LAST)",
    "RUNNINGSUM([Sales], NONE)",
    "MOVINGAVERAGE([Sales], 12, FALSE, KEEP)",
    "FIRST([Sales], none)",
    "CROSSFILTER(Sales[Id], Product[Id], both)",
    "CROSSFILTER(Sales[Id], Product[Id], OneWay_LeftFiltersRight)",
    "CONVERT([Sales], integer)",
    "DATATABLE(\"Name\", STRING, \"Price\", currency, {{\"a\", 1}})",
    "EXTERNALMEASURE(\"Sales\", DOUBLE, \"DirectQuery to AS - Sales\")",
    "PATHITEM(Employee[Path], 1, INTEGER)",
    "PATHITEMREVERSE(Employee[Path], 1, text)",
    "IF(true, 1, 0)",
    "RANKX(ALL(Sales[Id]), [Sales], , desc, skip)",
])
def test_argument_keywords_are_not_tables(dax):
    assert DAXExpression(dax).table_references == []


def test_words_of_a_function_parameter_are_not_tables():
    expr = DAXExpression("(x : SCALAR INT64 VAL, t : ANYREF EXPR) => x")

    assert expr.table_references == []


def test_option_next_to_a_table_with_the_same_name():
    expr = DAXExpression("DATEDIFF([Start], [End], Day) + COUNTROWS(Day)")

    assert [t.name for t in expr.table_references] == ["Day"]
    assert expr.table_references[0].token.start == expr.dax_expression.rindex("Day")


@pytest.mark.parametrize("dax", [
    "SUM /* total */ (Sales[Amount])",
    "SUM\n(\n    Sales[Amount]\n)",
])
def test_function_call_with_a_comment_or_newline_before_the_parenthesis(dax):
    assert token_names(dax)[0] == "SUM"


def test_reset_gives_the_same_tokens_again():
    lexer = PyDAXLexer(InputStream("VAR Year = 1 RETURN Year + COUNTROWS(Product) + COUNTROWS(Day) + DATEDIFF([a], [b], DAY"))
    lexer.removeErrorListeners()

    first = [(t.type, t.channel, t.text) for t in lexer.getAllTokens()]
    lexer.reset()
    second = [(t.type, t.channel, t.text) for t in lexer.getAllTokens()]

    assert first == second

# endregion
