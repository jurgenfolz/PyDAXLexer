# PyDAX

`PyDAX` is a package designed to analyze DAX expressions. It can extract comments, remove comments, and identify columns and measures referenced in DAX expressions.


## Installation

To install the package, use pip:

```bash
pip install PyDAXLexer
```
## Usage

Here's how to use `PyDAXLexer` to analyze a DAX expression and surface helpful insights.

The example below intentionally violates a few best-practice rules (notably Unused Variables and FILTER patterns), and demonstrates how to:
- Extract comments and remove comments
- Extract table/column/measure references
- Verify best practices and list violating tokens
- Generate HTML highlighting violations

```python
from PyDAX import DAXExpression

if __name__ == '__main__':
    # Intentionally problematic DAX (for demo purposes):
    # Three unused variables
    # FILTER on table+column inside CALCULATE
    # FILTER on table with measure predicate inside CALCULATE
    dax_expression = """
    // Demo measure with intentional violations
    VAR UnusedVar1 = 123
    VAR SalesPerCustomer = SUM(Sales[Amount]) / COUNTROWS(VALUES(Customers[CustomerID]))
    VAR UnusedVar2 = IFERROR(SUM('Sales'[DiscountAmount]), 0)
    RETURN
    CALCULATE(
        [Total Sales],
        FILTER('Sales', 'Sales'[Quantity] > 10), // column filter (violation)
        FILTER('Sales', [Total Sales] > 1000) // table + measure filter (violation)
    )
    """

    # Initialize the analyzer
    expression = DAXExpression(dax_expression)

    #Comments and comment-free expression
    print("Comments:", expression.comments)
    print("Expression without comments:", expression.dax_expression_no_comments)

    #Table/Column/Measure references
    print("Table/Artifact references:")
    for ref in expression.table_column_references:
        # DAXArtifactReference(table_name: str, artifact_name: str)
        print(f" - Table='{ref.table_name}' Artifact='{ref.artifact_name}'")

    #Best practices
    expression.print_best_practices_violations()
    print("Total best-practice violations:", expression.number_of_violations)

    # HTML highlighting (optional)
    # html_code = expression.generate_html_with_violations(name="Demo")
    # expression.save_html_with_violations_to_file("demo_violations.html", name="Demo")
```

## Additional Features

The DAXExpression class provides several utility methods:

- `remove_comments()`: Returns the expression with comments removed (accessible as `dax_expression_no_comments`).
- `extract_comments()`: Returns a list of comment strings (accessible as `comments`).
- `extract_references()`: Finds the references. It fills `table_column_references` (`DAXArtifactReference` objects), `table_references`, `variable_references`, `function_references` (calls of user-defined functions) and `relationship_references` (`USERELATIONSHIP`).
- `generate_html(name: str = "", light: bool = True)`: Generates HTML output with syntax coloring.
- `generate_html_with_violations(name: str = "", light: bool = True)`: Generates HTML and highlights best-practice violations.
- `save_html_to_file(file_name: str, name: str = "", light: bool = True)`: Saves the syntax-colored HTML output to a file.
- `save_html_with_violations_to_file(file_name: str, name: str = "", light: bool = True)`: Saves the violations-highlighted HTML output to a file.

### DAX queries

A DAX query can define names of its own, and it can write a column without its table. Two properties of `DAXExpression` read both. They are read from the tokens on each access, and they change nothing in the lists above.

```python
from PyDAX import DAXExpression

query = DAXExpression("""
    DEFINE
        MEASURE Sales[Total] = SUM(Sales[Amount])
        TABLE Big = FILTER(Sales, [Amount] > 100)
    EVALUATE
        SUMMARIZECOLUMNS(Product[Color], "Total", [Total], "Rows", COUNTROWS(Big))
""")

for definition in query.query_definitions:
    # DAXQueryDefinition: kind is MEASURE, COLUMN, TABLE, VAR or FUNCTION
    print(definition.kind, definition.table_name, definition.name)
# MEASURE Sales Total
# TABLE  Big

for reference in query.unqualified_references:
    # DAXUnqualifiedReference: a name without a table, with the tables whose rows it is evaluated for
    print(reference.name, reference.row_context_tables)
# Amount ['Sales']
# Total []
```

