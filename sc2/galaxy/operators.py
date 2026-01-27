__all__ = (
    'Operator',
    'OPERATORS',
    'OPERATOR_PLUS',
    'OPERATOR_MINUS',
    'OPERATOR_MUL',
    'OPERATOR_DIV',
    'OPERATOR_MOD',
    'OPERATOR_B_NOT',
    'OPERATOR_B_AND',
    'OPERATOR_B_OR',
    'OPERATOR_B_XOR',
    'OPERATOR_LSHIFT',
    'OPERATOR_RSHIFT',
    'OPERATOR_L_NOT',
    'OPERATOR_L_AND',
    'OPERATOR_L_OR',
    'OPERATOR_EQ',
    'OPERATOR_NE',
    'OPERATOR_GT',
    'OPERATOR_GE',
    'OPERATOR_LT',
    'OPERATOR_LE',
    'OPERATOR_ASSIGN',
    'OPERATOR_ASSIGN_PLUS',
    'OPERATOR_ASSIGN_MINUS',
    'OPERATOR_ASSIGN_MUL',
    'OPERATOR_ASSIGN_DIV',
    'OPERATOR_ASSIGN_MOD',
    'OPERATOR_ASSIGN_B_AND',
    'OPERATOR_ASSIGN_B_OR',
    'OPERATOR_ASSIGN_B_XOR',
    'OPERATOR_ASSIGN_LSHIFT',
    'OPERATOR_ASSIGN_RSHIFT',
    )

import re
from collections.abc import Callable
from itertools import combinations
from typing import Any

from .types import *

type SupportsUnary = Callable[[ExpressionType], bool]
type SupportsBinary = Callable[[ExpressionType, ExpressionType], bool]
type ApplyUnary = Callable[[ExpressionType], ExpressionType]
type ApplyBinary = Callable[[ExpressionType, ExpressionType], ExpressionType]


def _no_unary_support(t: ExpressionType, /) -> bool:
    return False


def _no_binary_support(t_left: ExpressionType, t_right: ExpressionType, /) -> bool:
    return False


def _apply_unary_any(t: ExpressionType, /) -> ExpressionType:
    return TypeAny


def _apply_binary_any(t_left: ExpressionType, t_right: ExpressionType, /) -> ExpressionType:
    return TypeAny


def _apply_comparison(t_left: ExpressionType, t_right: ExpressionType, /) -> ExpressionType:
    return TypeBool


def _apply_assignment(assignee: ExpressionType, value: ExpressionType, /) -> ExpressionType:
    return TypeVoid


class Operator:
    """
    An operator in Galaxy script.
    """
    __slots__ = 'literal', 'supports_unary', 'apply_unary', 'supports_binary', 'apply_binary'

    def __init__(self, literal: str, /) -> None:
        existing = OPERATORS.setdefault(literal, self)
        if existing is not self:
            raise ValueError(f'symbol {literal!r} is already used by {existing}')

        self.literal = literal
        """
        The literal symbol that forms this operator.
        """

        self.supports_unary: SupportsUnary = _no_unary_support
        """
        Returns whether this operator is supported
        for the given operand type in the unary fashion.
        """

        self.apply_unary: ApplyUnary = _apply_unary_any
        """
        Returns the tuple consisting of
        the type that is the result of applying this operator
        to the given operand type in the unary fashion
        and a boolean flag whether this operator supports such operand type.
        """

        self.supports_binary: SupportsBinary = _no_binary_support
        """
        Returns whether this operator is supported
        for the given operand types in the binary fashion.
        """

        self.apply_binary: ApplyBinary = _apply_binary_any
        """
        Returns the tuple consisting of
        the type that is the result of applying this operator
        to the given operand types in the binary fashion
        and a boolean flag whether this operator supports such operand types.
        """

    @property
    def regex(self, /) -> str:
        """
        Literal of this operator as a regular expression.
        """
        return re.escape(self.literal)

    def __repr__(self, /) -> str:
        return f'{self.__class__.__name__}({self.literal!r})'


