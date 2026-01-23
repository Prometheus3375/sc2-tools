__all__ = 'FormattingRules', 'GalaxyFormatter'

from dataclasses import dataclass
from typing import override

from .ast import *
from .types import BuiltinType, FunctionReferenceType, SpecialType, UnknownType


@dataclass(frozen=True, kw_only=True, slots=True)
class FormattingRules:
    """
    Rules for :class`GalaxyFormatter`.
    """
    indent: str = ' ' * 4
    """
    String to be used as indent. Can be spaces or tabs.
    """

    empty_lines_between_inline_globals: int = 0
    """
    How many empty lines to put between inline global statements.
    """

    empty_lines_between_multiline_globals: int = 2
    """
    How many empty lines to put between multiline global statements.
    """

    opening_curly_on_new_line: bool = False
    """
    Whether to put an opening curly brace on a new line.
    """

    else_on_new_line: bool = True
    """
    Whether to put keyword ``else`` on a new line.
    """

    while_on_new_line: bool = False
    """
    Whether to put keyword ``while`` on a new line in do-while loops.
    """

    closing_curly_on_new_line_if_empty: bool = True
    """
    Whether to put a closing curly brace on a new line when its scope is empty.
    """

    fold_inline_scopes: bool = True
    """
    Whether to fold scopes with singular ``break`` and ``continue`` statements.
    """

    indent_curly_braces: bool = False
    """
    Whether to indent curly brace to vertically align them
    with the underlying block of code.
    """

    space_after_return_with_no_value: bool = True
    """
    Whether to put a space after keyword ``return`` if there is no return expression.
    """

    space_after_function_name_in_declaration: bool = True
    """
    Whether to put a space after a function name in function's declaration.
    """

    # noinspection PyDataclass
    def __post_init__(self, /) -> None:
        if not (set(self.indent) <= {' ', '\t'}):
            raise ValueError('indent can consist of spaces or tabs')

        if self.empty_lines_between_inline_globals < 0:
            raise ValueError('empty_lines_between_inline_globals cannot be negative')

        if self.empty_lines_between_multiline_globals < 0:
            raise ValueError('empty_lines_between_multiline_globals cannot be negative')


_scope_inline_statements = (BreakContinue,)


