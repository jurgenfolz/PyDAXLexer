from .best_practice_rule import BestPracticeRule
from .calculate_table_filters import calculate_table_filters, code_tokens
from ..PyDAXLexer import PyDAXLexer
from ..DAXToken import DAXToken

rule_metadata = {
    "ID": "FILTER_MEASURE_VALUES_BY_COLUMNS",
    "Name": "[DAX Expressions] Filter measure values by columns, not tables",
    "Category": "DAX Expressions",
    "Description": (
        "Prefer FILTER over VALUES/ALL('Table'[Column]) for measure filters rather than filtering entire tables."
    ),
    "Severity": 2,
    "short_name": "Prefer FILTER over VALUES/ALL('Table'[Column]) for measure filters rather than filtering entire tables"
}


class FilterMeasureValuesByColumns(BestPracticeRule):
    def __init__(self) -> None:
        super().__init__(
            id=rule_metadata["ID"],
            name=rule_metadata["Name"],
            description=rule_metadata["Description"],
            severity=str(rule_metadata["Severity"]),
            category=rule_metadata["Category"],
            short_name=rule_metadata["short_name"],
        )

    def verify_violation(self, lexer: "PyDAXLexer") -> None:
        """Find FILTER('Table', [Measure] ...) in the filter arguments of CALCULATE and CALCULATETABLE."""
        self.clear_violations()
        tokens = code_tokens(lexer)

        for filter_index, condition_index in calculate_table_filters(tokens):
            if tokens[condition_index].type == PyDAXLexer.COLUMN_OR_MEASURE:
                self.violators_tokens.append(DAXToken(tokens[filter_index]))
                self.highlight_tokens.append(DAXToken(tokens[filter_index]))

        self.verified = True