OPERATORS: dict[str, Operator] = {}
"""
A mapping between literal symbols and :class:`Operator` instances.
"""

# Binary for bytes, integers, fixed, points, strings, texts.
# Points, strings, texts cannot add null.
# Unary only for bytes, integers, fixed.
OPERATOR_PLUS = Operator('+')

# Binary for bytes, integers, fixed, points.
# Points cannot subtract null.
# Unary only for bytes, integers, fixed.
OPERATOR_MINUS = Operator('-')

# Bytes, integers, fixed.
OPERATOR_MUL = Operator('*')
OPERATOR_DIV = Operator('/')
OPERATOR_MOD = Operator('%')

# Bytes with bytes, integers with integers.
OPERATOR_B_NOT = Operator('~')
OPERATOR_B_AND = Operator('&')
OPERATOR_B_OR = Operator('|')
OPERATOR_B_XOR = Operator('^')

# Bytes and integers, can be mixed.
OPERATOR_LSHIFT = Operator('<<')
OPERATOR_RSHIFT = Operator('>>')

# Is not supported by color, doodad, revealer, trigger, unit, wave,
# funcrefs, struct instances, null, arrays, structs, typedefs.
# Applying the operator preserves the original type.
# Probably is meaningful only for bools.
OPERATOR_L_NOT = Operator('!')

# Only bools between bools.
OPERATOR_L_AND = Operator('&&')
OPERATOR_L_OR = Operator('||')

# Supported by ANYTHING (except for structs and typedefs).
# Numeric types can be mixed, everything else is same-to-same.
# Inequalities make sense only for numeric types.
OPERATOR_EQ = Operator('==')
OPERATOR_NE = Operator('!=')
OPERATOR_GT = Operator('>')
OPERATOR_GE = Operator('>=')
OPERATOR_LT = Operator('<')
OPERATOR_LE = Operator('<=')

# Same-to-same, bytes to integers, bytes and integers to fixed.
# Integers can be assigned to bytes as well.
OPERATOR_ASSIGN = Operator('=')
OPERATOR_ASSIGN_PLUS = Operator('+=')
OPERATOR_ASSIGN_MINUS = Operator('-=')
OPERATOR_ASSIGN_MUL = Operator('*=')
OPERATOR_ASSIGN_DIV = Operator('/=')
OPERATOR_ASSIGN_MOD = Operator('%=')
OPERATOR_ASSIGN_B_AND = Operator('&=')
OPERATOR_ASSIGN_B_OR = Operator('|=')
OPERATOR_ASSIGN_B_XOR = Operator('^=')
OPERATOR_ASSIGN_LSHIFT = Operator('<<=')
OPERATOR_ASSIGN_RSHIFT = Operator('>>=')


# Other notes:
# Identifiers of all types can be used as conditions
# except for arrays, structs, funcrefs and typedefs.
# Null can be used as condition as well.


def set_unary_support_from_mapping(
        mapping: dict[ExpressionType, ExpressionType],
        /,
        *operators: Operator,
        type_if_not_supported: ExpressionType = TypeAny,
        ) -> None:
    """
    Creates functions ``supports_unary`` and ``apply_unary`` using the given mapping
    and assigns them to the respective attributes of the given operators.

    Parameter *type_if_not_supported* denotes a type
    that is returned by ``apply_unary`` if the given operand type is not supported.
    """
    def supports_unary(t: ExpressionType, /) -> bool:
        return t in mapping or t is TypeAny

    def apply_unary(t: ExpressionType, /) -> ExpressionType:
        return mapping.get(t, type_if_not_supported)

    for operator in operators:
        operator.supports_unary = supports_unary
        operator.apply_unary = apply_unary


