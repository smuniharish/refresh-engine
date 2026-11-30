# State stores

To keep state across restarts, implement
[`StateStore`](contracts.md#refresh_engine.StateStore) or subclass
[`StateStore`](contracts.md#refresh_engine.StateStore); see the
[state stores guide](../guides/state-stores.md).

<!-- api: refresh_engine.InMemoryStateStore -->

## `InMemoryStateStore` {#refresh_engine.InMemoryStateStore}

*class* · `refresh_engine.InMemoryStateStore`

```python
class InMemoryStateStore(StateStore):
    def __init__(self, initial: Mapping[str, ResourceState] | None = None) -> None: ...
```

Process-local state store; the default store of every engine.

Commits replace the stored mapping atomically (copy-on-write), so
[`load_all`](#refresh_engine.InMemoryStateStore.load_all) returns an immutable
snapshot in constant time. State is lost when the process exits; inject a
durable store to keep state across restarts.

**Parameters**

- `initial` (`Mapping[str, ResourceState] | None`, default `None`): States to start with, keyed by resource ID. The mapping is
    copied; each key must equal its state's `resource_id`.

**Raises**

- `ConfigurationError`: If `initial` is not a mapping of resource IDs to
    matching `ResourceState` objects.

### `load_all` {#refresh_engine.InMemoryStateStore.load_all}

*method* · `refresh_engine.InMemoryStateStore.load_all`

```python
async def load_all(self) -> Mapping[str, ResourceState]: ...
```

Return an immutable snapshot of every stored state.

### `transaction` {#refresh_engine.InMemoryStateStore.transaction}

*method* · `refresh_engine.InMemoryStateStore.transaction`

```python
async def transaction(self) -> StateTransaction: ...
```

Create a transaction that applies its changes atomically on commit.

<!-- /api -->

## State-store conformance tests

<!-- api: refresh_engine.testing.StateStoreContract -->

## `StateStoreContract` {#refresh_engine.testing.StateStoreContract}

*class* · `refresh_engine.testing.StateStoreContract`

```python
class StateStoreContract(ABC): ...
```

Async test suite for a custom state store.

Subclass this in a test module and implement `make_store()`. Pytest
collects the inherited `test_*` methods when the subclass name starts with
`Test`.

### `make_store` {#refresh_engine.testing.StateStoreContract.make_store}

*method* · `refresh_engine.testing.StateStoreContract.make_store`

```python
@abstractmethod
async def make_store(self) -> StateStore: ...
```

Return a fresh store for one test.

### `test_store_starts_empty` {#refresh_engine.testing.StateStoreContract.test_store_starts_empty}

*method* · `refresh_engine.testing.StateStoreContract.test_store_starts_empty`

```python
async def test_store_starts_empty(self) -> None: ...
```

Check that the initial store has no records.

### `test_commit_insert_and_overwrite` {#refresh_engine.testing.StateStoreContract.test_commit_insert_and_overwrite}

*method* · `refresh_engine.testing.StateStoreContract.test_commit_insert_and_overwrite`

```python
async def test_commit_insert_and_overwrite(self) -> None: ...
```

Check insertion and replacement through committed transactions.

### `test_delete_and_rollback` {#refresh_engine.testing.StateStoreContract.test_delete_and_rollback}

*method* · `refresh_engine.testing.StateStoreContract.test_delete_and_rollback`

```python
async def test_delete_and_rollback(self) -> None: ...
```

Check deletion commits and rollback preserves existing records.

### `test_context_manager_commits_and_rolls_back` {#refresh_engine.testing.StateStoreContract.test_context_manager_commits_and_rolls_back}

*method* · `refresh_engine.testing.StateStoreContract.test_context_manager_commits_and_rolls_back`

```python
async def test_context_manager_commits_and_rolls_back(self) -> None: ...
```

Check context-manager commit and rollback behavior.

### `test_loaded_snapshot_is_immutable` {#refresh_engine.testing.StateStoreContract.test_loaded_snapshot_is_immutable}

*method* · `refresh_engine.testing.StateStoreContract.test_loaded_snapshot_is_immutable`

```python
async def test_loaded_snapshot_is_immutable(self) -> None: ...
```

Check that loaded state cannot be mutated by callers.

### `test_loaded_keys_match_resource_ids` {#refresh_engine.testing.StateStoreContract.test_loaded_keys_match_resource_ids}

*method* · `refresh_engine.testing.StateStoreContract.test_loaded_keys_match_resource_ids`

```python
async def test_loaded_keys_match_resource_ids(self) -> None: ...
```

Check that every loaded state is keyed by its own resource ID.

<!-- /api -->
