from __future__ import annotations

import functools
import types
from enum import Enum
from typing import Any, Literal, Mapping, TypeVar, Union, get_args, get_origin

import httpx
import pydantic

from bird._exceptions import APIResponseValidationError, BirdError
from bird._types import Omit


class BaseModel(pydantic.BaseModel):
    """Base for every generated wire model.

    Forward-compatible by default: a field the server adds later is
    accepted and preserved rather than raising, so an older SDK keeps working
    against a newer API. The generator sets ``extra="allow"`` on each model via
    ``--extra-fields``; this base reasserts it and adds the config the facade needs.
    """

    model_config = pydantic.ConfigDict(
        extra="allow",
        populate_by_name=True,  # facade builds requests by field name (e.g. from_)
        validate_default=True,  # coerce enum defaults so a dump never warns
    )


_M = TypeVar("_M", bound=pydantic.BaseModel)


def _response_json(response: httpx.Response) -> Any:
    """Decode a response body, raising ``APIResponseValidationError`` (an
    ``APIError``) rather than a bare ``ValueError`` when it is not JSON."""
    try:
        return response.json()
    except ValueError as exc:
        raise APIResponseValidationError(
            "response body is not valid JSON",
            status_code=response.status_code,
            request_id=response.headers.get("x-request-id"),
        ) from exc


def _validate_response(
    model_cls: type[_M], data: Any, response: httpx.Response, *, strict: bool
) -> _M:
    """Turn decoded response data into ``model_cls``.

    A body that matches is validated as usual. A mismatch, such as a missing
    required field or a value the model does not list, is built loosely unless
    ``strict`` is set: fields that validate keep their types, the rest keep their
    wire values, and missing required fields read ``None``. One malformed field or
    row then does not fail the whole call, as with a missing field or an unknown
    value in the TS and Go SDKs.
    A body of the wrong JSON type has nothing to build from and always raises.
    """
    try:
        return model_cls.model_validate(data)
    except pydantic.ValidationError as exc:
        if not strict and isinstance(data, _json_type(model_cls)):
            return _loose_model(model_cls, data)
        # Error type codes, not pydantic's formatted messages: a custom validator's
        # message can quote the rejected value.
        reasons = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['type']}" for e in exc.errors())
        # Not chained: pydantic's error quotes the response values, and a logged
        # traceback would print it.
        raise APIResponseValidationError(
            f"response does not match {model_cls.__name__}: {reasons}",
            status_code=response.status_code,
            request_id=response.headers.get("x-request-id"),
        ) from None


@functools.lru_cache(maxsize=1024)
def _page_shape(model_cls: type[pydantic.BaseModel]) -> tuple[tuple[type, ...], tuple[str, ...]] | None:
    """For a Bird page model, the JSON types its rows take and the cursors it must
    carry. A caller's own ``cast_to`` model keeps whatever shape its validators allow."""
    if model_cls.__module__ != "bird._generated" or issubclass(model_cls, pydantic.RootModel):
        return None
    fields = model_cls.model_fields
    data = fields.get("data")
    rows = _options(data.annotation)[0] if data is not None else None
    if get_origin(rows) is not list or "next_cursor" not in fields:
        return None
    (row,) = get_args(rows) or (Any,)
    cursors = tuple(key for key, info in fields.items() if key.endswith("_cursor") and info.is_required())
    return _json_type(row), cursors


def _require_page(
    body: Any, response: httpx.Response, cursors: tuple[str, ...] = ("next_cursor",), rows: tuple[type, ...] = ()
) -> None:
    """A loose build would read a missing cursor as the end of the scan and keep a row
    it cannot build, and an empty cursor sent back restarts the scan."""
    page = body if isinstance(body, dict) else {}
    data = page.get("data")
    if (
        not isinstance(data, list)
        or not all(_is_cursor(page.get(key, "")) for key in cursors)
        or (rows and not all(isinstance(row, rows) for row in data))
    ):
        raise APIResponseValidationError(
            f"response is not a page: expected an object with a data list of objects and {', '.join(cursors)} as a string or null",
            status_code=response.status_code,
            request_id=response.headers.get("x-request-id"),
        )


def _is_cursor(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value != "")


def _parse_response(model_cls: type[_M], response: httpx.Response, *, strict: bool) -> _M:
    return _validate_body(model_cls, _response_json(response), response, strict=strict)


def _validate_body(model_cls: type[_M], data: Any, response: httpx.Response, *, strict: bool) -> _M:
    """A whole response body; list rows go through ``_validate_response`` alone."""
    if (shape := _page_shape(model_cls)) is not None:
        rows, cursors = shape
        _require_page(data, response, cursors, rows)
    return _validate_response(model_cls, data, response, strict=strict)


