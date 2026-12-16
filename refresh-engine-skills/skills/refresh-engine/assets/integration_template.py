"""Integration template for refresh-engine 2.0.0.

Each class implements one extension ABC with its exact abstract signatures.
Replace the bodies with the application's logic and delete the classes the
application does not need: only a source and an operation are required.
"""

from __future__ import annotations

from collections.abc import Mapping

from refresh_engine import (
    DiscoveryResult,
    EventHandler,
    FingerprintStrategy,
    MetricsSink,
    PlanAction,
    RefreshEngine,
    RefreshEngineConfig,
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


class ApplicationSource(ResourceSource):
    """List the application's resources and read their current content."""

    async def discover(self) -> DiscoveryResult:
        """Return every resource and whether the listing is complete."""
        raise NotImplementedError

    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        """Read the current content of one resource."""
        raise NotImplementedError


class ApplicationOperation(RefreshOperation):
    """Apply one change; an async function or instance with async __call__ works."""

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


class ApplicationFingerprint(FingerprintStrategy):
    """Fingerprint snapshots when the built-in strategies do not fit."""

    async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint:
        """Return a stable fingerprint of the snapshot."""
        raise NotImplementedError


class ApplicationStore(StateStore):
    """Persist resource state; `transaction()` is awaited by the engine."""

    async def load_all(self) -> Mapping[str, ResourceState]:
        """Return the committed state of every resource."""
        raise NotImplementedError

    async def transaction(self) -> StateTransaction:
        """Open a transaction for the state changes of one refresh."""
        raise NotImplementedError


class ApplicationSelector(ResourceSelector):
    """Select resources synchronously while the engine plans a refresh."""

    def matches(self, resource: Resource, /) -> bool:
        """Return whether the resource is selected."""
        raise NotImplementedError


class ApplicationMetrics(MetricsSink):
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


class ApplicationEvents(EventHandler):
    """Handle events; async functions and async __call__ instances also work."""

    async def __call__(self, event: RefreshEvent) -> None:
        """Handle one lifecycle event."""
        raise NotImplementedError


def build_engine() -> RefreshEngine:
    """Build the engine from one configuration object."""
    return RefreshEngine(
        RefreshEngineConfig(
            source=ApplicationSource(),
            operation=ApplicationOperation(),
        )
    )
