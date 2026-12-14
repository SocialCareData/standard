#!/usr/bin/env python3
"""Generate the OWL + SHACL artifacts published to SocialCareData/ontology.

The LinkML YAML under ``src/_data/model/`` is the authoritative source for the
Social Care MAIS standards; everything this script writes is derived from it and
must never be hand-edited.

Run it with::

    python src/assets/scripts/build_ontology.py --out build/ontology

which produces a tree mirroring ``src/_data/model`` but carrying ``.trig``
ontologies and ``-shape.trig`` SHACL shapes in place of the YAML. LinkML
generates Turtle, so each file is first built as ``.ttl``, then written as TriG
(see :func:`write_trig_copies`) and the Turtle deleted: only the TriG is
published. ``--keep-turtle`` leaves the ``.ttl`` in place, which
validate_examples.py needs to validate against the shapes.

Only the schema versions pinned in ``manifest.yaml`` are published, and each is
published under its unversioned name: if the manifest pins ``placements: 1.0.0``
and that version lives in ``placements-standard-v1.yaml``, it is written as
``placements/placements-standard.trig`` (and ``placements-standard-shape.trig``).
Unpinned versions are not published at all.

Here are things to keep in mind:

* **LinkML output is not byte-reproducible.** Two identical invocations emit
  isomorphic but differently-ordered Turtle, because rdflib's blank-node
  labelling varies per process (``PYTHONHASHSEED`` does not affect it). Publishing
  that directly would open a large, meaningless pull request on every run, so
  every file is canonicalised before it is written. See :func:`canonicalise`.

* **Import maps resolve relative to the importing schema, not to the map.** That
  is why every value is ``../<module>/<stem>`` and why the modules must stay
  exactly one directory below ``src/_data/model``. The umbrella schema sits at
  the model root, so it is built against an absolute copy of the map.

* **social-care.trig and social-care-shape.trig are not merged.**
  social-care.trig ``owl:imports`` the raw ``main``-branch ``.trig`` of each
  module at the version pinned in ``manifest.yaml``, and describes that
  manifest in RDF (see :func:`describe_release`), so the standard versions a
  release is made of can be read from the ontology alone. social-care-shape.trig
  likewise only ``owl:imports`` the shapes ``.trig`` of each of those modules
  (see :func:`release_shapes`).

* **Every ontology and shapes file is versioned.** Each declares an
  ``owl:Ontology`` with an ``owl:versionIRI``. A module and its shapes carry the
  module's version; the release and its shapes carry ``ontology_version``::

      https://ns.socialcaredata.io/placements          owl:versionIRI .../placements/2.0.0
      https://shapes.socialcaredata.io/placements      owl:versionIRI .../placements/2.0.0
      https://ns.socialcaredata.io/                    owl:versionIRI .../0.1.0
      https://shapes.socialcaredata.io/                owl:versionIRI .../0.1.0

  The shapes themselves are named below their shapes ontology, one namespace
  per module or profile (``https://shapes.socialcaredata.io/placements/AddressShape``),
  not in the ontology's. Several modules generate a shape for the same class
  (each module's AddressShape is its own copy), so in the shared TriG graph
  only these names keep one module's shapes apart from another's: they are
  what lets a query return the shapes of a single standard. A shapes file does
  not ``owl:imports`` its ontology, unlike volunteeringdata's shapes.trig:
  data-standard-validator refuses a shapes graph with ``owl:imports`` ("importGraph
  parameter is required"). The link runs from the ontology to its shapes only.
  social-care-shape.trig is the exception: it holds only imports, and the
  validator is never pointed at it.

* **Each ontology links to its shapes and tests** with ``prof:hasResource``
  (W3C Profiles Vocabulary): ``role:constraints`` for its shapes and
  ``role:validation`` for the SHACL test manifest build_example_trig.py writes
  for its examples, named ``https://test.socialcaredata.io/<key>/<ontology_version>``.
  See :func:`describe_ontology`.

* **The TriG puts the release in two graphs**: every ontology the release is
  made of (social-care.yaml and everything it imports, directly or not) in
  ``https://ns.socialcaredata.io/<ontology_version>``, and all their shapes in
  ``https://shapes.socialcaredata.io/<ontology_version>``, so loading the
  release into a quad store gives one ontology graph and one shapes graph. A
  profile the release does not import (person-connected) gets graphs of its
  own, ``.../person-connected/<ontology_version>``: its Person shape conflicts
  with person-subject-of-care's, and in one graph both would apply to every
  Person. Each module's shapes are still validated on their own, as
  validator.yml and validate_examples.py do, so the links to shapes
  (``sh:shapesGraph``, ``prof:hasArtifact``, ``sht:shapesGraph``) name each
  shapes file's ``owl:versionIRI``, not a TriG graph. See :func:`trig_graphs`.

* **The TriG is read from the intermediate Turtle**, so it holds exactly the
  triples LinkML generated (after the rewrites above); trig_writer checks each
  written file reads back as the same graph. It is laid out like
  volunteeringdata's ``ontology.trig`` and ``shapes.trig``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.compare import to_canonical_graph
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, SH
from trig_writer import NamedGraph, TrigError, write_trig

# src/assets/scripts/build_ontology.py -> repo root is four levels up.
REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_ROOT = REPO_ROOT / "src" / "_data" / "model"
IMPORTS_JSON = MODEL_ROOT / "imports.json"
MANIFEST = MODEL_ROOT / "manifest.yaml"
UMBRELLA = MODEL_ROOT / "social-care.yaml"
CONTEXT = MODEL_ROOT / "context.jsonld"
EXAMPLES = MODEL_ROOT / "examples"
# Annotation namespaces that describe the CSV representation of a model (see
# build_csvw.py). gen-owl and gen-shacl --include-annotations copy every slot
# annotation into their output; these belong in csv-metadata.json only, so
# canonicalise() drops them from the published ontologies and shapes.
CSV_MAPPING_NAMESPACES = (
    "http://www.w3.org/ns/csvw#",
    "https://theodi.github.io/data-standard-validator/ns#",
)
# Where the module ontologies are served from once synced to SocialCareData/ontology.
PUBLISHED_BASE = "https://raw.githubusercontent.com/SocialCareData/ontology/main/"
# Used to record the pinned standard versions in social-care.ttl. LinkML
# already writes each schema's `version` as pav:version, so the versions the
# release records line up with the ones each module states about itself.
PAV = Namespace("http://purl.org/pav/")
# Where the shapes and the SHACL test manifests are named (see the module
# docstring): https://shapes.socialcaredata.io/placements/2.0.0 and
# https://test.socialcaredata.io/placements/0.1.0.
SHAPES_BASE = "https://shapes.socialcaredata.io/"
TEST_BASE = "https://test.socialcaredata.io/"
# W3C Profiles Vocabulary, linking each ontology to its shapes and tests.
PROF = Namespace("http://www.w3.org/ns/dx/prof/")
ROLE = Namespace("http://www.w3.org/ns/dx/prof/role/")
TEST_MANIFEST = URIRef("http://www.w3.org/2001/sw/DataAccess/tests/test-manifest#")
MEDIA_TYPES = "https://www.iana.org/assignments/media-types/"
LINKML = "https://w3id.org/linkml/"
# A manifest.yaml entry with this value, or none, takes the highest version.
LATEST = "latest"
SEMVER = re.compile(r"(\d+)\.(\d+)\.(\d+)")
# A version (or slug) must be usable as an IRI path segment as it is.
IRI_SEGMENT = re.compile(r"[A-Za-z0-9._~-]+")
# gen-owl links each enum to its values with linkml:permissible_values.
LINKML_PERMISSIBLE_VALUES = URIRef("https://w3id.org/linkml/permissible_values")
# An enum whose `implements` lists this is published as a SKOS concept scheme.
SKOS_CONCEPT_SCHEME = "skos:ConceptScheme"
# A trailing version marker on a schema file stem, e.g. "-v1" or "-v1_1" in
# placements-standard-v1_1.yaml. It is dropped from the published file name, so
# whichever version the manifest pins is always served at the same URL.
VERSION_SUFFIX = re.compile(r"-v\d+(?:[._]\d+)*$")

# Flags copied verbatim from src/_data/model/model-management.md, plus
# --ontology-uri-suffix. Without that flag LinkML appends its default
# ".owl.ttl", so a schema declaring id https://ns.socialcaredata.io/mais
# publishes itself as https://ns.socialcaredata.io/mais.owl.ttl and is not
# dereferenceable at its own IRI. The artifacts checked in under
# src/assets/model/ predate this and still carry the bug.
OWL_FLAGS = [
    "--consolidate-cardinality-axioms",
    "--skip-vacuous-min-zero-cardinality-axioms",
    "--skip-vacuous-local-range-axioms",
]
# --include-annotations turns a slot's `annotations: {sh:message: ...}` into an
# sh:message on its property shape, which the validator shows when the slot's
# sh:pattern fails. See "Pattern messages" in model-management.md.
SHACL_FLAGS = ["--non-closed", "--suffix", "Shape", "--include-annotations"]

# person-standard.yaml is the shared core: its Person is deliberately permissive
# so the two profiles can tighten it. src/_data/model/person/README.md is
# explicit that shapes must only ever be generated from a profile, so publishing
# a person-standard-shape.trig would ship a shape the modellers forbid. The OWL
# is still generated - it is the vocabulary the profiles build on.
SHACL_SKIP = {"person/person-standard.yaml"}


class BuildError(RuntimeError):
    """A failure that must stop the build rather than publish a bad artifact."""


@dataclass(frozen=True)
class Schema:
    """One LinkML schema file on disk."""

    path: Path
    module: str  # directory name, e.g. "placements"
    stem: str  # file stem, e.g. "placements-standard-v1"
    id: str  # the `id:` IRI
    name: str  # the `name:` field, which manifest keys match
    version: str

    @property
    def rel(self) -> str:
        return f"{self.module}/{self.path.name}"

    @property
    def importmap_value(self) -> str:
        """Path as an import map value: relative to the *importing* schema."""
        return f"../{self.module}/{self.stem}"

    @property
    def published_stem(self) -> str:
        """File stem in the published repo: the source stem minus any version marker."""
        return VERSION_SUFFIX.sub("", self.stem)

    @property
    def published_rel(self) -> str:
        return f"{self.module}/{self.published_stem}"

    @property
    def published_url(self) -> str:
        return f"{PUBLISHED_BASE}{self.published_rel}.trig"

    @property
    def published_shapes_url(self) -> str:
        return f"{PUBLISHED_BASE}{self.published_rel}-shape.trig"


def own_tree_root(path: Path) -> str | None:
    """The ``tree_root`` class a schema file itself declares, if any.

    LinkML generators look for a tree_root across all *merged* classes, so a
    schema declaring none of its own picks up one from an import (a profile's
    Person, say). build_json_schema.py and build_er_diagrams.py use this to
    tell the two apart.
    """
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    roots = [name for name, cls in (doc.get("classes") or {}).items() if (cls or {}).get("tree_root")]
    if len(roots) > 1:
        raise BuildError(f"{path.name} declares more than one tree_root: {', '.join(roots)}")
    return roots[0] if roots else None


def version_iri(iri: str, version: str) -> str:
    """The IRI of one version of ``iri``: ``.../placements`` -> ``.../placements/2.0.0``."""
    if not IRI_SEGMENT.fullmatch(version):
        raise BuildError(f"version {version!r} cannot be used as an IRI path segment")
    return f"{iri.rstrip('/')}/{version}"


def shapes_iri(key: str = "") -> str:
    """The shapes ontology of a module or profile, by manifest key; the release's with no key."""
    return f"{SHAPES_BASE}{key}"


