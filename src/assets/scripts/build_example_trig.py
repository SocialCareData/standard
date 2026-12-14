#!/usr/bin/env python3
"""Publish the JSON-LD example records as TriG, next to their JSON.

Every ``src/_data/model/examples/**/*.jsonld`` is read into an RDF graph in
memory, through the module context its relative ``@context`` names, and
written with :mod:`trig_writer` as one named graph. Run it after
build_ontology.py, into the same tree::

    python src/assets/scripts/build_ontology.py      --out build/ontology
    python src/assets/scripts/build_example_trig.py  --out build/ontology

build_ontology.py copies ``examples/`` into that tree, so each
``examples/<path>/<name>.trig`` lands beside its ``<name>.jsonld``.

* **The graph** is named
  ``https://example.socialcaredata.io/<folder path>-<name>/<ontology_version>``,
  e.g. ``.../person-connected-invalid-bad-gender/0.1.0``, with the version taken
  from manifest.yaml. Its ``## Graph:`` comment says what the record is for:
  the shapes it conforms to, or the violations expectations.json pins for it.

* **The records keep the IRIs they are written with.** ``ex:`` is
  ``https://id.example.org/`` in every module context (see build_contexts.py).

* **Only a local context is accepted.** An example's ``@context`` must be a
  relative path to a ``context.jsonld`` in the model, the same path that
  resolves in the published ontology repository; a URL is refused, so the
  build never depends on the network or on a previous release.

Each examples folder's expectations.json is also published, as a SHACL test
manifest in the style of the W3C SHACL test suite (``mf:``/``sht:``)::

    tests/<folder path joined by ->.trig     e.g. tests/person-connected.trig

* **One manifest per folder**, in the graph
  ``https://test.socialcaredata.io/<folder>/<ontology_version>``, listing an
  ``sht:Validate`` entry per JSON-LD example: its ``mf:name`` (the file name
  without ``.jsonld``, the name the validator page gives it), its data graph
  (the example's graph above), its shapes graph and the expected
  ``sh:ValidationReport``.

* **The shapes graph** is the shapes validate_examples.py checks the folder
  against, by the ``owl:versionIRI`` build_ontology.py gives them, named by the
  module or profile and its pinned version, e.g.
  ``https://shapes.socialcaredata.io/placements/2.0.0``. It is not the name of
  a TriG graph: the published TriG puts all the release's shapes in one graph,
  and validating against all of them at once gives different results. Each ontology links back to its manifest
  with ``prof:hasResource`` / ``role:validation``.

* **Every entry comes from expectations.json**, valid examples included: its
  ``conforms`` becomes ``sh:conforms``, and its hand-set ``validatorExample``
  becomes ``sct:validatorExample true|false`` on the test entry, a term of our
  own (``https://test.socialcaredata.io/ns#``), defined in each manifest, for
  whether the validator page offers the example.

* **Expected results are converted, not recomputed.** Nothing is validated
  here: expectations.json is checked on every pull request, and records each
  violation's focus node, path, value and constraint (see
  validate_examples.violations). A focus node or value that is a blank node in
  the data graph cannot be named from the test graph, so it is left out and an
  ``rdfs:comment`` says so. ``sh:sourceShape`` is always left out, without a
  comment: gen-shacl writes every property shape as a blank node.

CSV examples are converted to neither, as they are not RDF; they are tested
through their CSVW metadata by data-standard-validator.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SH, XSD

from build_ontology import (
    MANIFEST,
    MODEL_ROOT,
    IRI_SEGMENT,
    REPO_ROOT,
    TEST_BASE,
    BuildError,
    load_schemas,
    resolve_pins,
    shapes_iri,
    test_iri,
    test_suites,
    version_iri,
)
from trig_writer import NamedGraph, TrigError, write_trig
from validate_examples import (
    EXAMPLES,
    EXPECTATIONS,
    constraint_component,
    context_prefixes,
    expand_iri,
    load_example,
    module_context,
)

GRAPH_BASE = "https://example.socialcaredata.io/"
DC = Namespace("http://purl.org/dc/terms/")
MF = Namespace("http://www.w3.org/2001/sw/DataAccess/tests/test-manifest#")
# Not dereferenceable; see https://w3c.github.io/data-shapes/data-shapes-test-suite/
SHT = Namespace("http://www.w3.org/ns/shacl-test#")
# Our own test vocabulary, for what the W3C test vocabularies have no term for.
SCT = Namespace(f"{TEST_BASE}ns#")
TEST_PREFIXES = {"dc": DC, "mf": MF, "rdfs": RDFS, "sct": SCT, "sh": SH, "sht": SHT, "xsd": XSD}
VALIDATOR_EXAMPLE_COMMENT = (
    "Whether the test's data graph is offered as an example on the Social Care "
    "Data validator page."
)
CSV_NOTE = (
    "CSV examples are not included: they are tested through their CSVW metadata "
    "by data-standard-validator."
)
HEADER = [
    "SPDX-License-Identifier: OGL-UK-3.0",
    "",
    "Generated from {source} in SocialCareData/standard by build_example_trig.py - do not edit.",
]


def example_context(path: Path) -> dict:
    """The ``@context`` object of the local context file ``path`` points at."""
    ref = json.loads(path.read_text(encoding="utf-8")).get("@context")
    rel = path.relative_to(REPO_ROOT)
    if not isinstance(ref, str) or "://" in ref or ref.startswith("/"):
        raise BuildError(f"{rel}: @context must be a relative path to a module context.jsonld, not {ref!r}")
    target = (path.parent / ref).resolve()
    if target.name != "context.jsonld" or MODEL_ROOT.resolve() not in target.parents or not target.is_file():
        raise BuildError(f"{rel}: @context {ref!r} does not resolve to a context.jsonld in {MODEL_ROOT.relative_to(REPO_ROOT)}")
    return json.loads(target.read_text(encoding="utf-8"))["@context"]


def folder_slug(folder: Path) -> str:
    """The examples folder's path below examples/ joined by ``-``: its module or profile's manifest key."""
    return "-".join(folder.relative_to(EXAMPLES).parts)


def shapes_graph(folder: Path, pins: dict[str, str]) -> str:
    """The version IRI of the shapes the folder's examples are validated against."""
    slug = folder_slug(folder)
    if slug not in pins:
        raise BuildError(f"examples/{folder.relative_to(EXAMPLES)}: {slug!r} is not a module or profile pinned in manifest.yaml")
    return version_iri(shapes_iri(slug), str(pins[slug]))


