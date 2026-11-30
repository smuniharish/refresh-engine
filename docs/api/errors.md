# Exceptions

Failures that happen while a refresh runs are reported in
[`RefreshResult.errors`](models.md#refresh_engine.RefreshResult) rather than raised; the
`exception_type` of each issue names the class of the original exception.
Exceptions are raised directly for invalid arguments and for invalid lifecycle
calls.

<!-- api: refresh_engine.RefreshError -->

## `RefreshError` {#refresh_engine.RefreshError}

*class* · `refresh_engine.RefreshError`

```python
class RefreshError(Exception): ...
```

Base class for every refresh-engine exception.

<!-- /api -->

<!-- api: refresh_engine.ConfigurationError -->

## `ConfigurationError` {#refresh_engine.ConfigurationError}

*class* · `refresh_engine.ConfigurationError`

```python
class ConfigurationError(RefreshError, ValueError): ...
```

An argument, model field, or configuration value is invalid.

It also derives from `ValueError`, so existing `except ValueError` handlers
continue to work.

<!-- /api -->

<!-- api: refresh_engine.DiscoveryError -->

## `DiscoveryError` {#refresh_engine.DiscoveryError}

*class* · `refresh_engine.DiscoveryError`

```python
class DiscoveryError(RefreshError): ...
```

Resource discovery failed or produced invalid data.

Sources may raise it to signal that a discovery cannot be trusted. The engine
reports discovery failures in `RefreshResult.errors` and never interprets a
failed discovery as an empty one.

<!-- /api -->

<!-- api: refresh_engine.SnapshotError -->

## `SnapshotError` {#refresh_engine.SnapshotError}

*class* · `refresh_engine.SnapshotError`

```python
class SnapshotError(RefreshError): ...
```

A resource snapshot could not be read or violated the source contract.

<!-- /api -->

<!-- api: refresh_engine.FingerprintError -->

## `FingerprintError` {#refresh_engine.FingerprintError}

*class* · `refresh_engine.FingerprintError`

```python
class FingerprintError(RefreshError): ...
```

A snapshot value cannot be fingerprinted deterministically.

<!-- /api -->

<!-- api: refresh_engine.DependencyCycleError -->

## `DependencyCycleError` {#refresh_engine.DependencyCycleError}

*class* · `refresh_engine.DependencyCycleError`

```python
class DependencyCycleError(RefreshError):
    def __init__(self, cycle: Sequence[str]) -> None: ...
```

Resources planned for refresh depend on each other in a cycle.

**Attributes**

- `cycle`: Resource IDs along the cycle. The first and last IDs are equal.

<!-- /api -->

<!-- api: refresh_engine.StateStoreError -->

## `StateStoreError` {#refresh_engine.StateStoreError}

*class* · `refresh_engine.StateStoreError`

```python
class StateStoreError(RefreshError): ...
```

A state store failed to load or commit resource state.

<!-- /api -->

<!-- api: refresh_engine.SchedulerError -->

## `SchedulerError` {#refresh_engine.SchedulerError}

*class* · `refresh_engine.SchedulerError`

```python
class SchedulerError(RefreshError): ...
```

A scheduler lifecycle method was called in an invalid state.

<!-- /api -->

<!-- api: refresh_engine.EngineClosedError -->

## `EngineClosedError` {#refresh_engine.EngineClosedError}

*class* · `refresh_engine.EngineClosedError`

```python
class EngineClosedError(RefreshError): ...
```

A refresh was submitted to an engine that is closing or closed.

<!-- /api -->
