"""Custom integration template for refresh-engine 2.0.0.

Each class implements one extension ABC with its exact abstract signatures.
Replace the bodies with the integration's logic.
"""

from __future__ import annotations

from collections.abc import Mapping, Set

from refresh_engine import (
    DiscoveryResult,
    EventHandler,
    EventHandlerLike,
    EventPublisher,
    FingerprintStrategy,
    MetricsSink,
    PlanAction,
    RefreshEvent,
    RefreshOperation,
    RefreshRequest,
    Resource,
    ResourceFingerprint,
    ResourceSelector,
    ResourceSnapshot,
    ResourceSource,
    ResourceState,
    StateStore,
    StateTransaction,
)


class CustomSource(ResourceSource):
    """Discover resources and read their snapshots."""

    async def discover(self) -> DiscoveryResult:
        """Return every resource and whether the listing is complete."""
        raise NotImplementedError

    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        """Read the current content of one resource."""
        raise NotImplementedError


class CustomFingerprint(FingerprintStrategy):
    """Return a stable fingerprint for a snapshot."""

    async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint:
        """Return a stable fingerprint of the snapshot."""
        raise NotImplementedError


class CustomStore(StateStore):
    """Load committed state and open transactions."""

    async def load_all(self) -> Mapping[str, ResourceState]:
        """Return the committed state of every resource."""
        raise NotImplementedError

    async def transaction(self) -> StateTransaction:
        """Open a transaction for the state changes of one refresh."""
        return CustomTransaction()


class CustomTransaction(StateTransaction):
    """Apply all puts and deletes of one refresh atomically."""

    async def apply_changes(
        self,
        puts: Mapping[str, ResourceState],
        deletes: Set[str],
        /,
    ) -> None:
        """Write all puts and deletes atomically."""
        raise NotImplementedError


class CustomSelector(ResourceSelector):
    """Match resources synchronously."""

    def matches(self, resource: Resource, /) -> bool:
        """Return whether the resource is selected."""
        raise NotImplementedError


class CustomMetrics(MetricsSink):
    """Write metrics asynchronously."""

    async def increment(
        self,
        name: str,
        value: int = 1,
        attributes: Mapping[str, str] | None = None,
        /,
    ) -> None:
        """Add a value to a counter."""
        raise NotImplementedError

    async def observe(
        self,
        name: str,
        value: float,
        attributes: Mapping[str, str] | None = None,
        /,
    ) -> None:
        """Record a value in a histogram."""
        raise NotImplementedError


class CustomPublisher(EventPublisher):
    """Deliver events to subscribed handlers."""

    def subscribe(self, handler: EventHandlerLike) -> None:
        """Register a handler."""
        raise NotImplementedError

    def unsubscribe(self, handler: EventHandlerLike) -> None:
        """Remove a handler."""
        raise NotImplementedError

    def publish(self, event: RefreshEvent) -> None:
        """Queue an event for delivery."""
        raise NotImplementedError

    async def drain(self) -> None:
        """Wait until every queued event has been delivered."""
        raise NotImplementedError


class CustomHandler(EventHandler):
    """Handle one lifecycle event."""

    async def __call__(self, event: RefreshEvent) -> None:
        """Handle one lifecycle event."""
        raise NotImplementedError


class CustomOperation(RefreshOperation):
    """Operation object; async functions and async __call__ instances also work."""

    async def __call__(
        self,
        resource: Resource,
        snapshot: ResourceSnapshot | None,
        action: PlanAction,
        request: RefreshRequest,
        /,
    ) -> None:
        """Apply the planned action to one resource."""
        raise NotImplementedError
