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

* **Output is reproducible.** Blank nodes are relabelled canonically before
  serialising, and the Turtle serialiser sorts subjects, predicates and
  objects, so identical graphs always produce identical bytes. When the blank
  nodes form trees - nested ``[ ... ]`` and lists, each used once, the only
  shape Turtle can nest - each is labelled by a hash of its content and
  position (see :func:`_tree_labels`), which takes well under a second where
  rdflib's general canonicaliser (``to_canonical_graph``, still the fallback)
  takes minutes on the merged shapes. The read-back check compares such
  graphs the same way.

* **Multi-line literals are kept verbatim.** A triple-quoted literal spanning
  several lines is not indented with the rest of the graph block, which would
  change its value; its continuation lines are written exactly as Turtle
  writes them.

* **Literals may be rewritten in canonical form.** The Turtle serialiser writes
  ``"12"^^xsd:decimal`` as ``12.0``: the same value, a different lexical form.
  :func:`write_trig` therefore checks the written file against its input by
  value (see :func:`_by_value`), and refuses to write anything that loses or
  changes data beyond that.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from rdflib import RDF, BNode, Dataset, Graph, Literal, URIRef
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.namespace import OWL, RDFS
from rdflib.plugins.serializers.turtle import TurtleSerializer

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
        for line, verbatim in body:
            if verbatim:  # inside a multi-line literal
                block.append(line)
                continue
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
        if not _same_graph(_by_value(dataset.graph(URIRef(named.iri))), _by_value(named.graph)):
            raise TrigError(f"graph <{named.iri}> does not read back as written")


def _turtle_body(graph: Graph) -> tuple[dict[str, str], list[tuple[str, bool]]]:
    """Serialise ``graph`` as Turtle; return its prefixes and its triple lines.

    Each line comes with whether it starts inside a multi-line literal, and
    must therefore be written exactly as it is.
    """
    canonical = Graph(bind_namespaces="none")
    labels = _tree_labels(graph)
    if labels is None:
        for triple in to_canonical_graph(graph):
            canonical.add(triple)
    else:
        for s, p, o in graph:
            canonical.add((labels.get(s, s), p, labels.get(o, o)))
    for prefix, namespace in graph.namespaces():
        canonical.bind(prefix, namespace, override=True, replace=True)
    # A graph made with bind_namespaces="none" has no rdf: prefix, and rdflib
    # would invent "ns1:" for the rdf:first/rdf:rest of any list it writes.
    canonical.bind("rdf", RDF, override=False)

    prefixes: dict[str, str] = {}
    body: list[tuple[str, bool]] = []
    # An owl:Ontology node - the header of an ontology or shapes graph - is
    # written first rather than in its alphabetical place, as rdflib already
    # does for rdfs:Class.
    serializer = TurtleSerializer(canonical)
    serializer.topClasses = [OWL.Ontology, RDFS.Class]
    buffer = io.BytesIO()
    serializer.serialize(buffer, encoding="utf-8")
    lines = buffer.getvalue().decode("utf-8").splitlines()
    verbatim = _in_long_literal(lines)
    for i, line in enumerate(lines):
        if verbatim[i]:
            body.append((line, True))
        elif match := PREFIX_LINE.fullmatch(line):
            prefixes[match["prefix"]] = match["namespace"]
        elif line.startswith(("@base", "BASE", "PREFIX")):
            raise TrigError(f"unexpected Turtle directive: {line}")
        else:
            # Trailing spaces are only dropped where the line does not end
            # inside a multi-line literal.
            ends_in_literal = i + 1 < len(lines) and verbatim[i + 1]
            body.append((line if ends_in_literal else line.rstrip(), False))
    while body and not body[0][0]:
        body.pop(0)
    while body and not body[-1][0]:
        body.pop()
    # rdflib declares every prefix it met while walking the graph, including
    # rdf: for a list it then writes as ( ... ) and xsd: for a plain boolean.
    # Only those the body actually writes are kept.
    text = "\n".join(line for line, _ in body)
    used = {p: ns for p, ns in prefixes.items() if re.search(rf"(?:^|[\s(\[^]){re.escape(p)}:", text)}
    return used, body


