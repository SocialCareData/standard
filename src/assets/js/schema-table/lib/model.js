'use strict'

const {
  getClass,
  getEnum,
  getSlot,
  classSlotNames,
  resolveSlot,
  rangeKind,
  typeXsd,
  permissibleValues,
  enumTitle,
  expandCurie
} = require('./linkml')
const { slugify } = require('./format')

/**
 * Turns the LinkML model into the semantic rows the renderer needs:
 *   - {@link extractProperties} — the ordered property rows of a class;
 *   - {@link resolveOptions} — the section link + labels for an enum-ranged
 *     (controlled-vocabulary) property's "Options" column;
 *   - {@link resolveVocabulary} — the Code / Description rows for an enum's
 *     collapsible vocabulary table, with any parent/child hierarchy the codes
 *     imply (see {@link addHierarchy});
 *   - {@link findVocabularyEnum} — resolve a property (or enum) name to the
 *     enum whose values a vocabulary table should list.
 */

// ---------------------------------------------------------------------------
// Property extraction (class -> rows)
// ---------------------------------------------------------------------------

/**
 * Extract the property rows for a class. Cardinality comes from the slot's
 * `required` (min) and `multivalued` (max); the range decides whether the row
 * is a datatype, a link to another class, or a controlled vocabulary.
 *
 * @returns {{name,cardinality:{min,max},kind,classRef,enumName,datatype,description,options}[]}
 */
function extractProperties (model, className) {
  if (!getClass(model, className)) {
    throw new Error(`No class matching "${className}" was found.`)
  }
  return classSlotNames(model, className).map(name => {
    const slot = resolveSlot(model, className, name)
    const range = slot.range || model.default_range || 'string'
    const kind = rangeKind(model, range)
    const row = {
      name,
      // Display label for the Field name cell: a slot's `title` when set (e.g.
      // where the wire/JSON key differs from the LinkML slot name), else the
      // slot name itself.
      label: slot.title || name,
      cardinality: { min: slot.required ? 1 : 0, max: slot.multivalued ? undefined : 1 },
      kind,
      classRef: kind === 'class' ? range : undefined,
      enumName: kind === 'enum' ? range : undefined,
      datatype: kind === 'type' ? typeXsd(model, range) : undefined,
      description: slot.description || ''
    }
    if (kind === 'enum') row.options = resolveOptions(model, range)
    return row
  })
}

// ---------------------------------------------------------------------------
// Controlled-vocabulary (enum) resolution
// ---------------------------------------------------------------------------

// A page names an enum's section "<title> Taxonomy" or "<title> Vocabulary".
const SECTION_SUFFIXES = ['Taxonomy', 'Vocabulary']

/**
 * The headings an enum's section may have on a page, preferred first: the
 * title with " Taxonomy" or " Vocabulary" appended, or the title alone when it
 * already ends in either word.
 */
function sectionTitles (rawTitle) {
  if (/(taxonomy|vocabulary)$/i.test(rawTitle)) return [rawTitle]
  return SECTION_SUFFIXES.map(suffix => `${rawTitle} ${suffix}`)
}

/**
 * Resolve an enum into the pieces the "Options" column needs: the section
 * title + anchor to link to and the full list of value labels
 * (permissible-value titles). `sections` lists every heading the section may
 * have; `title` and `anchor` are the first, used when the page's headings are
 * unknown. See {@link optionsLink}.
 *
 * @returns {{title,anchor,sections:{title,anchor}[],labels:string[]}}
 */
function resolveOptions (model, enumName) {
  const sections = sectionTitles(enumTitle(model, enumName)).map(title => ({ title, anchor: slugify(title) }))
  return {
    ...sections[0],
    sections,
    labels: permissibleValues(model, enumName).map(pv => pv.title)
  }
}

/**
 * The section an "Options" cell links to: the first of `options.sections`
 * whose anchor is on the page, or the preferred one when the page's anchors
 * are unknown (`availableAnchors` undefined). Null when the page has none.
 */
function optionsLink (options, availableAnchors) {
  if (!availableAnchors) return options.sections[0]
  return options.sections.find(s => availableAnchors.has(s.anchor)) || null
}

// ---------------------------------------------------------------------------
// Vocabulary hierarchy (inferred from dot-notation codes)
// ---------------------------------------------------------------------------

// LinkML has no way to declare that one permissible value is a narrower term of
// another, but the codes themselves say so: `SEND.SpLD` is a sub-type of
// `SEND`, `accommodation-status.refuge` of `accommodation-status`. So the
// hierarchy is read back off the codes, treating `.` as the separator.
const CODE_SEPARATOR = '.'

/**
 * The nearest ancestor of `code` that is itself a code in `codes`: the longest
 * dot-separated prefix present in the vocabulary, or null when there is none.
 *
 * Only prefixes that really exist as permissible values count, so a dotted code
 * whose parent was never declared (e.g. `CA.nutrition` with no `CA`) stays a
 * top-level term rather than being nested under a phantom parent.
 */
