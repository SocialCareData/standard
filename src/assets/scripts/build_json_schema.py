#!/usr/bin/env python3
"""Generate the JSON Schemas published to SocialCareData/ontology.

Like the OWL and SHACL artifacts, these are derived from the LinkML YAML under
``src/_data/model/`` with LinkML's own generator (``gen-json-schema``) and must
never be hand-edited. Run it after build_ontology.py, into the same tree::

    python src/assets/scripts/build_ontology.py    --out build/ontology
    python src/assets/scripts/build_json_schema.py --out build/ontology

It writes ``<module>/<stem>.schema.json`` next to each ``<stem>.trig``. The
schemas are exactly the ones build_ontology.py publishes (see
:func:`build_ontology.pinned_build`): only the versions pinned in
``manifest.yaml``, under their unversioned names, resolved through the same
manifest-pinned import map.

Things to keep in mind:

* **They describe LinkML's JSON form of the data, not the JSON-LD records.**
  That is what gen-json-schema produces: every class is closed
  (``additionalProperties: false``, whatever ``--not-closed`` says at the top
  level), enums are listed by their LinkML permissible-value text, and keys are
  slot names. JSON-LD examples - with ``@context``/``@id``/``@type``, and
  aliases resolved by the context - do not validate against them; the SHACL
  shapes remain the validation artifact for those.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from build_ontology import (
    MODEL_ROOT,
    REPO_ROOT,
    SHACL_SKIP,
    BuildError,
    own_tree_root,
    pinned_build,
    run,
)


def build(out_dir: Path) -> list[Path]:
    """Write one JSON Schema per pinned schema into ``out_dir``, which is not wiped."""
    written: list[Path] = []
    with pinned_build() as pb:
        for schema in pb.pinned:
            label = f"{schema.rel} -> {schema.published_rel}"
            if schema.rel in SHACL_SKIP:
                print(f"  {label}: skipped (core schema, see person/README.md)")
                continue

            dest = out_dir / schema.module / f"{schema.published_stem}.schema.json"
            root = own_tree_root(schema.path)
            top_class = ["--top-class", root] if root else []
            run(
                ["gen-json-schema", *top_class, "-im", str(pb.importmap), schema.path.name],
                cwd=MODEL_ROOT / schema.module,
                dest=dest,
            )
            try:
                doc = json.loads(dest.read_text(encoding="utf-8"))
            except ValueError as exc:
                raise BuildError(f"gen-json-schema wrote invalid JSON for {label}: {exc}") from exc
            if root is None and drop_inherited_top_class(doc):
                dest.write_text(json.dumps(doc, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
            written.append(dest)
            print(f"  {label}: JSON Schema ({f'top-level {root}' if root else 'definitions only'})")
    return written


def drop_inherited_top_class(doc: dict) -> bool:
    """Strip a top-level object the schema only has because of an import.

    gen-json-schema makes the first ``tree_root`` among *all* merged classes the
    top-level object. A schema declaring none of its own (referrals, for
    instance, which holds several record types) would otherwise publish the
    Person it imports from a profile as its own record. Removing it leaves a
    definitions-only schema, the same shape gen-json-schema gives common.yaml.
    """
    if "properties" not in doc:
        return False
    for key in ("properties", "required", "description"):
        doc.pop(key, None)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="the publishable ontology tree to add the JSON Schemas to (build_ontology.py --out)",
    )
    args = parser.parse_args()

    try:
        print(f"generating JSON Schema from {MODEL_ROOT.relative_to(REPO_ROOT)}")
        written = build(args.out.resolve())
    except BuildError as exc:
        print(f"\nerror: {exc}", file=sys.stderr)
        return 1
    print(f"{len(written)} JSON Schemas -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
