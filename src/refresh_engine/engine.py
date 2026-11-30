"""The refresh engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from inspect import iscoroutinefunction
from types import TracebackType
from typing import Self

from refresh_engine._internal.coordinator import RefreshCoordinator
from refresh_engine._internal.pipeline import RefreshPipeline
from refresh_engine._internal.reentrancy import awaited_by
from refresh_engine.contracts import (
    FingerprintStrategy,
    RefreshOperation,
    RefreshOperationLike,
    ResourceSource,
    StateStore,
)
from refresh_engine.events import AsyncEventPublisher, EventPublisher
from refresh_engine.fingerprints import CompositeHash
from refresh_engine.models import RefreshConfig, RefreshRequest, RefreshResult
from refresh_engine.stores import InMemoryStateStore

__all__ = ["RefreshEngine", "RefreshEngineConfig"]


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class RefreshEngineConfig:
    """Everything a [`RefreshEngine`][refresh_engine.RefreshEngine] is built from.

    The configuration holds the engine's dependencies and its execution settings.
    It is immutable and validated on construction. Defaults are created per
    configuration, so engines built from different configurations never share a
    store or publisher unless they are given the same one.

    Attributes:
        source: Discovers resources and reads their snapshots.
        operation: Applies the refresh or delete side effect of one resource.
        fingerprint: Detects content changes; defaults to
            [`CompositeHash`][refresh_engine.CompositeHash].
        store: Persists resource state; defaults to a new
            [`InMemoryStateStore`][refresh_engine.InMemoryStateStore].
        config: Execution settings; defaults to
            [`RefreshConfig()`][refresh_engine.RefreshConfig].
        events: Publisher for lifecycle events; defaults to a new
            [`AsyncEventPublisher`][refresh_engine.AsyncEventPublisher].

    Raises:
        TypeError: If a value does not implement its contract.

    Example:
        ```python
        config = RefreshEngineConfig(source=source, operation=operation)
        ```
    """

    source: ResourceSource
    operation: RefreshOperationLike
    fingerprint: FingerprintStrategy = field(default_factory=CompositeHash)
    store: StateStore = field(default_factory=InMemoryStateStore)
    config: RefreshConfig = field(default_factory=RefreshConfig)
    events: EventPublisher = field(default_factory=AsyncEventPublisher)

    def __post_init__(self) -> None:
        """Check that every value implements its contract."""
        if not isinstance(self.source, ResourceSource):
            raise TypeError("source must subclass ResourceSource")
        operation = self.operation
        if not (
            isinstance(operation, RefreshOperation)
            or (callable(operation) and iscoroutinefunction(operation))
        ):
            raise TypeError(
                "operation must subclass RefreshOperation or be an async function"
            )
        if not isinstance(self.fingerprint, FingerprintStrategy):
            raise TypeError("fingerprint must subclass FingerprintStrategy")
        if not isinstance(self.store, StateStore):
            raise TypeError("store must subclass StateStore")
        if not isinstance(self.config, RefreshConfig):
            raise TypeError("config must be a RefreshConfig")
        if not isinstance(self.events, EventPublisher):
            raise TypeError("events must be an EventPublisher")


class RefreshEngine:
    """Detect changes in a population of resources and refresh what changed.

    Every refresh loads the previous state, discovers resources, observes them
    (reading a snapshot and fingerprinting it, or reusing the previous state when a
    reliable cheap indicator is unchanged), classifies changes, plans operations in
    dependency order, runs them with bounded concurrency, and commits the state of
    each successful resource.

    An engine runs one refresh at a time; concurrent requests are handled by the
    overlap policy of its [`RefreshConfig`][refresh_engine.RefreshConfig]. Use the
    engine from a single event loop and close it when done, preferably with
    `async with`.

    The source, operation, fingerprint strategy, and state store of a refresh run
    in a copy of the context of the code that requested it, so context variables,
    such as tracing spans or bound log fields, reach them. Requests merged by the
    overlap policy run in the context of the first request.

    Args:
        config: The engine's dependencies and execution settings.

    Raises:
        TypeError: If `config` is not a `RefreshEngineConfig`.

    Example:
        ```python
        config = RefreshEngineConfig(source=source, operation=operation)
        async with RefreshEngine(config) as engine:
            result = await engine.refresh(RefreshRequest())
            print(result.status, result.refreshed_count)
        ```
    """

    def __init__(self, config: RefreshEngineConfig, /) -> None:
        """Create an engine."""
        if not isinstance(config, RefreshEngineConfig):
            raise TypeError("config must be a RefreshEngineConfig")
        self._config = config
        pipeline = RefreshPipeline(
            config.source,
            config.operation,
            config.fingerprint,
            config.store,
            config.config,
            config.events,
        )
        self._coordinator = RefreshCoordinator(
            pipeline.run, pipeline.finish_unrun, config.config.overlap_policy
        )

    @property
    def config(self) -> RefreshEngineConfig:
        """The configuration the engine was built from."""
        return self._config

    @property
    def closed(self) -> bool:
        """Whether the engine rejects new requests."""
        return self._coordinator.closed

    async def refresh(self, request: RefreshRequest, /) -> RefreshResult:
        """Run `request` and return its result.

        Failures of discovery, snapshots, operations, and the state store are
        reported in the result instead of being raised.

        Args:
            request: What to refresh and why.

        Returns:
            The refresh result.

        Raises:
            EngineClosedError: If the engine is closing or closed.
            RuntimeError: If awaited directly by the source, operation, fingerprint
                strategy, or state store of one of this engine's refreshes, which
                would wait for itself.
            TypeError: If `request` is not a `RefreshRequest`.
        """
        if not isinstance(request, RefreshRequest):
            raise TypeError("request must be a RefreshRequest")
        return await self._coordinator.submit(request)

    async def close(self, *, cancel: bool = False, wait: bool = True) -> None:
        """Stop accepting requests, finish accepted ones, and deliver pending events.

        Closing twice is safe.

        Args:
            cancel: Cancel the running and queued refreshes instead of letting them
                finish; their callers receive `CANCELLED` results.
            wait: Wait until the accepted refreshes have finished and their events
                have been delivered. Pass `False` to close from code that a refresh
                or an event handler waits for. Awaited directly by the source,
                operation, fingerprint strategy, or state store of one of this
                engine's refreshes, `close` never waits.
        """
        waiting = wait and not awaited_by(self._coordinator)
        await self._coordinator.close(cancel=cancel, wait=waiting)
        if waiting:
            await self._config.events.drain()

    async def __aenter__(self) -> Self:
        """Return the engine."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the engine, cancelling active work if the block raised."""
        await self.close(cancel=exc_type is not None)
