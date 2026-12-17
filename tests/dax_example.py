"""One DAX expression with everything that PyDAX must read in it.

The test files list their expressions as Example objects. To add a case, copy one and change it.
A field that is left out means "none": an Example without tables fails as soon as PyDAX finds a table.
"""
from dataclasses import dataclass, field

import pytest

from src.PyDAX import DAXExpression


@dataclass(frozen=True)
class Example:
    name: str
    dax: str
    #: 'Sales[Amount]' with its table, '[Total Sales]' without one. A table name is written without quotes.
    columns: list[str] = field(default_factory=list)
    #: Tables that stand on their own, as in COUNTROWS(Sales)
    tables: list[str] = field(default_factory=list)
    #: Calls of functions that are not part of DAX: the user-defined functions
    functions: list[str] = field(default_factory=list)
    #: Variables that are read, not the ones that are only declared
    variables: list[str] = field(default_factory=list)
    #: 'Sales[Ship Date] -> Date[Date]' for each USERELATIONSHIP
    relationships: list[str] = field(default_factory=list)
    #: The IDs of the best-practice rules that the expression violates
    rules: list[str] = field(default_factory=list)


def parameters(examples: list[Example]) -> list:
    """The examples for pytest.mark.parametrize, each one shown with its name."""
    return [pytest.param(example, id=example.name) for example in examples]


def expected(example: Example) -> dict[str, set[str]]:
    return {
        "columns": set(example.columns),
        "tables": set(example.tables),
        "functions": set(example.functions),
        "variables": set(example.variables),
        "relationships": set(example.relationships),
        "rules": set(example.rules),
    }


def read(dax: str) -> dict[str, set[str]]:
    """What PyDAX reads in an expression, in the form of 'expected'."""
    expression = DAXExpression(dax)
    return {
        "columns": {f"{ref.table_name}[{ref.artifact_name}]" for ref in expression.table_column_references},
        "tables": {ref.name for ref in expression.table_references},
        "functions": {ref.name for ref in expression.function_references},
        "variables": {ref.name for ref in expression.variable_references},
        "relationships": {str(ref) for ref in expression.relationship_references},
        "rules": {rule.id for rule in expression.best_practice_rules if rule.violated},
    }


def lowercase(references: dict[str, set[str]]) -> dict[str, set[str]]:
    """The same references with every name in lowercase, to compare two casings of one expression."""
    return {kind: {name.lower() for name in names} for kind, names in references.items()}
