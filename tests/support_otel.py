"""Recording OpenTelemetry API test doubles.

They subclass the ``opentelemetry-api`` abstract classes only, so the tests of
the OpenTelemetry adapters need neither the OpenTelemetry SDK nor a configured
global provider.
"""

from __future__ import annotations

import itertools
from abc import ABC, abstractmethod
from collections import Counter as Tally
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Never

from opentelemetry import metrics, trace
from opentelemetry.context import Context
from opentelemetry.trace import (
    Link,
    SpanContext,
    SpanKind,
    Status,
    StatusCode,
    TraceFlags,
    get_current_span,
    use_span,
)
from opentelemetry.util._decorator import _agnosticcontextmanager
from opentelemetry.util.types import Attributes, AttributeValue

__all__ = [
    "Measurement",
    "RecordedEvent",
    "RecordingCounter",
    "RecordingHistogram",
    "RecordingMeter",
    "RecordingSpan",
    "RecordingTracer",
    "SpanHook",
    "span_named",
]

_ids = itertools.count(1)


class SpanHook(ABC):
    """Observe spans as a `RecordingTracer` starts and ends them."""

    @abstractmethod
    def on_start(self, span: RecordingSpan) -> None:
        """Called after `span` was started."""

    @abstractmethod
    def on_end(self, span: RecordingSpan) -> None:
        """Called on every call of `span.end`, including repeated ones."""


@dataclass(frozen=True, slots=True)
class RecordedEvent:
    """One span event, including recorded exceptions."""

    name: str
    attributes: Mapping[str, Any]
    timestamp: int | None


class RecordingSpan(trace.Span):
    """A span that records every operation applied to it.

    Set `status_error` or `end_error` to make `set_status` or `end` raise; `end`
    records the end before raising, like an exporter failing after the span was
    ended.
    """

    def __init__(
        self,
        tracer: RecordingTracer,
        name: str,
        *,
        parent: SpanContext | None,
        kind: SpanKind,
        attributes: Attributes,
        links: Sequence[Link],
        start_time: int | None,
    ) -> None:
        self._tracer = tracer
        self.name = name
        self.parent = parent
        self.kind = kind
        self.context = SpanContext(
            trace_id=parent.trace_id if parent is not None else next(_ids),
            span_id=next(_ids),
            is_remote=False,
            trace_flags=TraceFlags(TraceFlags.SAMPLED),
        )
        self.attributes: dict[str, Any] = dict(attributes or {})
        self.links = list(links)
        self.events: list[RecordedEvent] = []
        self.status = Status(StatusCode.UNSET)
        self.start_time = start_time
        self.end_time: int | None = None
        self.end_count = 0
        self.status_error: Exception | None = None
        self.end_error: Exception | None = None

    @property
    def ended(self) -> bool:
        """Whether `end` was called at least once."""
        return self.end_count > 0

    def get_span_context(self) -> SpanContext:
        return self.context

    def set_attributes(self, attributes: Mapping[str, AttributeValue]) -> None:
        self.attributes.update(attributes)

    def set_attribute(self, key: str, value: AttributeValue) -> None:
        self.attributes[key] = value

    def add_event(
        self,
        name: str,
        attributes: Attributes = None,
        timestamp: int | None = None,
    ) -> None:
        self.events.append(RecordedEvent(name, dict(attributes or {}), timestamp))

    def add_link(self, context: SpanContext, attributes: Attributes = None) -> None:
        self.links.append(Link(context, attributes))

    def update_name(self, name: str) -> None:
        self.name = name

    def is_recording(self) -> bool:
        return not self.ended

    def set_status(
        self, status: Status | StatusCode, description: str | None = None
    ) -> None:
        if self.status_error is not None:
            raise self.status_error
        self.status = (
            status if isinstance(status, Status) else Status(status, description)
        )

    def record_exception(
        self,
        exception: BaseException,
        attributes: Attributes = None,
        timestamp: int | None = None,
        escaped: bool = False,
    ) -> None:
        values: dict[str, Any] = {
            "exception.type": type(exception).__name__,
            "exception.escaped": escaped,
        }
        values.update(attributes or {})
        self.events.append(RecordedEvent("exception", values, timestamp))

    def end(self, end_time: int | None = None) -> None:
        self.end_count += 1
        if self.end_time is None:
            self.end_time = end_time
        self._tracer._ended(self)
        if self.end_error is not None:
            raise self.end_error


