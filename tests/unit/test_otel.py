"""Tests for the optional OpenTelemetry adapters."""

from __future__ import annotations

import asyncio
import gc
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from refresh_engine import (
    EventPublisherConfig,
    MetricMeasurement,
    RefreshOperationContext,
    ShutdownOptions,
)

try:
    from opentelemetry.trace import StatusCode

    from refresh_engine import (
        AsyncEventPublisher,
        DiscoveryResult,
        EventKind,
        RefreshConfig,
        RefreshEngine,
        RefreshEngineConfig,
        RefreshEvent,
        RefreshRequest,
        RefreshStatus,
        Resource,
        ResourceSnapshot,
        ResourceSource,
        TimeoutConfig,
    )
    from refresh_engine._internal.values import Lifecycle
    from refresh_engine.otel import (
        OpenTelemetryEventHandler,
        OpenTelemetryMetricsSink,
        TelemetryConfig,
    )
    from tests.support import EventRecorder
    from tests.support_otel import (
        Measurement,
        RecordingMeter,
        RecordingSpan,
        RecordingTracer,
        SpanHook,
        span_named,
    )
except ModuleNotFoundError as error:
    if error.name is None or not error.name.startswith("opentelemetry"):
        raise
    pytest.skip("install the otel extra to run these tests", allow_module_level=True)

TIMESTAMP = datetime(2025, 1, 1, tzinfo=UTC)
TIMESTAMP_NS = int(TIMESTAMP.timestamp() * 1_000_000_000)


def test_telemetry_rejects_invalid_instruments_and_config() -> None:
    with pytest.raises(TypeError, match="OpenTelemetry Tracer"):
        TelemetryConfig(tracer=cast(Any, object()), meter=RecordingMeter())
    with pytest.raises(TypeError, match="OpenTelemetry Meter"):
        TelemetryConfig(tracer=RecordingTracer(), meter=cast(Any, object()))
    with pytest.raises(TypeError, match="config must be a TelemetryConfig"):
        OpenTelemetryEventHandler(cast(Any, RecordingTracer()))


async def test_metrics_sink_reuses_instruments_and_exports_attributes() -> None:
    meter = RecordingMeter()
    sink = OpenTelemetryMetricsSink(meter)

    await sink.increment(MetricMeasurement(name="refresh.count", value=1))
    await sink.increment(
        MetricMeasurement(name="refresh.count", value=2, attributes={"mode": "full"})
    )
    await sink.observe(MetricMeasurement(name="refresh.duration", value=1.25))
    await sink.observe(
        MetricMeasurement(
            name="refresh.duration", value=2.5, attributes={"mode": "full"}
        )
    )

    assert meter.created == {
        ("counter", "refresh.count"): 1,
        ("histogram", "refresh.duration"): 1,
    }
    assert meter.units == {"refresh.count": "", "refresh.duration": "s"}
    assert meter.measurements == [
        Measurement("counter", "refresh.count", 1, {}),
        Measurement("counter", "refresh.count", 2, {"mode": "full"}),
        Measurement("histogram", "refresh.duration", 1.25, {}),
        Measurement("histogram", "refresh.duration", 2.5, {"mode": "full"}),
    ]


async def test_metrics_sink_propagates_meter_failures() -> None:
    meter = RecordingMeter()
    sink = OpenTelemetryMetricsSink(meter)
    meter.error = RuntimeError("metrics backend down")

    with pytest.raises(RuntimeError, match="metrics backend down"):
        await sink.increment(MetricMeasurement(name="refresh.count", value=1))
    with pytest.raises(RuntimeError, match="metrics backend down"):
        await sink.observe(MetricMeasurement(name="refresh.duration", value=1.0))

    meter.error = None
    await sink.increment(MetricMeasurement(name="refresh.count", value=1))
    assert meter.created == {("counter", "refresh.count"): 1}
    assert meter.values("refresh.count") == [1]


