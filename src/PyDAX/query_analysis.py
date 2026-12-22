"""What a DAX query defines, and the tables that its names without a table can belong to.

Both are read from the code tokens of an expression (utils.code_tokens).
'DAXExpression.query_definitions' and 'DAXExpression.unqualified_references' are the way in.
"""
from antlr4 import Token

from .DAXQueryDefinition import DAXQueryDefinition
from .DAXReference import DAXArtifactReference, DAXTableReference, DAXUnqualifiedReference
from .PyDAXLexer import PyDAXLexer

_OPENING = (PyDAXLexer.OPEN_PARENS, PyDAXLexer.OPEN_CURLY)
_CLOSING = (PyDAXLexer.CLOSE_PARENS, PyDAXLexer.CLOSE_CURLY)
_TABLE_NAME = (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE)


def find_query_definitions(tokens: list[Token]) -> list[DAXQueryDefinition]:
    """Find the names a DAX query defines between DEFINE and EVALUATE.

    A definition starts outside every parenthesis: MEASURE, COLUMN, TABLE, VAR or FUNCTION, then the name and '='.
    The variables of an expression are no definitions of the query. In

        DEFINE MEASURE Sales[Total] = VAR Rate = 2 RETURN SUM(Sales[Amount]) * Rate

    Rate belongs to the measure: its VAR opens the expression, right after the '='.
    """
    definitions: list[DAXQueryDefinition] = []
    count = len(tokens)
    depth = 0  # open parentheses and curly braces
    in_define = False
    open_variable_blocks = 0  # VAR ... RETURN blocks of an expression that still wait for their RETURN
    for index, token in enumerate(tokens):
        if token.type in _OPENING:
            depth += 1
        elif token.type in _CLOSING:
            depth = max(depth - 1, 0)
        elif depth:
            continue
        elif token.type == PyDAXLexer.DEFINE:
            in_define, open_variable_blocks = True, 0
        elif token.type == PyDAXLexer.EVALUATE:
            in_define, open_variable_blocks = False, 0
        elif not in_define:
            continue
        elif token.type in (PyDAXLexer.MEASURE, PyDAXLexer.COLUMN):
            # MEASURE Sales[Total] = ...
            open_variable_blocks = 0
            if (index + 3 < count and tokens[index + 1].type in _TABLE_NAME and tokens[index + 2].type == PyDAXLexer.COLUMN_OR_MEASURE
                    and tokens[index + 3].type == PyDAXLexer.ASSIGNMENT):
                kind = DAXQueryDefinition.MEASURE if token.type == PyDAXLexer.MEASURE else DAXQueryDefinition.COLUMN
                definitions.append(DAXQueryDefinition(
                    kind=kind, name=tokens[index + 2].text, keyword_token=token, name_token=tokens[index + 2],
                    table_name=tokens[index + 1].text, table_token=tokens[index + 1],
                ))
        elif token.type == PyDAXLexer.TABLE_KEYWORD:
            # TABLE Big = ...
            open_variable_blocks = 0
            if index + 2 < count and tokens[index + 1].type in _TABLE_NAME and tokens[index + 2].type == PyDAXLexer.ASSIGNMENT:
                definitions.append(DAXQueryDefinition(
                    kind=DAXQueryDefinition.TABLE, name=tokens[index + 1].text, keyword_token=token, name_token=tokens[index + 1],
                ))
        elif token.type == PyDAXLexer.VAR:
            if tokens[index - 1].type in (PyDAXLexer.ASSIGNMENT, PyDAXLexer.RETURN):
                # The VAR opens an expression: MEASURE Sales[Total] = VAR ..., RETURN VAR ...
                open_variable_blocks += 1
            elif open_variable_blocks == 0 and index + 2 < count and tokens[index + 1].type in _TABLE_NAME and tokens[index + 2].type == PyDAXLexer.ASSIGNMENT:
                definitions.append(DAXQueryDefinition(
                    kind=DAXQueryDefinition.VAR, name=tokens[index + 1].text, keyword_token=token, name_token=tokens[index + 1],
                ))
        elif token.type == PyDAXLexer.RETURN:
            open_variable_blocks = max(open_variable_blocks - 1, 0)
        elif token.type == PyDAXLexer.TABLE_OR_VARIABLE and token.text.upper() == "FUNCTION":
            # FUNCTION Twice = (x : INT64) => x * 2. The lexer has no token for the word FUNCTION.
            if index + 2 < count and tokens[index + 1].type == PyDAXLexer.TABLE_OR_VARIABLE and tokens[index + 2].type == PyDAXLexer.ASSIGNMENT:
                open_variable_blocks = 0
                definitions.append(DAXQueryDefinition(
                    kind=DAXQueryDefinition.FUNCTION, name=tokens[index + 1].text, keyword_token=token, name_token=tokens[index + 1],
                ))
    return definitions


