from antlr4 import InputStream, Token

from .MDXReference import MDXDefinition, MDXName, MDXReference
from .PyDAXLexer import PyDAXLexer
from .utils import code_tokens, word_of


class MDXExpression:
    """The names an MDX query reads from its cube.

    MDX and DAX write a name in square brackets, a text in double quotes and a comment the same way.
    So the DAX lexer gives the tokens, and this class reads them with the rules of MDX:

    - 'references': the names of the cube that the query reads (MDXReference).
    - 'definitions': the names the query defines itself, with WITH MEMBER, WITH SET or as the alias of a set.
    - 'cubes': what the query reads from, after FROM.

    These are no references:

    - a query parameter: @[City]
    - the key of a member, and all that follows it: [Customer].[City].&[12].[Any Name]
    - a function or a property after a name: .Members, .CurrentMember.Properties("Key")
    - the call of a stored procedure: [Library].[Function](...)
    - [Measures] alone, as in [Measures].Members: it names no measure
    - the name of the cube
    - a name the query defines, wherever the query uses it

    A member that the query defines on a hierarchy still reads that hierarchy:
    WITH MEMBER [Product].[Category].[Top] AS ... gives the reference [Product].[Category].

    Known limits. A name without brackets is not read, except Measures in front of a bracket: Measures.[Sales] is
    read, Product.Category.Members is not. A name inside a text is not read either: StrToMember("[Date].[2024]").
    """

    def __init__(self, mdx_expression: str) -> None:
        mdx_expression = "" if not isinstance(mdx_expression, str) else mdx_expression
        self.mdx_expression: str = mdx_expression

        self.references: list[MDXReference] = []
        self.definitions: list[MDXDefinition] = []
        self.cubes: list[MDXName] = []

        self.extract_references()

    def __str__(self) -> str:
        return self.mdx_expression

    def extract_references(self) -> None:
        """Read the tokens of the query once, and fill 'references', 'definitions' and 'cubes'."""
        lexer = PyDAXLexer(InputStream(self.mdx_expression))
        lexer.removeErrorListeners()
        tokens: list[Token] = code_tokens(lexer)

        self.references, self.definitions, self.cubes = [], [], []
        names: list[MDXReference] = []  # every name read, before the names the query defines are taken out
        count = len(tokens)
        index = 0
        while index < count:
            token = tokens[index]
            word = word_of(token)
            if word in (MDXDefinition.MEMBER, MDXDefinition.SET):
                # WITH MEMBER [Measures].[Margin] AS ... and WITH SET [Top Cities] AS ...
                parts, name_tokens, end = self._read_name(tokens, index + 1)
                if parts and end < count and word_of(tokens[end]) == "AS":
                    self.definitions.append(MDXDefinition(word, parts, name_tokens))
                    if len(parts) > 2:
                        # A member defined on a hierarchy needs that hierarchy. A measure has two parts and a set has one
                        names.append(MDXReference(parts[:-1], name_tokens[:-1]))
                    index = end + 1
                    continue
            elif word == "AS":
                # The AS of a definition is read above. Any other AS names the set before it: Head(...) AS [Top]
                parts, name_tokens, end = self._read_name(tokens, index + 1)
                if len(parts) == 1 and (end == count or tokens[end].type not in (PyDAXLexer.DOT, PyDAXLexer.OPEN_PARENS)):
                    self.definitions.append(MDXDefinition(MDXDefinition.SET, parts, name_tokens))
                    index = end
                    continue
            elif word == "FROM":
                # FROM [Sales]. A query in parentheses can follow instead: FROM (SELECT ... FROM [Sales])
                parts, name_tokens, end = self._read_name(tokens, index + 1)
                if parts:
                    self.cubes.append(MDXName(parts, name_tokens))
                    index = end
                    continue
            elif token.type == PyDAXLexer.COLUMN_OR_MEASURE or self._starts_measure(tokens, index):
                parts, name_tokens, end = self._read_bracket_names(tokens, index)
                if self._is_reference(tokens, index, end, parts):
                    names.append(MDXReference(parts, name_tokens))
                index = end
                continue
            index += 1

        # A name the query defines is not read from the cube, written in full or by its last part
        defined = {tuple(part.lower() for part in definition.parts) for definition in self.definitions}
        defined_last_parts = {definition.parts[-1].lower() for definition in self.definitions}
        for name in names:
            parts = tuple(part.lower() for part in name.parts)
            if parts in defined:
                continue
            if (len(parts) == 1 or name.is_measure) and parts[-1] in defined_last_parts:
                continue
            self.references.append(name)

    @staticmethod
    def _read_name(tokens: list[Token], index: int) -> tuple[list[str], list[Token], int]:
        """Read one whole name at this index, with or without brackets: [Measures].[Margin], Measures.Margin, TopCities.

        Returns its parts, its tokens and the index after it. The parts are empty when no name starts here.
        """
        parts: list[str] = []
        name_tokens: list[Token] = []
        count = len(tokens)
        while index < count:
            token = tokens[index]
            if token.type == PyDAXLexer.COLUMN_OR_MEASURE:
                parts.append(token.text)
            elif word_of(token):
                parts.extend(token.text.split("."))  # the lexer reads Measures.Margin as one token
            else:
                break
            name_tokens.append(token)
            index += 1
            following = tokens[index + 1] if index + 1 < count else None
            if following is None or tokens[index].type != PyDAXLexer.DOT:
                break
            if following.type != PyDAXLexer.COLUMN_OR_MEASURE and not word_of(following):
                break
            index += 1  # the dot
        return parts, name_tokens, index

    @staticmethod
    def _starts_measure(tokens: list[Token], index: int) -> bool:
        """True for the word Measures in front of a bracket name: Measures.[Sales Amount]."""
        return (
            word_of(tokens[index]) == "MEASURES" and index + 2 < len(tokens)
            and tokens[index + 1].type == PyDAXLexer.DOT and tokens[index + 2].type == PyDAXLexer.COLUMN_OR_MEASURE
        )

    @staticmethod
    def _read_bracket_names(tokens: list[Token], index: int) -> tuple[list[str], list[Token], int]:
        """Read the bracket names chained with dots from this index: [Customer].[Geography].[City].

        The first token can be the word Measures ('_starts_measure').
        Returns the parts, their tokens and the index after the last name.
        """
        parts: list[str] = [tokens[index].text]
        name_tokens: list[Token] = [tokens[index]]
        index += 1
        while index + 1 < len(tokens) and tokens[index].type == PyDAXLexer.DOT and tokens[index + 1].type == PyDAXLexer.COLUMN_OR_MEASURE:
            parts.append(tokens[index + 1].text)
            name_tokens.append(tokens[index + 1])
            index += 2
        return parts, name_tokens, index

    @staticmethod
    def _is_reference(tokens: list[Token], start: int, end: int, parts: list[str]) -> bool:
        """Tell whether the bracket names tokens[start:end] name something of the cube."""
        # A query parameter needs no rule: the lexer drops the '@' and the brackets of @[City], and City is left as a plain word
        if start and tokens[start - 1].type in (PyDAXLexer.DOT, PyDAXLexer.AMP):
            # After a key or a function: [City].&[12].[Any Name], .Item(0).[Any Name]. And Product.[Category]: see the known limits
            return False
        if end < len(tokens) and tokens[end].type == PyDAXLexer.OPEN_PARENS:
            return False  # a call: [Library].[Function](...)
        if len(parts) == 1 and parts[0].lower() == "measures":
            return False  # every measure and none by its name: [Measures].Members
        return True
