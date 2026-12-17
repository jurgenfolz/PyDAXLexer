"""Checks that hold for every expression of the example files. A new example is checked here on its own."""
import html
import re

import pytest
from antlr4 import InputStream, Token

from src.PyDAX import DAXExpression
from src.PyDAX.PyDAXLexer import PyDAXLexer

from .dax_example import expected, lowercase, parameters, read
from .test_examples_demo_model import EXAMPLES as DEMO_MODEL
from .test_examples_microsoft_learn import EXAMPLES as MICROSOFT_LEARN
from .test_examples_special_syntax import EXAMPLES as SPECIAL_SYNTAX

EXAMPLES = DEMO_MODEL + MICROSOFT_LEARN + SPECIAL_SYNTAX


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_the_casing_changes_nothing(example):
    assert lowercase(read(example.dax.lower())) == lowercase(expected(example))
    assert lowercase(read(example.dax.upper())) == lowercase(expected(example))


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_the_lexer_skips_no_character(example):
    """A character that no rule of the grammar knows is dropped without an error, and its neighbours are misread."""
    lexer = PyDAXLexer(InputStream(example.dax))
    lexer.removeErrorListeners()

    next_start = 0
    for token in lexer.getAllTokens():
        assert token.start == next_start, f"Not read: {example.dax[next_start:token.start]!r}"
        next_start = token.stop + 1
    assert next_start == len(example.dax)


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_every_reference_points_at_its_text(example):
    expression = DAXExpression(example.dax)

    for reference in expression.table_column_references:
        token = reference.artifact_token
        assert example.dax[token.start:token.stop + 1] == f"[{reference.artifact_name.replace(']', ']]')}]"
    for reference in expression.table_references + expression.variable_references + expression.function_references:
        token = reference.token
        quoted = "'" + reference.name.replace("'", "''") + "'"
        assert example.dax[token.start:token.stop + 1] in (reference.name, quoted)


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_a_comment_between_the_tokens_changes_nothing(example):
    lexer = PyDAXLexer(InputStream(example.dax))
    lexer.removeErrorListeners()
    code = [
        example.dax[token.start:token.stop + 1]
        for token in lexer.getAllTokens()
        if token.channel in (Token.DEFAULT_CHANNEL, PyDAXLexer.KEYWORD_CHANNEL)
    ]

    # The space keeps a division from turning into a comment: / and /* would be //*
    assert read(" /* Sales[Old] */\n".join(code)) == expected(example)


@pytest.mark.parametrize("example", parameters(EXAMPLES))
def test_both_html_views_show_the_whole_text(example):
    expression = DAXExpression(example.dax)

    for view in (expression.generate_html(), expression.generate_html_with_violations()):
        assert html.unescape(re.sub(r"<[^>]*>", "", view)) == example.dax