async def test_event_handler_exports_parented_spans_and_metrics() -> None:
    tracer = RecordingTracer()
    meter = RecordingMeter()
    handler = OpenTelemetryEventHandler(
        TelemetryConfig(tracer=tracer, meter=meter, prefix="test.refresh")
    )

    await handler(
        RefreshEvent(
            EventKind.REFRESH_STARTED,
            refresh_id="refresh-1",
            correlation_id="correlation-1",
            timestamp=TIMESTAMP,
            attributes={
                "mode": "incremental",
                "trigger": "manual",
                "ignored": ["not", "scalar"],
            },
        )
    )
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED,
            refresh_id="refresh-1",
            resource_id="resource-1",
            timestamp=TIMESTAMP,
            attributes={"action": "refresh"},
        )
    )
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED,
            refresh_id="refresh-1",
            resource_id="resource-1",
            timestamp=TIMESTAMP,
            attributes={
                "action": "refresh",
                "attempts": 1,
                "duration": 0.25,
                "reason": True,
                "ignored": {"private": "value"},
            },
        )
    )
    await handler(
        RefreshEvent(
            EventKind.REFRESH_COMPLETED,
            refresh_id="refresh-1",
            timestamp=TIMESTAMP,
            attributes={
                "status": "success",
                "mode": "incremental",
                "trigger": "manual",
                "duration": 0.5,
                "refreshed": 1,
                "deleted": 0,
                "failed": 0,
            },
        )
    )

    spans = tracer.finished
    refresh = span_named(spans, "refresh_engine.refresh")
    resource = span_named(spans, "refresh_engine.resource")
    assert [span.name for span in spans] == [
        "refresh_engine.resource",
        "refresh_engine.refresh",
    ]
    assert refresh.parent is None
    assert resource.parent is not None
    assert resource.parent.span_id == refresh.context.span_id
    assert resource.parent.trace_id == refresh.context.trace_id
    assert resource.context.span_id != refresh.context.span_id
    assert all(span.end_count == 1 for span in spans)
    assert all(span.start_time == TIMESTAMP_NS for span in spans)
    assert all(span.end_time == TIMESTAMP_NS for span in spans)
    assert refresh.attributes["refresh_engine.refresh.id"] == "refresh-1"
    assert refresh.attributes["refresh_engine.mode"] == "incremental"
    assert refresh.attributes["refresh_engine.refreshed"] == 1
    assert "refresh_engine.correlation_id" not in refresh.attributes
    assert "refresh_engine.resource.id" not in resource.attributes
    assert resource.attributes["refresh_engine.refresh.id"] == "refresh-1"
    assert resource.attributes["refresh_engine.reason"] is True
    assert resource.attributes["refresh_engine.attempts"] == 1
    assert "refresh_engine.ignored" not in refresh.attributes
    assert "refresh_engine.ignored" not in resource.attributes
    assert all(span.status.status_code is StatusCode.UNSET for span in spans)
    assert meter.values("test.refresh.operations") == [1]
    assert meter.values("test.refresh.operation.duration") == [0.25]
    assert meter.values("test.refresh.refreshes") == [1]
    assert meter.values("test.refresh.refresh.duration") == [0.5]


async def test_event_handler_records_identifiers_when_enabled() -> None:
    tracer = RecordingTracer()
    handler = OpenTelemetryEventHandler(
        TelemetryConfig(tracer=tracer, meter=RecordingMeter(), record_identifiers=True)
    )

    for event in (
        RefreshEvent(
            EventKind.REFRESH_STARTED,
            refresh_id="refresh-1",
            correlation_id="correlation-1",
            timestamp=TIMESTAMP,
        ),
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED,
            refresh_id="refresh-1",
            resource_id="resource-1",
            timestamp=TIMESTAMP,
        ),
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED,
            refresh_id="refresh-1",
            resource_id="resource-1",
            timestamp=TIMESTAMP,
        ),
        RefreshEvent(
            EventKind.REFRESH_COMPLETED, refresh_id="refresh-1", timestamp=TIMESTAMP
        ),
    ):
        await handler(event)

    spans = {span.name: span for span in tracer.finished}
    refresh_attributes = spans["refresh_engine.refresh"].attributes
    resource_attributes = spans["refresh_engine.resource"].attributes
    assert refresh_attributes["refresh_engine.correlation_id"] == "correlation-1"
    assert resource_attributes["refresh_engine.resource.id"] == "resource-1"


