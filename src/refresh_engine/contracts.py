"""Abstract base classes for application-defined extensions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Coroutine, Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from inspect import iscoroutine
from math import inf
from types import MappingProxyType, TracebackType
from typing import TYPE_CHECKING, Any, Self

from refresh_engine._internal.values import id_set, number, require_id
from refresh_engine.errors import ConfigurationError, StateStoreError

if TYPE_CHECKING:
    from refresh_engine.models import (
        DiscoveryResult,
        RefreshOperationContext,
        Resource,
        ResourceFingerprint,
        ResourceSnapshot,
        ResourceState,
    )

__all__ = [
    "FingerprintStrategy",
    "MetricMeasurement",
    "MetricsSink",
    "RefreshOperation",
    "RefreshOperationCallable",
    "RefreshOperationLike",
    "ResourceSelector",
    "ResourceSource",
    "StateChanges",
    "StateStore",
    "StateTransaction",
]


class ResourceSource(ABC):
    """Base class for resource sources."""

    @abstractmethod
    async def discover(self) -> DiscoveryResult:
        """Discover the current resources."""

    @abstractmethod
    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        """Read the observable state of one discovered resource."""


class RefreshOperation(ABC):
    """Base class for refresh operations."""

    @abstractmethod
    async def __call__(self, context: RefreshOperationContext, /) -> None:
        """Refresh or delete one resource."""


type RefreshOperationCallable = Callable[
    ["RefreshOperationContext"], Coroutine[Any, Any, None]
]
"""An async function, bound method, or callable instance with an async `__call__`.

Also accepts a `functools.partial` of any of these.
"""

type RefreshOperationLike = RefreshOperation | RefreshOperationCallable


class FingerprintStrategy(ABC):
    """Base class for fingerprint strategies."""

    __slots__ = ()

    @abstractmethod
    async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint:
        """Fingerprint a snapshot deterministically."""


@dataclass(frozen=True, slots=True, kw_only=True)
class StateChanges:
    """Immutable batch of state changes for one atomic commit.

    Attributes:
        puts: States to insert or update, keyed by their resource IDs.
        deletes: IDs to remove. Disjoint from the keys of `puts`.
    """

    puts: Mapping[str, ResourceState] = field(default_factory=dict, hash=False)
    deletes: AbstractSet[str] = frozenset()

    def __post_init__(self) -> None:
        """Validate and copy the batch."""
        from refresh_engine._internal.states import check_states

        puts = MappingProxyType(dict(check_states(self.puts, "puts")))
        if not isinstance(self.deletes, AbstractSet):
            raise ConfigurationError("deletes must be a set of resource IDs")
        deletes = id_set(self.deletes, "deletes")
        if not deletes.isdisjoint(puts):
            raise ConfigurationError("puts and deletes must not contain the same ID")
        object.__setattr__(self, "puts", puts)
        object.__setattr__(self, "deletes", deletes)


class StateTransaction(ABC):
    """Base class for transactions that stage changes and apply them at once.

    `put` and `delete` stage changes in memory; `commit` passes them to
    [`apply_changes`][refresh_engine.StateTransaction.apply_changes], which
    subclasses implement atomically. A transaction is also an asynchronous context
    manager that commits on success and rolls back when the block raises.

    Subclasses that define `__init__` must call `super().__init__()`.

    Example:
        ```python
        class MyTransaction(StateTransaction):
            def __init__(self, database: Database) -> None:
                super().__init__()
                self._database = database

            async def apply_changes(self, changes: StateChanges, /) -> None:
                async with self._database.transaction():
                    await self._database.upsert_many(changes.puts.values())
                    await self._database.delete_many(changes.deletes)
        ```
    """

    def __init__(self) -> None:
        """Create an empty, open transaction."""
        self._staged_puts: dict[str, ResourceState] = {}
        self._staged_deletes: set[str] = set()
        self._closed = False

    @property
    def closed(self) -> bool:
        """Whether the transaction was committed or rolled back."""
        return self._closed

    async def put(self, state: ResourceState, /) -> None:
        """Stage an insert or update, replacing any staged change for the ID.

        Raises:
            StateStoreError: If the transaction is closed.
        """
        self._ensure_open()
        self._staged_deletes.discard(state.resource_id)
        self._staged_puts[state.resource_id] = state

    async def delete(self, resource_id: str, /) -> None:
        """Stage a removal, replacing any staged change for the ID.

        Raises:
            StateStoreError: If the transaction is closed.
        """
        self._ensure_open()
        self._staged_puts.pop(resource_id, None)
        self._staged_deletes.add(resource_id)

    async def commit(self) -> None:
        """Apply the staged changes and close the transaction.

        Nothing is applied when no change is staged. The transaction is closed even
        if applying the changes fails.

        Raises:
            StateStoreError: If the transaction is already closed.
        """
        self._ensure_open()
        self._closed = True
        puts, deletes = self._staged_puts, self._staged_deletes
        self._staged_puts = {}
        self._staged_deletes = set()
        if puts or deletes:
            await self.apply_changes(StateChanges(puts=puts, deletes=deletes))

    async def rollback(self) -> None:
        """Discard the staged changes and close the transaction; safe to repeat."""
        self._closed = True
        self._staged_puts = {}
        self._staged_deletes = set()

    async def __aenter__(self) -> Self:
        """Return the transaction."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Commit when the block succeeds, otherwise roll back."""
        if self._closed:
            return
        if exc_type is None:
            await self.commit()
        else:
            await self.rollback()

    @abstractmethod
    async def apply_changes(self, changes: StateChanges, /) -> None:
        """Persist staged upserts and deletions atomically.

        Either every change is applied or none is.

        Args:
            changes: The immutable batch of states to upsert and IDs to delete.

        Raises:
            StateStoreError: If the changes cannot be applied.
        """

    def _ensure_open(self) -> None:
        if self._closed:
            raise StateStoreError("the state transaction is already closed")