def example_graph_iri(path: Path, version: str) -> str:
    """The name of the example's graph: also its data graph in the test manifest."""
    rel = path.relative_to(EXAMPLES)
    slug = "-".join([*rel.parent.parts, path.stem])
    if not IRI_SEGMENT.fullmatch(slug):
        raise BuildError(f"examples/{rel}: {slug!r} cannot be used as an IRI path segment")
    return f"{GRAPH_BASE}{slug}/{version}"


def graph_comment(path: Path, entry: dict, shapes: str) -> str:
    """What the record demonstrates: conformance to ``shapes``, or the violations it is pinned to."""
    if entry["conforms"]:
        return f"conforms to {shapes}"
    violations = entry["violations"]
    if not violations:
        return "invalid example"
    reasons = [
        f"{v['focus']}.{v['path']} ({v['constraint']})" if v.get("path") else f"{v['focus']} ({v['constraint']})"
        for v in violations
    ]
    return "fails " + "; ".join(reasons)


def load_expectations(folder: Path) -> dict[str, dict]:
    """The folder's expectations.json: file name -> {conforms, validatorExample, violations}."""
    expectations_file = folder / EXPECTATIONS
    if not expectations_file.is_file():
        return {}
    expectations = json.loads(expectations_file.read_text(encoding="utf-8"))
    for name, entry in expectations.items():
        if not isinstance(entry, dict) or not {"conforms", "validatorExample", "violations"} <= set(entry):
            raise BuildError(
                f"{expectations_file.relative_to(REPO_ROOT)}: {name} is not pinned as "
                '{"conforms", "validatorExample", "violations"}; run validate_examples.py --update'
            )
    return expectations


