"""MDX queries with what PyDAX must read in each of them.

Every text is hand-written, with the names of Microsoft's Adventure Works sample. To add a case, copy one and change it.
A field that is left out means "none": an example without measures fails as soon as PyDAX finds a measure.
"""
import pickle
from dataclasses import dataclass, field

import pytest

from src.PyDAX import MDXDefinition, MDXExpression, MDXName, MDXReference


@dataclass(frozen=True)
class MdxExample:
    name: str
    mdx: str
    #: The names that are no measures, as MDX writes them: '[Customer].[City]'
    names: list[str] = field(default_factory=list)
    #: The measures, by their name alone: 'Sales Amount' for [Measures].[Sales Amount]
    measures: list[str] = field(default_factory=list)
    #: What the query defines: 'MEMBER [Measures].[Margin]', 'SET [Top Cities]'
    definitions: list[str] = field(default_factory=list)
    #: The cubes after FROM: '[Adventure Works]'
    cubes: list[str] = field(default_factory=list)


def expected(example: MdxExample) -> dict[str, set[str]]:
    return {
        "names": set(example.names),
        "measures": set(example.measures),
        "definitions": set(example.definitions),
        "cubes": set(example.cubes),
    }


def read(mdx: str) -> dict[str, set[str]]:
    """What PyDAX reads in a query, in the form of 'expected'."""
    expression = MDXExpression(mdx)
    return {
        "names": {str(reference) for reference in expression.references if not reference.is_measure},
        "measures": {reference.parts[1] for reference in expression.references if reference.is_measure},
        "definitions": {f"{definition.kind} {definition}" for definition in expression.definitions},
        "cubes": {str(cube) for cube in expression.cubes},
    }


def lowercase(references: dict[str, set[str]]) -> dict[str, set[str]]:
    return {kind: {name.lower() for name in names} for kind, names in references.items()}