class RecordingTracer(trace.Tracer):
    """A tracer that keeps every span it starts.

    Attributes:
        started: Spans in start order.
        finished: Spans in end order; a span ended twice appears twice.
        hooks: Hooks notified of every start and end.
    """

    def __init__(self, *hooks: SpanHook) -> None:
        self.started: list[RecordingSpan] = []
        self.finished: list[RecordingSpan] = []
        self.hooks: list[SpanHook] = list(hooks)

    def named(self, name: str) -> list[RecordingSpan]:
        """Return the finished spans called `name`."""
        return [span for span in self.finished if span.name == name]

    def start_span(
        self,
        name: str,
        context: Context | None = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Attributes = None,
        links: Sequence[Link] | None = None,
        start_time: int | None = None,
        record_exception: bool = True,
        set_status_on_exception: bool = True,
        *,
        _type: str | None = None,
        **_kwargs: Never,
    ) -> RecordingSpan:
        parent = get_current_span(context).get_span_context()
        span = RecordingSpan(
            self,
            name,
            parent=parent if parent.is_valid else None,
            kind=kind,
            attributes=attributes,
            links=links or (),
            start_time=start_time,
        )
        self.started.append(span)
        for hook in self.hooks:
            hook.on_start(span)
        return span

    @_agnosticcontextmanager
    def start_as_current_span(
        self,
        name: str,
        context: Context | None = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Attributes = None,
        links: Sequence[Link] | None = None,
        start_time: int | None = None,
        record_exception: bool = True,
        set_status_on_exception: bool = True,
        end_on_exit: bool = True,
        *,
        _type: str | None = None,
        **_kwargs: Never,
    ) -> Iterator[trace.Span]:
        span = self.start_span(name, context, kind, attributes, links, start_time)
        with use_span(
            span,
            end_on_exit=end_on_exit,
            record_exception=record_exception,
            set_status_on_exception=set_status_on_exception,
        ) as current:
            yield current

    def _ended(self, span: RecordingSpan) -> None:
        self.finished.append(span)
        for hook in self.hooks:
            hook.on_end(span)


@dataclass(frozen=True, slots=True)
class Measurement:
    """One value added to a counter or recorded in a histogram."""

    instrument: str
    name: str
    value: float
    attributes: Mapping[str, Any]


class RecordingCounter(metrics.Counter):
    """A counter appending each addition to its meter's measurements."""

    def __init__(
        self, name: str, unit: str = "", description: str = "", *, meter: RecordingMeter
    ) -> None:
        self.name = name
        self.unit = unit
        self._meter = meter

    def add(
        self,
        amount: int | float,
        attributes: Attributes = None,
        context: Context | None = None,
    ) -> None:
        self._meter._record("counter", self.name, amount, attributes)


class RecordingHistogram(metrics.Histogram):
    """A histogram appending each recording to its meter's measurements."""

    def __init__(
        self, name: str, unit: str = "", description: str = "", *, meter: RecordingMeter
    ) -> None:
        self.name = name
        self.unit = unit
        self._meter = meter

    def record(
        self,
        amount: int | float,
        attributes: Attributes = None,
        context: Context | None = None,
    ) -> None:
        self._meter._record("histogram", self.name, amount, attributes)


class RecordingMeter(metrics.Meter):
    """A meter recording instrument creations and measurements.

    Attributes:
        measurements: Every measurement in recording order.
        created: How often each ``(instrument kind, name)`` was created.
        error: Raised by every instrument creation and measurement while set.
    """

    def __init__(self, name: str = "refresh-engine-tests") -> None:
        super().__init__(name)
        self.measurements: list[Measurement] = []
        self.created: Tally[tuple[str, str]] = Tally()
        self.units: dict[str, str] = {}
        self.error: Exception | None = None

    def values(self, name: str) -> list[float]:
        """Return the values measured by the instrument called `name`."""
        return [item.value for item in self.measurements if item.name == name]

    def create_counter(
        self,
        name: str,
        unit: str = "",
        description: str = "",
        *,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> RecordingCounter:
        self._create("counter", name, unit)
        return RecordingCounter(name, unit, description, meter=self)

    def create_histogram(
        self,
        name: str,
        unit: str = "",
        description: str = "",
        *,
        explicit_bucket_boundaries_advisory: Sequence[float] | None = None,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> RecordingHistogram:
        self._create("histogram", name, unit)
        return RecordingHistogram(name, unit, description, meter=self)

    def create_up_down_counter(
        self,
        name: str,
        unit: str = "",
        description: str = "",
        *,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> metrics.UpDownCounter:
        self._create("up_down_counter", name, unit)
        return metrics.NoOpUpDownCounter(name, unit, description)

    def create_observable_counter(
        self,
        name: str,
        callbacks: Sequence[metrics.CallbackT] | None = None,
        unit: str = "",
        description: str = "",
        *,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> metrics.ObservableCounter:
        self._create("observable_counter", name, unit)
        return metrics.NoOpObservableCounter(name, callbacks, unit, description)

    def create_observable_gauge(
        self,
        name: str,
        callbacks: Sequence[metrics.CallbackT] | None = None,
        unit: str = "",
        description: str = "",
        *,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> metrics.ObservableGauge:
        self._create("observable_gauge", name, unit)
        return metrics.NoOpObservableGauge(name, callbacks, unit, description)

    def create_observable_up_down_counter(
        self,
        name: str,
        callbacks: Sequence[metrics.CallbackT] | None = None,
        unit: str = "",
        description: str = "",
        *,
        _attributes_advisory: Sequence[str] | None = None,
        **_kwargs: Never,
    ) -> metrics.ObservableUpDownCounter:
        self._create("observable_up_down_counter", name, unit)
        return metrics.NoOpObservableUpDownCounter(name, callbacks, unit, description)

    def _create(self, instrument: str, name: str, unit: str) -> None:
        self._raise()
        self.created[instrument, name] += 1
        self.units[name] = unit

    def _record(
        self, instrument: str, name: str, value: float, attributes: Attributes
    ) -> None:
        self._raise()
        self.measurements.append(
            Measurement(instrument, name, value, dict(attributes or {}))
        )

    def _raise(self) -> None:
        if self.error is not None:
            raise self.error


def span_named(spans: Sequence[RecordingSpan], name: str) -> RecordingSpan:
    """Return the only span in `spans` called `name`."""
    (span,) = (span for span in spans if span.name == name)
    return span
