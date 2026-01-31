__all__ = (
    'AST',
    'Loc',
    'Node',
    'GLOBAL_NAMESPACE_SL',
    'LOCAL_NAMESPACE_SL',
    'GlobalStatement',
    'GlobalStatements',
    'GlobalEmpty',
    'GlobalEmptyType',
    'Include',
    'Variable',
    'Index',
    'Indexes',
    'ArrayType',
    'Assignable',
    'Assignment',
    'Identifier',
    'MemberAccess',
    'Expression',
    'Literal',
    'LiteralNull',
    'LiteralFalse',
    'LiteralTrue',
    'UnaryExpression',
    'BinaryExpression',
    'PExpression',
    'Empty',
    'EmptyType',
    'Evaluation',
    'Identifiable',
    'Namespace',
    'Statement',
    'TerminatedEvaluation',
    'AnyScope',
    'Scope',
    'ScopeWithNamespace',
    'If',
    'IfElse',
    'While',
    'For',
    'BreakContinue',
    'Return',
    'Parameter',
    'FunctionScope',
    'Function',
    'FunctionCall',
    'StructMember',
    'Struct',
    'StructInstanceType',
    'TypeDefinition',
    'AliasedType',
    'is_global_statement',
    'is_global_statements',
    'is_indexes',
    'is_assignable',
    'is_evaluation',
    'AbstractFormatter',
    )

import gc
from abc import ABCMeta, abstractmethod
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from inspect import signature
from typing import Any, ClassVar, Final, NamedTuple, Self, TypeAliasType, TypeIs, Union, final

from common.functions import iterate_over_all_subclasses
from .operators import Operator
from .types import *


@dataclass(kw_only=True, slots=True)
class AST:
    """
    An abstract syntax tree.
    """
    global_statements: GlobalStatements
    namespace: Namespace
    static_identifiers: set[str]


class Loc(NamedTuple):
    """
    Location in a text file.
    """
    file: str
    line: int = 0
    colon: int = 0

    def __str__(self, /) -> str:
        if self.line > 0:
            return f'"{self.file}":{self.line}:{self.colon}'

        return f'"{self.file}"'


class Node:
    """
    Base class for all members of an abstract syntax tree.
    """
    __slots__ = ()


@dataclass
class Identifiable(Node, metaclass=ABCMeta):
    """
    Base class for nodes with identifier and other properties.
    """
    __slots__ = ()

    @property
    @abstractmethod
    def type(self, /) -> Type:
        """
        Type of this identifiable.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def identifier(self, /) -> str:
        """
        Identifier of this identifiable.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_const(self, /) -> bool:
        """
        Whether this identifiable has a constant value.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def scope_level(self, /) -> int:
        """
        Scope level of this identifiable.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def as_type(self, /) -> Type | None:
        """
        An instance of :class:`Type` that allows this identifiable
        to act as a type or ``None`` if it is not possible.
        """
        raise NotImplementedError

    def __init_subclass__(cls, /) -> None:
        chars = []
        for char in cls.__name__:
            if char.isupper():
                chars.append(' ')
                char = char.lower()

            chars.append(char)

        cls.class_name = ''.join(chars).strip()

    class_name: ClassVar[str]
    """
    Name of this class as a phrase.
    """

    loc: Loc = field(repr=False, compare=False, kw_only=True)
    """
    Location of this identifiable.
    """