@pytest.mark.parametrize(
    ("resource_kind", "refresh_kind", "expected_status"),
    [
        (EventKind.RESOURCE_REFRESH_FAILED, EventKind.REFRESH_FAILED, StatusCode.ERROR),
        (
            EventKind.RESOURCE_REFRESH_SKIPPED,
            EventKind.REFRESH_SKIPPED,
            StatusCode.UNSET,
        ),
    ],
)
async def test_event_handler_sets_failure_and_skipped_status(
    resource_kind: EventKind,
    refresh_kind: EventKind,
    expected_status: StatusCode,
) -> None:
    tracer = RecordingTracer()
    handler = OpenTelemetryEventHandler(
        TelemetryConfig(tracer=tracer, meter=RecordingMeter())
    )

    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="refresh-2"))
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED,
            refresh_id="refresh-2",
            resource_id="resource-2",
        )
    )
    await handler(
        RefreshEvent(
            resource_kind,
            refresh_id="refresh-2",
            resource_id="resource-2",
            attributes={
                "action": "refresh",
                "attempts": 2,
                "duration": 0.5,
                "phase": "execution",
                "error_type": "RuntimeError",
                "reason": "policy",
            },
        )
    )
    await handler(
        RefreshEvent(
            refresh_kind,
            refresh_id="refresh-2",
            attributes={
                "status": "failed",
                "mode": "full",
                "trigger": "manual",
                "duration": 1.0,
                "refreshed": 0,
                "deleted": 0,
                "failed": 1,
            },
        )
    )

    spans = tracer.finished
    assert len(spans) == 2
    assert all(span.status.status_code is expected_status for span in spans)
    resource = span_named(spans, "refresh_engine.resource")
    assert resource.attributes["refresh_engine.error_type"] == "RuntimeError"
    assert resource.attributes["refresh_engine.phase"] == "execution"


async def test_event_handler_covers_cancelled_and_unmatched_events() -> None:
    tracer = RecordingTracer()
    handler = OpenTelemetryEventHandler(
        TelemetryConfig(tracer=tracer, meter=RecordingMeter())
    )

    await handler(RefreshEvent(EventKind.REFRESH_STARTED))
    await handler(RefreshEvent(EventKind.DISCOVERY_STARTED))
    await handler(RefreshEvent(EventKind.RESOURCE_REFRESH_STARTED))
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED,
            resource_id="resource-without-refresh",
        )
    )
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_FAILED,
            refresh_id="missing",
            resource_id="resource-3",
        )
    )
    await handler(RefreshEvent(EventKind.REFRESH_COMPLETED))
    await handler(RefreshEvent(EventKind.REFRESH_FAILED, refresh_id="missing"))
    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="refresh-3"))
    await handler(
        RefreshEvent(
            EventKind.REFRESH_CANCELLED,
            refresh_id="refresh-3",
            attributes={"status": "cancelled"},
        )
    )

    assert len(tracer.started) == 1
    spans = tracer.finished
    assert len(spans) == 1
    assert spans[0].status.status_code is StatusCode.ERROR
    assert spans[0].attributes["refresh_engine.status"] == "cancelled"


def telemetry(
    *hooks: SpanHook,
) -> tuple[RecordingTracer, RecordingMeter, OpenTelemetryEventHandler]:
    tracer = RecordingTracer(*hooks)
    meter = RecordingMeter()
    return (
        tracer,
        meter,
        OpenTelemetryEventHandler(TelemetryConfig(tracer=tracer, meter=meter)),
    )