class _OpenBracket:
    """An open parenthesis or curly brace, with the commas read in it so far."""

    def __init__(self, index: int, gives_row_context: bool) -> None:
        self.index: int = index
        self.gives_row_context: bool = gives_row_context  # False when a table in front of an expression does not iterate for it
        self.separators: list[int] = [index]  # the opening token, then each comma: an argument lies between two of them


def find_unqualified_references(
    tokens: list[Token],
    references: list[DAXArtifactReference],
    table_references: list[DAXTableReference],
    definitions: list[DAXQueryDefinition],
) -> list[DAXUnqualifiedReference]:
    """Give each name without a table the tables of its row context.

    A call that takes a table and then an expression evaluates the expression for the rows of that table:
    FILTER, SUMX, ADDCOLUMNS, SELECTCOLUMNS, TOPN and so on. So for each call around the name, the nearest first,
    the tables of the arguments before the one that holds the name are taken. An argument gives a table when it is

    - the table itself: SUMX(Sales, [Amount]), or
    - a call whose first argument gives one: FILTER(ALL(Sales), [Amount] > 100).

    No list of iterator functions is needed, so a user-defined function is read the same way.
    A column is not a table: ADDCOLUMNS(VALUES(Product[Color]), "Total", [Total Sales]) gives nothing.
    Neither is a variable, nor a table that the query defines.
    SUMMARIZECOLUMNS is the one function left out: it takes a table as a filter, and evaluates no expression for its rows.
    """
    defined_tables = {definition.name.lower() for definition in definitions if definition.kind == DAXQueryDefinition.TABLE}
    # A table written on its own, by the position of its token
    tables = {reference.token.start: reference.name for reference in table_references if reference.name.lower() not in defined_tables}
    unqualified_starts = {reference.artifact_token.start for reference in references if not reference.table_name}

    closings: dict[int, int] = {}  # index of an opening token -> index of its closing token
    first_argument_ends: dict[int, int] = {}  # index of an opening token -> index of the token that ends its first argument

    def base_table(start: int, end: int) -> str | None:
        """The table whose rows the argument tokens[start:end] gives."""
        if end - start == 1:
            return tables.get(tokens[start].start)
        if end - start > 2 and tokens[start + 1].type == PyDAXLexer.OPEN_PARENS and closings.get(start + 1) == end - 1:
            return base_table(start + 2, first_argument_ends[start + 1])
        return None

    found: list[DAXUnqualifiedReference] = []
    open_brackets: list[_OpenBracket] = []
    for index, token in enumerate(tokens):
        if token.type in _OPENING:
            # A curly brace holds values, not arguments. SUMMARIZECOLUMNS takes its tables as filters.
            iterates = token.type == PyDAXLexer.OPEN_PARENS and not (index and tokens[index - 1].type == PyDAXLexer.SUMMARIZECOLUMNS)
            open_brackets.append(_OpenBracket(index, gives_row_context=iterates))
        elif token.type in _CLOSING:
            if open_brackets:
                closed = open_brackets.pop()
                closings[closed.index] = index
                first_argument_ends[closed.index] = closed.separators[1] if len(closed.separators) > 1 else index
        elif token.type == PyDAXLexer.COMMA:
            if open_brackets:
                open_brackets[-1].separators.append(index)
        elif token.start in unqualified_starts:
            row_context_tables: list[str] = []
            seen: set[str] = set()
            for bracket in reversed(open_brackets):
                if not bracket.gives_row_context:
                    continue
                for position in range(len(bracket.separators) - 1):
                    table = base_table(bracket.separators[position] + 1, bracket.separators[position + 1])
                    if table is not None and table.lower() not in seen:
                        seen.add(table.lower())
                        row_context_tables.append(table)
            found.append(DAXUnqualifiedReference(name=token.text, token=token, row_context_tables=row_context_tables))
    return found
