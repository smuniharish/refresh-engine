from __future__ import annotations

from collections.abc import Coroutine
from dataclasses import FrozenInstanceError
from functools import partial, wraps
from inspect import markcoroutinefunction
from typing import Any, cast

import pytest

from refresh_engine import (
    AsyncEventPublisher,
    CompositeHash,
    ConfigurationError,
    ContentHash,
    DiscoveryResult,
    InMemoryStateStore,
    RefreshConfig,
    RefreshEngine,
    RefreshEngineConfig,
    RefreshMode,
    RefreshOperationContext,
    RefreshOperationLike,
    RefreshRequest,
    Resource,
    ResourceSnapshot,
    TagSelector,
    TriggerSource,
)
from tests.support import FakeSource, RecordingOperation


def test_engine_config_uses_documented_defaults() -> None:
    source = FakeSource({})
    operation = RecordingOperation()
    config = RefreshEngineConfig(source=source, operation=operation)
    engine = RefreshEngine(config)
    assert engine.config is config
    assert config.source is source
    assert config.operation is operation
    assert isinstance(config.fingerprint, CompositeHash)
    assert isinstance(config.store, InMemoryStateStore)
    assert config.config == RefreshConfig()
    assert isinstance(config.events, AsyncEventPublisher)
    assert not engine.closed


def test_engine_config_creates_fresh_defaults_per_instance() -> None:
    first = RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    second = RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    assert first.store is not second.store
    assert first.events is not second.events


def test_engine_config_is_immutable() -> None:
    config = RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    with pytest.raises(FrozenInstanceError):
        cast(Any, config).store = InMemoryStateStore()
    with pytest.raises((AttributeError, TypeError)):
        cast(Any, config).extra = 1


def test_engine_config_requires_keyword_source_and_operation() -> None:
    with pytest.raises(TypeError):
        cast(Any, RefreshEngineConfig)()
    with pytest.raises(TypeError):
        cast(Any, RefreshEngineConfig)(FakeSource({}), RecordingOperation())


def test_engine_keeps_injected_components_even_when_falsy() -> None:
    class EmptyStore(InMemoryStateStore):
        def __len__(self) -> int:
            return 0

    store = EmptyStore()
    fingerprint = ContentHash()
    settings = RefreshConfig(max_concurrency=2)
    events = AsyncEventPublisher()
    engine = RefreshEngine(
        RefreshEngineConfig(
            source=FakeSource({}),
            operation=RecordingOperation(),
            fingerprint=fingerprint,
            store=store,
            config=settings,
            events=events,
        )
    )
    assert not store
    assert engine.config.store is store
    assert engine.config.fingerprint is fingerprint
    assert engine.config.config is settings
    assert engine.config.events is events


class DuckTypedComponents:
    async def discover(self) -> DiscoveryResult:
        return DiscoveryResult([])

    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        return ResourceSnapshot(resource.resource_id)

    async def __call__(self, *args: object) -> None:
        return None

    async def fingerprint(self, snapshot: ResourceSnapshot, /) -> object:
        return object()

    async def load_all(self) -> dict[str, object]:
        return {}

    async def transaction(self) -> object:
        return object()


class SynchronousOperation:
    def __call__(self, *args: object) -> None:
        return None


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"source": DuckTypedComponents()}, "source must subclass ResourceSource"),
        (
            {"operation": object()},
            "operation must be an async callable",
        ),
        (
            {"operation": SynchronousOperation()},
            "operation must be an async callable",
        ),
        (
            {"operation": lambda *_: None},
            "operation must be an async callable",
        ),
        (
            {"operation": DuckTypedComponents},
            "operation must be an async callable",
        ),
        (
            {"fingerprint": DuckTypedComponents()},
            "fingerprint must subclass FingerprintStrategy",
        ),
        ({"store": DuckTypedComponents()}, "store must subclass StateStore"),
        ({"config": object()}, "config must be a RefreshConfig"),
        ({"events": object()}, "events must be an EventPublisher"),
    ],
)
def test_engine_rejects_components_that_violate_their_contract(
    arguments: dict[str, object], message: str
) -> None:
    values: dict[str, Any] = {
        "source": FakeSource({}),
        "operation": RecordingOperation(),
        **arguments,
    }
    source = values.pop("source")
    operation = values.pop("operation")
    with pytest.raises(TypeError, match=message):
        RefreshEngine(RefreshEngineConfig(source=source, operation=operation, **values))


