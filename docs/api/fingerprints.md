# Fingerprints

<!-- api: refresh_engine.CompositeHash -->

## `CompositeHash` {#refresh_engine.CompositeHash}

*class* · `refresh_engine.CompositeHash`

```python
class CompositeHash(FingerprintStrategy): ...
```

Fingerprint content, metadata, version, version token, and ETag together.

This is the default strategy. Dependencies are not part of the fingerprint;
the engine tracks dependency changes separately.

### `fingerprint` {#refresh_engine.CompositeHash.fingerprint}

*method* · `refresh_engine.CompositeHash.fingerprint`

```python
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Return a `sha256:composite` fingerprint of the snapshot.

<!-- /api -->

<!-- api: refresh_engine.ContentHash -->

## `ContentHash` {#refresh_engine.ContentHash}

*class* · `refresh_engine.ContentHash`

```python
class ContentHash(FingerprintStrategy): ...
```

Fingerprint only the snapshot content.

### `fingerprint` {#refresh_engine.ContentHash.fingerprint}

*method* · `refresh_engine.ContentHash.fingerprint`

```python
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Return a `sha256:content` fingerprint of the snapshot content.

<!-- /api -->

<!-- api: refresh_engine.MetadataHash -->

## `MetadataHash` {#refresh_engine.MetadataHash}

*class* · `refresh_engine.MetadataHash`

```python
class MetadataHash(FingerprintStrategy): ...
```

Fingerprint only the snapshot metadata.

### `fingerprint` {#refresh_engine.MetadataHash.fingerprint}

*method* · `refresh_engine.MetadataHash.fingerprint`

```python
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Return a `sha256:metadata` fingerprint of the snapshot metadata.

<!-- /api -->

<!-- api: refresh_engine.VersionTokenFingerprint -->

## `VersionTokenFingerprint` {#refresh_engine.VersionTokenFingerprint}

*class* · `refresh_engine.VersionTokenFingerprint`

```python
class VersionTokenFingerprint(FingerprintStrategy): ...
```

Use the source-provided version token as the fingerprint.

### `fingerprint` {#refresh_engine.VersionTokenFingerprint.fingerprint}

*method* · `refresh_engine.VersionTokenFingerprint.fingerprint`

```python
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Return a `version-token` fingerprint.

**Raises**

- `FingerprintError`: If the snapshot has no version token.

<!-- /api -->

<!-- api: refresh_engine.ETagFingerprint -->

## `ETagFingerprint` {#refresh_engine.ETagFingerprint}

*class* · `refresh_engine.ETagFingerprint`

```python
class ETagFingerprint(FingerprintStrategy): ...
```

Use the source-provided ETag as the fingerprint.

### `fingerprint` {#refresh_engine.ETagFingerprint.fingerprint}

*method* · `refresh_engine.ETagFingerprint.fingerprint`

```python
async def fingerprint(self, snapshot: ResourceSnapshot, /) -> ResourceFingerprint: ...
```

Return an `etag` fingerprint.

**Raises**

- `FingerprintError`: If the snapshot has no ETag.

<!-- /api -->

<!-- api: refresh_engine.canonical_digest -->

## `canonical_digest` {#refresh_engine.canonical_digest}

*function* · `refresh_engine.canonical_digest`

```python
def canonical_digest(value: object) -> str: ...
```

Return the SHA-256 hex digest of the canonical encoding of `value`.

Use it to build custom fingerprint strategies.

**Parameters**

- `value` (`object`): A value composed of the supported types listed in this module.

**Returns**

- `str`: A 64-character lowercase hexadecimal digest.

**Raises**

- `FingerprintError`: If `value` contains an unsupported type, a non-finite
    number, or a reference cycle.

!!! example "Example"

    ```python
    class TitleHash(FingerprintStrategy):
        async def fingerprint(self, snapshot, /):
            title = snapshot.content["title"]
            return ResourceFingerprint("sha256:title", canonical_digest(title))
    ```

<!-- /api -->
