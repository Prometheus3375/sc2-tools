__all__ = (
    'Loc',
    'Node',
    'GLOBAL_NAMESPACE_SL',
    'LOCAL_NAMESPACE_SL',
    'GlobalStatement',
    'GlobalStatements',
    'Include',
    'Variable',
    'VarSimple',
    'VarArray',
    'VarAssign',
    'Index',
    'Indexes',
    'Assignable',
    'Assignment',
    'Identifier',
    'IndexedIdentifier',
    'MemberAccess',
    'Expression',
    'Literal',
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
    'Function',
    'FunctionCall',
    'StructMember',
    'Struct',
    'is_global_statement',
    'is_global_statements',
    'is_indexes',
    'is_assignable',
    'is_expression',
    'is_evaluation',
    'AbstractFormatter',
    )

import gc
from abc import ABCMeta, abstractmethod
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from inspect import signature
from typing import Any, ClassVar, NamedTuple, Self, TypeAliasType, TypeIs, Union, final

from .types import Type


class Loc(NamedTuple):
    """
    Location in a text file.
    """
    line: int
    colon: int

    def __str__(self, /) -> str:
        return f'{self.line}:{self.colon}'


class Node:
    """
    Base class for all members of an abstract syntax tree.
    """
    __slots__ = ()

    @property
    def nt_name(self, /) -> str:
        """
        Type name of this node.
        """
        return self.__class__.__name__


class Identifiable(Node, metaclass=ABCMeta):
    """
    Base class for node with an identifier, scope level and location.
    """
    __slots__ = ()

    @property
    @abstractmethod
    def identifier(self, /) -> str:
        """
        Identifier of this node.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def scope_level(self, /) -> str:
        """
        Scope level of this node.
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def loc(self, /) -> str:
        """
        Location of this node.
        """
        raise NotImplementedError


type NamespaceI[I: Identifiable] = dict[str, I]
type Namespace = NamespaceI[Identifiable]

GLOBAL_NAMESPACE_SL = 0
"""
Scope level of the global namespace.
"""

LOCAL_NAMESPACE_SL = 1
"""
Scope level of the local namespace.
"""

type GlobalStatement = Include | Variable | Function | Struct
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


@dataclass(slots=True)
class Include(Node):
    """
    An include statement.
    """
    library_name: str


@dataclass(slots=True)
class Variable(Identifiable):
    """
    A variable declaration with a semicolon.
    """
    value: VarSimple | VarArray | VarAssign
    scope_level: int = field(kw_only=True)

    @property
    def identifier(self, /) -> str:
        """
        Identifier of this variable.
        """
        return self.value.identifier

    @property
    def loc(self, /) -> Loc:
        """
        Location where this variable is declared.
        """
        return self.value.loc


@dataclass(slots=True)
class VarSimple(Node):
    """
    A simple variable declaration.
    """
    type_name: str
    identifier: str
    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)


@dataclass(slots=True)
class VarArray(Node):
    """
    An array variable declaration.
    """
    type_name: str
    indexes: Indexes
    identifier: str
    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)


@dataclass(slots=True)
class VarAssign(Node):
    """
    A variable declaration with a value.
    """
    type_name: str
    identifier: str
    value: Expression
    is_const: bool = False
    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)


@dataclass(slots=True)
class Index(Node):
    """
    A singular index declaration.
    """
    value: Expression


type Indexes = list[Index]
type Assignable = Identifier | IndexedIdentifier | MemberAccess


def is_indexes(a: Any, /) -> TypeIs[Indexes]:
    """
    Whether the given object is of type ``Indexes``.
    """
    return isinstance(a, list) and all(isinstance(i, Index) for i in a)


def is_assignable(a: Any, /) -> TypeIs[Assignable]:
    """
    Whether the given object is of type ``Assignable``.
    """
    return isinstance(a, _AssignableClasses)


@dataclass(slots=True)
class Assignment(Node):
    """
    An assignment.
    """
    assignee: Assignable
    operator: str
    value: Expression