class GalaxyFormatter(AbstractFormatter):
    """
    Code formatter for Galaxy script language.
    """
    __slots__ = 'rules',

    def __init__(self, rules: FormattingRules | None = None, /) -> None:
        self.rules = rules or FormattingRules()

    @property
    def _space_before_curly(self, /) -> str:
        return '\n' if self.rules.opening_curly_on_new_line else ' '

    @override
    def format_special_type(self, t: SpecialType, /) -> str:
        return t.literal_name

    @override
    def format_builtin_type(self, t: BuiltinType, /) -> str:
        return t.literal_name

    @override
    def format_unknown_type(self, t: UnknownType, /) -> str:
        return t.name

    @override
    def format_function_reference(self, t: FunctionReferenceType, /) -> str:
        return f'funcref<{t.function_name}>'

    @override
    def format_global_statements(self, n: GlobalStatements, /) -> str:
        result = []
        for st in n:
            text = self.format(st).rstrip()
            result.append(text)
            result.append('\n')
            if '\n' in text:
                result.append('\n' * self.rules.empty_lines_between_inline_globals)
            else:
                result.append('\n' * self.rules.empty_lines_between_multiline_globals)

        while len(result) > 1 and result[-1] == '\n' and result[-2] == '\n':
            result.pop()

        return ''.join(result)

    @override
    def format_global_empty(self, n: GlobalEmptyType, /) -> str:
        return ';'

    @override
    def format_include(self, n: Include, /) -> str:
        return f'include {n.library_name}'

    @override
    def format_index(self, n: Index, /) -> str:
        return f'[{self.format(n.value)}]'

    @override
    def format_indexes(self, n: Indexes, /) -> str:
        return ''.join(map(self.format_index, n))

    @override
    def format_array_type(self, t: ArrayType, /) -> str:
        return self.format(t.base_type) + self.format_indexes(t.indexes)

    @override
    def format_variable(self, n: Variable, /) -> str:
        return (
            f'{self.rules.indent * n.scope_level}'
            f'{'static ' if n.is_static else ''}'
            f'{'const ' if n.is_const else ''}'
            f'{self.format(n.type)} {n.identifier}'
            f'{'' if n.value is None else f' = {self.format(n.value)}'};'
        )

    @override
    def format_assignment(self, n: Assignment, /) -> str:
        # todo properly convert operator to string
        return f'{self.format(n.assignee)} {n.operator} {self.format(n.value)}'

    @override
    def format_identifier(self, n: Identifier, /) -> str:
        return f'{n.identifier}{self.format_indexes(n.indexes)}'

    @override
    def format_member_access(self, n: MemberAccess, /) -> str:
        return f'{self.format(n.parent)}.{self.format(n.member)}'

    @override
    def format_literal(self, n: Literal, /) -> str:
        return n.value

    @override
    def format_unary_expression(self, n: UnaryExpression, /) -> str:
        # todo properly convert operator to string
        return f'{n.operator}{self.format(n.expression)}'

    @override
    def format_binary_expression(self, n: BinaryExpression, /) -> str:
        # todo properly convert operator to string
        return f'{self.format(n.op_l)} {n.operator} {self.format(n.op_r)}'

    @override
    def format_p_expression(self, n: PExpression, /) -> str:
        return f'({self.format(n.expression)})'

    @override
    def format_empty(self, n: EmptyType, /) -> str:
        return ''

    @override
    def format_terminated_evaluation(self, n: TerminatedEvaluation, /) -> str:
        return f'{self.rules.indent * n.scope_level}{self.format(n.value)};'

    @override
    def format_break_continue(self, n: BreakContinue, /) -> str:
        return f'{self.rules.indent * n.scope_level}{n.keyword};'

    @override
    def format_return(self, n: Return, /) -> str:
        indent = self.rules.indent * n.scope_level
        if n.value:
            return f'{indent}return {self.format(n.value)};'

        return f'{indent}return{' ' if self.rules.space_after_return_with_no_value else ''};'

    @override
    def format_scope(self, n: AnyScope, /) -> str:
        indent = self.rules.indent * (n.scope_level + self.rules.indent_curly_braces)
        if self.rules.opening_curly_on_new_line:
            opening = f'{indent}{{'
        else:
            opening = '{'

        if n.statements:
            if (
                    self.rules.fold_inline_scopes
                    and
                    len(n.statements) == 1
                    and
                    isinstance(st := n.statements[0], _scope_inline_statements)
            ):
                return f'{opening} {self.format(st).lstrip()} }}'

            if self.rules.opening_curly_on_new_line:
                statements = '\n'.join(map(self.format, n.statements))
            else:
                n_indent = self.rules.indent * (n.scope_level + 1 + self.rules.indent_curly_braces)
                statements = '\n'.join(
                    f'{isinstance(st, Scope) * n_indent}'
                    f'{self.format(st)}'
                    for st in n.statements
                    )
            return f'{opening}\n{statements}\n{indent}}}'

        closing = f'\n{indent}}}' if self.rules.closing_curly_on_new_line_if_empty else '}'
        return f'{opening}{closing}'

    @override
    def format_if(self, n: If, /) -> str:
        indent = self.rules.indent * n.scope_level
        space = self._space_before_curly
        return f'{indent}if ({self.format(n.condition)}){space}{self.format(n.then_statement)}'

    @override
    def format_if_else(self, n: IfElse, /) -> str:
        indent = self.rules.indent * n.scope_level
        space_before_else = f'\n{indent}' if self.rules.else_on_new_line else ' '
        else_ifs = space_before_else.join(
            f'else if ({self.format(st.condition)})'
            f'{self._space_before_curly}'
            f'{self.format(st.then_statement)}'
            for st in n.else_if_statements
            )
        if else_ifs:
            else_ifs = f'{space_before_else}{else_ifs}'

        if n.else_statement:
            else_st = (
                f'{space_before_else}else'
                f'{self._space_before_curly}'
                f'{self.format(n.else_statement)}'
            )
        else:
            else_st = ''

        return (
            f'{indent}if ({self.format(n.condition)})'
            f'{self._space_before_curly}'
            f'{self.format(n.then_statement)}'
            f'{else_ifs}{else_st}'
        )

    @override
    def format_while(self, n: While, /) -> str:
        indent = self.rules.indent * n.scope_level
        space = self._space_before_curly
        if n.at_least_once:
            space_before_while = f'\n{indent}' if self.rules.while_on_new_line else ' '
            return (
                f'{indent}do{space}'
                f'{self.format(n.statement)}'
                f'{space_before_while}while ({self.format(n.condition)});'
            )

        return f'{indent}while ({self.format(n.condition)}){space}{self.format(n.statement)}'

    @override
    def format_for(self, n: For, /) -> str:
        return (
            f'{self.rules.indent * n.scope_level}for ('
            f'{self.format(n.init_clause)};'
            f'{'' if n.condition is Empty else ' '}'
            f'{self.format(n.condition)};'
            f'{'' if n.iter_clause is Empty else ' '}'
            f'{self.format(n.iter_clause)}'
            f'){self._space_before_curly}'
            f'{self.format(n.statement)}'
        )

    @override
    def format_parameter(self, n: Parameter, /) -> str:
        return f'{self.format(n.type)} {n.identifier}'

    @override
    def format_function(self, n: Function, /) -> str:
        if n.has_body:
            scope = f'{self._space_before_curly}{self.format_scope(n.scope)}'
        else:
            scope = ';'

        return (
            f'{'static ' if n.is_static else ''}'
            f'{'native ' if n.is_native else ''}'
            f'{self.format(n.return_type)} {n.identifier}'
            f'{' ' if self.rules.space_after_function_name_in_declaration else ''}'
            f'({', '.join(map(self.format_parameter, n.parameters))}){scope}'
        )

    @override
    def format_function_call(self, n: FunctionCall, /) -> str:
        return f'{n.identifier}({', '.join(map(self.format, n.arguments))})'

    @override
    def format_struct_member(self, n: StructMember, /) -> str:
        return f'{self.rules.indent * n.scope_level}{self.format(n.type)} {n.identifier};'

    @override
    def format_struct(self, n: Struct, /) -> str:
        return f'struct {n.identifier}{self._space_before_curly}{self.format_scope(n.scope)};'

    @override
    def format_struct_instance_type(self, t: StructInstanceType, /) -> str:
        return t.literal_name

    @override
    def format_type_definition(self, n: TypeDefinition, /) -> str:
        return f'typedef {self.format(n.aliased_type)} {n.identifier};'

    @override
    def format_aliased_type(self, t: AliasedType, /) -> str:
        return t.identifier