class StateStore(ABC):
    """Base class for state stores."""

    @abstractmethod
    async def load_all(self) -> Mapping[str, ResourceState]:
        """Return the last committed state of every resource, keyed by ID."""

    @abstractmethod
    async def transaction(self) -> StateTransaction:
        """Create a transaction for staging and committing changes."""


class ResourceSelector(ABC):
    """Base class for selectors that supports composition with operators.

    Selectors combine with `&` (all must match), `|` (any must match), and `~`
    (negation). Operands may be any object that satisfies
    [`ResourceSelector`][refresh_engine.ResourceSelector].

    Example:
        ```python
        selector = TagSelector(["critical"]) | IDSelector(["alpha"])
        stale = ~TagSelector(["archived"])
        ```
    """

    __slots__ = ()

    @abstractmethod
    def matches(self, resource: Resource, /) -> bool:
        """Return `True` or `False` synchronously, not a truthy stand-in."""

    def __and__(self, other: ResourceSelector) -> ResourceSelector:
        """Select resources matched by both selectors."""
        if not _is_selector(other):
            return NotImplemented
        return _AllOf((*_parts(self, _AllOf), *_parts(other, _AllOf)))

    def __rand__(self, other: ResourceSelector) -> ResourceSelector:
        """Select resources matched by both selectors."""
        if not _is_selector(other):
            return NotImplemented
        return _AllOf((*_parts(other, _AllOf), *_parts(self, _AllOf)))

    def __or__(self, other: ResourceSelector) -> ResourceSelector:
        """Select resources matched by either selector."""
        if not _is_selector(other):
            return NotImplemented
        return selector_union(self, other)

    def __ror__(self, other: ResourceSelector) -> ResourceSelector:
        """Select resources matched by either selector."""
        if not _is_selector(other):
            return NotImplemented
        return selector_union(other, self)

    def __invert__(self) -> ResourceSelector:
        """Select resources that this selector does not match."""
        if isinstance(self, _Not):
            return self.selector
        return _Not(self)


@dataclass(frozen=True, slots=True, kw_only=True)
class MetricMeasurement[Value: (int, float)]:
    """One named numeric measurement with immutable string labels.

    Attributes:
        name: Non-empty metric name.
        value: Finite number. Counters require a non-negative integer.
        attributes: String labels with non-empty keys; values may be empty.
    """

    name: str
    value: Value
    attributes: Mapping[str, str] = field(default_factory=dict, hash=False)

    def __post_init__(self) -> None:
        """Validate and copy the measurement."""
        require_id(self.name, "name")
        number(self.value, "value", minimum=-inf)
        if not isinstance(self.attributes, Mapping):
            raise ConfigurationError("attributes must be a mapping")
        attributes = dict(self.attributes)
        for key, value in attributes.items():
            require_id(key, "attribute key")
            if not isinstance(value, str):
                raise ConfigurationError("attribute values must be strings")
        object.__setattr__(self, "attributes", MappingProxyType(attributes))


class MetricsSink(ABC):
    """Base class for metric sinks."""

    @abstractmethod
    async def increment(self, measurement: MetricMeasurement[int], /) -> None:
        """Add a non-negative integer measurement to a counter."""

    @abstractmethod
    async def observe(self, measurement: MetricMeasurement[float], /) -> None:
        """Record a numeric observation."""


def _require_measurement(measurement: object, /) -> None:
    if not isinstance(measurement, MetricMeasurement):
        raise TypeError("measurement must be a MetricMeasurement")


def _is_selector(value: object) -> bool:
    return isinstance(value, ResourceSelector)


def selector_matches(selector: ResourceSelector, resource: Resource) -> bool:
    """Evaluate one selector without coercing an invalid return value."""
    result: object = selector.matches(resource)
    if type(result) is bool:
        return result
    if iscoroutine(result):
        result.close()
    raise TypeError("ResourceSelector.matches() must return a bool")


def selector_union(
    first: ResourceSelector, second: ResourceSelector
) -> ResourceSelector:
    """Return a selector matching resources that either selector matches."""
    return _AnyOf((*_parts(first, _AnyOf), *_parts(second, _AnyOf)))


def _parts(
    selector: ResourceSelector, kind: type[_AllOf] | type[_AnyOf]
) -> tuple[ResourceSelector, ...]:
    if isinstance(selector, kind):
        return selector.selectors
    return (selector,)


@dataclass(frozen=True, slots=True)
class _AllOf(ResourceSelector):
    selectors: tuple[ResourceSelector, ...]

    def matches(self, resource: Resource, /) -> bool:
        return all(selector_matches(selector, resource) for selector in self.selectors)


@dataclass(frozen=True, slots=True)
class _AnyOf(ResourceSelector):
    selectors: tuple[ResourceSelector, ...]

    def matches(self, resource: Resource, /) -> bool:
        return any(selector_matches(selector, resource) for selector in self.selectors)


@dataclass(frozen=True, slots=True)
class _Not(ResourceSelector):
    selector: ResourceSelector

    def matches(self, resource: Resource, /) -> bool:
        return not selector_matches(self.selector, resource)