@pytest.mark.parametrize(
    "kind", ["function", "instance", "method", "wrapped", "partial-instance"]
)
async def test_engine_awaits_async_operations(kind: str) -> None:
    calls: list[str] = []

    async def operation(context: RefreshOperationContext) -> None:
        calls.append(context.resource.resource_id)

    class Destination:
        async def __call__(self, context: RefreshOperationContext) -> None:
            await operation(context)

    @markcoroutinefunction
    @wraps(operation)
    def wrapped(context: RefreshOperationContext) -> Coroutine[Any, Any, None]:
        return operation(context)

    destination = Destination()
    operations: dict[str, RefreshOperationLike] = {
        "function": operation,
        "instance": destination,
        "method": destination.__call__,
        "wrapped": wrapped,
        "partial-instance": partial(destination),
    }
    config = RefreshEngineConfig(
        source=FakeSource({"a": 1}), operation=operations[kind]
    )
    async with RefreshEngine(config) as engine:
        result = await engine.refresh(RefreshRequest())

    assert result.refreshed_count == 1
    assert calls == ["a"]


@pytest.mark.parametrize(
    "arguments",
    [
        (),
        (object(),),
        (FakeSource({}), RecordingOperation()),
        ({"source": FakeSource({}), "operation": RecordingOperation()},),
    ],
)
def test_engine_accepts_only_one_engine_config(arguments: tuple[object, ...]) -> None:
    with pytest.raises(TypeError):
        cast(Any, RefreshEngine)(*arguments)


def test_engine_rejects_keyword_construction() -> None:
    config = RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    with pytest.raises(TypeError):
        cast(Any, RefreshEngine)(config=config)
    with pytest.raises(TypeError):
        cast(Any, RefreshEngine)(source=config.source, operation=config.operation)


def test_engine_exposes_one_execution_entry_point() -> None:
    assert not hasattr(RefreshEngine, "submit")
    public = {name for name in vars(RefreshEngine) if not name.startswith("_")}
    assert public == {"config", "closed", "refresh", "close"}


async def test_refresh_runs_the_requested_mode() -> None:
    operation = RecordingOperation()
    async with RefreshEngine(
        RefreshEngineConfig(source=FakeSource({"a": 1}), operation=operation)
    ) as engine:
        incremental = await engine.refresh(RefreshRequest())
        by_id = await engine.refresh(
            RefreshRequest(mode=RefreshMode.TARGETED, resource_ids=frozenset({"a"}))
        )
        by_selector = await engine.refresh(
            RefreshRequest(mode=RefreshMode.TARGETED, selector=TagSelector("x"))
        )
        full = await engine.refresh(RefreshRequest(mode=RefreshMode.FULL))
    assert incremental.request.mode is RefreshMode.INCREMENTAL
    assert by_id.request.mode is RefreshMode.TARGETED
    assert by_selector.request.mode is RefreshMode.TARGETED
    assert full.request.mode is RefreshMode.FULL


async def test_refresh_returns_the_request_it_ran() -> None:
    request = RefreshRequest(
        trigger=TriggerSource.EVENT,
        metadata={"reason": "webhook"},
        correlation_id="abc",
    )
    async with RefreshEngine(
        RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    ) as engine:
        result = await engine.refresh(request)
    assert result.request is request


@pytest.mark.parametrize(
    ("arguments", "keywords"),
    [
        ((), {}),
        (({"mode": "full"},), {}),
        ((), {"mode": RefreshMode.FULL}),
        ((), {"request": RefreshRequest()}),
        ((RefreshRequest(), RefreshRequest()), {}),
    ],
)
async def test_refresh_accepts_exactly_one_request(
    arguments: tuple[object, ...], keywords: dict[str, object]
) -> None:
    async with RefreshEngine(
        RefreshEngineConfig(source=FakeSource({}), operation=RecordingOperation())
    ) as engine:
        with pytest.raises(TypeError):
            await cast(Any, engine.refresh)(*arguments, **keywords)


def test_requests_reject_inconsistent_arguments() -> None:
    with pytest.raises(ConfigurationError, match="only valid for targeted"):
        RefreshRequest(mode=RefreshMode.FULL, resource_ids=frozenset({"a"}))
    with pytest.raises(ConfigurationError, match="non-empty strings"):
        RefreshRequest(mode=RefreshMode.TARGETED, resource_ids=cast(Any, [1]))