def expectation_for(path: Path, expectations: dict[str, dict]) -> dict:
    """The pinned entry of one example; every example has one (validate_examples.py checks it)."""
    entry = expectations.get(path.name)
    if entry is None:
        rel = path.relative_to(EXAMPLES)
        raise BuildError(f"examples/{rel} is not in {rel.parent}/{EXPECTATIONS}; run validate_examples.py --update")
    return entry


def build(out_dir: Path) -> tuple[list[Path], list[Path]]:
    """Write the example and test TriG under ``out_dir``, which is not wiped."""
    manifest = yaml.safe_load(MANIFEST.read_text())
    version = str(manifest["ontology_version"])
    if not IRI_SEGMENT.fullmatch(version):
        raise BuildError(f"ontology_version {version!r} cannot be used as an IRI path segment")
    # The version each module or profile resolves to, "latest" included.
    pins = {key: schema.version for key, schema in resolve_pins(load_schemas(), manifest).items()}
    folders = list(test_suites().values())
    examples = build_examples(out_dir, folders, version, pins)
    tests = [build_tests(out_dir, folder, version, manifest, pins) for folder in folders]
    return examples, tests


def build_examples(out_dir: Path, folders: list[Path], version: str, pins: dict[str, str]) -> list[Path]:
    """One examples/<path>/<name>.trig per JSON-LD example."""
    written: list[Path] = []
    for folder in folders:
        shapes = shapes_graph(folder, pins)
        expectations = load_expectations(folder)
        for path in sorted(folder.glob("*.jsonld")):
            rel = path.relative_to(EXAMPLES)
            graph = load_example(path, example_context(path))
            if not len(graph):
                raise BuildError(f"examples/{rel} holds no triples")
            named = NamedGraph(
                iri=example_graph_iri(path, version),
                graph=graph,
                comment=graph_comment(path, expectation_for(path, expectations), shapes),
            )
            dest = out_dir / "examples" / rel.with_suffix(".trig")
            header = [line.format(source=f"src/_data/model/examples/{rel}") for line in HEADER]
            try:
                write_trig(dest, [named], header=header)
            except TrigError as exc:
                raise BuildError(f"examples/{rel}: {exc}") from exc
            written.append(dest)
    return written


def build_tests(out_dir: Path, folder: Path, version: str, manifest: dict, pins: dict[str, str]) -> Path:
    """tests/<folder>.trig: the folder's expectations.json as a SHACL test manifest."""
    rel_dir = folder.relative_to(EXAMPLES)
    slug = folder_slug(folder)
    shapes = shapes_graph(folder, pins)
    expectations = load_expectations(folder)
    prefixes = context_prefixes(module_context(rel_dir.parts[0]))

    graph = Graph(bind_namespaces="none")
    for prefix, namespace in prefixes.items():
        graph.bind(prefix, namespace)
    for prefix, namespace in TEST_PREFIXES.items():
        graph.bind(prefix, namespace, override=True, replace=True)

    suite = URIRef(test_iri(slug))
    graph.add((suite, RDF.type, MF.Manifest))
    graph.add((suite, RDFS.label, Literal(f"SHACL tests for the {slug} examples")))
    graph.add((suite, DC.subject, URIRef(f"{manifest['namespace']}{slug}")))
    if any(name.endswith(".csv") for name in expectations) or any(folder.glob("*.csv")):
        graph.add((suite, RDFS.comment, Literal(CSV_NOTE)))
    # The one term of our own, defined where it is used.
    graph.add((SCT.validatorExample, RDF.type, RDF.Property))
    graph.add((SCT.validatorExample, RDFS.label, Literal("validator example")))
    graph.add((SCT.validatorExample, RDFS.comment, Literal(VALIDATOR_EXAMPLE_COMMENT)))
    graph.add((SCT.validatorExample, RDFS.range, XSD.boolean))

    entries = []
    for path in sorted(folder.glob("*.jsonld")):
        pinned = expectation_for(path, expectations)
        entry = BNode()
        entries.append(entry)
        graph.add((entry, RDF.type, SHT.Validate))
        graph.add((entry, MF.name, Literal(path.stem)))
        graph.add((entry, RDFS.label, Literal(f"{path.name} {graph_comment(path, pinned, shapes)}")))
        graph.add((entry, SCT.validatorExample, Literal(bool(pinned["validatorExample"]))))
        action = BNode()
        graph.add((entry, MF.action, action))
        graph.add((action, SHT.dataGraph, URIRef(example_graph_iri(path, version))))
        graph.add((action, SHT.shapesGraph, URIRef(shapes)))
        report = BNode()
        graph.add((entry, MF.result, report))
        graph.add((report, RDF.type, SH.ValidationReport))
        conforms = bool(pinned["conforms"])
        graph.add((report, SH.conforms, Literal(conforms)))
        graph.add((entry, MF.status, SHT.approved))
        if conforms:
            continue

        notes = []
        try:
            unnamed_focus, unnamed_value = add_results(graph, report, pinned["violations"], prefixes)
        except (KeyError, ValueError) as exc:
            raise BuildError(f"examples/{rel_dir}/{EXPECTATIONS}: {path.name}: {exc}") from exc
        if unnamed_focus:
            notes.append(
                f"{unnamed_focus} expected result(s) have no sh:focusNode: the focus node is a "
                "blank node in the data graph."
            )
        if unnamed_value:
            notes.append(
                f"{unnamed_value} expected result(s) have no sh:value: the value is a blank node "
                "in the data graph, or the constraint reports none."
            )
        if notes:
            graph.add((entry, RDFS.comment, Literal(" ".join(notes))))

    entries_list = BNode()
    Collection(graph, entries_list, entries)
    graph.add((suite, MF.entries, entries_list))

    dest = out_dir / "tests" / f"{slug}.trig"
    source = f"src/_data/model/examples/{rel_dir.as_posix()}/{EXPECTATIONS}"
    try:
        write_trig(
            dest,
            [NamedGraph(iri=version_iri(test_iri(slug), version), graph=graph, comment=f"SHACL tests for the {slug} examples")],
            header=[line.format(source=source) for line in HEADER],
        )
    except TrigError as exc:
        raise BuildError(f"tests/{slug}.trig: {exc}") from exc
    return dest