def tracked(handler: OpenTelemetryEventHandler) -> tuple[int, int]:
    open_resources = sum(len(spans) for spans in handler._resource_spans.values())
    return len(handler._refresh_spans), open_resources


def resource_spans(tracer: RecordingTracer) -> list[RecordingSpan]:
    return [span for span in tracer.finished if span.name == "refresh_engine.resource"]


@pytest.mark.parametrize(
    ("terminal", "description"),
    [
        (EventKind.REFRESH_FAILED, "the refresh failed before the operation finished"),
        (
            EventKind.REFRESH_CANCELLED,
            "the refresh was cancelled before the operation finished",
        ),
        (
            EventKind.REFRESH_COMPLETED,
            "the refresh finished before the operation reported",
        ),
        (
            EventKind.REFRESH_SKIPPED,
            "the refresh was skipped before the operation finished",
        ),
    ],
)
async def test_terminal_refresh_event_ends_outstanding_resource_spans(
    terminal: EventKind, description: str
) -> None:
    tracer, _, handler = telemetry()

    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="r"))
    for resource_id in ("a", "b"):
        await handler(
            RefreshEvent(
                EventKind.RESOURCE_REFRESH_STARTED,
                refresh_id="r",
                resource_id=resource_id,
            )
        )
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED, refresh_id="r", resource_id="a"
        )
    )
    await handler(RefreshEvent(terminal, refresh_id="r"))

    spans = tracer.finished
    assert len(spans) == 3
    assert all(span.end_count == 1 for span in tracer.started)
    refresh = span_named(spans, "refresh_engine.refresh")
    interrupted = [
        span
        for span in spans
        if span.attributes.get("refresh_engine.resource.interrupted")
    ]
    assert len(interrupted) == 1
    assert interrupted[0] is tracer.started[2]
    assert interrupted[0].status.status_code is StatusCode.ERROR
    assert interrupted[0].status.description == description
    assert interrupted[0].parent is not None
    assert interrupted[0].parent.span_id == refresh.context.span_id
    assert tracked(handler) == (0, 0)


async def test_duplicate_and_late_events_are_ignored() -> None:
    tracer, _, handler = telemetry()
    started = RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="r")
    resource = RefreshEvent(
        EventKind.RESOURCE_REFRESH_STARTED, refresh_id="r", resource_id="a"
    )

    await handler(started)
    await handler(started)
    await handler(resource)
    await handler(resource)
    await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id="r"))
    await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id="r"))
    await handler(started)
    await handler(resource)
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED, refresh_id="r", resource_id="a"
        )
    )

    assert len(tracer.started) == 2
    assert len(tracer.finished) == 2
    assert all(span.end_count == 1 for span in tracer.started)
    assert tracked(handler) == (0, 0)


async def test_resource_events_without_an_open_refresh_span_start_nothing() -> None:
    tracer, _, handler = telemetry()

    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED, refresh_id="r", resource_id="a"
        )
    )
    await handler(RefreshEvent(EventKind.REFRESH_FAILED, refresh_id="r"))

    assert tracer.started == []
    assert tracer.finished == []
    assert handler._resource_spans == {}
    assert tracked(handler) == (0, 0)


async def test_finished_refresh_memory_is_bounded() -> None:
    _, _, handler = telemetry()

    for index in range(1100):
        await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id=str(index)))

    assert len(handler._finished) == 1024
    assert "0" not in handler._finished