def test_iri(slug: str) -> str:
    """The SHACL test manifest of an examples folder, by slug (its path joined by -)."""
    return f"{TEST_BASE}{slug}"


def test_suites() -> dict[str, Path]:
    """Each examples folder holding JSON-LD, by slug: build_example_trig.py writes a test manifest for each.

    The slug is the folder's path below examples/ joined by ``-``
    (``person/connected`` -> ``person-connected``), which is the manifest key
    of the module or profile the folder's examples are validated against.
    """
    folders = sorted({p.parent for p in EXAMPLES.rglob("*.jsonld")})
    suites = {"-".join(f.relative_to(EXAMPLES).parts): f for f in folders}
    for slug in suites:
        if not IRI_SEGMENT.fullmatch(slug):
            raise BuildError(f"examples folder {slug!r} cannot be used as an IRI path segment")
    return suites


def run(cmd: list[str], cwd: Path, dest: Path) -> None:
    """Run a generator, writing stdout to ``dest``.

    The generators write the artifact to stdout and their (routine) deprecation
    warnings to stderr, so stderr is only surfaced when the command actually
    fails. A non-zero exit or an empty result aborts the build: shell-style
    redirection would otherwise leave a truncated or zero-byte .ttl that looks
    like a legitimate artifact.
    """
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", env=env)
    if proc.returncode != 0:
        raise BuildError(
            f"{cmd[0]} failed for {dest.name} (exit {proc.returncode})\n"
            f"  command: {' '.join(cmd)}\n"
            f"  cwd:     {cwd}\n{proc.stderr}"
        )
    if not proc.stdout.strip():
        raise BuildError(f"{cmd[0]} produced no output for {dest.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(proc.stdout, encoding="utf-8")


def canonicalise(path: Path) -> None:
    """Rewrite ``path`` so identical input always yields identical bytes.

    LinkML emits isomorphic-but-reordered Turtle across runs. Relabelling the
    blank nodes canonically (RDFC-1.0) and re-serialising makes the output
    stable, while keeping the readable nested ``[ a owl:Restriction ; ... ]``
    form that makes these files reviewable. Prefixes are rebound from the
    original graph because the canonical graph does not carry them.

    The CSV mapping annotations are dropped here too: they only feed
    csv-metadata.json and say nothing about the ontology or its constraints.

    gen-shacl also writes each ``sh:ignoredProperties`` list in an order that
    varies between runs (it comes from a Python set). SHACL reads that list as
    a set, so it is sorted.
    """
    graph = Graph()
    graph.parse(path, format="turtle")
    for triple in [t for t in graph if str(t[1]).startswith(CSV_MAPPING_NAMESPACES)]:
        graph.remove(triple)
    sort_ignored_properties(graph)
    canonical = to_canonical_graph(graph)

    out = Graph()
    for triple in canonical:
        out.add(triple)
    for prefix, namespace in graph.namespaces():
        if str(namespace) not in CSV_MAPPING_NAMESPACES:
            out.bind(prefix, namespace)
    out.serialize(destination=path, format="turtle")


def sort_ignored_properties(graph: Graph) -> None:
    """Rewrite every ``sh:ignoredProperties`` list in ``graph`` in sorted order."""
    for owner, head in list(graph.subject_objects(SH.ignoredProperties)):
        items = sorted(Collection(graph, head), key=str)
        node = head
        while node != RDF.nil:
            rest = graph.value(node, RDF.rest)
            graph.remove((node, None, None))
            node = rest
        graph.remove((owner, SH.ignoredProperties, head))
        sorted_head = BNode()
        Collection(graph, sorted_head, items)
        graph.add((owner, SH.ignoredProperties, sorted_head))

def concept_scheme_enums(schemas: list[Schema]) -> set[str]:
    """Names of the enums whose ``implements`` lists ``skos:ConceptScheme``.

    gen-owl cannot emit SKOS: :func:`publish_as_skos` adds it afterwards. Such an
    enum must also implement ``owl:NamedIndividual``, which makes gen-owl emit
    its values as individuals of the enum class rather than as subclasses of it.
    """
    names: set[str] = set()
    for schema in schemas:
        doc = yaml.safe_load(schema.path.read_text(encoding="utf-8"))
        for name, enum in (doc.get("enums") or {}).items():
            implements = (enum or {}).get("implements") or []
            if SKOS_CONCEPT_SCHEME in implements:
                if "owl:NamedIndividual" not in implements:
                    raise BuildError(
                        f"{schema.rel}: enum {name} implements {SKOS_CONCEPT_SCHEME} "
                        "but not owl:NamedIndividual; add both"
                    )
                names.add(name)
    return names


def publish_as_skos(path: Path, enum_names: set[str]) -> None:
    """Describe each of ``enum_names`` found in ``path`` as a SKOS concept scheme.

    gen-owl already writes, for an enum whose values are individuals::

        p:gender-code a owl:Class ; rdfs:label "GenderCode" ; dct:title "Gender Code" ;
            owl:oneOf ( gc:Male ... ) ; linkml:permissible_values gc:Male, ... .
        gc:Male a owl:NamedIndividual, p:gender-code ; rdfs:label "1" ; dct:title "Male" .

    This adds the SKOS reading of the same list, leaving the OWL in place::

        p:gender-code a skos:ConceptScheme ; skos:prefLabel "Gender Code" ;
            skos:hasTopConcept gc:Male, ... ; rdfs:isDefinedBy p:person .
        gc:Male a skos:Concept ; skos:inScheme p:gender-code ; skos:topConceptOf p:gender-code ;
            skos:notation "1" ; skos:prefLabel "Male" .

    The code lists are flat, so every concept is a top concept.
    """
    graph = Graph()
    graph.parse(path, format="turtle")
    changed = False
    for scheme, _, name in list(graph.triples((None, RDFS.label, None))):
        if str(name) not in enum_names or (scheme, LINKML_PERMISSIBLE_VALUES, None) not in graph:
            continue
        changed = True
        graph.add((scheme, RDF.type, SKOS.ConceptScheme))
        # gen-owl puts every element "in scheme" of its module. Said of a concept
        # scheme, that would make the module a concept scheme too: say where the
        # scheme is defined instead.
        for module in list(graph.objects(scheme, SKOS.inScheme)):
            graph.remove((scheme, SKOS.inScheme, module))
            graph.add((scheme, RDFS.isDefinedBy, module))
        for title in graph.objects(scheme, DCTERMS.title):
            graph.add((scheme, SKOS.prefLabel, title))
        for concept in list(graph.objects(scheme, LINKML_PERMISSIBLE_VALUES)):
            if (concept, RDF.type, OWL.NamedIndividual) not in graph:
                raise BuildError(f"{path.name}: {concept} in {name} is not an owl:NamedIndividual")
            graph.add((concept, RDF.type, SKOS.Concept))
            graph.add((concept, SKOS.inScheme, scheme))
            graph.add((concept, SKOS.topConceptOf, scheme))
            graph.add((scheme, SKOS.hasTopConcept, concept))
            for code in graph.objects(concept, RDFS.label):
                graph.add((concept, SKOS.notation, code))
            for label in graph.objects(concept, DCTERMS.title):
                graph.add((concept, SKOS.prefLabel, label))
    if changed:
        graph.bind("skos", SKOS)
        graph.serialize(destination=path, format="turtle")


def load_schemas() -> list[Schema]:
    """Index every LinkML schema under the model root."""
    schemas: list[Schema] = []
    for path in sorted(MODEL_ROOT.glob("*/*.yaml")):
        doc = yaml.safe_load(path.read_text())
        if not isinstance(doc, dict) or "id" not in doc:
            continue  # not a LinkML schema
        missing = [k for k in ("id", "name", "version") if k not in doc]
        if missing:
            raise BuildError(f"{path} is missing required field(s): {', '.join(missing)}")
        schemas.append(
            Schema(
                path=path,
                module=path.parent.name,
                stem=path.stem,
                id=doc["id"],
                name=doc["name"],
                version=str(doc["version"]),
            )
        )
    if not schemas:
        raise BuildError(f"no LinkML schemas found under {MODEL_ROOT}")

    # Every module must sit exactly one level below the model root, or the
    # ../<module>/<stem> import map convention silently stops resolving.
    for schema in schemas:
        if schema.path.parent.parent != MODEL_ROOT:
            raise BuildError(
                f"{schema.path} is nested too deeply; modules must be direct "
                f"children of {MODEL_ROOT}"
            )
    return schemas


def resolve_pins(schemas: list[Schema], manifest: dict) -> dict[str, Schema]:
    """Resolve each manifest version pin to exactly one schema file.

    A social-care MAIS release is defined by the module versions recorded in manifest.yaml,
    so a pin that cannot be resolved to precisely one file means the release
    does not describe a buildable ontology. That is always fatal - falling back
    to "whatever imports.json points at" would publish a release whose contents
    contradict its own manifest.

    A key with no version (``placements:``) or with ``latest`` takes the highest
    semantic version among the schemas declaring its id.
    """
    namespace = manifest["namespace"]
    pins: dict[str, str | None] = {}
    pins.update(manifest.get("modules") or {})
    pins.update(manifest.get("profiles") or {})

    resolved: dict[str, Schema] = {}
    for key, version in pins.items():
        expected_id = f"{namespace}{key}"
        near = [s for s in schemas if s.id == expected_id]
        if version is None or str(version) == LATEST:
            version = latest_version(key, near)
            print(f"  {key}: latest is {version}")
        version = str(version)
        matches = [s for s in near if s.version == version]
        if not matches:
            detail = (
                "available versions: " + ", ".join(sorted(s.version for s in near))
                if near
                else f"no schema declares id {expected_id}"
            )
            raise BuildError(
                f"manifest pins {key} at {version}, but no schema matches ({detail})"
            )
        if len(matches) > 1:
            paths = ", ".join(str(m.path.relative_to(REPO_ROOT)) for m in matches)
            raise BuildError(
                f"manifest pin {key}=={version} is ambiguous; matched: {paths}"
            )
        resolved[key] = matches[0]

    return resolved


def latest_version(key: str, schemas: list[Schema]) -> str:
    """The highest ``MAJOR.MINOR.PATCH`` version among ``schemas``, all declaring ``key``'s id."""
    if not schemas:
        raise BuildError(f"manifest asks for the latest {key}, but no schema declares its id")
    by_number: dict[tuple[int, int, int], str] = {}
    for schema in schemas:
        match = SEMVER.fullmatch(schema.version)
        if not match:
            raise BuildError(
                f"{schema.rel}: version {schema.version!r} is not MAJOR.MINOR.PATCH, so the latest "
                f"{key} cannot be chosen; pin a version in manifest.yaml"
            )
        by_number[tuple(int(n) for n in match.groups())] = schema.version
    return by_number[max(by_number)]


def versioned_umbrella(manifest: dict, dest_dir: Path) -> Path:
    """Write social-care.yaml into ``dest_dir`` with the manifest's ``ontology_version``.

    The release version is recorded once, in manifest.yaml. The umbrella
    deliberately declares no version of its own, so the two cannot disagree;
    one written there anyway is refused rather than silently overridden.
    """
    if not UMBRELLA.exists():
        raise BuildError(f"{UMBRELLA} not found")
    doc = yaml.safe_load(UMBRELLA.read_text())
    if "version" in doc:
        raise BuildError(
            "social-care.yaml declares a version; remove it, the release version "
            "is ontology_version in manifest.yaml"
        )
    doc["version"] = str(manifest["ontology_version"])
    dest = dest_dir / UMBRELLA.name
    dest.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    return dest


def resolved_importmap(resolved: dict[str, Schema]) -> dict[str, str]:
    """The repo import map, overridden by the manifest-pinned files, as absolute paths.

    Overriding rather than rebuilding matters: imports.json may carry entries
    the manifest does not pin (or that are only needed transitively), and
    dropping those would break the umbrella build in a way that is tedious to
    diagnose. Absolute paths let the root-level umbrella use a map whose values
    are written relative to a module directory.
    """
    importmap = json.loads(IMPORTS_JSON.read_text())
    for schema in resolved.values():
        importmap[schema.id] = schema.importmap_value
    return {k: str((MODEL_ROOT / "_" / v).resolve()) for k, v in importmap.items()}


def point_imports_at_published(path: Path, resolved: dict[str, Schema]) -> None:
    """Replace each owl:imports module IRI with its pinned, published file URL."""
    by_id = {s.id: s for s in resolved.values()}
    graph = Graph()
    graph.parse(path, format="turtle")
    for ontology, _, target in list(graph.triples((None, OWL.imports, None))):
        schema = by_id.get(str(target))
        if schema is None:
            raise BuildError(f"social-care.yaml imports {target}, which manifest.yaml does not pin")
        graph.remove((ontology, OWL.imports, target))
        graph.add((ontology, OWL.imports, URIRef(schema.published_url)))
    graph.serialize(destination=path, format="turtle")


def describe_release(path: Path, resolved: dict[str, Schema]) -> None:
    """Record the manifest.yaml pins in social-care.ttl, so the release says what it is made of.

    The release version is already there as ``pav:version`` (from the
    ``ontology_version`` written into the umbrella). This adds each pinned
    module and profile as a ``dcterms:hasPart`` of the release, with the
    version pinned::

        sc: dcterms:hasPart sc:placements, ... .
        sc:placements pav:version "2.0.0" .

    pav:version agrees with the triple each module file asserts about itself,
    so loading the release with its imports adds no conflicting statement.
    """
    graph = Graph()
    graph.parse(path, format="turtle")
    releases = list(graph.subjects(RDF.type, OWL.Ontology))
    if len(releases) != 1:
        raise BuildError(f"{path.name} declares {len(releases)} ontologies; expected exactly 1")
    release = releases[0]
    graph.bind("pav", PAV)
    for schema in resolved.values():
        part = URIRef(schema.id)
        graph.add((release, DCTERMS.hasPart, part))
        graph.add((part, PAV.version, Literal(schema.version)))
    graph.serialize(destination=path, format="turtle")


def single_ontology(graph: Graph, path: Path) -> URIRef:
    """The one owl:Ontology a published file declares."""
    ontologies = list(graph.subjects(RDF.type, OWL.Ontology))
    if len(ontologies) != 1:
        raise BuildError(f"{path.name} declares {len(ontologies)} ontologies; expected exactly 1")
    return ontologies[0]


def add_resource(graph: Graph, ontology: URIRef, role: URIRef, artifact: str, conforms_to: URIRef, media_type: str) -> None:
    """``ontology prof:hasResource [ a prof:ResourceDescriptor ; prof:hasRole role ; ... ]``."""
    descriptor = BNode()
    graph.add((ontology, PROF.hasResource, descriptor))
    graph.add((descriptor, RDF.type, PROF.ResourceDescriptor))
    graph.add((descriptor, PROF.hasRole, role))
    graph.add((descriptor, PROF.hasArtifact, URIRef(artifact)))
    graph.add((descriptor, DCTERMS.conformsTo, conforms_to))
    graph.add((descriptor, DCTERMS.format, URIRef(f"{MEDIA_TYPES}{media_type}")))


def describe_ontology(path: Path, version: str, shapes: str | None, tests: list[str]) -> None:
    """Give the ontology in ``path`` its version IRI, and link it to its shapes and tests.

    ``shapes`` is the version IRI of its shapes (also stated as
    ``sh:shapesGraph``, which tells a SHACL processor what to validate data
    described with this ontology against), and ``tests`` those of the SHACL test
    manifests exercising them, as in volunteeringdata's ontology.trig::

        p:placements owl:versionIRI <https://ns.socialcaredata.io/placements/2.0.0> ;
            sh:shapesGraph <https://shapes.socialcaredata.io/placements/2.0.0> ;
            prof:hasResource [ prof:hasRole role:constraints ; prof:hasArtifact <shapes> ; ... ],
                [ prof:hasRole role:validation ; prof:hasArtifact <tests> ; ... ] .

    Everything is published as TriG, so both are described as application/trig.
    """
    graph = Graph()
    graph.parse(path, format="turtle")
    ontology = single_ontology(graph, path)
    graph.add((ontology, OWL.versionIRI, URIRef(version_iri(str(ontology), version))))
    if shapes:
        graph.add((ontology, SH.shapesGraph, URIRef(shapes)))
        add_resource(graph, ontology, ROLE.constraints, shapes, URIRef(str(SH)), "application/trig")
    for tests_iri in tests:
        add_resource(graph, ontology, ROLE.validation, tests_iri, TEST_MANIFEST, "application/trig")
    for prefix, namespace in (("sh", SH), ("prof", PROF), ("role", ROLE)):
        graph.bind(prefix, namespace)
    graph.serialize(destination=path, format="turtle")


def describe_shapes(path: Path, ontology_path: Path, shapes: str, version: str, namespace: str) -> None:
    """Name the shapes in ``path`` in the shapes namespace, and declare them a versioned ontology.

    gen-shacl names each shape after its class (``p:PersonShape``), in the
    ontology's own namespace. They are renamed into ``<shapes>/``
    (``https://shapes.socialcaredata.io/placements/PersonShape``, written
    ``shapes:PersonShape``) wherever they occur, and so is a shape for one of
    LinkML's own classes (``linkml:AnyShape``), which every module would
    otherwise share. See the module docstring. The file then gets an
    ``owl:Ontology`` header like volunteeringdata's shapes.trig, with the title
    and licence of the ontology in ``ontology_path``::

        <https://shapes.socialcaredata.io/placements> a owl:Ontology ;
            owl:versionIRI <https://shapes.socialcaredata.io/placements/2.0.0> ;
            pav:version "2.0.0" ; dcterms:title "... - SHACL shapes" ; dcterms:license ... .

    Unlike shapes.trig, it does not ``owl:imports`` the ontology: see the
    module docstring.
    """
    graph = Graph()
    graph.parse(path, format="turtle")
    if list(graph.subjects(RDF.type, OWL.Ontology)):
        raise BuildError(f"{path.name} already declares an ontology")
    shapes_namespace = f"{shapes}/"
    renamed: dict[URIRef, URIRef] = {}
    for shape in sorted(set(graph.subjects(RDF.type, SH.NodeShape))):
        if not isinstance(shape, URIRef):
            raise BuildError(f"{path.name}: a shape is a blank node")
        # LinkML's own, e.g. linkml:AnyShape for its built-in Any class, or ours.
        prefix = LINKML if str(shape).startswith(LINKML) else namespace
        if not str(shape).startswith(prefix):
            raise BuildError(f"{path.name}: shape {shape} is not named in {namespace}")
        name = URIRef(f"{shapes_namespace}{str(shape).removeprefix(prefix)}")
        if name in renamed.values():
            raise BuildError(f"{path.name}: two shapes would both be named {name}")
        renamed[shape] = name
    for s, p, o in list(graph):
        if s in renamed or o in renamed:
            graph.remove((s, p, o))
            graph.add((renamed.get(s, s), p, renamed.get(o, o)))

    add_shapes_header(graph, ontology_path, shapes, version)
    graph.bind("shapes", shapes_namespace, replace=True)
    graph.serialize(destination=path, format="turtle")


def add_shapes_header(graph: Graph, ontology_path: Path, shapes: str, version: str) -> URIRef:
    """Declare ``shapes`` a versioned ``owl:Ontology`` in ``graph``, titled and licensed like ``ontology_path``."""
    owl = Graph()
    owl.parse(ontology_path, format="turtle")
    ontology = single_ontology(owl, ontology_path)
    node = URIRef(shapes)
    graph.add((node, RDF.type, OWL.Ontology))
    graph.add((node, OWL.versionIRI, URIRef(version_iri(shapes, version))))
    graph.add((node, PAV.version, Literal(version)))
    for title in owl.objects(ontology, DCTERMS.title):
        graph.add((node, DCTERMS.title, Literal(f"{title} - SHACL shapes")))
    for licence in owl.objects(ontology, DCTERMS.license):
        graph.add((node, DCTERMS.license, licence))
    for prefix, ns in (("shapes", SHAPES_BASE), ("owl", OWL), ("pav", PAV), ("dcterms", DCTERMS)):
        graph.bind(prefix, ns)
    return node


def release_shapes(path: Path, release_path: Path, resolved: dict[str, Schema], version: str) -> None:
    """Write social-care-shape.ttl: the release's shapes header, importing each module's shapes.

    It mirrors social-care.ttl, which this reads: for every module ``.trig``
    that ``owl:imports``, the module's ``-shape.trig`` is imported, from the
    same published location::

        <https://shapes.socialcaredata.io/> a owl:Ontology ;
            owl:versionIRI <https://shapes.socialcaredata.io/0.1.0> ;
            owl:imports <.../placements/placements-standard-shape.trig>, ... .
    """
    by_url = {s.published_url: s for s in resolved.values()}
    release = Graph()
    release.parse(release_path, format="turtle")
    graph = Graph()
    node = add_shapes_header(graph, release_path, shapes_iri(), version)
    for target in release.objects(single_ontology(release, release_path), OWL.imports):
        schema = by_url.get(str(target))
        if schema is None:
            raise BuildError(f"{release_path.name} imports {target}, which is not a published module")
        if schema.rel in SHACL_SKIP:
            raise BuildError(f"{release_path.name} imports {schema.rel}, which publishes no shapes")
        graph.add((node, OWL.imports, URIRef(schema.published_shapes_url)))
    graph.serialize(destination=path, format="turtle")


TRIG_HEADER = [
    "SPDX-License-Identifier: OGL-UK-3.0",
    "",
    "Generated from the LinkML schemas in SocialCareData/standard by",
    "build_ontology.py - do not edit.",
]


def release_members(umbrella: Path, resolved: dict[str, Schema]) -> set[Schema]:
    """The pinned schemas the release is made of: everything ``umbrella`` imports, directly or not."""
    by_id = {s.id: s for s in resolved.values()}
    members: set[Schema] = set()
    todo = list(yaml.safe_load(umbrella.read_text()).get("imports") or [])
    while todo:
        schema = by_id.get(todo.pop())
        if schema is None or schema in members:
            continue  # linkml:types and the like are not published
        members.add(schema)
        todo.extend(yaml.safe_load(schema.path.read_text()).get("imports") or [])
    return members


def trig_graphs(pb: PinnedBuild, key_of: dict[Schema, str], out_dir: Path) -> dict[Path, str]:
    """The TriG graph each ontology and shapes ``.ttl`` the build writes goes in.

    The release and everything it is made of share one ontology graph and one
    shapes graph, named by ``ontology_version``; a schema outside the release
    gets its own pair, named by its manifest key. See the module docstring.
    """
    members = release_members(pb.umbrella, pb.resolved)
    ontologies = version_iri(pb.namespace, pb.release_version)
    shapes = version_iri(shapes_iri(), pb.release_version)
    graphs = {out_dir / "social-care.ttl": ontologies, out_dir / "social-care-shape.ttl": shapes}
    for schema in pb.pinned:
        key = key_of[schema]
        base = out_dir / schema.module / schema.published_stem
        shared = schema in members
        graphs[Path(f"{base}.ttl")] = ontologies if shared else version_iri(schema.id, pb.release_version)
        if schema.rel not in SHACL_SKIP:
            graphs[Path(f"{base}-shape.ttl")] = shapes if shared else version_iri(shapes_iri(key), pb.release_version)
    return graphs


def to_named_graph(path: Path, iri: str) -> NamedGraph:
    """The triples in ``path``, in the graph ``iri``, with its ontology's title and version as comment."""
    graph = Graph()
    graph.parse(path, format="turtle")
    ontology = single_ontology(graph, path)
    title = graph.value(ontology, DCTERMS.title) or graph.value(ontology, RDFS.label) or ontology
    version = graph.value(ontology, PAV.version)
    comment = f"{title} {version}" if version else str(title)
    return NamedGraph(iri=iri, graph=graph, comment=comment)


def write_trig_copies(graphs: dict[Path, str], out_dir: Path) -> None:
    """Write ``<name>.trig`` beside each ``<name>.ttl`` in ``graphs``, in the named graph given.

    Each holds the same triples as its Turtle; run it on the canonicalised files.
    """
    for path, iri in sorted(graphs.items()):
        rel = path.relative_to(out_dir).as_posix()
        try:
            write_trig(path.with_suffix(".trig"), [to_named_graph(path, iri)], header=TRIG_HEADER)
        except TrigError as exc:
            raise BuildError(f"{rel}: {exc}") from exc


def assert_unique_published_names(resolved: dict[str, Schema]) -> None:
    """No two pinned schemas may publish to the same file once versions are stripped."""
    seen: dict[str, Schema] = {}
    for schema in resolved.values():
        other = seen.get(schema.published_rel)
        if other is not None:
            raise BuildError(
                f"{schema.rel} and {other.rel} would both be published as "
                f"{schema.published_rel}.trig"
            )
        seen[schema.published_rel] = schema


def warn_on_stale_aux(resolved: dict[str, Schema]) -> None:
    """Flag modules whose context.jsonld / csv-metadata.json describe another version.

    Those files are generated (build_contexts.py, build_csvw.py) from the schema
    imports.json points at, not from the manifest pin. When the two differ, the
    published aux files describe a different version from the published ontology.
    """
    importmap = json.loads(IMPORTS_JSON.read_text())
    for key, schema in sorted(resolved.items()):
        current = importmap.get(schema.id)
        if current is None or current == schema.importmap_value:
            continue
        aux = [n for n in ("context.jsonld", "csv-metadata.json") if (MODEL_ROOT / schema.module / n).exists()]
        if aux:
            print(
                f"warning: manifest pins {key} to {schema.rel}, but imports.json points at "
                f"{current.removeprefix('../')}.yaml, which {', '.join(aux)} "
                f"{'is' if len(aux) == 1 else 'are'} generated from",
                file=sys.stderr,
            )


def assert_unique_ontology_iris(out_dir: Path) -> None:
    """No two published files may claim the same owl:Ontology IRI.

    Two files asserting the same ontology identity merge into one
    self-contradictory graph in any reasoner or triplestore that loads the repo
    wholesale, which is exactly the failure this repo exists to avoid.
    """
    seen: dict[str, str] = {}
    for path in sorted(out_dir.rglob("*.ttl")):
        graph = Graph()
        graph.parse(path, format="turtle")
        for subject in graph.subjects(RDF.type, OWL.Ontology):
            iri = str(subject)
            rel = str(path.relative_to(out_dir))
            if iri in seen:
                raise BuildError(
                    f"{rel} and {seen[iri]} both declare ontology IRI {iri}"
                )
            seen[iri] = rel


def copy_aux(schemas: list[Schema], out_dir: Path) -> None:
    """Copy the non-generated files consumers need alongside the ontologies."""
    modules = sorted({s.module for s in schemas})
    for module in modules:
        # The module READMEs are documentation for this repo and are not published.
        for name in ("context.jsonld", "csv-metadata.json"):
            src = MODEL_ROOT / module / name
            if src.exists():  # only some modules have a CSV form
                shutil.copy2(src, out_dir / module / name)
    # manifest.yaml is not published as a file: social-care.trig carries it in RDF
    # (see describe_release).
    shutil.copy2(CONTEXT, out_dir / CONTEXT.name)
    # The ontology repo's README links to model-management.md. Being
    # overwritten on each run, this copy cannot drift from the original.
    shutil.copy2(MODEL_ROOT / "model-management.md", out_dir / "model-management.md")
    # The example records (JSON-LD and CSV) and their expectations.json, so the
    # published shapes ship with data to try them on.
    shutil.copytree(
        MODEL_ROOT / "examples",
        out_dir / "examples",
        ignore=shutil.ignore_patterns(".DS_Store"),
    )


@dataclass(frozen=True)
class PinnedBuild:
    """What every generator run works from: the pinned schemas and how to resolve them."""

    pinned: list[Schema]  # the manifest-pinned schemas, sorted by path
    resolved: dict[str, Schema]  # manifest key -> pinned schema
    importmap: Path  # the manifest-pinned import map, absolute paths
    umbrella: Path  # social-care.yaml carrying the manifest's ontology_version
    release_version: str  # the manifest's ontology_version
    namespace: str  # the manifest's namespace, e.g. https://ns.socialcaredata.io/


@contextmanager
def pinned_build() -> Generator[PinnedBuild, None, None]:
    """Resolve the manifest pins and yield what the generators need, in a temp dir.

    This is shared by build_ontology.py, build_json_schema.py and
    build_er_diagrams.py, so every published artifact is generated from the same
    schema versions, under the same names.

    Every schema - modules and umbrella alike - is resolved through the
    manifest-pinned import map, so a module importing another gets the pinned
    version rather than whatever imports.json happens to point at. The map is
    written outside src/ deliberately: Jekyll's source is src/, and it parses
    every JSON file under src/_data/ into site.data, so a generated file there
    would pollute the site build. The umbrella copy carrying the manifest's
    version is written there too; the import map's absolute paths let it
    resolve the modules from outside MODEL_ROOT.
    """
    manifest = yaml.safe_load(MANIFEST.read_text())
    schemas = load_schemas()
    resolved = resolve_pins(schemas, manifest)
    assert_unique_published_names(resolved)
    pinned = sorted(resolved.values(), key=lambda s: s.rel)

    for schema in schemas:
        if schema not in pinned:
            print(f"  {schema.rel}: skipped (version {schema.version} not pinned in manifest.yaml)")

    with tempfile.TemporaryDirectory() as tmp:
        importmap_path = Path(tmp) / "resolved-imports.json"
        importmap_path.write_text(json.dumps(resolved_importmap(resolved), indent=2))
        umbrella = versioned_umbrella(manifest, Path(tmp))
        yield PinnedBuild(
            pinned=pinned,
            resolved=resolved,
            importmap=importmap_path,
            umbrella=umbrella,
            release_version=str(manifest["ontology_version"]),
            namespace=manifest["namespace"],
        )


def build(out_dir: Path, keep_turtle: bool = False) -> list[Schema]:
    """Write the publishable tree to ``out_dir``: TriG only, unless ``keep_turtle``."""
    generated: list[Path] = []

    with pinned_build() as pb:
        pinned, resolved, importmap_path, umbrella = pb.pinned, pb.resolved, pb.importmap, pb.umbrella
        key_of = {schema: key for key, schema in resolved.items()}
        suites = test_suites()
        unknown = sorted(set(suites) - set(resolved))
        if unknown:
            raise BuildError(f"examples folder(s) {', '.join(unknown)} match no module or profile pinned in manifest.yaml")
        tests = {slug: version_iri(test_iri(slug), pb.release_version) for slug in suites}

        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)

        for schema in pinned:
            module_dir = MODEL_ROOT / schema.module
            target_dir = out_dir / schema.module
            label = f"{schema.rel} -> {schema.published_rel}"

            # Only the pinned version of each IRI is published, so every file
            # keeps the bare ontology IRI (e.g. .../placements).
            owl_dest = target_dir / f"{schema.published_stem}.ttl"
            run(
                [
                    "gen-owl",
                    "--no-mergeimports",
                    "--ontology-uri-suffix",
                    "",
                    *OWL_FLAGS,
                    "-im",
                    str(importmap_path),
                    schema.path.name,
                ],
                cwd=module_dir,
                dest=owl_dest,
            )
            generated.append(owl_dest)
            key = key_of[schema]
            has_shapes = schema.rel not in SHACL_SKIP
            shapes = version_iri(shapes_iri(key), schema.version) if has_shapes else None
            describe_ontology(owl_dest, schema.version, shapes, [tests[key]] if key in tests else [])

            if not has_shapes:
                print(f"  {label}: OWL only (core schema, see person/README.md)")
                continue

            shacl_dest = target_dir / f"{schema.published_stem}-shape.ttl"
            run(
                ["gen-shacl", *SHACL_FLAGS, "-im", str(importmap_path), schema.path.name],
                cwd=module_dir,
                dest=shacl_dest,
            )
            describe_shapes(shacl_dest, owl_dest, shapes_iri(key), schema.version, pb.namespace)
            generated.append(shacl_dest)
            print(f"  {label}: OWL + SHACL")

        # The umbrella, written to the root of the published tree.

        social_care_ttl = out_dir / "social-care.ttl"
        run(
            [
                "gen-owl",
                "--no-mergeimports",
                "--ontology-uri-suffix",
                "",
                *OWL_FLAGS,
                "-im",
                str(importmap_path),
                str(umbrella),
            ],
            cwd=MODEL_ROOT,
            dest=social_care_ttl,
        )
        point_imports_at_published(social_care_ttl, resolved)
        describe_release(social_care_ttl, resolved)
        # The release links to its shapes and to every test manifest.
        describe_ontology(
            social_care_ttl,
            pb.release_version,
            version_iri(shapes_iri(), pb.release_version),
            [tests[slug] for slug in sorted(tests)],
        )
        social_care_shape = out_dir / "social-care-shape.ttl"
        release_shapes(social_care_shape, social_care_ttl, resolved, pb.release_version)
        generated.extend([social_care_ttl, social_care_shape])
        print("  social-care.yaml: OWL + SHACL (each imports the pinned modules')")
        graphs = trig_graphs(pb, key_of, out_dir)

    skos_enums = concept_scheme_enums(pinned)
    for path in generated:
        if not path.name.endswith("-shape.ttl"):
            publish_as_skos(path, skos_enums)

    print(f"canonicalising {len(generated)} files")
    for path in generated:
        canonicalise(path)

    assert_unique_ontology_iris(out_dir)
    if set(graphs) != set(generated):
        raise BuildError(f"no TriG graph decided for {sorted(map(str, set(generated) ^ set(graphs)))}")
    print(f"writing {len(graphs)} TriG files")
    write_trig_copies(graphs, out_dir)
    if not keep_turtle:
        for path in generated:
            path.unlink()
    copy_aux(pinned, out_dir)
    warn_on_stale_aux(resolved)
    return pinned


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="directory to write the publishable ontology tree into",
    )
    parser.add_argument(
        "--keep-turtle",
        action="store_true",
        help="also keep the intermediate .ttl beside each .trig (validate_examples.py --shapes needs them)",
    )
    args = parser.parse_args()

    try:
        print(f"generating from {MODEL_ROOT.relative_to(REPO_ROOT)}")
        build(args.out.resolve(), keep_turtle=args.keep_turtle)
    except BuildError as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        return 1
    print(f"ontology tree -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
