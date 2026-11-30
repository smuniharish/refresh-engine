"""Render the API reference pages from the package's docstrings.

Each page in `docs/api/` lists the objects it documents with marker pairs:

    <!-- api: refresh_engine.RefreshEngine -->
    <!-- /api -->

This script loads the package statically with griffe, renders the signature,
docstring, and documented public members of every marked object, and writes the
result between the markers. Hand-written text outside the markers is preserved.

Cross-references written as `[text][refresh_engine.Name]` in docstrings become
links to the page and anchor that document `refresh_engine.Name`.

Usage:
    python scripts/render_api_docs.py           # rewrite the pages
    python scripts/render_api_docs.py --check   # fail when a page is stale
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import griffe
from ruff.__main__ import find_ruff_bin

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "docs" / "api"
PACKAGE = "refresh_engine"
MARKER = re.compile(
    r"(?P<open><!-- api: (?P<path>[\w.]+) -->\n)(?P<body>.*?)(?P<close><!-- /api -->)",
    re.DOTALL,
)
REFERENCE = re.compile(
    r"\[(?P<text>[^\]\n]+)\]\[(?P<target>refresh_engine(?:\.\w+)+)\]"
)
WIDTH = 88
INDENT = "    "


@dataclass(frozen=True, slots=True)
class Target:
    """Where a public path is documented."""

    page: Path
    anchor: str


def load() -> griffe.Module:
    """Load the package from `src` without importing it."""
    package = griffe.load(
        PACKAGE,
        search_paths=[ROOT / "src"],
        docstring_parser="google",
        docstring_options={"ignore_init_summary": True},
    )
    if not isinstance(package, griffe.Module):
        raise TypeError(f"{PACKAGE} did not load as a module")
    return package


def lookup(package: griffe.Module, path: str) -> griffe.Object:
    """Return the object documented under a public path."""
    found = package[path.removeprefix(f"{PACKAGE}.")]
    return found.final_target if isinstance(found, griffe.Alias) else found


def public_members(obj: griffe.Object) -> list[griffe.Object]:
    """Return the documented public members of a class, in source order."""
    if not obj.is_class:
        return []
    members: list[griffe.Object] = []
    for name, member in obj.members.items():
        if name.startswith("_") or isinstance(member, griffe.Alias):
            continue
        if member.docstring is None or not member.docstring.value.strip():
            continue
        members.append(member)
    return members


def collect_targets(package: griffe.Module) -> dict[str, Target]:
    """Map every documented public path to its page and anchor."""
    targets: dict[str, Target] = {}
    for page in sorted(API.glob("*.md")):
        for match in MARKER.finditer(page.read_text(encoding="utf-8")):
            path = match["path"]
            if path in targets:
                raise ValueError(f"{path} is documented on more than one page")
            targets[path] = Target(page, path)
            for member in public_members(lookup(package, path)):
                member_path = f"{path}.{member.name}"
                targets[member_path] = Target(page, member_path)
    return targets


def link_references(text: str, page: Path, targets: dict[str, Target]) -> str:
    """Turn `[text][refresh_engine.Name]` references into page links."""

    def replace(match: re.Match[str]) -> str:
        target = targets.get(match["target"])
        if target is None:
            raise KeyError(f"{match['target']} is referenced but not documented")
        prefix = "" if target.page == page else target.page.name
        return f"[{match['text']}]({prefix}#{target.anchor})"

    return REFERENCE.sub(replace, text)


def parameter_text(parameter: griffe.Parameter) -> str:
    """Render one parameter of a signature."""
    name = parameter.name
    if parameter.kind is griffe.ParameterKind.var_positional:
        name = f"*{name}"
    elif parameter.kind is griffe.ParameterKind.var_keyword:
        name = f"**{name}"
    text = name
    if parameter.annotation is not None:
        text += f": {parameter.annotation}"
    if parameter.default is not None:
        text += (
            f" = {parameter.default}"
            if parameter.annotation
            else f"={parameter.default}"
        )
    return text


def parameter_list(parameters: griffe.Parameters) -> list[str]:
    """Render parameters with their `/` and `*` separators."""
    rendered: list[str] = []
    kinds = [parameter.kind for parameter in parameters]
    for index, parameter in enumerate(parameters):
        kind = parameter.kind
        if kind is griffe.ParameterKind.keyword_only and (
            index == 0
            or kinds[index - 1]
            not in {
                griffe.ParameterKind.keyword_only,
                griffe.ParameterKind.var_positional,
            }
        ):
            rendered.append("*")
        rendered.append(parameter_text(parameter))
        following = kinds[index + 1] if index + 1 < len(kinds) else None
        if (
            kind is griffe.ParameterKind.positional_only
            and following is not griffe.ParameterKind.positional_only
        ):
            rendered.append("/")
    return rendered


def call(prefix: str, parameters: list[str], suffix: str, indent: str = "") -> str:
    """Join a signature on one line, or one parameter per line when it is long."""
    line = f"{indent}{prefix}({', '.join(parameters)}){suffix}"
    if len(line) <= WIDTH or not parameters:
        return line
    body = "".join(f"{indent}{INDENT}{parameter},\n" for parameter in parameters)
    return f"{indent}{prefix}(\n{body}{indent}){suffix}"


def function_stub(function: griffe.Function, indent: str = "") -> str:
    """Render a function as a compilable stub."""
    decorators = []
    if "classmethod" in function.labels:
        decorators.append("@classmethod")
    if "staticmethod" in function.labels:
        decorators.append("@staticmethod")
    if "abstractmethod" in function.labels:
        decorators.append("@abstractmethod")
    keyword = "async def" if "async" in function.labels else "def"
    returns = f" -> {function.returns}" if function.returns is not None else ""
    signature = call(
        f"{keyword} {function.name}",
        parameter_list(function.parameters),
        f"{returns}: ...",
        indent,
    )
    return "".join(f"{indent}{decorator}\n" for decorator in decorators) + signature


def attribute_stub(attribute: griffe.Attribute) -> str:
    """Render an attribute or property as a compilable stub."""
    annotation = attribute.annotation
    if "property" in attribute.labels:
        returns = f" -> {annotation}" if annotation is not None else ""
        return f"@property\ndef {attribute.name}(self){returns}: ..."
    text = attribute.name
    if annotation is not None:
        text += f": {annotation}"
    if attribute.value is not None:
        text += f" = {attribute.value}"
    return text


def class_stub(cls: griffe.Class) -> str:
    """Render a class with its constructor signature as a compilable stub."""
    bases = ", ".join(str(base) for base in cls.bases)
    header = f"class {cls.name}({bases}):" if bases else f"class {cls.name}:"
    parameters = list(cls.parameters)
    if not parameters or (len(parameters) == 1 and parameters[0].name == "self"):
        return f"{header} ..."
    constructor = call(
        "def __init__",
        parameter_list(cls.parameters),
        " -> None: ...",
        INDENT,
    )
    return f"{header}\n{constructor}"


def stub(obj: griffe.Object) -> str:
    """Render the signature of any documented object."""
    if isinstance(obj, griffe.Class):
        return class_stub(obj)
    if isinstance(obj, griffe.Function):
        return function_stub(obj)
    if isinstance(obj, griffe.TypeAlias):
        return f"type {obj.name} = {obj.value}"
    if isinstance(obj, griffe.Attribute):
        return attribute_stub(obj)
    raise TypeError(f"cannot render {obj.path} ({obj.kind.value})")


def indented(text: str, prefix: str = INDENT) -> str:
    """Indent continuation lines so they stay inside a list item or admonition."""
    return "\n".join(prefix + line if line else line for line in text.splitlines())


def item(head: str, description: str) -> str:
    """Render one entry of a parameter, attribute, raises, or returns list."""
    description = description.strip()
    if not description:
        return f"- {head}"
    first, _, rest = description.partition("\n")
    text = f"- {head}: {first}"
    return f"{text}\n{indented(rest)}" if rest else text


def named_items(entries: list[griffe.DocstringNamedElement]) -> list[str]:
    lines = []
    for entry in entries:
        details = [f"`{entry.annotation}`"] if entry.annotation is not None else []
        default = getattr(entry, "default", None)
        if default is not None:
            details.append(f"default `{default}`")
        head = f"`{entry.name}`" + (f" ({', '.join(details)})" if details else "")
        lines.append(item(head, entry.description))
    return lines


def typed_items(entries: list[griffe.DocstringElement]) -> list[str]:
    lines = []
    for entry in entries:
        name = getattr(entry, "name", "")
        annotation = f"`{entry.annotation}`" if entry.annotation is not None else ""
        head = " ".join(
            part for part in (f"`{name}`" if name else "", annotation) if part
        )
        lines.append(item(head or "Value", entry.description))
    return lines


TITLES = {
    griffe.DocstringSectionKind.parameters: "Parameters",
    griffe.DocstringSectionKind.other_parameters: "Other parameters",
    griffe.DocstringSectionKind.attributes: "Attributes",
    griffe.DocstringSectionKind.raises: "Raises",
    griffe.DocstringSectionKind.warns: "Warns",
    griffe.DocstringSectionKind.returns: "Returns",
    griffe.DocstringSectionKind.yields: "Yields",
    griffe.DocstringSectionKind.receives: "Receives",
}


def section(part: griffe.DocstringSection) -> str:
    """Render one parsed docstring section as Markdown."""
    kind = part.kind
    if kind is griffe.DocstringSectionKind.text:
        return str(part.value).strip()
    if kind is griffe.DocstringSectionKind.admonition:
        admonition = part.value
        title = part.title or str(admonition.annotation).title()
        body = indented(admonition.description.strip())
        return f'!!! {admonition.annotation} "{title}"\n\n{body}'
    if kind is griffe.DocstringSectionKind.examples:
        blocks = []
        for example_kind, text in part.value:
            if example_kind is griffe.DocstringSectionKind.examples:
                blocks.append(f"```pycon\n{text.strip()}\n```")
            else:
                blocks.append(text.strip())
        return "**Examples**\n\n" + "\n\n".join(blocks)
    title = TITLES.get(kind)
    if title is None:
        raise ValueError(f"unsupported docstring section {kind.value}")
    named = kind in {
        griffe.DocstringSectionKind.parameters,
        griffe.DocstringSectionKind.other_parameters,
        griffe.DocstringSectionKind.attributes,
    }
    lines = named_items(part.value) if named else typed_items(part.value)
    return f"**{title}**\n\n" + "\n".join(lines)


def docstring(obj: griffe.Object) -> list[str]:
    """Render the parsed docstring of an object."""
    if obj.docstring is None:
        return []
    return [text for part in obj.docstring.parsed if (text := section(part))]


def kind_label(obj: griffe.Object) -> str:
    if isinstance(obj, griffe.Attribute) and "property" in obj.labels:
        return "property"
    if (
        isinstance(obj, griffe.Function)
        and obj.parent is not None
        and obj.parent.is_class
    ):
        return "method"
    return obj.kind.value


def render_object(obj: griffe.Object, path: str, level: int) -> list[str]:
    """Render the heading, signature, docstring, and members of an object."""
    hashes = "#" * level
    blocks = [
        f"{hashes} `{obj.name}` {{#{path}}}",
        f"*{kind_label(obj)}* · `{path}`",
        f"```python\n{stub(obj)}\n```",
        *docstring(obj),
    ]
    for member in public_members(obj):
        blocks.extend(render_object(member, f"{path}.{member.name}", level + 1))
    return blocks


def render_page(page: Path, package: griffe.Module, targets: dict[str, Target]) -> str:
    """Return the page with every marked object rendered between its markers."""

    def replace(match: re.Match[str]) -> str:
        path = match["path"]
        blocks = render_object(lookup(package, path), path, 2)
        body = link_references("\n\n".join(blocks), page, targets)
        return f"{match['open']}\n{body}\n\n{match['close']}"

    return formatted(page, MARKER.sub(replace, page.read_text(encoding="utf-8")))


def formatted(page: Path, text: str) -> str:
    """Format the page's Python blocks with the project's ruff settings."""
    result = subprocess.run(
        [find_ruff_bin(), "format", "--stdin-filename", str(page), "-"],
        input=text,
        capture_output=True,
        check=True,
        cwd=ROOT,
        encoding="utf-8",
    )
    return result.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="fail instead of rewriting stale pages"
    )
    arguments = parser.parse_args(argv)
    package = load()
    targets = collect_targets(package)
    stale = []
    for page in sorted(API.glob("*.md")):
        current = page.read_text(encoding="utf-8")
        rendered = render_page(page, package, targets)
        if rendered == current:
            continue
        stale.append(page.relative_to(ROOT).as_posix())
        if not arguments.check:
            page.write_text(rendered, encoding="utf-8", newline="\n")
    if arguments.check and stale:
        for name in stale:
            print(
                f"{name} is stale; run python scripts/render_api_docs.py",
                file=sys.stderr,
            )
        return 1
    action = "stale" if arguments.check else "rewritten"
    print(f"{len(targets)} API objects documented; {len(stale)} page(s) {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