@dataclass(slots=True)
class Identifier(Node):
    """
    An identifier.
    """
    name: str


@dataclass(slots=True)
class IndexedIdentifier(Node):
    """
    An identifier with indexes.
    """
    name: str
    indexes: Indexes


@dataclass(slots=True)
class MemberAccess(Node):
    """
    An assignable with member access.
    """
    parent: Assignable
    member: Assignable


type Expression = (
        Literal
        | Assignable
        | FunctionCall
        | UnaryExpression
        | BinaryExpression
        | PExpression
)


def is_expression(a: Any, /) -> TypeIs[Expression]:
    """
    Whether the given object is of type ``Expression``.
    """
    return isinstance(a, _ExpressionClasses)


@dataclass(slots=True)
class Literal(Node):
    """
    A literal expression.
    """
    value: None | bool | str


@dataclass(slots=True)
class UnaryExpression(Node):
    """
    An expression with unary operator.
    """
    operator: str
    expression: Expression


@dataclass(slots=True)
class BinaryExpression(Node):
    """
    An expression with binary operator.
    """
    op_l: Expression
    operator: str
    op_r: Expression


@dataclass(slots=True)
class PExpression(Node):
    """
    An expression within parenthesis.
    """
    expression: Expression


@final
class EmptyType(Node):
    """
    An empty statement.
    """
    __slots__ = ()

    def __init__(self, /) -> None:
        raise TypeError(f'cannot instantiate type {EmptyType.__name__!r}')

    def __repr__(self, /) -> str:
        return 'Empty'


Empty = object.__new__(EmptyType)
type Evaluation = EmptyType | Assignment | Expression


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


@dataclass(slots=True)
class TerminatedEvaluation(Statement):
    """
    An evaluation with a semicolon.
    """
    value: Evaluation


type AnyScope = Scope | ScopeWithNamespace


@dataclass(slots=True)
class Scope(Statement):
    """
    A scope declaration.
    """
    statements: list[Statement]


@dataclass(slots=True)
class ScopeWithNamespace[T: Node, I: Identifiable](Node):
    """
    A scope declaration with a namespace.
    """
    statements: list[T]
    namespace: NamespaceI[I] = field(repr=False, hash=False, compare=False)

    scope_level: ClassVar[int] = GLOBAL_NAMESPACE_SL


@dataclass(slots=True)
class If(Statement):
    """
    If statement.
    """
    condition: Expression
    then_statement: Statement


@dataclass(slots=True)
class IfElse(Statement):
    """
    If statement with else-if and else clauses.
    """
    condition: Expression
    then_statement: Statement
    else_if_statements: deque[If]
    else_statement: Statement | None


@dataclass(slots=True)
class While(Statement):
    """
    While and do-while statements.
    """
    condition: Expression
    statement: Statement
    at_least_once: bool = False


@dataclass(slots=True)
class For(Statement):
    """
    For statement.
    """
    init_clause: Evaluation
    condition: Evaluation
    iter_clause: Evaluation
    statement: Statement


@dataclass(slots=True)
class BreakContinue(Statement):
    """
    Break and continue statements.
    """
    keyword: str


@dataclass(slots=True)
class Return(Statement):
    """
    Return statement.
    """
    value: Expression | None = None


@dataclass(slots=True)
class Parameter(Identifiable):
    """
    A parameter of a function.
    """
    type_name: str
    identifier: str = field()
    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)

    scope_level: ClassVar[int] = LOCAL_NAMESPACE_SL


@dataclass(slots=True)
class Function(Identifiable):
    """
    A function declaration.
    """
    return_type: str
    identifier: str = field()
    parameters: list[Parameter]
    scope: ScopeWithNamespace[Variable | Statement, Parameter | Variable] | None = None

    is_native: bool = field(default=False, kw_only=True)
    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)

    scope_level: ClassVar[int] = ScopeWithNamespace.scope_level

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
        """
        return self.scope is None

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

        A signature includes function parameters and its return type.
        """
        return self.return_type == other.return_type and self.parameters == other.parameters


