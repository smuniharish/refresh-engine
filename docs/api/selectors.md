# Selectors

Selectors compose with `&`, `|`, and `~`; see
[`ResourceSelector`](contracts.md#refresh_engine.ResourceSelector). Matching is synchronous;
subclass `ResourceSelector` to implement a custom selector.

<!-- api: refresh_engine.IDSelector -->

## `IDSelector` {#refresh_engine.IDSelector}

*class* · `refresh_engine.IDSelector`

```python
class IDSelector(ResourceSelector):
    def __init__(self, resource_ids: str | Iterable[str]) -> None: ...
```

Select resources whose ID is in a fixed set.

**Parameters**

- `resource_ids` (`str | Iterable[str]`): IDs to select. A single string is treated as one ID.

**Raises**

- `ConfigurationError`: If no ID is given or an ID is not a non-empty string.

**Attributes**

- `resource_ids` (`frozenset[str]`): The selected IDs.

### `matches` {#refresh_engine.IDSelector.matches}

*method* · `refresh_engine.IDSelector.matches`

```python
def matches(self, resource: Resource, /) -> bool: ...
```

Return whether the resource ID is selected.

<!-- /api -->

<!-- api: refresh_engine.TagSelector -->

## `TagSelector` {#refresh_engine.TagSelector}

*class* · `refresh_engine.TagSelector`

```python
class TagSelector(ResourceSelector):
    def __init__(
        self,
        tags: str | Iterable[str],
        *,
        match_all: bool = True,
        key: str = "tags",
    ) -> None: ...
```

Select resources by the tags stored in their metadata.

A resource's tags are read from `metadata[key]`, which may hold a single string
or an iterable of strings.

**Parameters**

- `tags` (`str | Iterable[str]`): Tags to look for. A single string is treated as one tag.
- `match_all` (`bool`, default `True`): Require every tag when `True`; any tag when `False`.
- `key` (`str`, default `'tags'`): Metadata key that holds the resource's tags.

**Raises**

- `ConfigurationError`: If no tag is given or a tag is not a non-empty string.

**Attributes**

- `tags` (`frozenset[str]`): The tags to look for.
- `match_all` (`bool`): Whether every tag is required.
- `key` (`str`): Metadata key that holds the resource's tags.

### `matches` {#refresh_engine.TagSelector.matches}

*method* · `refresh_engine.TagSelector.matches`

```python
def matches(self, resource: Resource, /) -> bool: ...
```

Return whether the resource carries the required tags.

<!-- /api -->

<!-- api: refresh_engine.PredicateSelector -->

## `PredicateSelector` {#refresh_engine.PredicateSelector}

*class* · `refresh_engine.PredicateSelector`

```python
class PredicateSelector(ResourceSelector):
    def __init__(self, predicate: Callable[[Resource], object]) -> None: ...
```

Select resources for which a synchronous predicate returns a truthy value.

**Attributes**

- `predicate` (`Callable[[Resource], object]`): Function called with each resource.

**Raises**

- `TypeError`: If the predicate is not a synchronous callable or returns an
    awaitable, a generator, or an asynchronous generator.

### `matches` {#refresh_engine.PredicateSelector.matches}

*method* · `refresh_engine.PredicateSelector.matches`

```python
def matches(self, resource: Resource, /) -> bool: ...
```

Return whether the predicate accepts the resource.

<!-- /api -->
