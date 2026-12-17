"""What the two FILTER rules look for: CALCULATE(..., FILTER(<table>, <condition>))."""
from collections.abc import Iterator

from antlr4 import Token

from ..PyDAXLexer import PyDAXLexer


def code_tokens(lexer: PyDAXLexer) -> list[Token]:
    """The tokens of the expression without whitespace and comments."""
    lexer.reset()
    return [token for token in lexer.getAllTokens() if token.channel in (Token.DEFAULT_CHANNEL, PyDAXLexer.KEYWORD_CHANNEL)]


def calculate_table_filters(tokens: list[Token]) -> Iterator[tuple[int, int]]:
    """Find each FILTER over a whole table that is a filter argument of CALCULATE or CALCULATETABLE.

    Gives the index of the FILTER token and the index of the first token of its condition.
    The first argument of CALCULATE is the expression and not a filter, so a FILTER there does not count.
    A FILTER inside another function does not count either: CALCULATE([Sales], KEEPFILTERS(FILTER(...))).
    """
    open_calls: list[int | None] = []  # for each open bracket the token type before it: the function of a call
    for i, token in enumerate(tokens):
        if token.type == PyDAXLexer.OPEN_PARENS:
            open_calls.append(tokens[i - 1].type if i > 0 else None)
        elif token.type == PyDAXLexer.OPEN_CURLY:
            open_calls.append(None)
        elif token.type in (PyDAXLexer.CLOSE_PARENS, PyDAXLexer.CLOSE_CURLY):
            if open_calls:
                open_calls.pop()
        elif (
            token.type == PyDAXLexer.FILTER
            and open_calls
            and open_calls[-1] in (PyDAXLexer.CALCULATE, PyDAXLexer.CALCULATETABLE)
            and tokens[i - 1].type == PyDAXLexer.COMMA
            and i + 4 < len(tokens)
            and tokens[i + 1].type == PyDAXLexer.OPEN_PARENS
            and tokens[i + 2].type in (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE)
            and tokens[i + 3].type == PyDAXLexer.COMMA
        ):
            yield i, i + 4