def _loose_model(model_cls: type[_M], data: Any) -> _M:
    if issubclass(model_cls, pydantic.RootModel):
        root = model_cls.model_fields["root"].annotation
        return model_cls.model_construct(_loose_value(root, data))
    fields = model_cls.model_fields
    present: dict[str, Any] = {}
    consumed: set[str] = set()
    for name, info in fields.items():
        found = _lookup(model_cls, name, data)
        if found is not None:
            present[name], key = found
            consumed.add(key)
    # As in a strict parse, a second accepted spelling of a field already read stays an extra.
    extra = {key: value for key, value in data.items() if key not in consumed}
    model = model_cls.model_construct()
    for name, info in fields.items():
        if name in present:
            object.__setattr__(model, name, present[name])
        elif info.is_required():
            object.__setattr__(model, name, None)
    for name, value in present.items():
        try:
            # Validates one field through the model's own schema, so a field that is
            # fine keeps exactly the type a strict parse would give it. Every field is
            # set first: older pydantic-core reads the others while assigning one.
            model_cls.__pydantic_validator__.validate_assignment(model, name, value)
        except Exception:  # noqa: BLE001 — whatever rejects one field, keep its wire value
            object.__setattr__(model, name, _loose_value(fields[name].annotation, value))
    # Set last and directly: assigning a field resets the extras, and passed to
    # model_construct an extra spelled like a field's Python name (from_) fills it.
    if model.__pydantic_extra__ is not None:
        model.__pydantic_extra__.update(extra)
    model.__pydantic_fields_set__ = set(present)
    return model


def _json_type(annotation: Any) -> tuple[type, ...]:
    """The JSON types ``annotation`` can be built from: an object for a model, a
    list or object for a list or map, and for a root model whatever its root takes.
    Anything else has nothing to build from."""
    kinds: set[type] = set()
    for option in _options(annotation):
        model = _model_class(option)
        if model is not None and issubclass(model, pydantic.RootModel):
            kinds.update(_json_type(model.model_fields["root"].annotation))
        elif model is not None or get_origin(option) is dict:
            kinds.add(dict)
        elif get_origin(option) is list:
            kinds.add(list)
    return tuple(kinds)


def _loose_value(annotation: Any, value: Any) -> Any:
    """Build ``value`` as far as ``annotation`` allows, keeping what does not fit."""
    if value is None:
        return None
    options = _options(annotation)
    if len(options) > 1:
        return _loose_union(options, value)
    annotation = options[0]
    origin = get_origin(annotation)
    if origin is list and isinstance(value, list):
        (item,) = get_args(annotation) or (Any,)
        return [_loose_item(item, entry) for entry in value]
    if origin is dict and isinstance(value, dict):
        _, item = get_args(annotation) or (Any, Any)
        return {key: _loose_item(item, entry) for key, entry in value.items()}
    model = _model_class(annotation)
    if model is not None and isinstance(value, _json_type(model)):
        return _loose_model(model, value)
    return value


def _loose_item(annotation: Any, value: Any) -> Any:
    """One list entry or map value: typed when it validates on its own, so a bad
    neighbour does not strip the good ones of their types."""
    try:
        return _adapter(annotation).validate_python(value)
    except Exception:  # noqa: BLE001 — an entry that does not fit is built loosely
        return _loose_value(annotation, value)


_ADAPTERS: dict[int, tuple[Any, pydantic.TypeAdapter[Any]]] = {}


def _adapter(annotation: Any) -> pydantic.TypeAdapter[Any]:
    # Keyed by identity because Annotated metadata is not always hashable; the
    # annotation is kept alongside so its id cannot be reused.
    cached = _ADAPTERS.get(id(annotation))
    if cached is None:
        cached = _ADAPTERS[id(annotation)] = (annotation, pydantic.TypeAdapter(annotation))
    return cached[1]