async def test_span_cleanup_runs_when_a_metric_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer, _, handler = telemetry()

    async def broken(event: RefreshEvent) -> None:
        raise RuntimeError("metrics backend down")

    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="r"))
    monkeypatch.setattr(handler, "_metrics", broken)
    with pytest.raises(RuntimeError, match="metrics backend down"):
        await handler(
            RefreshEvent(
                EventKind.RESOURCE_REFRESH_STARTED, refresh_id="r", resource_id="a"
            )
        )
    with pytest.raises(RuntimeError, match="metrics backend down"):
        await handler(RefreshEvent(EventKind.REFRESH_CANCELLED, refresh_id="r"))

    assert len(tracer.finished) == 2
    assert all(span.end_count == 1 for span in tracer.started)
    assert tracked(handler) == (0, 0)


async def test_span_cleanup_runs_when_the_meter_fails() -> None:
    tracer, meter, handler = telemetry()
    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="r"))
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED, refresh_id="r", resource_id="a"
        )
    )
    meter.error = RuntimeError("metrics backend down")

    with pytest.raises(RuntimeError, match="metrics backend down"):
        await handler(
            RefreshEvent(
                EventKind.RESOURCE_REFRESH_FAILED, refresh_id="r", resource_id="a"
            )
        )
    with pytest.raises(RuntimeError, match="metrics backend down"):
        await handler(RefreshEvent(EventKind.REFRESH_FAILED, refresh_id="r"))

    assert meter.measurements == []
    assert len(tracer.finished) == 2
    assert all(span.end_count == 1 for span in tracer.started)
    assert all(span.status.status_code is StatusCode.ERROR for span in tracer.finished)
    assert tracked(handler) == (0, 0)


async def test_concurrent_refreshes_are_tracked_independently() -> None:
    tracer, _, handler = telemetry()

    for refresh_id in ("r1", "r2"):
        await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id=refresh_id))
        await handler(
            RefreshEvent(
                EventKind.RESOURCE_REFRESH_STARTED,
                refresh_id=refresh_id,
                resource_id="shared",
            )
        )
    await handler(RefreshEvent(EventKind.REFRESH_CANCELLED, refresh_id="r1"))

    assert len(tracer.finished) == 2
    assert tracked(handler) == (1, 1)
    await handler(
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED, refresh_id="r2", resource_id="shared"
        )
    )
    await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id="r2"))

    spans = tracer.finished
    assert len(spans) == 4
    r2_resource = next(
        span
        for span in resource_spans(tracer)
        if span.attributes["refresh_engine.refresh.id"] == "r2"
    )
    assert r2_resource.status.status_code is StatusCode.UNSET
    assert "refresh_engine.resource.interrupted" not in r2_resource.attributes
    r2_refresh = tracer.started[2]
    assert r2_resource.parent is not None
    assert r2_resource.parent.span_id == r2_refresh.context.span_id
    assert all(span.end_count == 1 for span in tracer.started)
    assert tracked(handler) == (0, 0)


class Blocking(ResourceSource):
    async def discover(self) -> DiscoveryResult:
        return DiscoveryResult([Resource("a"), Resource("b")])

    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        return ResourceSnapshot(resource.resource_id, content=resource.resource_id)


async def hang(operation_context: RefreshOperationContext, /) -> None:
    await asyncio.Event().wait()


async def test_engine_overall_timeout_leaves_no_open_resource_spans() -> None:
    tracer, _, handler = telemetry()
    events = AsyncEventPublisher()
    events.subscribe(handler)
    engine = RefreshEngine(
        RefreshEngineConfig(
            source=Blocking(),
            operation=hang,
            config=RefreshConfig(timeout=TimeoutConfig(overall=0.05)),
            events=events,
        )
    )

    result = await engine.refresh(RefreshRequest())
    await engine.close()

    assert result.status is RefreshStatus.FAILED
    resources = resource_spans(tracer)
    assert len(resources) == 2
    assert all(span.status.status_code is StatusCode.ERROR for span in resources)
    assert all(span.end_count == 1 for span in tracer.started)
    assert tracked(handler) == (0, 0)