def _in_long_literal(lines: list[str]) -> list[bool]:
    """For each line, whether it starts inside a ``\"\"\"`` or ``'''`` literal.

    A small Turtle tokenizer: it skips IRIs (``<...#...>``), short strings with
    their escapes, and comments, so a quote or ``#`` inside any of them is not
    mistaken for the start of a literal.
    """
    flags: list[bool] = []
    long_quote: str | None = None  # the delimiter of the long literal we are in
    for line in lines:
        flags.append(long_quote is not None)
        i = 0
        while i < len(line):
            if long_quote:
                if line[i] == "\\":
                    i += 2
                elif line.startswith(long_quote, i):
                    long_quote, i = None, i + 3
                else:
                    i += 1
            elif line[i] == "#":
                break  # a comment runs to the end of the line
            elif line[i] == "<":
                end = line.find(">", i)
                i = len(line) if end < 0 else end + 1
            elif line.startswith(('"""', "'''"), i):
                long_quote, i = line[i : i + 3], i + 3
            elif line[i] in "\"'":
                quote, i = line[i], i + 1
                while i < len(line) and line[i] != quote:
                    i += 2 if line[i] == "\\" else 1
                i += 1
            else:
                i += 1
    return flags


class _NotATree(Exception):
    pass


def _tree_signatures(graph: Graph) -> dict[BNode, str] | None:
    """A hash of each blank node's content, if the blank nodes form trees; else None.

    A blank node's signature covers its predicates and objects, those of the
    blank nodes below it included, so two blank nodes have the same signature
    exactly when the trees below them are identical.
    """
    if any(n > 1 for n in Counter(o for _, _, o in graph if isinstance(o, BNode)).values()):
        return None  # a blank node used twice: a graph, not a tree
    signatures: dict[BNode, str] = {}
    visiting: set[BNode] = set()

    def signature(node: BNode) -> str:
        if node in signatures:
            return signatures[node]
        if node in visiting:
            raise _NotATree
        visiting.add(node)
        parts = sorted(
            f"{p.n3()} {signature(o) if isinstance(o, BNode) else o.n3()}" for p, o in graph.predicate_objects(node)
        )
        visiting.discard(node)
        signatures[node] = "_:" + hashlib.sha256("\n".join(parts).encode()).hexdigest()
        return signatures[node]

    try:
        for s, _, o in graph:
            for node in (s, o):
                if isinstance(node, BNode):
                    signature(node)
    except _NotATree:
        return None
    return signatures


def _tree_labels(graph: Graph) -> dict[BNode, BNode] | None:
    """Canonical labels for the graph's blank nodes, if they form trees; else None.

    Each label hashes the node's content (its signature) and where it hangs:
    its parent's label or IRI and the predicate. Identical siblings, which
    would otherwise share a label and be merged, are numbered; which of them
    gets which number does not matter, as their trees are identical.
    """
    signatures = _tree_signatures(graph)
    if signatures is None:
        return None
    parent = {o: (s, p) for s, p, o in graph if isinstance(o, BNode)}
    labels: dict[BNode, BNode] = {}
    seen: Counter[tuple[str, str, str]] = Counter()

    def label(node: BNode) -> BNode:
        if node not in labels:
            if node in parent:
                s, p = parent[node]
                key = (str(label(s)) if isinstance(s, BNode) else s.n3(), p.n3(), signatures[node])
            else:
                key = ("", "", signatures[node])
            index = seen[key]
            seen[key] += 1
            digest = hashlib.sha256("|".join([*key, str(index)]).encode()).hexdigest()
            labels[node] = BNode(f"b{digest[:24]}")
        return labels[node]

    for node in signatures:
        label(node)
    return labels


def _same_graph(a: Graph, b: Graph) -> bool:
    """Whether ``a`` and ``b`` are isomorphic: by tree signatures where possible."""
    sig_a, sig_b = _tree_signatures(a), _tree_signatures(b)
    if sig_a is None or sig_b is None:
        return isomorphic(a, b)
    return _tree_triples(a, sig_a) == _tree_triples(b, sig_b)


def _tree_triples(graph: Graph, signatures: dict[BNode, str]) -> Counter:
    """The graph's triples with every blank node replaced by its signature.

    Triples below another blank node are already part of that node's signature.
    """
    nested = {o for _, _, o in graph if isinstance(o, BNode)}
    return Counter(
        (signatures.get(s, s.n3()), p.n3(), signatures[o] if isinstance(o, BNode) else o.n3())
        for s, p, o in graph
        if s not in nested
    )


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