def _loose_union(options: list[Any], value: Any) -> Any:
    """Build ``value`` as the variant it most likely is, among those of its JSON type.

    An object goes to the record variant declaring the most of its keys, among those
    whose tag fields (a ``type`` literal or a one-value enum) match it when any do,
    so it keeps attribute access; a map variant takes it when no record declares any. A
    list goes to the first variant built from a list. A root-model variant is judged
    by what it wraps, and still built as itself.
    """
    kind = list if isinstance(value, list) else dict if isinstance(value, dict) else None
    fitting = [option for option in options if kind is not None and kind in _json_type(option)]
    if isinstance(value, dict):
        records = [(option, record) for option in fitting for record in _records(option)]
        tagged = [
            (option, record)
            for option, record in records
            if (tags := _tags(record))
            and all(_is_one_of(found[0] if (found := _lookup(record, k, value)) else None, v) for k, v in tags.items())
        ]
        maps = [option for option in fitting if any(get_origin(shape) is dict for shape in _shapes(option))]

        def fit(record: type[pydantic.BaseModel]) -> tuple[int, int]:
            # Most declared keys first; among variants declaring the same keys, the
            # one whose required fields the object's nulls leave intact.
            declared = misfit = 0
            for name, info in record.model_fields.items():
                found = _lookup(record, name, value)
                if found is not None:
                    declared += 1
                    if found[0] is None and info.is_required() and not _nullable(info.annotation):
                        misfit += 1
            return declared, -misfit

        # Matching tags narrow the choice; arms can share a tag, so the fit still decides.
        candidates = tagged or records
        if candidates:
            option, record = max(candidates, key=lambda pair: fit(pair[1]))
            if tagged or fit(record)[0] > 0 or not maps:
                return _loose_item(option, value)
        fitting = maps
    for option in fitting:
        return _loose_item(option, value)
    return value


def _shapes(option: Any) -> list[Any]:
    """What a variant can hold, looking through root models, including root models
    of unions, whose members each count."""
    model = _model_class(option)
    if model is None or not issubclass(model, pydantic.RootModel):
        return [option]
    return [shape for inner in _options(model.model_fields["root"].annotation) for shape in _shapes(inner)]


def _records(option: Any) -> list[type[pydantic.BaseModel]]:
    return [model for shape in _shapes(option) if (model := _model_class(shape)) is not None]


def _is_one_of(value: Any, allowed: set[Any]) -> bool:
    # A tag sent as an object or list is unhashable, and simply not a match.
    try:
        return value in allowed
    except TypeError:
        return False


def _tags(model: type[pydantic.BaseModel]) -> dict[str, set[Any]]:
    """The fields that name a union variant, by Python name, with the values each accepts."""
    tags: dict[str, set[Any]] = {}
    for name, info in model.model_fields.items():
        options = _options(info.annotation)
        if len(options) != 1:  # an open enum (Enum | str) accepts any value, so names nothing
            continue
        annotation = options[0]
        if get_origin(annotation) is Literal:
            tags[name] = set(get_args(annotation))
        elif isinstance(annotation, type) and issubclass(annotation, Enum) and len(annotation) == 1:
            tags[name] = {member.value for member in annotation}
    return tags


def _lookup(model_cls: type[pydantic.BaseModel], name: str, data: Mapping[str, Any]) -> tuple[Any, str] | None:
    """The value a strict parse would read for field ``name`` from ``data``, and the
    top-level key it came from; ``None`` when no accepted spelling is present."""
    for path in _accepted_paths(model_cls, name):
        node: Any = data
        for step in path:
            if isinstance(step, str) and isinstance(node, dict) and step in node:
                node = node[step]
            elif isinstance(step, int) and isinstance(node, list) and -len(node) <= step < len(node):
                node = node[step]
            else:
                break
        else:
            return node, str(path[0])
    return None


@functools.lru_cache(maxsize=4096)
def _accepted_paths(model_cls: type[pydantic.BaseModel], name: str) -> tuple[tuple[str | int, ...], ...]:
    """Where pydantic reads a field from, in the order it tries them: its alias choices
    (keys or paths), then the field name when the model allows it."""
    info = model_cls.model_fields[name]
    config = model_cls.model_config
    paths: list[tuple[str | int, ...]] = []
    if config.get("validate_by_alias", True):
        alias = info.validation_alias if info.validation_alias is not None else info.alias
        for choice in alias.choices if isinstance(alias, pydantic.AliasChoices) else [alias]:
            if isinstance(choice, str):
                paths.append((choice,))
            elif isinstance(choice, pydantic.AliasPath):
                paths.append(tuple(choice.path))
    aliased = info.validation_alias is not None or info.alias is not None
    # pydantic 2.11+ lets validate_by_name override the older populate_by_name.
    by_name = config["validate_by_name"] if "validate_by_name" in config else config.get("populate_by_name")
    if (not aliased or by_name) and (name,) not in paths:
        paths.append((name,))
    return tuple(paths)