async def test_engine_cancellation_leaves_no_open_resource_spans() -> None:
    tracer, _, handler = telemetry()
    events = AsyncEventPublisher()
    running = asyncio.Event()

    async def notice(event: RefreshEvent) -> None:
        if event.kind is EventKind.RESOURCE_REFRESH_STARTED:
            running.set()

    events.subscribe(handler)
    events.subscribe(notice)
    engine = RefreshEngine(
        RefreshEngineConfig(source=Blocking(), operation=hang, events=events)
    )

    task = asyncio.create_task(engine.refresh(RefreshRequest()))
    await running.wait()
    await engine.close(ShutdownOptions(cancel=True))
    result = await task

    assert result.status is RefreshStatus.CANCELLED
    resources = resource_spans(tracer)
    assert resources
    assert all(
        span.attributes["refresh_engine.resource.interrupted"] for span in resources
    )
    assert all(span.end_count == 1 for span in tracer.started)
    assert tracked(handler) == (0, 0)


class SpanLedger(SpanHook):
    """Counts how often each span is started and ended."""

    def __init__(self) -> None:
        self.started: dict[int, str] = {}
        self.ended: dict[int, int] = {}

    def on_start(self, span: RecordingSpan) -> None:
        self.started[span.context.span_id] = span.name

    def on_end(self, span: RecordingSpan) -> None:
        span_id = span.context.span_id
        self.ended[span_id] = self.ended.get(span_id, 0) + 1

    def assert_balanced(self) -> None:
        assert self.started.keys() == self.ended.keys()
        assert set(self.ended.values()) <= {1}


def ledger_telemetry() -> tuple[SpanLedger, RecordingTracer, OpenTelemetryEventHandler]:
    ledger = SpanLedger()
    tracer, _, handler = telemetry(ledger)
    return ledger, tracer, handler


def refresh_events(
    refresh_id: str, lifecycle: Lifecycle | None = None
) -> list[RefreshEvent]:
    return [
        RefreshEvent(
            EventKind.REFRESH_STARTED, refresh_id=refresh_id, _lifecycle=lifecycle
        ),
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_STARTED,
            refresh_id=refresh_id,
            resource_id="a",
            _lifecycle=lifecycle,
        ),
        RefreshEvent(
            EventKind.RESOURCE_REFRESH_COMPLETED,
            refresh_id=refresh_id,
            resource_id="a",
            _lifecycle=lifecycle,
        ),
        RefreshEvent(
            EventKind.REFRESH_COMPLETED, refresh_id=refresh_id, _lifecycle=lifecycle
        ),
    ]


async def test_span_ledger_detects_unbalanced_spans() -> None:
    ledger, tracer, _ = ledger_telemetry()
    span = tracer.start_span("refresh_engine.refresh")

    with pytest.raises(AssertionError):
        ledger.assert_balanced()
    span.end()
    ledger.assert_balanced()
    span.end()
    with pytest.raises(AssertionError):
        ledger.assert_balanced()


async def test_late_events_after_history_eviction_start_no_spans() -> None:
    ledger, _, handler = ledger_telemetry()
    old = refresh_events("old")
    for item in old:
        await handler(item)
    for index in range(1100):
        await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id=str(index)))
    assert "old" not in handler._finished
    started = len(ledger.started)

    for item in old:
        await handler(item)

    assert len(ledger.started) == started == 2
    assert "old" not in handler._finished
    assert tracked(handler) == (0, 0)
    for item in refresh_events("new"):
        await handler(item)
    assert len(ledger.started) == 4
    assert "new" in handler._finished
    ledger.assert_balanced()


async def test_events_delivered_by_several_publishers_end_each_span_once() -> None:
    ledger, _, handler = ledger_telemetry()
    publishers = [AsyncEventPublisher(), AsyncEventPublisher()]
    for publisher in publishers:
        publisher.subscribe(handler)

    for refresh_id in ("r1", "r2"):
        for item in refresh_events(refresh_id):
            for publisher in publishers:
                publisher.publish(item)
    for publisher in publishers:
        await publisher.drain()

    assert len(ledger.started) == 4
    ledger.assert_balanced()
    assert tracked(handler) == (0, 0)


