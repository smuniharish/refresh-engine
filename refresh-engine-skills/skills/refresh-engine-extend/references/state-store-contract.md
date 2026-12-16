# State-store contract

Implement a durable state backend by subclassing `StateStore` and using the
`StateTransaction` ABC as required by the installed public API.

- `StateStore.transaction()` is awaited.
- `load_all()` returns a mapping whose every key equals its state's
  `resource_id`; the engine rejects any other mapping.
- `apply_changes(changes: StateChanges, /)` consumes `changes.puts` and
  `changes.deletes` and applies the whole batch atomically.
- The reusable store contract is `refresh_engine.testing.StateStoreContract`.
- Use the contract when checking a custom store; consult the installed
  `StateStoreContract` signatures for its test integration details.

Avoid inferring a database schema, transaction method list, serialization
format, or concurrency guarantees from the ABC names alone. Keep backend
choices and guarantees explicit in the integration's own documentation.
