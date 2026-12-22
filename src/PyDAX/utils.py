from antlr4 import Token
from typing import Any
from .PyDAXLexer import PyDAXLexer


def code_tokens(lexer: PyDAXLexer) -> list[Token]:
    """The tokens that are code, in the order they are written: no whitespace and no comment."""
    lexer.reset()  # Reset the lexer to start from the beginning
    tokens: list[Token] = []
    token: Token = lexer.nextToken()
    while token.type != Token.EOF:
        if token.channel in (Token.DEFAULT_CHANNEL, PyDAXLexer.KEYWORD_CHANNEL):
            tokens.append(token)
        token = lexer.nextToken()
    return tokens


#: Tokens whose text is what stood between their brackets or quotes: a name or a text, never a word of the language
_QUOTED_TOKENS = (PyDAXLexer.COLUMN_OR_MEASURE, PyDAXLexer.TABLE, PyDAXLexer.STRING_LITERAL, PyDAXLexer.DATE_LITERAL)


def word_of(token: Token) -> str:
    """The text of a token that is a word, in upper case: a keyword, a function or a name without quotes.

    Empty for any other token, such as [Sales], 'Sales', "Sales", a number or an operator.
    """
    if token.type in _QUOTED_TOKENS:
        return ""
    text: str = token.text
    return text.upper() if text[:1].isalpha() or text[:1] == "_" else ""


def check_contains_function(lexer: PyDAXLexer, function: Any) -> bool:
        lexer.reset()  # Reset the lexer to start from the beginning
        token: Token = lexer.nextToken()
         
        while token.type != Token.EOF:
            if token.type == function:
                return True
            token = lexer.nextToken()
        return False