async def test_a_delayed_start_from_another_publisher_is_traced() -> None:
    ledger, _, handler = ledger_telemetry()
    slow, fast = AsyncEventPublisher(), AsyncEventPublisher()
    for publisher in (slow, fast):
        publisher.subscribe(handler)
    delayed = refresh_events("delayed", Lifecycle())
    replayed = refresh_events("replayed", Lifecycle())
    for item in replayed:
        fast.publish(item)
    await fast.drain()

    for index in range(1100):
        for item in refresh_events(f"other-{index}", Lifecycle()):
            fast.publish(item)
    await fast.drain()
    assert handler._finished == {}
    for item in delayed:
        slow.publish(item)
    slow.publish(delayed[0])
    for item in replayed:
        slow.publish(item)
    await slow.drain()

    assert sorted(ledger.started.values()).count("refresh_engine.refresh") == 1102
    ledger.assert_balanced()
    assert tracked(handler) == (0, 0)


async def test_a_new_lifecycle_of_a_finished_refresh_id_is_traced() -> None:
    ledger, _, handler = ledger_telemetry()

    for _ in range(2):
        lifecycle = Lifecycle()
        for item in refresh_events("r", lifecycle):
            await handler(item)
            await handler(item)

    assert len(ledger.started) == 4
    ledger.assert_balanced()


async def test_events_without_lifecycle_identity_keep_the_bounded_fallback() -> None:
    ledger, _, handler = ledger_telemetry()
    delayed = refresh_events("delayed")
    for index in range(1100):
        await handler(RefreshEvent(EventKind.REFRESH_COMPLETED, refresh_id=str(index)))

    for item in delayed:
        await handler(item)

    assert ledger.started == {}
    assert "delayed" not in handler._finished


async def test_finished_lifecycles_are_forgotten_with_their_events() -> None:
    ledger, _, handler = ledger_telemetry()
    events = refresh_events("r", Lifecycle())
    for item in events:
        await handler(item)
    assert len(handler._finished_lifecycles) == 1

    del events, item
    gc.collect()

    assert len(handler._finished_lifecycles) == 0
    ledger.assert_balanced()


async def test_lifecycle_tracking_stays_bounded_over_many_refreshes() -> None:
    ledger, _, handler = ledger_telemetry()

    for index in range(3000):
        for item in refresh_events(str(index)):
            await handler(item)

    assert len(handler._finished) == 1024
    assert handler._resource_spans == {}
    assert tracked(handler) == (0, 0)
    assert len(ledger.started) == 6000
    ledger.assert_balanced()


async def test_a_failing_span_operation_does_not_leave_other_spans_open() -> None:
    ledger, tracer, handler = ledger_telemetry()
    await handler(RefreshEvent(EventKind.REFRESH_STARTED, refresh_id="r"))
    for resource_id in ("a", "b"):
        await handler(
            RefreshEvent(
                EventKind.RESOURCE_REFRESH_STARTED,
                refresh_id="r",
                resource_id=resource_id,
            )
        )
    refresh, first, second = tracer.started
    first.status_error = RuntimeError("status rejected")
    second.end_error = RuntimeError("exporter rejected")

    with pytest.raises(RuntimeError, match="status rejected"):
        await handler(RefreshEvent(EventKind.REFRESH_CANCELLED, refresh_id="r"))
    await handler(RefreshEvent(EventKind.REFRESH_CANCELLED, refresh_id="r"))

    assert len(ledger.started) == 3
    ledger.assert_balanced()
    assert all(span.ended for span in (refresh, first, second))
    assert first.status.status_code is StatusCode.UNSET
    assert second.status.status_code is StatusCode.ERROR
    assert refresh.status.status_code is StatusCode.ERROR
    assert tracked(handler) == (0, 0)