- `query_definitions`: what the query defines between `DEFINE` and `EVALUATE`. Such a name is no object of the model. `table_column_references` and `table_references` still hold it, where it is defined and where it is used, so compare them with this list to leave it out.
- `unqualified_references`: the entries of `table_column_references` without a table, each with `row_context_tables`. A name without a table is a measure, or a column of a table that is being iterated. The tables come from the calls around the name, the nearest first: the table an earlier argument gives, either the table itself (`SUMX(Sales, [Amount])`) or the first argument of a call (`FILTER(ALL(Sales), [Amount] > 100)`). `SUMMARIZECOLUMNS` is left out: it takes a table as a filter. The table behind a variable is not followed.

### MDX queries

MDX writes a name in square brackets, a text and a comment the same way as DAX. `MDXExpression` reads an MDX query with the same lexer.

```python
from PyDAX import MDXExpression, query_language

text = """
    WITH MEMBER [Measures].[Margin] AS [Measures].[Sales Amount] - [Measures].[Total Product Cost]
    SELECT { [Measures].[Margin] } ON COLUMNS, [Customer].[City].Members ON ROWS
    FROM [Adventure Works]
    WHERE [Date].[Calendar Year].&[2024]
"""
print(query_language(text))  # MDX ("DAX" for a DAX query, None for any other text)

query = MDXExpression(text)
for reference in query.references:
    print(reference.parts, reference.is_measure)
# ('Measures', 'Sales Amount') True
# ('Measures', 'Total Product Cost') True
# ('Customer', 'City') False
# ('Date', 'Calendar Year') False
print([str(definition) for definition in query.definitions])  # ['[Measures].[Margin]']
print([str(cube) for cube in query.cubes])                    # ['[Adventure Works]']
```

- `references` (`MDXReference`): the names the query reads from its cube, as their parts. `[Measures].[X]` and `Measures.[X]` are measures (`is_measure`). With two parts or more, the first part is a dimension (a table of a Power BI model), and only the model can tell a column from a hierarchy, or a level from a member. One part alone can be a measure.
- `definitions` (`MDXDefinition`): what the query defines with `WITH MEMBER` and `WITH SET`, and the alias of a set (`... AS [Top]`). A use of such a name is no reference. A member defined on a hierarchy still reads that hierarchy.
- `cubes`: the name after `FROM`.
- Not read as references: a query parameter (`@[City]`), the key of a member (`&[12]`) and what follows it, a function or a property after a name (`.Members`), and the call of a stored procedure.
- Known limits: a name without brackets is read only as `Measures` in front of a bracket, and a name inside a text is not read.

### Best-practices overview

When `DAXExpression` is created, it initializes a set of best-practice rules and verifies them by default. You can access:

- `best_practice_rules`: List of rule instances
- `number_of_violations`: Total count of violations across all rules
- `print_best_practices_violations()`: Print rule names and violating tokens with locations

Included rules (subject to change):
- Use DIVIDE instead of division operator
- Avoid IFERROR
- Use TREATAS instead of INTERSECT
- Filter column values with proper syntax
- Filter measure values by columns, not tables
- Unused variables
- Avoid 1 - x/y syntax
- Avoid EvaluateAndLog in production
- Avoid CALENDARAUTO function

## License

This project is licensed under the MIT License.

## Acknowledgments

### TabularEditor

The lexer grammar used in this project is adapted from the TabularEditor GitHub repository.

- **Source**: [TabularEditor GitHub Repository](https://github.com/TabularEditor/TabularEditor/blob/master/AntlrGrammars/DAXLexer.g4)
- **License**: MIT License

### ANTLR

This project uses ANTLR (ANother Tool for Language Recognition) to generate the lexer for DAX expressions. 

- **Project**: The ANTLR Project
- **License**: BSD-3-Clause License