function nearestAncestor (code, codes) {
  const parts = String(code).split(CODE_SEPARATOR)
  for (let i = parts.length - 1; i > 0; i--) {
    const candidate = parts.slice(0, i).join(CODE_SEPARATOR)
    if (codes.has(candidate)) return candidate
  }
  return null
}

/**
 * Annotate concepts with the hierarchy their codes imply and order them as a
 * tree: each concept gains `parent` (the code of its nearest declared ancestor,
 * or null), `depth` (0 for a top-level term) and `hasChildren`.
 *
 * Ordering is depth-first and stable: top-level terms keep their declaration
 * order, and every descendant follows its parent — so a child declared away
 * from its parent still renders beneath it. A flat vocabulary (no code is a
 * prefix of another) comes back annotated but otherwise untouched.
 *
 * @returns {{code,label,description,parent:?string,depth:number,hasChildren:boolean}[]}
 */
function addHierarchy (concepts) {
  const codes = new Set(concepts.map(c => c.code))
  // Children by parent code, in declaration order; null keys the roots.
  const childrenOf = new Map()
  concepts.forEach(concept => {
    const parent = nearestAncestor(concept.code, codes)
    const siblings = childrenOf.get(parent) || []
    siblings.push({ ...concept, parent })
    childrenOf.set(parent, siblings)
  })

  const ordered = []
  const visit = (concept, depth) => {
    const children = childrenOf.get(concept.code) || []
    ordered.push({ ...concept, depth, hasChildren: children.length > 0 })
    children.forEach(child => visit(child, depth + 1))
  }
  ;(childrenOf.get(null) || []).forEach(root => visit(root, 0))
  return ordered
}

/** Whether any concept in a resolved vocabulary sits below a parent term. */
function isHierarchical (concepts) {
  return concepts.some(c => c.depth > 0)
}

/**
 * Resolve an enum into the rows a vocabulary table needs: one
 * `{ code, id, label, description }` per permissible value, in declaration
 * order. The code is the value's name (its key — the SKOS-style notation used
 * in data, e.g. `1`, `usual`, `MTH`); the id is its `meaning` as written in the
 * model, a CURIE such as `pu:WithinFiveDays` (empty when it has none); the
 * label is its `title`; the description its definition.
 *
 * Each row also carries the hierarchy its code implies — `parent`, `depth` and
 * `hasChildren` — so the renderer can indent narrower terms under broader ones.
 * See {@link addHierarchy}.
 *
 * @returns {{concepts:{code,id,label,description,parent,depth,hasChildren}[]}}
 */
function resolveVocabulary (model, enumName) {
  return {
    concepts: addHierarchy(permissibleValues(model, enumName).map(pv => ({
      code: pv.name,
      id: pv.meaning || '',
      label: pv.title,
      description: pv.description || ''
    })))
  }
}

/**
 * The namespace a vocabulary's values share: `{ prefix, namespace }` when every
 * value's `meaning` is a CURIE with the same prefix and the model declares that
 * prefix (`pu` -> `https://ns.socialcaredata.io/PlacementUrgency/`), else null.
 */
function vocabularyNamespace (model, concepts) {
  const prefixes = new Set(concepts.map(c => {
    const m = /^([A-Za-z_][\w.-]*):(?!\/\/)/.exec(c.id || '')
    return m ? m[1] : null
  }))
  if (prefixes.size !== 1 || prefixes.has(null)) return null
  const [prefix] = prefixes
  const declared = (model.prefixes || {})[prefix]
  const namespace = typeof declared === 'string' ? declared : declared && declared.prefix_reference
  return namespace ? { prefix, namespace } : null
}

/**
 * The IRI of a vocabulary (its SKOS concept scheme): the enum's `enum_uri`, or
 * LinkML's default `<default_prefix>:<EnumName>`, expanded with the model's
 * prefixes (`pl:PlacementUrgency` ->
 * `https://ns.socialcaredata.io/PlacementUrgency`). Null when it does not
 * expand to an http(s) IRI.
 */
function vocabularyIri (model, enumName) {
  const en = getEnum(model, enumName)
  if (!en) return null
  const curie = en.enum_uri || (model.default_prefix ? `${model.default_prefix}:${enumName}` : null)
  const iri = curie ? expandCurie(model, curie) : null
  return typeof iri === 'string' && /^https?:\/\//.test(iri) ? iri : null
}

/**
 * Resolve an entity name to the enum a vocabulary table should list: either a
 * property (slot) name whose range is an enum, or an enum name directly.
 * Returns the enum name, or null when neither applies.
 */
function findVocabularyEnum (model, entity) {
  const slot = getSlot(model, entity)
  if (slot && rangeKind(model, slot.range) === 'enum') return slot.range
  if (getEnum(model, entity)) return entity
  return null
}

module.exports = {
  extractProperties,
  resolveOptions,
  optionsLink,
  resolveVocabulary,
  vocabularyNamespace,
  vocabularyIri,
  findVocabularyEnum,
  addHierarchy,
  isHierarchical,
  nearestAncestor,
  CODE_SEPARATOR
}