async def test_unsubscribing_mid_refresh_still_ends_every_started_span() -> None:
    ledger, _, handler = ledger_telemetry()
    events = AsyncEventPublisher()
    events.subscribe(handler)

    async def operation(operation_context: RefreshOperationContext, /) -> None:
        resource = operation_context.resource
        await events.drain()
        if resource.resource_id == "1":
            events.unsubscribe(handler)

    engine = RefreshEngine(
        RefreshEngineConfig(
            source=Mixed(3),
            operation=operation,
            config=RefreshConfig(max_concurrency=1),
            events=events,
        )
    )
    await engine.refresh(RefreshRequest())
    await engine.close()
    await events.drain()

    assert len(ledger.started) == 3
    ledger.assert_balanced()
    assert tracked(handler) == (0, 0)
    assert events.open_lifecycles == 0
    assert events.has_subscribers is False


class Mixed(ResourceSource):
    def __init__(self, count: int) -> None:
        self.count = count

    async def discover(self) -> DiscoveryResult:
        return DiscoveryResult([Resource(str(index)) for index in range(self.count)])

    async def snapshot(self, resource: Resource, /) -> ResourceSnapshot:
        return ResourceSnapshot(resource.resource_id, content=resource.resource_id)


async def test_saturated_concurrent_refreshes_leave_no_orphaned_spans(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(AsyncEventPublisher, "BOUNDARY_RESERVE", 2)
    ledger, _, handler = ledger_telemetry()
    events = AsyncEventPublisher(EventPublisherConfig(capacity=64))
    release = asyncio.Event()
    blocked = asyncio.Event()

    async def gate(event: RefreshEvent) -> None:
        if not release.is_set():
            blocked.set()
            await release.wait()

    events.subscribe(gate)
    events.subscribe(handler)
    recorder = EventRecorder()
    events.subscribe(recorder)
    hanging = asyncio.Event()

    async def operation(operation_context: RefreshOperationContext, /) -> None:
        resource = operation_context.resource
        request = operation_context.request
        mode = request.metadata["mode"]
        if mode == "fail" and resource.resource_id == "1":
            raise RuntimeError("boom")
        if mode in {"hang", "timeout"} and resource.resource_id == "0":
            await hanging.wait()

    def engine(mode: str) -> RefreshEngine:
        config = RefreshConfig(
            timeout=TimeoutConfig(overall=0.05 if mode == "timeout" else None)
        )
        return RefreshEngine(
            RefreshEngineConfig(
                source=Mixed(4), operation=operation, config=config, events=events
            )
        )

    modes = ["ok", "fail", "hang", "timeout"] * 15
    engines = [engine(mode) for mode in modes]
    tasks = [
        asyncio.create_task(item.refresh(RefreshRequest(metadata={"mode": mode})))
        for item, mode in zip(engines, modes, strict=True)
    ]
    await blocked.wait()
    for item, mode in zip(engines, modes, strict=True):
        if mode == "hang":
            await item.close(ShutdownOptions(cancel=True, wait=False))
    results = await asyncio.gather(*tasks)
    assert events.dropped > 0
    assert {result.status for result in results} == {
        RefreshStatus.SUCCESS,
        RefreshStatus.PARTIAL,
        RefreshStatus.CANCELLED,
        RefreshStatus.FAILED,
    }

    release.set()
    await events.drain()

    assert ledger.started
    ledger.assert_balanced()
    assert tracked(handler) == (0, 0)
    assert events._lifecycles == {}
    terminals = [
        item
        for item in recorder.events
        if item.kind.value.startswith("refresh_")
        and item.kind is not EventKind.REFRESH_STARTED
    ]
    started = [
        item for item in recorder.events if item.kind is EventKind.REFRESH_STARTED
    ]
    assert {item.refresh_id for item in started} <= {
        item.refresh_id for item in terminals
    }