@dataclass(slots=True)
class FunctionCall(Node):
    """
    A function call expression.
    """
    identifier: str
    arguments: list[Expression]


@dataclass(slots=True)
class StructMember(Identifiable):
    """
    A member of a struct.
    """
    value: VarSimple | VarArray

    scope_level: ClassVar[int] = LOCAL_NAMESPACE_SL

    @property
    def identifier(self, /) -> str:
        """
        Identifier of this member.
        """
        return self.value.identifier

    @property
    def loc(self, /) -> Loc:
        """
        Location where this member is declared.
        """
        return self.value.loc


@dataclass(slots=True)
class Struct(Identifiable, Type):
    """
    A struct declaration.
    """
    identifier: str = field()
    scope: ScopeWithNamespace[StructMember, StructMember]

    loc: Loc = field(repr=False, hash=False, compare=False, kw_only=True)

    scope_level: ClassVar[int] = ScopeWithNamespace.scope_level

    @property
    def members(self, /) -> NamespaceI[StructMember]:
        """
        Members of this struct.
        """
        return self.scope.namespace

    # Type attributes
    is_declarable: ClassVar[bool] = True
    is_assignable: ClassVar[bool] = False
    is_returnable: ClassVar[bool] = False

    @property
    def type_name(self, /) -> str:
        return self.identifier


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
_ExpressionClasses = tuple(_unwrap_named_union(Expression))
_EvaluationClasses = tuple(_unwrap_named_union(Evaluation))


class AbstractFormatter(metaclass=ABCMeta):
    """
    Abstract base class for formatters.
    """
    __slots__ = ()

    type2format: dict[type[Node], Callable[[Self, Node], str]]
    """
    Mapping between types and their format function.
    """

    def __init_subclass__(cls, /) -> None:
        if not hasattr(cls, '__abstractmethods__'):
            cls.type2format = _make_type2format(cls)

    def format(self, node: Node, /) -> str:
        """
        Formats any node.
        """
        method = self.type2format.get(type(node))
        if method:
            return method(self, node)

        if is_global_statements(node):
            return self.format_global_statements(node)

        if is_indexes(node):
            return self.format_indexes(node)

        raise TypeError(f'cannot format a node of type {type(node)}')

    @abstractmethod
    def format_global_statements(self, n: GlobalStatements, /) -> str:
        """
        Formats a list of global statements.
        """
        raise NotImplementedError

    @abstractmethod
    def format_include(self, n: Include, /) -> str:
        """
        Formats an include statement.
        """
        raise NotImplementedError

    @abstractmethod
    def format_variable(self, n: Variable, /) -> str:
        """
        Formats a variable declaration with a semicolon.
        """
        raise NotImplementedError

    @abstractmethod
    def format_var_simple(self, n: VarSimple, /) -> str:
        """
        Formats a simple variable declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_var_array(self, n: VarArray, /) -> str:
        """
        Formats an array variable declaration.
        """
        raise NotImplementedError

    @abstractmethod
    def format_var_assign(self, n: VarAssign, /) -> str:
        """
        Formats a variable declaration with a value.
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
    def format_indexed_identifier(self, n: IndexedIdentifier, /) -> str:
        """
        Formats an identifier with indexes.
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


def _make_type2format(cls, /) -> dict[type[Node], Callable[[AbstractFormatter, Node], str]]:
    type2format = {}
    for method_name in AbstractFormatter.__abstractmethods__:
        method = getattr(cls, method_name)
        a = signature(method).parameters['n'].annotation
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
_node_subclasses: set[type] = set(Node.__subclasses__())
# No need to define methods for abstract classes.
_node_subclasses.discard(Identifiable)
_node_subclasses.discard(Statement)
_types_in_abstract_methods = _make_type2format(AbstractFormatter).keys()
assert _types_in_abstract_methods >= _node_subclasses, \
    f'{AbstractFormatter.__name__} does not define methods for the next node types: ' \
    + ', '.join(map(repr, _node_subclasses - _types_in_abstract_methods))

del _node_subclasses
del _types_in_abstract_methods