def add_results(graph: Graph, report: BNode, pinned: list[dict], prefixes: dict[str, str]) -> tuple[int, int]:
    """Add each pinned violation to ``report``; count those without a focus node or value."""
    unnamed_focus = unnamed_value = 0
    for violation in pinned:
        result = BNode()
        graph.add((report, SH.result, result))
        graph.add((result, RDF.type, SH.ValidationResult))
        if "focusNode" in violation:
            graph.add((result, SH.focusNode, URIRef(expand_iri(violation["focusNode"], prefixes))))
        else:
            unnamed_focus += 1
        if "resultPath" in violation:
            graph.add((result, SH.resultPath, URIRef(expand_iri(violation["resultPath"], prefixes))))
        if "value" in violation:
            graph.add((result, SH.value, value_node(violation["value"], prefixes)))
        elif violation["constraint"] != "sh:minCount":
            unnamed_value += 1
        graph.add((result, SH.resultSeverity, SH.Violation))
        graph.add((result, SH.sourceConstraintComponent, constraint_component(violation["constraint"])))
    return unnamed_focus, unnamed_value


def value_node(obj: dict, prefixes: dict[str, str]) -> URIRef | Literal:
    """The inverse of validate_examples.value_object."""
    if "@id" in obj:
        return URIRef(expand_iri(obj["@id"], prefixes))
    if "@language" in obj:
        return Literal(obj["@value"], lang=obj["@language"])
    if "@type" in obj:
        return Literal(obj["@value"], datatype=URIRef(expand_iri(obj["@type"], prefixes)))
    return Literal(obj["@value"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="the publishable ontology tree to add the TriG examples and tests to (build_ontology.py --out)",
    )
    args = parser.parse_args()
    # Invalid examples carry deliberately ill-typed literals ("11/08/2026" as an
    # xsd:date); rdflib logs a traceback for each, which reads like a failure.
    # They are written as they are, and the TriG round trip still checks them.
    logging.getLogger("rdflib.term").setLevel(logging.ERROR)

    try:
        print(f"converting examples from {EXAMPLES.relative_to(REPO_ROOT)}")
        examples, tests = build(args.out.resolve())
    except BuildError as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        return 1
    print(f"{len(examples)} TriG examples and {len(tests)} test manifests -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
