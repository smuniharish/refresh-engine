# Extension contracts

Extension points are abstract base classes that enforce the required methods and,
where useful, add reusable behavior. Subclass the corresponding base class when
implementing an extension.

## Sources

<!-- api: refresh_engine.ResourceSource -->

## `ResourceSource` {#refresh_engine.ResourceSource}

*class* · `refresh_engine.ResourceSource`

```python
class ResourceSource(ABC): ...
```

Base class for resource sources.

### `discover` {#refresh_engine.ResourceSource.discover}

*method* · `refresh_engine.ResourceSource.discover`

```python
@abstractmethod
async def discover(self) -> DiscoveryResult: ...
```

Discover the current resources.

### `snapshot` {#refresh_engine.ResourceSource.snapshot}

*method* · `refresh_engine.ResourceSource.snapshot`

```python
@abstractmethod
async def snapshot(self, resource: Resource, /) -> ResourceSnapshot: ...
```

Read the observable state of one discovered resource.

<!-- /api -->

## Operations

An operation can be an async function, bound async method, an instance with an
async `__call__`, or a subclass of [`RefreshOperation`](#refresh_engine.RefreshOperation).
The callable aliases
[`RefreshOperationCallable`](#refresh_engine.RefreshOperationCallable) and
[`RefreshOperationLike`](#refresh_engine.RefreshOperationLike) describe these forms.

<!-- api: refresh_engine.RefreshOperation -->

## `RefreshOperation` {#refresh_engine.RefreshOperation}

*class* · `refresh_engine.RefreshOperation`

```python
class RefreshOperation(ABC): ...
```

Base class for refresh operations.

<!-- /api -->

<!-- api: refresh_engine.RefreshOperationCallable -->

## `RefreshOperationCallable` {#refresh_engine.RefreshOperationCallable}

*type alias* · `refresh_engine.RefreshOperationCallable`

```python
type RefreshOperationCallable = Callable[
    ["RefreshOperationContext"], Coroutine[Any, Any, None]
]
```

An async function, bound method, or callable instance with an async `__call__`.

Also accepts a `functools.partial` of any of these.

<!-- /api -->

<!-- api: refresh_engine.RefreshOperationLike -->

## `RefreshOperationLike` {#refresh_engine.RefreshOperationLike}

*type alias* · `refresh_engine.RefreshOperationLike`

```python
type RefreshOperationLike = RefreshOperation | RefreshOperationCallable
```

<!-- /api -->

## Fingerprint strategies

<!-- api: refresh_engine.FingerprintStrategy -->

## `FingerprintStrategy` {#refresh_engine.FingerprintStrategy}

*class* · `refresh_engine.FingerprintStrategy`

```python
class FingerprintStrategy(ABC): ...
```

Base class for fingerprint strategies.

### `fingerprint` {#refresh_engine.FingerprintStrategy.fingerprint}

*method* · `refresh_engine.FingerprintStrategy.fingerprint`

```python
@abstractmethod
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Fingerprint a snapshot deterministically.

<!-- /api -->

## State stores

<!-- api: refresh_engine.StateStore -->

## `StateStore` {#refresh_engine.StateStore}

*class* · `refresh_engine.StateStore`

```python
class StateStore(ABC): ...
```

Base class for state stores.

### `load_all` {#refresh_engine.StateStore.load_all}

*method* · `refresh_engine.StateStore.load_all`

```python
@abstractmethod
async def load_all(self) -> Mapping[str, ResourceState]: ...
```

Return the last committed state of every resource, keyed by ID.

### `transaction` {#refresh_engine.StateStore.transaction}

*method* · `refresh_engine.StateStore.transaction`

```python
@abstractmethod
async def transaction(self) -> StateTransaction: ...
```

Create a transaction for staging and committing changes.

<!-- /api -->

<!-- api: refresh_engine.StateChanges -->

## `StateChanges` {#refresh_engine.StateChanges}

*class* · `refresh_engine.StateChanges`

```python
class StateChanges:
    def __init__(
        self,
        *,
        puts: Mapping[str, ResourceState] = dict(),
        deletes: AbstractSet[str] = frozenset(),
    ) -> None: ...
```

Immutable batch of state changes for one atomic commit.

**Attributes**

- `puts` (`Mapping[str, ResourceState]`): States to insert or update, keyed by their resource IDs.
- `deletes` (`AbstractSet[str]`): IDs to remove. Disjoint from the keys of `puts`.

<!-- /api -->

<!-- api: refresh_engine.StateTransaction -->

## `StateTransaction` {#refresh_engine.StateTransaction}

*class* · `refresh_engine.StateTransaction`

```python
class StateTransaction(ABC): ...
```

Base class for transactions that stage changes and apply them at once.

`put` and `delete` stage changes in memory; `commit` passes them to
[`apply_changes`](#refresh_engine.StateTransaction.apply_changes), which
subclasses implement atomically. A transaction is also an asynchronous context
manager that commits on success and rolls back when the block raises.

Subclasses that define `__init__` must call `super().__init__()`.

!!! example "Example"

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

### `closed` {#refresh_engine.StateTransaction.closed}

*property* · `refresh_engine.StateTransaction.closed`

```python
@property
def closed(self) -> bool: ...
```

Whether the transaction was committed or rolled back.

### `put` {#refresh_engine.StateTransaction.put}

*method* · `refresh_engine.StateTransaction.put`

```python
async def put(self, state: ResourceState, /) -> None: ...
```

Stage an insert or update, replacing any staged change for the ID.

**Raises**

- `StateStoreError`: If the transaction is closed.

### `delete` {#refresh_engine.StateTransaction.delete}

*method* · `refresh_engine.StateTransaction.delete`

```python
async def delete(self, resource_id: str, /) -> None: ...
```

Stage a removal, replacing any staged change for the ID.

**Raises**

- `StateStoreError`: If the transaction is closed.

### `commit` {#refresh_engine.StateTransaction.commit}

*method* · `refresh_engine.StateTransaction.commit`

```python
async def commit(self) -> None: ...
```

Apply the staged changes and close the transaction.

Nothing is applied when no change is staged. The transaction is closed even
if applying the changes fails.

**Raises**

- `StateStoreError`: If the transaction is already closed.

### `rollback` {#refresh_engine.StateTransaction.rollback}

*method* · `refresh_engine.StateTransaction.rollback`

```python
async def rollback(self) -> None: ...
```

Discard the staged changes and close the transaction; safe to repeat.

### `apply_changes` {#refresh_engine.StateTransaction.apply_changes}

*method* · `refresh_engine.StateTransaction.apply_changes`

```python
@abstractmethod
async def apply_changes(self, changes: StateChanges, /) -> None: ...
```

Persist staged upserts and deletions atomically.

Either every change is applied or none is.

**Parameters**

- `changes` (`StateChanges`): The immutable batch of states to upsert and IDs to delete.

**Raises**

- `StateStoreError`: If the changes cannot be applied.

<!-- /api -->

## Selectors

`ResourceSelector.matches()` is synchronous; selectors are used as pure predicates
while the engine plans a refresh.

<!-- api: refresh_engine.ResourceSelector -->

## `ResourceSelector` {#refresh_engine.ResourceSelector}

*class* · `refresh_engine.ResourceSelector`

```python
class ResourceSelector(ABC): ...
```

Base class for selectors that supports composition with operators.

Selectors combine with `&` (all must match), `|` (any must match), and `~`
(negation). Operands may be any object that satisfies
[`ResourceSelector`](#refresh_engine.ResourceSelector).

!!! example "Example"

    ```python
    selector = TagSelector(["critical"]) | IDSelector(["alpha"])
    stale = ~TagSelector(["archived"])
    ```

### `matches` {#refresh_engine.ResourceSelector.matches}

*method* · `refresh_engine.ResourceSelector.matches`

```python
@abstractmethod
def matches(self, resource: Resource, /) -> bool: ...
```

Return `True` or `False` synchronously, not a truthy stand-in.

<!-- /api -->

## Metric sinks

<!-- api: refresh_engine.MetricMeasurement -->

## `MetricMeasurement` {#refresh_engine.MetricMeasurement}

*class* · `refresh_engine.MetricMeasurement`

```python
class MetricMeasurement:
    def __init__(
        self,
        *,
        name: str,
        value: Value,
        attributes: Mapping[str, str] = dict(),
    ) -> None: ...
```

One named numeric measurement with immutable string labels.

**Attributes**

- `name` (`str`): Non-empty metric name.
- `value` (`Value`): Finite number. Counters require a non-negative integer.
- `attributes` (`Mapping[str, str]`): String labels with non-empty keys; values may be empty.

<!-- /api -->

<!-- api: refresh_engine.MetricsSink -->

## `MetricsSink` {#refresh_engine.MetricsSink}

*class* · `refresh_engine.MetricsSink`

```python
class MetricsSink(ABC): ...
```

Base class for metric sinks.

### `increment` {#refresh_engine.MetricsSink.increment}

*method* · `refresh_engine.MetricsSink.increment`

```python
@abstractmethod
async def increment(self, measurement: MetricMeasurement[int], /) -> None: ...
```

Add a non-negative integer measurement to a counter.

### `observe` {#refresh_engine.MetricsSink.observe}

*method* · `refresh_engine.MetricsSink.observe`

```python
@abstractmethod
async def observe(self, measurement: MetricMeasurement[float], /) -> None: ...
```

Record a numeric observation.

<!-- /api -->