EXAMPLES = [
    MdxExample(
        name="query of a query designer",
        mdx="""
            SELECT NON EMPTY { [Measures].[Internet Sales Amount], [Measures].[Internet Order Count] } ON COLUMNS,
            NON EMPTY { ([Customer].[Country].[Country].ALLMEMBERS * [Product].[Category].[Category].ALLMEMBERS ) }
            DIMENSION PROPERTIES MEMBER_CAPTION, MEMBER_UNIQUE_NAME ON ROWS
            FROM [Adventure Works]
            CELL PROPERTIES VALUE, BACK_COLOR, FORE_COLOR, FORMATTED_VALUE, FORMAT_STRING
        """,
        names=["[Customer].[Country].[Country]", "[Product].[Category].[Category]"],
        measures=["Internet Sales Amount", "Internet Order Count"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member and a set of the query",
        mdx="""
            WITH MEMBER [Measures].[Margin] AS [Measures].[Sales Amount] - [Measures].[Total Product Cost]
                 SET [Top Cities] AS Head([Customer].[City].Members, 5)
            SELECT { [Measures].[Margin], [Measures].[Order Quantity] } ON 0, [Top Cities] ON 1
            FROM [Adventure Works]
        """,
        names=["[Customer].[City]"],
        measures=["Sales Amount", "Total Product Cost", "Order Quantity"],
        definitions=["MEMBER [Measures].[Margin]", "SET [Top Cities]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a defined name in another case",
        mdx="WITH MEMBER [Measures].[Margin] AS 1 SELECT { [MEASURES].[margin], measures.[MARGIN], [margin] } ON 0 FROM [Adventure Works]",
        definitions=["MEMBER [Measures].[Margin]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member without a dimension",
        mdx="""
            WITH MEMBER Margin AS [Measures].[Sales Amount] - [Measures].[Total Product Cost]
            SELECT { Margin, [Measures].[Margin], [Margin] } ON COLUMNS FROM [Adventure Works]
        """,
        measures=["Sales Amount", "Total Product Cost"],
        definitions=["MEMBER [Margin]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member without brackets on Measures",
        mdx="WITH MEMBER Measures.Margin AS Measures.[Sales Amount] * 2 SELECT [Measures].[Margin] ON 0 FROM [Adventure Works]",
        measures=["Sales Amount"],
        definitions=["MEMBER [Measures].[Margin]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member of the query on a hierarchy reads the hierarchy",
        mdx="""
            WITH MEMBER [Product].[Category].[Twice] AS [Measures].[Sales Amount] * 2
            SELECT [Measures].[Sales Amount] ON 0, { [Product].[Category].[Twice] } ON 1
            FROM [Adventure Works]
        """,
        names=["[Product].[Category]"],
        measures=["Sales Amount"],
        definitions=["MEMBER [Product].[Category].[Twice]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member of the query under the key of a member",
        mdx="""
            WITH MEMBER [Date].[Calendar].[Calendar Year].&[2024].[Twice] AS [Measures].[Sales Amount] * 2
                 MEMBER [Date].[Calendar].[Calendar Year].&[2024].[Sum] AS Sum([Customer].[City].Members, [Measures].[Tax Amount])
            SELECT [Measures].[Order Quantity] ON 0 FROM [Adventure Works]
        """,
        names=["[Date].[Calendar].[Calendar Year]", "[Customer].[City]"],
        measures=["Sales Amount", "Tax Amount", "Order Quantity"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a dimension without brackets is not read, and its hierarchy is no name of its own",
        mdx="SELECT [Measures].[Sales Amount] ON 0, Product.[Category].Members ON 1 FROM [Adventure Works]",
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="the alias of a set",
        mdx="""
            SELECT [Measures].[Sales Amount] ON 0,
                   Generate(Head([Customer].[City].Members, 5) AS [First Cities], { [First Cities].Current }) ON 1
            FROM [Adventure Works]
        """,
        names=["[Customer].[City]"],
        measures=["Sales Amount"],
        definitions=["SET [First Cities]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="the key of a member",
        mdx="""
            SELECT [Measures].[Sales Amount] ON 0
            FROM [Adventure Works]
            WHERE ([Date].[Calendar Year].&[2024], [Date].[Calendar].[Month].&[2024]&[7], [Customer].[Customer Geography].[Country].&[CH].[Zurich])
        """,
        names=["[Date].[Calendar Year]", "[Date].[Calendar].[Month]", "[Customer].[Customer Geography].[Country]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a member by its names",
        mdx="SELECT { [Product].[Product Categories].[Bikes].[Mountain Bikes] } ON 0 FROM [Adventure Works]",
        names=["[Product].[Product Categories].[Bikes].[Mountain Bikes]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="functions and properties after a name",
        mdx="""
            WITH MEMBER [Measures].[City Key] AS [Customer].[City].CurrentMember.Properties("Key")
                 MEMBER [Measures].[City Name] AS [Customer].[City].currentmember.member_caption
                 MEMBER [Measures].[Share] AS [Measures].[Sales Amount] / ([Measures].[Sales Amount], [Customer].[City].CurrentMember.Parent)
            SELECT { [Measures].[City Key], [Measures].[City Name], [Measures].[Share] } ON COLUMNS,
                   [Customer].[Customer Geography].[City].Members.Item(0).Children ON ROWS
            FROM [Adventure Works]
        """,
        names=["[Customer].[City]", "[Customer].[Customer Geography].[City]"],
        measures=["Sales Amount"],
        definitions=["MEMBER [Measures].[City Key]", "MEMBER [Measures].[City Name]", "MEMBER [Measures].[Share]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="query parameters",
        mdx="""
            SELECT [Measures].[Sales Amount] ON COLUMNS, StrToSet(@[CustomerCountry], CONSTRAINED) ON ROWS
            FROM [Adventure Works]
            WHERE (StrToMember(@Year), IIF(@Detail = "No", [Product].[Category].[All], [Product].[Category].[Category]))
        """,
        names=["[Product].[Category].[All]", "[Product].[Category].[Category]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="Measures alone names no measure",
        mdx="SELECT Head([Measures].AllMembers, 3) ON 0, [Measures].Members ON 1 FROM [Adventure Works]",
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="Measures in any case, with or without brackets",
        mdx="SELECT { [MEASURES].[Sales Amount], measures.[Order Quantity], Measures.[Tax Amount] } ON 0 FROM [Adventure Works]",
        measures=["Sales Amount", "Order Quantity", "Tax Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="one name alone",
        mdx="SELECT { [Sales Amount] } ON 0, [Customer].Members ON 1 FROM [Adventure Works]",
        names=["[Sales Amount]", "[Customer]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="the call of a stored procedure",
        mdx="SELECT [Measures].[Sales Amount] ON 0, [MyLibrary].[TopCustomers](5, [Customer].[City].Members) ON 1 FROM [Adventure Works]",
        names=["[Customer].[City]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a query inside FROM",
        mdx="""
            SELECT [Measures].[Sales Amount] ON COLUMNS, [Customer].[Country].[Country].ALLMEMBERS ON ROWS
            FROM ( SELECT ( { [Date].[Calendar Year].&[2024] } ) ON COLUMNS
                   FROM ( SELECT ( StrToSet(@ProductCategory, CONSTRAINED) ) ON COLUMNS FROM [Adventure Works] ) )
        """,
        names=["[Customer].[Country].[Country]", "[Date].[Calendar Year]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a cube without brackets",
        mdx="SELECT [Measures].[Sales Amount] ON 0 FROM Sales WHERE [Date].[Calendar Year].&[2024]",
        names=["[Date].[Calendar Year]"],
        measures=["Sales Amount"],
        cubes=["[Sales]"],
    ),
    MdxExample(
        name="names in comments and in texts",
        mdx="""
            -- [Hidden].[One]
            // [Hidden].[Two]
            /* [Hidden].[Three] */
            WITH MEMBER [Measures].[Label] AS "[In].[A Text]" + 'and [In].[Another Text]'
            SELECT [Measures].[Label] ON 0 FROM [Adventure Works]
        """,
        definitions=["MEMBER [Measures].[Label]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="a bracket inside a name",
        mdx="SELECT [Measures].[Sales [EUR]]] ON 0, [Product].[Size [cm]]].Members ON 1 FROM [Adventure Works]",
        names=["[Product].[Size [cm]]]"],
        measures=["Sales [EUR]"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="member properties of an axis",
        mdx="""
            SELECT [Measures].[Sales Amount] ON 0,
                   [Customer].[Customer].[Customer].Members DIMENSION PROPERTIES MEMBER_CAPTION, [Customer].[Customer].[Customer].[Phone] ON 1
            FROM [Adventure Works]
        """,
        names=["[Customer].[Customer].[Customer]", "[Customer].[Customer].[Customer].[Phone]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
    MdxExample(
        name="names that are words of MDX",
        mdx="SELECT { [Measures].[From], [Measures].[As] } ON 0, [Set].[Member].[As].Members ON 1 FROM [Select] WHERE [With].[On].&[1]",
        names=["[Set].[Member].[As]", "[With].[On]"],
        measures=["From", "As"],
        cubes=["[Select]"],
    ),
    MdxExample(
        name="sets crossed with a star",
        mdx="SELECT {[Measures].[Sales Amount]}*[Date].[Calendar Year].[Calendar Year] ON 0 FROM [Adventure Works]",
        names=["[Date].[Calendar Year].[Calendar Year]"],
        measures=["Sales Amount"],
        cubes=["[Adventure Works]"],
    ),
]


@pytest.mark.parametrize("example", [pytest.param(example, id=example.name) for example in EXAMPLES])
def test_references(example):
    assert read(example.mdx) == expected(example)


@pytest.mark.parametrize("example", [pytest.param(example, id=example.name) for example in EXAMPLES])
def test_the_casing_changes_nothing(example):
    assert lowercase(read(example.mdx.lower())) == lowercase(expected(example))
    assert lowercase(read(example.mdx.upper())) == lowercase(expected(example))


@pytest.mark.parametrize("example", [pytest.param(example, id=example.name) for example in EXAMPLES])
def test_every_name_points_at_its_text(example):
    expression = MDXExpression(example.mdx)

    for name in expression.references + expression.definitions + expression.cubes:
        written = [example.mdx[token.start:token.stop + 1] for token in name.tokens]
        bracketed = ["[" + part.replace("]", "]]") + "]" for part in name.parts]
        assert written in (bracketed, list(name.parts), [".".join(name.parts)], [name.parts[0]] + bracketed[1:])


def test_the_parts_of_a_reference():
    reference = MDXExpression("SELECT [Customer].[Customer Geography].[City].&[12].Children ON 0 FROM [Adventure Works]").references[0]

    assert isinstance(reference, MDXReference)
    assert reference.parts == ("Customer", "Customer Geography", "City")
    assert [token.text for token in reference.tokens] == ["Customer", "Customer Geography", "City"]
    assert not reference.is_measure
    assert str(reference) == "[Customer].[Customer Geography].[City]"


def test_a_measure_is_the_second_part():
    reference = MDXExpression("SELECT Measures.[Sales Amount] ON 0 FROM [Adventure Works]").references[0]

    assert reference.is_measure
    assert reference.parts == ("Measures", "Sales Amount")


def test_the_references_keep_the_order_and_the_repeats_of_the_text():
    expression = MDXExpression("SELECT { [Measures].[B], [Measures].[A], [Measures].[B] } ON 0, [Customer].[City].Members ON 1 FROM [Adventure Works]")

    assert [str(reference) for reference in expression.references] == ["[Measures].[B]", "[Measures].[A]", "[Measures].[B]", "[Customer].[City]"]


def test_a_definition_names_its_kind():
    member, named_set, alias = MDXExpression(
        "WITH MEMBER [Measures].[Margin] AS 1 SET [Cities] AS [Customer].[City].Members SELECT Head([Cities], 2) AS [First] ON 0 FROM [Adventure Works]"
    ).definitions

    assert isinstance(member, MDXDefinition)
    assert (member.kind, member.parts) == (MDXDefinition.MEMBER, ("Measures", "Margin"))
    assert (named_set.kind, named_set.parts) == (MDXDefinition.SET, ("Cities",))
    assert (alias.kind, alias.parts) == (MDXDefinition.SET, ("First",))
    assert (MDXDefinition.MEMBER, MDXDefinition.SET) == ("MEMBER", "SET")


def test_names_are_equal_by_their_parts_and_their_class():
    first = MDXExpression("SELECT [Customer].[City].Members ON 0 FROM [Adventure Works]").references[0]
    second = MDXExpression("SELECT\n  [Customer].[City].Children ON 1 FROM [Other]").references[0]
    other = MDXExpression("SELECT [Customer].[Country].Members ON 0 FROM [Adventure Works]").references[0]
    defined_set = MDXExpression("WITH SET [Cities] AS {} SELECT [Cities] ON 0 FROM [Adventure Works]").definitions[0]
    defined_member = MDXExpression("WITH MEMBER [Cities] AS 1 SELECT [Cities] ON 0 FROM [Adventure Works]").definitions[0]
    cube = MDXExpression("SELECT [Measures].[A] ON 0 FROM [Cities]").cubes[0]

    assert first == second
    assert hash(first) == hash(second)
    assert first != other
    assert defined_set != defined_member
    assert isinstance(cube, MDXName)
    assert cube != defined_set
    assert defined_set != cube


@pytest.mark.parametrize("mdx", ["", "   ", None, 12, "-- only a comment"])
def test_a_text_without_a_query_gives_nothing(mdx):
    expression = MDXExpression(mdx)

    assert expression.references == []
    assert expression.definitions == []
    assert expression.cubes == []


def test_the_text_is_kept():
    mdx = "SELECT [Measures].[Sales Amount] ON 0 FROM [Adventure Works]"

    assert MDXExpression(mdx).mdx_expression == mdx
    assert str(MDXExpression(mdx)) == mdx


def test_a_broken_query_raises_nothing():
    expression = MDXExpression("WITH MEMBER AS SELECT { [Measures].[Sales Amount], ( ON 0 FROM WHERE [Date].[Calendar Year].&[")

    assert [str(reference) for reference in expression.references] == ["[Measures].[Sales Amount]", "[Date].[Calendar Year]"]


def test_the_word_member_without_as_defines_nothing():
    expression = MDXExpression("SELECT Member [Measures].[Sales Amount] ON 0 FROM [Adventure Works]")

    assert expression.definitions == []
    assert [str(reference) for reference in expression.references] == ["[Measures].[Sales Amount]"]


def test_an_expression_survives_pickle():
    expression = MDXExpression("WITH SET [Cities] AS [Customer].[City].Members SELECT [Cities] ON 0, [Measures].[Sales Amount] ON 1 FROM [Adventure Works]")

    restored = pickle.loads(pickle.dumps(expression))

    assert restored.mdx_expression == expression.mdx_expression
    assert restored.references == expression.references
    assert restored.definitions == expression.definitions
    assert restored.cubes == expression.cubes
    assert [reference.tokens for reference in restored.references] == [reference.tokens for reference in expression.references]


LIMITS = [
    (
        "A name without brackets is only read as Measures in front of a bracket",
        MdxExample(
            name="names without brackets",
            mdx="SELECT Measures.SalesAmount ON 0, Product.Category.Members ON 1 FROM [Adventure Works]",
            names=["[Product].[Category]"],
            measures=["SalesAmount"],
            cubes=["[Adventure Works]"],
        ),
    ),
    (
        "A name inside a text is not read",
        MdxExample(
            name="a name in a text",
            mdx='SELECT [Measures].[Sales Amount] ON 0 FROM [Adventure Works] WHERE StrToMember("[Date].[Calendar Year].&[2024]")',
            names=["[Date].[Calendar Year]"],
            measures=["Sales Amount"],
            cubes=["[Adventure Works]"],
        ),
    ),
    (
        "The expression of a member written as a text in single quotes is not read",
        MdxExample(
            name="an expression in single quotes",
            mdx="WITH MEMBER [Measures].[Margin] AS '[Measures].[Sales Amount] - [Measures].[Total Product Cost]' SELECT [Measures].[Margin] ON 0 FROM [Adventure Works]",
            measures=["Sales Amount", "Total Product Cost"],
            definitions=["MEMBER [Measures].[Margin]"],
            cubes=["[Adventure Works]"],
        ),
    ),
    (
        "A measure the query defines in DAX is read as a reference",
        MdxExample(
            name="WITH MEASURE",
            mdx="WITH MEASURE 'Sales'[Margin] = SUM(Sales[Amount]) SELECT [Measures].[Margin] ON 0 FROM [Model]",
            cubes=["[Model]"],
        ),
    ),
]


@pytest.mark.parametrize("example", [
    pytest.param(example, id=example.name, marks=pytest.mark.xfail(strict=True, reason=reason)) for reason, example in LIMITS
])
def test_known_limits(example):
    assert read(example.mdx) == expected(example)