def set_binary_support_from_mapping(
        mapping: dict[tuple[ExpressionType, ExpressionType], ExpressionType],
        /,
        *operators: Operator,
        type_if_not_supported: ExpressionType = TypeAny,
        ) -> None:
    """
    Creates functions ``supports_binary`` and ``apply_binary`` using the given mapping
    and assigns them to the respective attributes of the given operators.

    Parameter *type_if_not_supported* denotes a type
    that is returned by ``apply_binary`` if the given operand types are not supported.
    """
    supported_left_types = frozenset(tl for tl, tr in mapping)
    supported_right_types = frozenset(tr for tl, tr in mapping)

    def supports_binary(t_left: ExpressionType, t_right: ExpressionType, /) -> bool:
        return (
                (t_left in supported_left_types or t_left is TypeAny)
                and (t_right in supported_right_types or t_right is TypeAny)
        )

    def apply_binary(t_left: ExpressionType, t_right: ExpressionType, /) -> ExpressionType:
        return mapping.get((t_left, t_right), type_if_not_supported)

    for operator in operators:
        operator.supports_binary = supports_binary
        operator.apply_binary = apply_binary


def set_support_for_complex_assignment(
        operator_to_set: Operator,
        associated_operator: Operator,
        /,
        ) -> None:
    """
    Creates function ``supports_assignment`` using *associated_operator* and ``OPERATOR_ASSIGN``
    and assigns it to attribute :attr:`~Operator.supports_binary` of *operator_to_set*.

    Attribute :attr:`~Operator.apply_binary` of *operator_to_set*
    is always set to :func:`_apply_assignment`.
    """
    def supports_assignment(assignee: ExpressionType, value: ExpressionType, /) -> bool:
        type_result = associated_operator.apply_binary(assignee, value)
        return OPERATOR_ASSIGN.supports_binary(assignee, type_result)

    operator_to_set.supports_binary = supports_assignment
    operator_to_set.apply_binary = _apply_assignment


