#!/usr/bin/env python3
"""Write RDF graphs as a readable, reproducible TriG file.

A reusable building block, independent of what the graphs hold: it is used by
build_example_trig.py for the example records, and is meant to serve the
ontology and the SHACL shapes the same way::

    from trig_writer import NamedGraph, write_trig

    write_trig(
        dest,
        [NamedGraph(iri, graph, comment="fails PersonShape: no name")],
        header=["SPDX-License-Identifier: OGL-UK-3.0"],
    )

The layout follows the TriG published elsewhere in the social sector, e.g.
volunteeringdata/ontology's ``src/examples/*.trig``::

    # <header line>

    ## Namespaces
    @prefix ex: <https://id.example.org/> .

    ## Graph: <comment>
    <https://example.socialcaredata.io/...> {
        ## Placement
        ex:MINIMAL-001 a pl:Placement ;
            pl:placementAvailability [ a pl:PlacementAvailability ; ... ] .
    }

Here are things to keep in mind:

* **Each graph is serialised as Turtle, then wrapped in a graph block.** rdflib's
  own ``trig`` serialiser labels every blank node (``_:cb3f...``) instead of
  nesting it as ``[ ... ]``, which makes records unreadable. A Turtle body is
  valid inside a TriG graph block, so the Turtle serialiser does the work and
  this module only lifts its prefixes to the top of the file.

* **Output is reproducible.** Blank nodes are relabelled canonically
  (RDFC-1.0, as build_ontology.canonicalise does) before serialising, and the
  Turtle serialiser sorts subjects and predicates, so identical graphs always
  produce identical bytes.

* **Literals may be rewritten in canonical form.** The Turtle serialiser writes
  ``"12"^^xsd:decimal`` as ``12.0``: the same value, a different lexical form.
  :func:`write_trig` therefore checks the written file against its input by
  value (see :func:`_by_value`), and refuses to write anything that loses or
  changes data beyond that.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from rdflib import RDF, Dataset, Graph, Literal, URIRef
from rdflib.compare import isomorphic, to_canonical_graph

PREFIX_LINE = re.compile(r"@prefix (?P<prefix>[^:\s]*): <(?P<namespace>[^>]*)> \.")
# The first line of a subject block in rdflib's Turtle: unindented, and with
# rdf:type always serialised first, as " a <type>".
SUBJECT_TYPE = re.compile(r"^\S.*? a (?P<type><[^>]+>|[^\s,;]+)")
INDENT = "    "


class TrigError(RuntimeError):
    """The graphs cannot be written as TriG faithfully."""


@dataclass(frozen=True)
class NamedGraph:
    """One graph of a TriG file: its name, its triples and what it is for."""

    iri: str
    graph: Graph
    comment: str | None = None  # written as "## Graph: <comment>" above the block


def to_trig(
    graphs: Sequence[NamedGraph],
    *,
    header: Sequence[str] = (),
    label_subjects: bool = True,
) -> str:
    """Serialise ``graphs`` as one TriG document.

    ``header`` lines are written first, as ``#`` comments (licence, provenance).
    With ``label_subjects``, each top-level subject is preceded by a
    ``## <type>`` comment naming its rdf:type.
    """
    if not graphs:
        raise TrigError("no graphs to write")
    iris = [g.iri for g in graphs]
    if len(set(iris)) != len(iris):
        raise TrigError(f"graph names are not unique: {iris}")

    prefixes: dict[str, str] = {}
    blocks: list[list[str]] = []
    for named in graphs:
        graph_prefixes, body = _turtle_body(named.graph)
        for prefix, namespace in graph_prefixes.items():
            if prefixes.setdefault(prefix, namespace) != namespace:
                raise TrigError(
                    f"prefix {prefix}: means both {prefixes[prefix]} and {namespace}; "
                    "graphs in one file must agree on their prefixes"
                )
        block = [f"## Graph: {named.comment}"] if named.comment else []
        block.append(f"<{named.iri}> {{")
        for line in body:
            if label_subjects and (label := _subject_label(line)):
                block.append(f"{INDENT}## {label}")
            block.append(f"{INDENT}{line}" if line else "")
        block.append("}")
        blocks.append(block)

    lines = [f"# {h}" if h else "#" for h in header]
    if lines:
        lines.append("")
    lines.append("## Namespaces")
    lines += [f"@prefix {p}: <{ns}> ." for p, ns in sorted(prefixes.items())]
    for block in blocks:
        lines += ["", "", *block]
    return "\n".join(lines) + "\n"


def write_trig(dest: Path, graphs: Sequence[NamedGraph], **kwargs) -> None:
    """Write ``graphs`` to ``dest`` as TriG, after checking the text reads back the same.

    Takes the keyword arguments of :func:`to_trig`.
    """
    text = to_trig(graphs, **kwargs)
    verify(text, graphs)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")


def verify(text: str, graphs: Sequence[NamedGraph]) -> None:
    """Fail unless ``text`` parses to exactly ``graphs``, literals compared by value."""
    dataset = Dataset()
    try:
        dataset.parse(data=text, format="trig")
    except Exception as exc:  # rdflib raises several unrelated types on bad syntax
        raise TrigError(f"generated TriG does not parse: {exc}") from exc
    if len(dataset.default_graph):
        raise TrigError("generated TriG has triples outside any named graph")
    expected = {URIRef(g.iri) for g in graphs}
    found = {c.identifier for c in dataset.graphs() if len(c)}
    if found != expected:
        raise TrigError(f"generated TriG names graphs {sorted(found)}, expected {sorted(expected)}")
    for named in graphs:
        if not isomorphic(_by_value(dataset.graph(URIRef(named.iri))), _by_value(named.graph)):
            raise TrigError(f"graph <{named.iri}> does not read back as written")


def _turtle_body(graph: Graph) -> tuple[dict[str, str], list[str]]:
    """Serialise ``graph`` as Turtle; return its prefixes and its triple lines."""
    canonical = Graph(bind_namespaces="none")
    for triple in to_canonical_graph(graph):
        canonical.add(triple)
    for prefix, namespace in graph.namespaces():
        canonical.bind(prefix, namespace, override=True, replace=True)
    # A graph made with bind_namespaces="none" has no rdf: prefix, and rdflib
    # would invent "ns1:" for the rdf:first/rdf:rest of any list it writes.
    canonical.bind("rdf", RDF, override=False)

    prefixes: dict[str, str] = {}
    body: list[str] = []
    for line in canonical.serialize(format="turtle").splitlines():
        if match := PREFIX_LINE.fullmatch(line):
            prefixes[match["prefix"]] = match["namespace"]
        elif line.startswith(("@base", "BASE", "PREFIX")):
            raise TrigError(f"unexpected Turtle directive: {line}")
        else:
            body.append(line.rstrip())
    while body and not body[0]:
        body.pop(0)
    while body and not body[-1]:
        body.pop()
    # rdflib declares every prefix it met while walking the graph, including
    # rdf: for a list it then writes as ( ... ) and xsd: for a plain boolean.
    # Only those the body actually writes are kept.
    text = "\n".join(body)
    used = {p: ns for p, ns in prefixes.items() if re.search(rf"(?:^|[\s(\[^]){re.escape(p)}:", text)}
    return used, body


def _subject_label(line: str) -> str | None:
    """The local name of the rdf:type on the first line of a subject block."""
    match = SUBJECT_TYPE.match(line)
    if not match:
        return None
    rdf_type = match["type"].strip("<>")
    return re.split(r"[:/#]", rdf_type)[-1] or None


def _by_value(graph: Graph) -> Graph:
    """A copy of ``graph`` with each typed literal in one canonical lexical form."""
    out = Graph()
    for s, p, o in graph:
        out.add((s, p, _canonical_literal(o) if isinstance(o, Literal) else o))
    return out


def _canonical_literal(literal: Literal) -> Literal:
    if literal.datatype is None or literal.value is None:
        return literal  # plain, language-tagged or ill-typed: compare as written
    value = literal.value
    if isinstance(value, Decimal):
        return Literal(format(value.normalize(), "f"), datatype=literal.datatype)
    if isinstance(value, float):
        return Literal(repr(value), datatype=literal.datatype)
    return Literal(value, datatype=literal.datatype)


__all__ = ["NamedGraph", "TrigError", "to_trig", "verify", "write_trig"]
