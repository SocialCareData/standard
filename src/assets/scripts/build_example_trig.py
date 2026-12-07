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

CSV examples are not converted.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

import yaml

from build_ontology import MANIFEST, MODEL_ROOT, REPO_ROOT, BuildError
from trig_writer import NamedGraph, TrigError, write_trig
from validate_examples import EXAMPLES, EXPECTATIONS, load_example, shape_path

GRAPH_BASE = "https://example.socialcaredata.io/"
HEADER = [
    "SPDX-License-Identifier: OGL-UK-3.0",
    "",
    "Generated from {source} in SocialCareData/standard by build_example_trig.py - do not edit.",
]
# A path segment of the graph IRI must need no escaping.
IRI_SEGMENT = re.compile(r"[A-Za-z0-9._~-]+")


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


def graph_comment(path: Path, expectations: dict, shapes_root: Path) -> str:
    """What the record demonstrates: conformance, or the violations it is pinned to."""
    if path.name.startswith("valid-"):
        try:
            return f"conforms to {shape_path(path.parent, shapes_root).name}"
        except FileNotFoundError as exc:
            raise BuildError(f"{exc}; run build_ontology.py --out {shapes_root} first") from exc
    violations = expectations.get(path.name) or []
    if not violations:
        return "invalid example"
    reasons = [
        f"{v['focus']}.{v['path']} ({v['constraint']})" if v.get("path") else f"{v['focus']} ({v['constraint']})"
        for v in violations
    ]
    return "fails " + "; ".join(reasons)


def build(out_dir: Path) -> list[Path]:
    """Write one .trig per JSON-LD example under ``out_dir/examples``, which is not wiped."""
    version = str(yaml.safe_load(MANIFEST.read_text())["ontology_version"])
    if not IRI_SEGMENT.fullmatch(version):
        raise BuildError(f"ontology_version {version!r} cannot be used as an IRI path segment")

    written: list[Path] = []
    for folder in sorted({p.parent for p in EXAMPLES.rglob("*.jsonld")}):
        expectations_file = folder / EXPECTATIONS
        expectations = json.loads(expectations_file.read_text()) if expectations_file.is_file() else {}
        for path in sorted(folder.glob("*.jsonld")):
            rel = path.relative_to(EXAMPLES)
            slug = "-".join([*rel.parent.parts, path.stem])
            if not IRI_SEGMENT.fullmatch(slug):
                raise BuildError(f"examples/{rel}: {slug!r} cannot be used as an IRI path segment")

            graph = load_example(path, example_context(path))
            if not len(graph):
                raise BuildError(f"examples/{rel} holds no triples")
            named = NamedGraph(
                iri=f"{GRAPH_BASE}{slug}/{version}",
                graph=graph,
                comment=graph_comment(path, expectations, out_dir),
            )
            dest = out_dir / "examples" / rel.with_suffix(".trig")
            header = [line.format(source=f"src/_data/model/examples/{rel}") for line in HEADER]
            try:
                write_trig(dest, [named], header=header)
            except TrigError as exc:
                raise BuildError(f"examples/{rel}: {exc}") from exc
            written.append(dest)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="the publishable ontology tree to add the TriG examples to (build_ontology.py --out)",
    )
    args = parser.parse_args()
    # Invalid examples carry deliberately ill-typed literals ("11/08/2026" as an
    # xsd:date); rdflib logs a traceback for each, which reads like a failure.
    # They are written as they are, and the TriG round trip still checks them.
    logging.getLogger("rdflib.term").setLevel(logging.ERROR)

    try:
        print(f"converting examples from {EXAMPLES.relative_to(REPO_ROOT)}")
        written = build(args.out.resolve())
    except BuildError as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        return 1
    print(f"{len(written)} TriG examples -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