class Expression(Node, metaclass=ABCMeta):
    """
    Base class for all expressions.
    """
    __slots__ = ()

    @property
    @abstractmethod
    def type(self, /) -> ExpressionType:
        """
        Type of this expression.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def is_const(self, /) -> bool:
        """
        Whether this expression is known at compile time.
        """
        raise NotImplementedError


GLOBAL_NAMESPACE_SL = 0
"""
Scope level of the global namespace.
"""

LOCAL_NAMESPACE_SL = 1
"""
Scope level of the local namespace.
"""

type NamespaceI[I: Identifiable] = dict[str, I]
type Namespace = NamespaceI[Identifiable]
type GlobalStatement = GlobalEmptyType | Include | Variable | Function | Struct | TypeDefinition
type GlobalStatements = list[GlobalStatement]


def is_global_statement(a: Any, /) -> TypeIs[GlobalStatement]:
    """
    Whether the given object is of type ``GlobalStatement``.
    """
    return isinstance(a, _GlobalStatementClasses)


def is_global_statements(a: Any, /) -> TypeIs[GlobalStatements]:
    """
    Whether the given object is of type ``GlobalStatements``.
    """
    return isinstance(a, list) and all(map(is_global_statement, a))


@final
class GlobalEmptyType(Node):
    """
    An empty statement in the global scope.
    """
    __slots__ = ()

    def __init__(self, /, *args, **kwargs) -> None:
        raise TypeError(f'cannot instantiate type {GlobalEmptyType.__name__!r}')

    def __repr__(self, /) -> str:
        return 'GlobalEmpty'


GlobalEmpty = object.__new__(GlobalEmptyType)


@final
@dataclass(slots=True)
class Include(Node):
    """
    An include statement.
    """
    literal_string: str

    # Meta fields
    file: str = field(repr=False, compare=False, kw_only=True)
    ast: AST = field(repr=False, compare=False, kw_only=True)


@final
@dataclass(slots=True)
class Index(Node):
    """
    A singular index declaration.
    """
    value: Expression


type Indexes = Sequence[Index]


def is_indexes(a: Any, /) -> TypeIs[Indexes]:
    """
    Whether the given object is of type ``Indexes``.
    """
    return isinstance(a, Sequence) and all(isinstance(i, Index) for i in a)


@final
class ArrayType(Type):
    """
    A type with several dimensions.
    """
    __slots__ = '_base_type', '_indexes', '_hash'

    def __init__(self, base_type: Type, indexes: Indexes, /) -> None:
        if len(indexes) == 0:
            raise ValueError('indexes cannot be an empty list')

        if isinstance(base_type, ArrayType):
            indexes = (*base_type._indexes, *indexes)
            base_type = base_type._base_type
        else:
            indexes = tuple(indexes)

        self._base_type = base_type
        self._indexes = indexes
        self._hash = hash((base_type, self.dimensions))

    @property
    def base_type(self, /) -> Type:
        """
        Type of this array.
        """
        return self._base_type

    @property
    def indexes(self, /) -> Indexes:
        """
        Defined dimensions of this array.
        """
        return self._indexes

    # @property
    # def identifier(self, /) -> str:
    #     return self._base_type.identifier + '[]' * len(self._indexes)

    @property
    def dimensions(self, /) -> int:
        return self._base_type.dimensions + len(self._indexes)

    @property
    def as_expression_type(self, /) -> ExpressionType:
        return self._base_type.as_expression_type

    is_declarable: Final[bool] = True
    is_assignable: Final[bool] = False
    is_nullable: Final[bool] = False
    is_returnable: Final[bool] = False

    def __eq__(self, other: Any, /) -> bool:
        if isinstance(other, ArrayType):
            return self._base_type == other._base_type and self.dimensions == other.dimensions

        return NotImplemented

    def __hash__(self, /) -> int:
        return self._hash


@final
@dataclass(slots=True)
class Variable(Identifiable):
    """
    A variable declaration.
    """
    type: Type = field()
    identifier: str = field()
    value: Expression | None = None
    is_const: bool = field(default=False, kw_only=True)
    is_static: bool = field(default=False, kw_only=True)

    # Meta fields
    scope_level: int = field(repr=False, compare=False, kw_only=True)
    as_type: ClassVar[None] = None


type Assignable = Identifier | MemberAccess


def is_assignable(a: Any, /) -> TypeIs[Assignable]:
    """
    Whether the given object is of type ``Assignable``.
    """
    return isinstance(a, _AssignableClasses)


@final
@dataclass(slots=True)
class Assignment(Node):
    """
    An assignment.
    """
    assignee: Assignable
    operator: Operator
    value: Expression


@final
@dataclass(slots=True)
class Identifier(Expression):
    """
    An identifier.
    """
    identifier: str
    indexes: Indexes

    # Meta fields
    type: ExpressionType = field(repr=False, compare=False, kw_only=True)
    is_const: bool = field(repr=False, compare=False, kw_only=True)
    identifiable: Identifiable | None = field(repr=False, compare=False, kw_only=True)


@final
@dataclass(slots=True)
class MemberAccess(Expression):
    """
    An assignable with member access.
    """
    parent: Assignable
    member: Assignable

    # Meta fields
    is_const: ClassVar[bool] = False

    @property
    def type(self, /) -> ExpressionType:
        return self.member.type


@final
@dataclass(slots=True)
class Literal(Expression):
    """
    A literal expression.
    """
    value: str
    python_value: None | bool | int | float | str

    # Meta fields
    type: ExpressionType = field(repr=False, compare=False, kw_only=True)
    is_const: ClassVar[bool] = True

    @classmethod
    def integer(cls, value: str, base: int, /) -> Self:
        """
        Creates an integer literal with an appropriate type.
        """
        python_value = int(value, base)
        if python_value in BOUNDS_BYTE:
            type_ = TypeByte
        else:
            type_ = TypeInt

        return cls(value, python_value, type=type_)

    @classmethod
    def fixed(cls, value: str, /) -> Self:
        """
        Creates :class:`TypeFixed` literal.
        """
        return cls(value, float(value), type=TypeFixed)

    @classmethod
    def string(cls, value: str, /) -> Self:
        """
        Creates :class:`TypeString` literal.
        """
        return cls(value, value[1:-1], type=TypeString)

    def merge_unary(self, sign: str, /) -> bool:
        """
        Attempts to merge a unary operator with this literal.
        Returns ``True`` on success and ``False`` otherwise.
        """
        if self.type not in TypesNumeric:
            return False

        if self.value[0] == '-' or self.value[0] == '+':
            return False

        match sign:
            case '-':
                self.value = f'-{self.value}'
                self.python_value = -self.python_value
            case '+':
                self.value = f'+{self.value}'
            case unknown:
                raise ValueError(f'unknown sign {unknown!r}')

        return True


LiteralNull = Literal('null', None, type=TypeNull)
LiteralFalse = Literal('false', False, type=TypeBool)
LiteralTrue = Literal('true', True, type=TypeBool)


@final
@dataclass(slots=True)
class UnaryExpression(Expression):
    """
    An expression with unary operator.
    """
    operator: Operator
    expression: Expression

    # Meta fields
    type: ExpressionType = field(repr=False, compare=False, kw_only=True)

    @property
    def is_const(self, /) -> bool:
        return self.expression.is_const


@final
@dataclass(slots=True)
class BinaryExpression(Expression):
    """
    An expression with binary operator.
    """
    op_l: Expression
    operator: Operator
    op_r: Expression

    # Meta fields
    type: ExpressionType = field(repr=False, compare=False, kw_only=True)

    @property
    def is_const(self, /) -> bool:
        return self.op_l.is_const and self.op_r.is_const


@final
@dataclass(slots=True)
class PExpression(Expression):
    """
    An expression within parenthesis.
    """
    expression: Expression

    @property
    def type(self, /) -> ExpressionType:
        return self.expression.type

    @property
    def is_const(self, /) -> bool:
        return self.expression.is_const


@final
class EmptyType(Node):
    """
    An empty statement.
    """
    __slots__ = ()

    def __init__(self, /, *args, **kwargs) -> None:
        raise TypeError(f'cannot instantiate type {EmptyType.__name__!r}')

    def __repr__(self, /) -> str:
        return 'Empty'


Empty = object.__new__(EmptyType)
type Evaluation = EmptyType | Assignment | FunctionCall


def is_evaluation(a: Any, /) -> TypeIs[Evaluation]:
    """
    Whether the given object is of type ``Evaluation``.
    """
    return isinstance(a, _EvaluationClasses)


@dataclass(kw_only=True, slots=True)
class Statement(Node):
    """
    Base class for all non-global statements.
    """
    scope_level: int


@final
@dataclass(slots=True)
class TerminatedEvaluation(Statement):
    """
    An evaluation with a semicolon.
    """
    value: Evaluation


@final
@dataclass(slots=True)
class BreakContinue(Statement):
    """
    Break and continue statements.
    """
    keyword: str


@final
@dataclass(slots=True)
class Return(Statement):
    """
    Return statement.
    """
    value: Expression | None = None


type AnyScope = Scope | ScopeWithNamespace


@final
@dataclass(slots=True)
class Scope(Statement):
    """
    A scope declaration.
    """
    statements: list[Statement]


@final
@dataclass(slots=True)
class ScopeWithNamespace[T: Node, I: Identifiable](Node):
    """
    A scope declaration with a namespace.
    """
    statements: list[T]

    # Meta fields
    namespace: NamespaceI[I] = field(repr=False, compare=False)
    scope_level: ClassVar[int] = GLOBAL_NAMESPACE_SL


@final
@dataclass(slots=True)
class If(Statement):
    """
    If statement.
    """
    condition: Expression
    then_statement: Scope


@final
@dataclass(slots=True)
class IfElse(Statement):
    """
    If statement with else-if and else clauses.
    """
    condition: Expression
    then_statement: Scope
    else_if_statements: deque[If]
    else_statement: Scope | None


@final
@dataclass(slots=True)
class While(Statement):
    """
    While and do-while statements.
    """
    condition: Expression
    statement: Scope
    at_least_once: bool = False


@final
@dataclass(slots=True)
class For(Statement):
    """
    For statement.
    """
    init_clause: Evaluation
    condition: Expression | EmptyType
    iter_clause: Evaluation
    statement: Scope


@final
@dataclass(slots=True)
class Parameter(Identifiable):
    """
    A parameter of a function.
    """
    type: Type = field()
    identifier: str = field()

    # Meta fields
    is_const: ClassVar[bool] = False
    scope_level: ClassVar[int] = LOCAL_NAMESPACE_SL
    as_type: ClassVar[None] = None


type FunctionScope = ScopeWithNamespace[Variable | Statement, Parameter | Variable]


@final
@dataclass(slots=True)
class Function(Identifiable):
    """
    A function declaration.
    """
    return_type: Type
    identifier: str = field()
    parameters: list[Parameter]
    scope: FunctionScope | None = None
    is_native: bool = field(default=False, kw_only=True)
    is_static: bool = field(default=False, kw_only=True)

    # Meta fields
    _type_obj: FunctionReferenceType | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
        )
    is_const: ClassVar[bool] = True
    scope_level: ClassVar[int] = GLOBAL_NAMESPACE_SL
    as_type: ClassVar[None] = None

    @property
    def type(self, /) -> Type:
        if self._type_obj is None:
            self._type_obj = FunctionReferenceType(
                self.identifier,
                self.return_type.as_expression_type,
                (p.type.as_expression_type for p in self.parameters),
                )

        return self._type_obj

    @property
    def has_no_body(self, /) -> bool:
        """
        Whether this declaration does not have a body.
        """
        return self.scope is None

    @property
    def has_body(self, /) -> bool:
        """
        Whether this declaration has a body.
        """
        return self.scope is not None

    @property
    def is_header(self, /) -> bool:
        """
        Whether this declaration is just a header.
        Native functions are not considered as headers.
        """
        return self.scope is None and not self.is_native

    @property
    def namespace(self, /) -> NamespaceI[Parameter | Variable] | None:
        """
        Namespace of this function or ``None`` if it is a header.
        This namespace includes its parameters.
        """
        if self.scope is None: return None
        return self.scope.namespace

    def compare_signatures(self, other: Function, /) -> bool:
        """
        Returns ``True`` if this function has the same signature as the other function
        and ``False`` otherwise.

        A signature includes it return type and a sequence of parameter types.
        """
        return self.type == other.type


@final
@dataclass(slots=True)
class FunctionCall(Expression):
    """
    A function call expression.
    """
    identifier: str
    arguments: list[Expression]

    # Meta fields
    type: ExpressionType = field(repr=False, compare=False, kw_only=True)
    is_const: ClassVar[bool] = False


@final
@dataclass(slots=True)
class StructMember(Identifiable):
    """
    A member of a struct.
    """
    type: Type = field()
    identifier: str = field()

    # Meta fields
    is_const: ClassVar[bool] = False
    scope_level: ClassVar[int] = LOCAL_NAMESPACE_SL
    as_type: ClassVar[None] = None


@final
@dataclass(slots=True)
class Struct(Identifiable):
    """
    A struct declaration.
    """
    identifier: str = field()
    scope: ScopeWithNamespace[StructMember, StructMember]

    # Meta fields
    _instance_type: StructInstanceType | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
        )
    type: ClassVar[Type] = TypeStructIdentifier
    is_const: ClassVar[bool] = True
    scope_level: ClassVar[int] = GLOBAL_NAMESPACE_SL

    @property
    def as_type(self, /) -> StructInstanceType:
        if self._instance_type is None:
            self._instance_type = StructInstanceType(self)

        return self._instance_type

    @property
    def members(self, /) -> NamespaceI[StructMember]:
        """
        Members of this struct.
        """
        return self.scope.namespace


@final
class StructInstanceType(ExpressionType):
    """
    A type for struct instances.
    """
    __slots__ = '_struct', '_identifier'

    def __init__(self, struct: Struct, /) -> None:
        self._struct = struct
        self._identifier = struct.identifier

    @property
    def literal_name(self, /) -> str:
        return self._identifier

    dimensions: Final[int] = 0
    is_declarable: Final[bool] = True
    is_assignable: Final[bool] = False
    is_nullable: Final[bool] = False
    is_returnable: Final[bool] = False

    def __contains__(self, item: str, /) -> bool:
        return item in self._struct.members

    def __getitem__(self, item: str, /) -> StructMember:
        return self._struct.members[item]

    def get_struct_member(self, member_name: str, /) -> StructMember | None:
        """
        Returns as instance of :class:`StructMember`
        associated with the given member name
        or ``None`` if a member with such name does not exist.
        """
        return self._struct.members.get(member_name)

    def __eq__(self, other: Any, /) -> bool:
        if isinstance(other, StructInstanceType):
            return self._identifier == other._identifier

        return NotImplemented

    def __hash__(self, /) -> int:
        return hash(self._identifier)


@final
@dataclass(slots=True)
class TypeDefinition(Identifiable):
    """
    A type definition.
    """
    aliased_type: Type
    identifier: str = field()

    # Meta fields
    _type_obj: AliasedType | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
        )
    type: ClassVar[Type] = TypeTypeDefIdentifier
    is_const: ClassVar[bool] = True
    scope_level: ClassVar[int] = GLOBAL_NAMESPACE_SL

    @property
    def as_type(self, /) -> AliasedType:
        if self._type_obj is None:
            self._type_obj = AliasedType(self)

        return self._type_obj


@final
class AliasedType(Type):
    """
    An aliased type.
    """
    __slots__ = '_typedef', '_aliased_type',

    def __init__(self, type_def: TypeDefinition, /) -> None:
        self._typedef = type_def
        self._aliased_type = type_def.aliased_type

    @property
    def identifier(self, /) -> str:
        """
        Identifier of the connected type definition.
        """
        return self._typedef.identifier

    @property
    def dimensions(self, /) -> int:
        return self._aliased_type.dimensions

    @property
    def as_expression_type(self, /) -> ExpressionType:
        return self._aliased_type.as_expression_type

    @property
    def is_declarable(self, /) -> bool:
        return self._aliased_type.is_declarable

    @property
    def is_assignable(self, /) -> bool:
        return self._aliased_type.is_assignable

    @property
    def is_nullable(self, /) -> bool:
        return self._aliased_type.is_nullable

    @property
    def is_returnable(self, /) -> bool:
        return self._aliased_type.is_returnable

    def __eq__(self, other: Any, /) -> bool:
        return other == self._aliased_type

    def __hash__(self, /) -> int:
        return hash(self._aliased_type)


def _unwrap_named_union(t: TypeAliasType, /) -> Iterator[type]:
    u = t.__value__
    if not isinstance(u, Union):
        raise TypeError(f'this function supports only named unions')

    for arg in u.__args__:
        if isinstance(arg, type):
            yield arg
        elif isinstance(arg, TypeAliasType):
            yield from _unwrap_named_union(arg)
        else:
            raise TypeError(f'unsupported union argument of type {type(arg)!r}')


_GlobalStatementClasses = tuple(_unwrap_named_union(GlobalStatement))
_AssignableClasses = tuple(_unwrap_named_union(Assignable))
_EvaluationClasses = tuple(_unwrap_named_union(Evaluation))


class AbstractFormatter(metaclass=ABCMeta):
    """
    Abstract base class for formatters.
    """
    __slots__ = ()

    type2format: dict[type, Callable[[Self, Any], str]]
    """
    Mapping between types and their format method.
    """

    def __init_subclass__(cls, /) -> None:
        if not hasattr(cls, '__abstractmethods__'):
            cls.type2format = _make_type2format(cls)

    def format(self, obj: Any, /) -> str:
        """
        Formats any supported object.
        """
        method = self.type2format.get(type(obj))
        if method:
            return method(self, obj)

        if is_global_statements(obj):
            return self.format_global_statements(obj)

        if is_indexes(obj):
            return self.format_indexes(obj)

        raise TypeError(f'cannot format value of type {type(obj)}')

    def format_ast(self, a: AST, /) -> str:
        """
        Formats an abstract syntax tree.
        """
        return self.format_global_statements(a.global_statements)

    @abstractmethod
    def format_special_type(self, t: SpecialType, /) -> str:
        """
        Formats a special type.
        """
        raise NotImplementedError

    @abstractmethod
    def format_builtin_type(self, t: BuiltinType, /) -> str:
        """
        Formats a builtin type.
        """
        raise NotImplementedError

    @abstractmethod
    def format_unknown_type(self, t: UnknownType, /) -> str:
        """
        Formats an undefined type.
        """
        raise NotImplementedError

    @abstractmethod
    def format_function_reference(self, t: FunctionReferenceType, /) -> str:
        """
        Formats a type for functions.
        """
        raise NotImplementedError

    @abstractmethod
    def format_global_statements(self, n: GlobalStatements, /) -> str:
        """
        Formats a list of global statements.
        """
        raise NotImplementedError

    @abstractmethod
    def format_global_empty(self, n: GlobalEmptyType, /) -> str:
        """
        Formats an empty statement in the global scope.
        """
        raise NotImplementedError

    @abstractmethod
    def format_include(self, n: Include, /) -> str:
        """
        Formats an include statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_index(self, n: Index, /) -> str:
        """
        Formats a singular index declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_indexes(self, n: Indexes, /) -> str:
        """
        Formats a list of index declarations.
        """
        raise NotImplementedError

    @abstractmethod
    def format_array_type(self, t: ArrayType, /) -> str:
        """
        Formats a type with several dimensions.
        """
        raise NotImplementedError

    @abstractmethod
    def format_variable(self, n: Variable, /) -> str:
        """
        Formats a variable declaration with a semicolon.
        """
        raise NotImplementedError

    @abstractmethod
    def format_assignment(self, n: Assignment, /) -> str:
        """
        Formats an assignment.
        """
        raise NotImplementedError

    @abstractmethod
    def format_identifier(self, n: Identifier, /) -> str:
        """
        Formats an identifier.
        """
        raise NotImplementedError

    @abstractmethod
    def format_member_access(self, n: MemberAccess, /) -> str:
        """
        Formats an assignable with member access.
        """
        raise NotImplementedError

    @abstractmethod
    def format_literal(self, n: Literal, /) -> str:
        """
        Formats a literal expression.
        """
        raise NotImplementedError

    @abstractmethod
    def format_unary_expression(self, n: UnaryExpression, /) -> str:
        """
        Formats an expression with unary operator.
        """
        raise NotImplementedError

    @abstractmethod
    def format_binary_expression(self, n: BinaryExpression, /) -> str:
        """
        Formats an expression with binary operator.
        """
        raise NotImplementedError

    @abstractmethod
    def format_p_expression(self, n: PExpression, /) -> str:
        """
        Formats an expression within parenthesis.
        """
        raise NotImplementedError

    @abstractmethod
    def format_empty(self, n: EmptyType, /) -> str:
        """
        Formats an empty statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_terminated_evaluation(self, n: TerminatedEvaluation, /) -> str:
        """
        Formats an evaluation with a semicolon.
        """
        raise NotImplementedError

    @abstractmethod
    def format_break_continue(self, n: BreakContinue, /) -> str:
        """
        Formats break and continue statements.
        """
        raise NotImplementedError

    @abstractmethod
    def format_return(self, n: Return, /) -> str:
        """
        Formats return statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_scope(self, n: AnyScope, /) -> str:
        """
        Formats a scope declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_if(self, n: If, /) -> str:
        """
        Formats if statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_if_else(self, n: IfElse, /) -> str:
        """
        Formats if statement with else-if and else clauses.
        """
        raise NotImplementedError

    @abstractmethod
    def format_while(self, n: While, /) -> str:
        """
        Formats while and do-while statements.
        """
        raise NotImplementedError

    @abstractmethod
    def format_for(self, n: For, /) -> str:
        """
        Formats for statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_parameter(self, n: Parameter, /) -> str:
        """
        Formats a parameter of a function.
        """
        raise NotImplementedError

    @abstractmethod
    def format_function(self, n: Function, /) -> str:
        """
        Formats a function declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_function_call(self, n: FunctionCall, /) -> str:
        """
        Formats a function call expression.
        """
        raise NotImplementedError

    @abstractmethod
    def format_struct_member(self, n: StructMember, /) -> str:
        """
        Formats a member of a struct.
        """
        raise NotImplementedError

    @abstractmethod
    def format_struct(self, n: Struct, /) -> str:
        """
        Formats a struct declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_struct_instance_type(self, t: StructInstanceType, /) -> str:
        """
        Formats a type for struct instances.
        """
        raise NotImplementedError

    @abstractmethod
    def format_type_definition(self, n: TypeDefinition, /) -> str:
        """
        Formats a type definition.
        """
        raise NotImplementedError

    @abstractmethod
    def format_aliased_type(self, t: AliasedType, /) -> str:
        """
        Formats an aliased type.
        """
        raise NotImplementedError