def _nullable(annotation: Any) -> bool:
    while getattr(annotation, "__metadata__", None) is not None:  # Annotated
        annotation = get_args(annotation)[0]
    return (get_origin(annotation) is Union or get_origin(annotation) is types.UnionType) and type(None) in get_args(annotation)


def _options(annotation: Any) -> list[Any]:
    """``annotation`` without ``Annotated`` and ``None``: its union members, or itself."""
    while getattr(annotation, "__metadata__", None) is not None:  # Annotated
        annotation = get_args(annotation)[0]
    if get_origin(annotation) is Union or get_origin(annotation) is types.UnionType:
        options = [option for arg in get_args(annotation) if arg is not type(None) for option in _options(arg)]
        return options or [annotation]
    return [annotation]


def _model_class(annotation: Any) -> type[pydantic.BaseModel] | None:
    options = _options(annotation)
    if len(options) == 1 and isinstance(options[0], type) and issubclass(options[0], pydantic.BaseModel):
        return options[0]
    return None


def _validate(model_cls: type[pydantic.BaseModel], data: Mapping[str, Any]) -> pydantic.BaseModel:
    """Validate request fields through the generated model, re-raising a client-side
    ``pydantic.ValidationError`` as a ``BirdError`` so everything the SDK raises is a
    ``BirdError`` — and never collides with the SDK's own ``ValidationError`` (a 422
    server response). The message reports which field failed and why (field path +
    reason) but never the offending value, so a caller logging the error can't leak
    recipient/subject content; the original validation error is preserved as
    ``__cause__``.
    """
    try:
        supplied = _without_omit(data)
        # Existing optional nonnullable keyword parameters use None for omission.
        # Apply that convention only at this facade boundary; nested supplied
        # None values retain their meaning and are validated below.
        omitted = _optional_nonnullable_keys(model_cls)
        supplied = {key: value for key, value in supplied.items() if value is not None or key not in omitted}
        model = model_cls.model_validate(supplied)
        _validate_request_nulls(model, "")
        return model
    except pydantic.ValidationError as exc:
        reasons = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        raise BirdError(f"invalid request: {reasons}") from exc


def _without_omit(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _without_omit(item) for key, item in value.items() if not isinstance(item, Omit)}
    if isinstance(value, (list, tuple)):
        return [_without_omit(item) for item in value]
    return value


def _optional_nonnullable_keys(model_cls: type[pydantic.BaseModel]) -> set[str]:
    keys: set[str] = set()
    for name, field in model_cls.model_fields.items():
        metadata = field.json_schema_extra
        if not field.is_required() and isinstance(metadata, dict) and metadata.get("x-bird-nullable") is False:
            keys.add(name)
            if isinstance(field.alias, str):
                keys.add(field.alias)
            if isinstance(field.validation_alias, str):
                keys.add(field.validation_alias)
    return keys


def _reject_nested_input_nulls(model_cls: type[pydantic.BaseModel], data: Mapping[str, Any]) -> None:
    # Batch messages have an authored friendly mapper before model validation.
    # Check their supplied keys before that mapper applies the root None-default
    # convention and erases whether a nested property was explicitly null.
    for key in _optional_nonnullable_keys(model_cls):
        if key in data and data[key] is None:
            raise BirdError(f"invalid request: {key}: null is not allowed")


def _validate_request_nulls(value: Any, path: str) -> None:
    # Response models retain their permissive defaults. Only a request's supplied
    # fields are checked against the generator's independent nullable contract.
    if isinstance(value, pydantic.BaseModel):
        for name in value.model_fields_set:
            field = type(value).model_fields.get(name)
            item = getattr(value, name)
            key = (field.serialization_alias or field.alias or name) if field else name
            child = f"{path}.{key}" if path else key
            metadata = field.json_schema_extra if field else None
            if item is None and isinstance(metadata, dict) and metadata.get("x-bird-nullable") is False:
                raise BirdError(f"invalid request: {child}: null is not allowed")
            _validate_request_nulls(item, child)
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_request_nulls(item, f"{path}.{index}")
    elif isinstance(value, Mapping):
        for key, item in value.items():
            _validate_request_nulls(item, f"{path}.{key}" if path else str(key))


def to_wire(model_cls: type[pydantic.BaseModel], data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate supplied request fields, preserving explicit nulls at every depth.

    Optional nonnullable root None values keep their existing omission convention;
    nullable and nested None values remain explicit. Omit also omits a field.
    Generated model defaults never enter a request.
    ``by_alias`` maps Python identifiers such as ``from_`` to their wire names.
    """
    return _validate(model_cls, data).model_dump(by_alias=True, exclude_unset=True, mode="json")