def init_operators() -> None:
    numeric_types = (TypeByte, TypeInt, TypeFixed)
    assert set(numeric_types) == TypesNumeric, f'local numeric_types does not include all'

    unary_plus_minus = {type_: type_ for type_ in numeric_types}
    set_unary_support_from_mapping(unary_plus_minus, OPERATOR_PLUS, OPERATOR_MINUS)

    binary_plus = {
        (type_, type_): type_
        for type_ in (TypeByte, TypeInt, TypeFixed, TypePoint, TypeString, TypeText)
        }
    binary_minus = {
        (type_, type_): type_
        for type_ in (TypeByte, TypeInt, TypeFixed, TypePoint)
        }
    mul_div_mod = {(type_, type_): type_ for type_ in numeric_types}

    mappings = binary_plus, binary_minus, mul_div_mod
    for type1, type2 in combinations(numeric_types, 2):
        for mapping in mappings:
            mapping[type1, type2] = mapping[type2, type1] = type2

    set_binary_support_from_mapping(binary_plus, OPERATOR_PLUS)
    set_binary_support_from_mapping(binary_minus, OPERATOR_MINUS)
    set_binary_support_from_mapping(mul_div_mod, OPERATOR_MUL, OPERATOR_DIV, OPERATOR_MOD)

    bit_inverse = {TypeByte: TypeByte, TypeInt: TypeInt}
    set_unary_support_from_mapping(bit_inverse, OPERATOR_B_NOT)

    bitwise = {(TypeByte, TypeByte): TypeByte, (TypeInt, TypeInt): TypeInt}
    set_binary_support_from_mapping(bitwise, OPERATOR_B_AND, OPERATOR_B_OR, OPERATOR_B_XOR)

    shifts = bitwise | {(TypeByte, TypeInt): TypeByte, (TypeInt, TypeByte): TypeInt}
    set_binary_support_from_mapping(shifts, OPERATOR_LSHIFT, OPERATOR_RSHIFT)

    # Logical operations and comparisons always result in bool.
    set_unary_support_from_mapping(
        {TypeBool: TypeBool},
        OPERATOR_L_NOT,
        type_if_not_supported=TypeBool,
        )
    set_binary_support_from_mapping(
        {(TypeBool, TypeBool): TypeBool},
        OPERATOR_L_AND,
        OPERATOR_L_OR,
        type_if_not_supported=TypeBool,
        )

    no_equality_support = {TypeStructIdentifier, TypeTypeDefIdentifier}

    def supports_equality(t_left: ExpressionType, t_right: ExpressionType, /) -> bool:
        return (
                (t_left in TypesNumeric and t_right in TypesNumeric)
                or (
                        t_left not in no_equality_support
                        and t_right not in no_equality_support
                        and (
                                t_left is TypeAny
                                or t_right is TypeAny
                                or t_left == t_right
                                or t_left.is_nullable and t_right is TypeNull
                                or t_left is TypeNull and t_right.is_nullable
                        )
                )
        )

    for operator in (OPERATOR_EQ, OPERATOR_NE):
        operator.supports_binary = supports_equality
        operator.apply_binary = _apply_comparison

    def supports_inequality(t_left: ExpressionType, t_right: ExpressionType, /) -> bool:
        return (
                (t_left in TypesNumeric or t_left is TypeAny)
                and (t_right in TypesNumeric or t_right is TypeAny)
        )

    for operator in (OPERATOR_GT, OPERATOR_GE, OPERATOR_LT, OPERATOR_LE):
        operator.supports_binary = supports_inequality
        operator.apply_binary = _apply_comparison

    numeric_assignments = {(t, t) for t in numeric_types}
    numeric_assignments.update(combinations(reversed(numeric_types), 2))
    numeric_assignments.add((TypeByte, TypeInt))

    def supports_assignment(assignee: ExpressionType, value: ExpressionType, /) -> bool:
        return (
                assignee is TypeAny
                or value is TypeAny
                or assignee == value
                or assignee.is_nullable and value is TypeNull
                or (assignee, value) in numeric_assignments
        )

    OPERATOR_ASSIGN.supports_binary = supports_assignment
    OPERATOR_ASSIGN.apply_binary = _apply_assignment

    set_support_for_complex_assignment(OPERATOR_ASSIGN_PLUS, OPERATOR_PLUS)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_MINUS, OPERATOR_MINUS)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_MUL, OPERATOR_MUL)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_DIV, OPERATOR_DIV)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_MOD, OPERATOR_MOD)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_B_AND, OPERATOR_B_AND)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_B_OR, OPERATOR_B_OR)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_B_XOR, OPERATOR_B_XOR)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_LSHIFT, OPERATOR_LSHIFT)
    set_support_for_complex_assignment(OPERATOR_ASSIGN_RSHIFT, OPERATOR_RSHIFT)


init_operators()
del set_unary_support_from_mapping, set_binary_support_from_mapping, \
    set_support_for_complex_assignment, init_operators


# region Freeze Operator
def __init(self, /, *args, **kwargs) -> None:
    raise TypeError(f'cannot instantiate type {self.__class__.__name__!r}')


def __setattr(self, attr: str, value: Any, /) -> None:
    raise AttributeError(f'cannot set attributes to instances of {self.__class__.__name__!r}')


def __delattr(self, attr: str, /) -> None:
    raise AttributeError(f'cannot delete attributes from instances of {self.__class__.__name__!r}')


__init.__name__ = '__init__'
__init.__qualname__ = f'{Operator.__name__}.{__init.__name__}'
Operator.__init__ = __init

__setattr.__name__ = '__setattr__'
__setattr.__qualname__ = f'{Operator.__name__}.{__setattr.__name__}'
Operator.__setattr__ = __setattr

__delattr.__name__ = '__delattr__'
__delattr.__qualname__ = f'{Operator.__name__}.{__delattr.__name__}'
Operator.__delattr__ = __delattr

del __init, __setattr, __delattr
# endregion