def _make_type2format(cls, /) -> dict[type[Node], Callable[[AbstractFormatter, Node], str]]:
    type2format = {}
    for method_name in AbstractFormatter.__abstractmethods__:
        method = getattr(cls, method_name)
        parameters = tuple(signature(method).parameters.values())
        assert len(parameters) == 2, 'abstract formatting methods must have two arguments'
        a = parameters[1].annotation
        if isinstance(a, type):
            types = (a,)
        elif isinstance(a, TypeAliasType) and isinstance(a.__value__, Union):
            types = (_unwrap_named_union(a))
        else:
            types = ()

        for t in types:
            existing = type2format.setdefault(t, method)
            if existing is not method:
                raise TypeError(
                    f'formatting method for type {t} is defined twice: '
                    f'{existing} and {method}',
                    )

    return type2format


# Clear duplicated dataclasses.
gc.collect()
_classes_to_format: set[type] = set(iterate_over_all_subclasses(Node))
_classes_to_format.update(iterate_over_all_subclasses(Type))
# No need to define methods for abstract classes.
_classes_to_format.discard(ExpressionType)
_classes_to_format.discard(Identifiable)
_classes_to_format.discard(Statement)
_classes_to_format.discard(Expression)
_types_in_abstract_methods = _make_type2format(AbstractFormatter).keys()
assert _types_in_abstract_methods >= _classes_to_format, \
    f'{AbstractFormatter.__name__} does not define methods for the next classes: ' \
    + ', '.join(map(repr, _classes_to_format - _types_in_abstract_methods))

del _classes_to_format
del _types_in_abstract_methods
