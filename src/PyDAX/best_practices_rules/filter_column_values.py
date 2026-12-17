from .best_practice_rule import BestPracticeRule
from .calculate_table_filters import calculate_table_filters, code_tokens
from ..PyDAXLexer import PyDAXLexer
from ..DAXToken import DAXToken

rule_metadata = {
    "ID": "FILTER_COLUMN_VALUES",
    "Name": "[DAX Expressions] Filter column values with proper syntax",
    "Category": "DAX Expressions",
    "Description": (
        "Prefer KEEPFILTERS('Table'[Column] = \"Value\") or 'Table'[Column] = \"Value\" over FILTER('Table', 'Table'[Column] = \"Value\")."
    ),
    "Severity": 2,
    "short_name": "Prefer KEEPFILTERS('Table'[Column] = Value) or 'Table'[Column] = Value over FILTER('Table', 'Table'[Column] = Value)."
}


class FilterColumnValues(BestPracticeRule):
    def __init__(self) -> None:
        super().__init__(
            id=rule_metadata["ID"],
            name=rule_metadata["Name"],
            description=rule_metadata["Description"],
            severity=str(rule_metadata["Severity"]),
            category=rule_metadata["Category"],
            short_name=rule_metadata["short_name"]
        )

    def verify_violation(self, lexer: "PyDAXLexer") -> None:
        """Find FILTER('Table', 'Table'[Column] ...) in the filter arguments of CALCULATE and CALCULATETABLE."""
        self.clear_violations()
        tokens = code_tokens(lexer)

        for filter_index, condition_index in calculate_table_filters(tokens):
            column_index = condition_index + 1
            if (
                column_index < len(tokens)
                and tokens[condition_index].type in (PyDAXLexer.TABLE, PyDAXLexer.TABLE_OR_VARIABLE)
                and tokens[column_index].type == PyDAXLexer.COLUMN_OR_MEASURE
            ):
                # Only the FILTER counts as the violation. The highlight goes on up to the column
                self.violators_tokens.append(DAXToken(tokens[filter_index]))
                self.highlight_tokens.extend(DAXToken(token) for token in tokens[filter_index:column_index + 1])

        self.verified = True
