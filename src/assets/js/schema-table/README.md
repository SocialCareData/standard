# schema-table

Generate a Markdown table from a [LinkML](https://linkml.io/) data model. The
tool inspects the second argument and produces one of two tables:

- **Class table** — when the argument names a **class**, a table of that class's
  properties (slots).
- **Vocabulary table** — when the argument names a **property** (a slot whose
  range is an enum) or an **enum**, a **Code** / **Label** / **Definition** table
  wrapped in a collapsible `<details>`/`<summary>` element. Where the codes use
  dot notation (`SEND` / `SEND.SpLD`) the table shows the
  [hierarchy](#hierarchy-inferred-from-the-codes) they imply.

## Imports

A model's `imports:` are resolved and merged before rendering, so a table can be
generated from a schema that inherits its slots, enums and sub-entity classes
from a shared core. The importing schema's own definitions override imported ones
of the same name — which is what lets the Person profiles (e.g.
`person-subject-of-care.yaml`, which imports the Person core and redefines only
`Person`) render complete tables with the profile's cardinalities. An import
reached twice (a diamond: `mais.yaml` imports `common` directly *and* through
`person`) is merged once, at its first occurrence, so a profile's override is
never clobbered by a sibling branch re-importing the same base.

### Resolving an import by its ontology id

An import written as a schema id IRI (`https://ns.socialcaredata.io/common`)
is resolved to a local file through an `imports.json` importmap, mirroring
LinkML's own `--importmap` / `-im`. The map is looked for **in the schema's own
directory and in every ancestor up to the repository root**, because a modular
model keeps one map beside the module folders rather than a copy per module:

```
src/_data/model/imports.json          <- one map for the whole tree
src/_data/model/common/common.yaml
src/_data/model/person/person-standard.yaml
```

Maps found nearer the schema override ones found further up, id by id, so a
module can pin a single import without hiding the rest of the shared map.

**Paths in the map are relative to the importing schema, not to the map itself.**
This is what LinkML does, which is why the entries read `../<module>/<file>` and
why the generators are run from the module's own directory (`cd person &&
gen-owl -im ../imports.json person-standard.yaml`). It follows that every module
directory must sit exactly one level below the map. Resolving map paths any other
way would let this tool find an import that `gen-owl` cannot, so the rendered
docs and the published OWL/SHACL would quietly disagree about what the model
contains.

LinkML's own modules (`linkml:types`, `linkml:mappings`, …) are not local files
and are skipped silently.

### When an import cannot be resolved

Any other import that does not resolve to a file is an **error**. It is not
skipped, because dropping one quietly removes every class, slot and enum that
schema contributes: the entity is then reported as "not found", or — harder to
notice — a slot ranged on one of its classes renders with a blank Data Type cell
instead of a link.

```
schema-table: Unresolved import "https://ns.socialcaredata.io/common" in
…/person-standard.yaml: no "imports.json" entry for it was found in …/person or
any directory up to …/standard.
```

The Jekyll plugin catches this per `{% schema_table %}` tag, so the build still
completes: the affected table is replaced with an inline error note naming the
cause (`src/_plugins/schema_table.rb`).

## Mixins

A class's `is_a:` and `mixins:` are resolved, so slots a class inherits appear in
its table rather than going missing. Inherited slots are listed **first** — the
`is_a:` parent's, then each mixin's in the order they are declared, each parent's
own parents resolved first — followed by the class's declared `slots:` and inline
`attributes:`. A slot reached more than once
(via two mixins, or via a mixin and the class itself) is listed once, at its
first position. This matches what `gen-shacl` / `gen-owl` do, and it means a
model can factor shared slots into a mixin (e.g. the assessments-and-plans
`FoundationalInformation`) instead of repeating them on every class, or
specialise an imported class with `is_a:` (e.g. the assessments-and-plans
`CareAssessmentQuestion`, which narrows the common `AssessmentQuestion`).

`slot_usage` / `attributes` overrides are applied most-specific-last: the global
slot first, then each parent's override, then the class's own — so a class can
narrow a slot it inherits.

## Class table

Describes a class's slots, in declared order (inherited slots first — see
[Mixins](#mixins)). Five columns:

| Column | Source (LinkML) |
| --- | --- |
| **Field name** | the slot's `title` when set, else the slot name (a `title` lets the displayed key differ from the internal slot name — e.g. two slots shown under the same key that map to distinct enums) |
| **Cardinality** | `min..max` where min = `required ? 1 : 0`, max = `multivalued ? * : 1` |
| **Data Type** | for a type-ranged slot, a friendly label (`String` / `Date` / `Boolean` / `Integer` / `Decimal`, resolved via the type's `xsd` uri); `Categorical` when the range is an enum; a link to another class when the range is a class |
| **Description** | the slot's `description` |
| **Options** | for an enum-ranged slot, a link to the taxonomy section plus a preview of example labels (default 3) — **but** if that section is not present on the page being rendered, every possible value is listed inline (no dangling link) |

The Options column is page-aware: the Jekyll plugin passes the page's headings
to the generator (`--page-headings`), and a taxonomy is only linked when the
page actually has a matching section (the enum's `title` + " Taxonomy" →
e.g. `#specific-communication-requirement-taxonomy`). From the command line no headings are
supplied, so every taxonomy is linked.

**How many previews:** the number of example values shown in the Options column
is configurable (default `3`). Pass an integer, or `all` to show every value
with no trailing ellipsis:

- CLI: `--options-limit <n|all>` (e.g. `--options-limit 5`, `--options-limit all`).
- Jekyll tag: an optional third argument, e.g.
  `{% schema_table page.data_model Person all %}` or
  `{% schema_table page.data_model Person 5 %}`.

An unlinked Options cell (no matching section on the page) always lists every
value, regardless of this setting.

## Vocabulary table

Describes an enum's permissible values, in declared order. Three columns, inside
a collapsible `<details>` element:

| Column | Source (LinkML) |
| --- | --- |
| **Code** | the permissible value's **name** (its key) — the SKOS-style notation used as the value in data, e.g. `1`, `usual`, `MTH` |
| **Label** | the permissible value's `title` (omit this column with `no-label`) |
| **Definition** | the permissible value's `description` |

An optional leading **ID** column (see below) shows each permissible value's
`meaning`, as a CURIE.

So the code lives in the schema itself: set each permissible value's key to the
data code, its `title` to the human label, and (optionally) its `meaning` to the
concept IRI. The taxonomy section title/anchor comes from the enum's `title`; the
value labels shown in the Options column come from each permissible value's
`title`.

### Hierarchy (inferred from the codes)

LinkML has no way to say that one permissible enum value is a narrower term of
another, so the hierarchy is read back off the codes themselves, using `.` as
the separator: `SEND.SpLD` is a sub-type of `SEND`, `accommodation-status.refuge`
of `accommodation-status`. When a vocabulary nests, the Code column shows it —
broader terms in **bold**, narrower ones indented one level (four `&nbsp;`) and
prefixed with `└─`:

| Code | Label | Definition |
| :--- | :--- | :--- |
| **`SEND`** | SEND | Observed special educational needs and disabilities, via DfE codes |
| &nbsp;&nbsp;&nbsp;&nbsp;└─ `SEND.SpLD` | SEND SpLD | Specific learning Difficulty: … |
| **`NEET`** | NEET | Not in Education, Employment, or Training |

Nesting to any depth works (`a` → `a.b` → `a.b.c`). Two rules keep it
predictable:

- A dotted code is only nested when its parent is **itself a permissible value**
  of the same enum. A code such as `CA.nutrition` in an enum with no `CA` value
  stays a top-level term rather than being nested under a parent that does not
  exist — so a vocabulary that merely uses dots as a naming convention renders
  flat, exactly as before.
- Rows are ordered depth-first: top-level terms keep their declaration order and
  every narrower term follows its parent, so a child declared away from its
  parent still renders beneath it.

Nothing extra is needed in the model — just name the permissible values
accordingly. Vocabulary **diff** tables show the same hierarchy; the indentation
is display-only, so a term moving level (because its parent was added or removed)
is not reported as a changed code.

**Collapsible wrapper:** by default the table is wrapped in a `<details>` /
`<summary>` element. To render just the table instead:

- CLI: `--no-collapse` (alias `--expanded`).
- Jekyll tag: an `expanded` (or `no-collapse`) modifier, e.g.
  `{% schema_table page.data_model genderCode expanded %}`.

**Dropping the Label column:** where each permissible value's `title` only
restates its key (`SEND.SpLD` → "SEND SpLD"), the Label column is noise. Render
**Code** / **Definition** only:

- CLI: `--no-label` (alias `--no-labels`).
- Jekyll tag: a `no-label` (or `no-labels`) modifier, e.g.
  `{% schema_table page.data_model ObservationType no-label %}`.
- Same modifier on the diff tag: `{% schema_table_diff current previous outOfLAReason no-label %}`.

Only the Label column can be dropped — Code and Definition are always shown, and
a class property table is unaffected. In a vocabulary **diff**, dropping Label
also drops any label-only change from the comparison, since that column is no
longer displayed.

**Adding an ID column:** a vocabulary table can lead with an **ID** column, each
permissible value's identifier: its `meaning` as written in the model, a CURIE
such as `pu:WithinFiveDays`. A value without a `meaning` gets an empty cell. Off
by default:

- CLI: `--id`.
- Jekyll tag: an `id` (or `show-id`) modifier, e.g.
  `{% schema_table page.data_model neededBy expanded code-as-label id %}`.

Class property tables and vocabulary diff tables are unaffected.

**Showing the prefix and namespace:** a vocabulary table can be preceded by the
prefix its values' `meaning`s share and the namespace the model declares for it.
The namespace links to the vocabulary's own IRI, its `enum_uri` expanded (or
`<default_prefix>:<EnumName>` when it has none), since that is the resource the
IRI service describes:

```html
<dl class="vocabulary-namespace" markdown="0">
  <dt>Prefix</dt><dd><code>pu:</code></dd>
  <dt>Namespace</dt><dd><a href="https://ns.socialcaredata.io/PlacementUrgency"><code>https://ns.socialcaredata.io/PlacementUrgency/</code></a></dd>
</dl>
```

Nothing is added when the values don't all use one declared prefix. Off by
default:

- CLI: `--namespace`.
- Jekyll tag: a `namespace` (or `show-namespace`) modifier, e.g.
  `{% schema_table page.data_model neededBy expanded code-as-label id namespace %}`.

**Explaining booleans:** for audiences who may not know what "Boolean" means, a
class property table can list **Yes, No** in the Options column of every boolean
property (off by default):

- CLI: `--explain-boolean`.
- Jekyll tag: an `explain-boolean` (or `yes-no`) modifier, e.g.
  `{% schema_table page.data_model Placement explain-boolean %}`.
- Same modifier on the diff tag: `{% schema_table_diff current previous Placement explain-boolean %}`.

Vocabulary tables are unaffected.

Tag modifiers after `<entity>` are order-independent: mix the options-limit, the
collapse control, the label control and `explain-boolean` freely, e.g.
`{% schema_table page.data_model genderCode all expanded no-label %}`.

## Diff table

With `--previous <file>`, the tool compares the current model against a previous
one and emits a Markdown table whose cell contents carry inline HTML for the diff
colours:

- **added** — a property/enum value present only in the current model → green text.
- **removed** — present only in the previous model → red, struck-through text.
- **changed** — a cell whose value differs → old value struck through beside the
  new (`<del class="diff-old">…</del> <ins class="diff-new">…</ins>`).

Properties are matched by name and enum values by code; ordering follows the
current version, with removed entries slotted back in after their previous
predecessor. Class and vocabulary entities are resolved exactly as for the plain
tables. Because it is a Markdown table, kramdown builds the `<table>` (styled
like the plain tables) — but Markdown cannot class a `<td>`/`<tr>`, so only the
text is coloured, not the cell background. In a page use the
`{% schema_table_diff %}` tag (see `src/_plugins/schema_table_diff.rb`):

```liquid
{% schema_table_diff current.yaml previous.yaml PlacementAvailability %}
```

## Usage in a page (Jekyll)

The `{% schema_table %}` Liquid tag (see `src/_plugins/schema_table.rb`) renders
the table at build time, so it ends up as a real `<table>` in the compiled site
and is indexed by Pagefind. Place the tag on its own line:

```liquid
{% schema_table src/_data/model/placements/placements-standard.yaml PlacementAvailability %}
{% schema_table src/_data/model/placements/placements-standard.yaml communicationNeeds %}
```

Arguments: the LinkML YAML path (relative to the project root) and either a
class name (class table) or a controlled-vocabulary property/enum name
(vocabulary table).

## Usage from the command line

```bash
node src/assets/js/schema-table/index.js src/_data/model/placements/placements-standard.yaml PlacementAvailability
node src/assets/js/schema-table/index.js src/_data/model/placements/placements-standard.yaml communicationNeeds
# diff two versions:
node src/assets/js/schema-table/index.js src/_data/model/placements/placements-standard.yaml RiskAssessment \
  --previous src/_data/model/placements/placements-standard-v1.yaml
```

## Layout

```
lib/
  linkml.js    load the YAML model; class/slot/enum lookups, range classification, type->xsd
  format.js    pure formatters: slugs, cardinality, datatype labels
  model.js     model -> property rows; Options + vocabulary (concept) resolution,
               incl. the hierarchy dot-notation codes imply
  table.js     rows -> Markdown property table; concepts -> vocabulary table
  diff.js      diff two model versions -> HTML property/vocabulary diff table
  generate.js  orchestration (load model, classify entity, render)
index.js       CLI entry point
test/          node:test unit + integration suites
```

## Tests

```bash
cd src/assets/js/schema-table
npm install
npm test
```

`node_modules` is not checked in. The project's Docker image already has the
dependency installed (`NODE_PATH=/opt/schema-table/node_modules`), so the suite
can also be run without a local install:

```bash
docker compose run --rm -w /dist/src/assets/js/schema-table build node --test
```

`test/imports.test.js` builds throwaway schema trees on disk to cover importmap
discovery and multi-level resolution; the other suites parse inline YAML.
