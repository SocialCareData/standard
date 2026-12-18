'use strict'

const { datatypeLabel, cardinality } = require('./format')
const { optionsLink } = require('./model')

const COLUMNS = ['Field name', 'Cardinality', 'Data Type', 'Description', 'Options']
const VOCAB_COLUMNS = ['Code', 'Label', 'Definition']
// The one vocabulary column that can be dropped: where a permissible value's
// `title` is mechanically derived from its key (`SEND.SpLD` -> "SEND SpLD") the
// Label column is noise, so a table can be rendered without it.
const VOCAB_LABEL_COLUMN = 'Label'

// Where a permissible value's key is itself the readable label (`Today`,
// `< 5 days`) rather than a code, the key column is headed "Label" instead.
const VOCAB_CODE_AS_LABEL_COLUMNS = ['Label', 'Definition']

// The optional leading column: each value's identifier, its `meaning` CURIE
// (`pu:WithinFiveDays`).
const VOCAB_ID_COLUMN = 'ID'

/**
 * The vocabulary columns to render; `showLabel: false` drops "Label",
 * `codeAsLabel: true` drops it too and heads the Code column "Label", and
 * `showId: true` adds a leading "ID" column.
 */
function vocabularyColumns (showLabel = true, codeAsLabel = false, showId = false) {
  const columns = codeAsLabel
    ? VOCAB_CODE_AS_LABEL_COLUMNS
    : showLabel ? VOCAB_COLUMNS : VOCAB_COLUMNS.filter(c => c !== VOCAB_LABEL_COLUMN)
  return showId ? [VOCAB_ID_COLUMN, ...columns] : columns
}

/** The "ID" cell of a vocabulary row: its id in a code span, or empty. */
function vocabularyIdCell (concept) {
  return concept.id ? `\`${escapeCell(concept.id)}\`` : ''
}

/** Make a value safe to place inside a Markdown table cell. */
function escapeCell (text) {
  return String(text == null ? '' : text)
    .replace(/\r?\n+/g, ' ')
    .replace(/\s+/g, ' ')
    .replace(/\|/g, '\\|')
    .trim()
}

/**
 * Make a value safe to place inside inline HTML within a Markdown table cell
 * (used by the diff table). Whitespace (including newlines) is collapsed so
 * multi-line descriptions sit on one line, and `|` is encoded so cell text can
 * never break the surrounding pipe table.
 */
function escapeHtml (text) {
  return String(text == null ? '' : text)
    .replace(/\s+/g, ' ')
    .trim()
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/\|/g, '&#124;')
}

/**
 * The "Data Type" cell. A property typed by another class becomes a link to
 * that class's section; a controlled vocabulary (enum range) is "Categorical";
 * otherwise the datatype label.
 */
function dataTypeCell (row) {
  if (row.classRef) return `[${row.classRef}](#${row.classRef.toLowerCase()})`
  if (row.enumName) return 'Categorical'
  if (row.datatype) return datatypeLabel(row.datatype)
  return ''
}

// Default number of example values previewed in the Options column.
const DEFAULT_OPTIONS_LIMIT = 3

// The values a boolean property's Options cell lists when `explainBoolean` is
// on, so non-technical readers see "Yes, No" rather than having to know what
// "Boolean" means.
const BOOLEAN_OPTIONS = ['Yes', 'No']

/** Whether a property row is a plain boolean (not a class or enum range). */
function isBooleanRow (row) {
  return !row.classRef && !row.enumName && !!row.datatype &&
    datatypeLabel(row.datatype) === 'Boolean'
}

/**
 * Normalise an options-preview limit to a positive integer or Infinity.
 * Accepts a number, a numeric string, or the string `'all'` (→ Infinity).
 * Anything invalid falls back to {@link DEFAULT_OPTIONS_LIMIT}.
 */
function normalizeOptionsLimit (limit) {
  if (limit === 'all' || limit === Infinity) return Infinity
  const n = typeof limit === 'number' ? limit : parseInt(String(limit), 10)
  return Number.isInteger(n) && n > 0 ? n : DEFAULT_OPTIONS_LIMIT
}

/**
 * The "Options" cell for a controlled vocabulary. When the taxonomy has its own
 * section on the page (its anchor is in `availableAnchors`) the cell links to
 * that section and previews up to `optionsLimit` example labels (default 3;
 * `'all'`/`Infinity` shows every value with no ellipsis) — otherwise there is
 * nothing to link to, so it lists every possible value instead.
 *
 * `availableAnchors` of `null`/`undefined` means "page context unknown" (e.g.
 * the CLI), in which case the link is always emitted.
 *
 * With `explainBoolean`, a boolean property (which has no vocabulary) lists
 * {@link BOOLEAN_OPTIONS} ("Yes, No") instead of leaving the cell empty.
 */
function optionsCell (row, availableAnchors, optionsLimit = DEFAULT_OPTIONS_LIMIT, explainBoolean = false) {
  if (!row.options) return explainBoolean && isBooleanRow(row) ? BOOLEAN_OPTIONS.join(', ') : ''
  const { labels } = row.options
  const link = optionsLink(row.options, availableAnchors)
  if (link) {
    const limit = normalizeOptionsLimit(optionsLimit)
    const examples = labels.slice(0, limit)
    const tail = labels.length > examples.length ? ' …' : ''
    return `[${link.title}](#${link.anchor}): ${examples.join(', ')}${tail}`
  }
  return labels.join(', ')
}

/** Convert a semantic property row into escaped display cells. */
function toViewRow (row, availableAnchors, optionsLimit, explainBoolean = false) {
  return [
    `\`${escapeCell(row.label || row.name)}\``,
    escapeCell(cardinality(row.cardinality.min, row.cardinality.max)),
    escapeCell(dataTypeCell(row)),
    escapeCell(row.description),
    escapeCell(optionsCell(row, availableAnchors, optionsLimit, explainBoolean))
  ]
}

/** Render an array of cell-arrays as a GitHub/kramdown Markdown table. */
function renderMarkdown (viewRows) {
  const lines = [
    `| ${COLUMNS.join(' | ')} |`,
    `| ${COLUMNS.map(() => '---').join(' | ')} |`,
    ...viewRows.map(cells => `| ${cells.join(' | ')} |`)
  ]
  return lines.join('\n')
}

/**
 * Build the full Markdown property table for a class's rows.
 *
 * @param {Set<string>} [availableAnchors] Section anchors present on the target
 *   page; controls whether the Options column links to a taxonomy section or
 *   lists its values inline. See {@link optionsCell}.
 * @param {number|string} [optionsLimit] How many example values the Options
 *   column previews (default 3; `'all'` shows every value). See {@link optionsCell}.
 * @param {boolean} [explainBoolean=false] List "Yes, No" in the Options column
 *   of boolean properties. See {@link optionsCell}.
 */
function renderTable (rows, availableAnchors, optionsLimit, explainBoolean = false) {
  return renderMarkdown(rows.map(row => toViewRow(row, availableAnchors, optionsLimit, explainBoolean)))
}

// A hierarchical vocabulary indents each level by four non-breaking spaces and
// marks a narrower term with a branch glyph, so `SEND.SpLD` reads as sitting
// under `SEND`. Entities (rather than plain spaces) are used because Markdown
// collapses leading whitespace inside a table cell.
const HIERARCHY_INDENT = '&nbsp;&nbsp;&nbsp;&nbsp;'
const HIERARCHY_BRANCH = '└─'

/** Whether any concept sits below a parent term (see model.addHierarchy). */
function hasHierarchy (concepts) {
  return concepts.some(c => c && c.depth > 0)
}

/**
 * The "Code" cell of a vocabulary row. In a flat vocabulary it is just the code
 * in a code span. In a hierarchical one, top-level terms are bolded and
 * narrower terms are indented one level per {@link HIERARCHY_INDENT} and
 * prefixed with {@link HIERARCHY_BRANCH}.
 */
function vocabularyCodeCell (concept, hierarchical) {
  const code = `\`${escapeCell(concept.code)}\``
  if (!hierarchical) return code
  const depth = Number.isInteger(concept.depth) ? concept.depth : 0
  if (depth === 0) return `**${code}**`
  return `${HIERARCHY_INDENT.repeat(depth)}${HIERARCHY_BRANCH} ${code}`
}

/**
 * Render an enum's permissible values as a "Code" / "Label" / "Definition"
 * Markdown table. By default it is wrapped in a collapsible <details>/<summary>
 * element; pass `{ collapsible: false }` to emit just the table, and
 * `{ showLabel: false }` to drop the Label column (Code / Definition only), or
 * `{ codeAsLabel: true }` to drop it and head the Code column "Label" (Label /
 * Definition), for vocabularies whose keys are the labels themselves.
 * `{ showId: true }` adds a leading "ID" column with each value's id (its
 * `meaning` CURIE, e.g. `pu:WithinFiveDays`).
 *
 * When the codes imply a hierarchy (`SEND` / `SEND.SpLD`), the Code column
 * shows it: broader terms in bold, narrower ones indented beneath their parent.
 * A flat vocabulary renders exactly as before.
 *
 * The blank line after <summary> and before </details> is required so kramdown
 * parses the enclosed Markdown table into a real HTML <table>; the trailing
 * `{: .table-bordered}` IAL styles it to match the other vocabulary tables.
 */
function renderVocabularyTable (concepts, { collapsible = true, showLabel = true, codeAsLabel = false, showId = false } = {}) {
  const hierarchical = hasHierarchy(concepts)
  const columns = vocabularyColumns(showLabel, codeAsLabel, showId)
  const body = [
    `| ${columns.join(' | ')} |`,
    `| ${columns.map(() => ':---').join(' | ')} |`,
    ...concepts.map(c => {
      const cells = showId ? [vocabularyIdCell(c)] : []
      cells.push(vocabularyCodeCell(c, hierarchical))
      if (showLabel && !codeAsLabel) cells.push(escapeCell(c.label))
      cells.push(escapeCell(c.description))
      return `| ${cells.join(' | ')} |`
    })
  ].join('\n')

  if (!collapsible) return `${body}\n{: .table-bordered}`

  return [
    '<details>',
    '<summary markdown="span">See vocabulary</summary>',
    '',
    body,
    '{: .table-bordered}',
    '',
    '</details>'
  ].join('\n')
}

/**
 * The block naming a vocabulary's prefix and namespace above its table, as a
 * small definition list (styled by `.vocabulary-namespace`). The namespace is
 * shown as text and links to `href`, the vocabulary's own IRI, which is what
 * the IRI service describes (default: the namespace itself). `markdown="0"` stops
 * kramdown (`parse_block_html: true`) from parsing its contents as Markdown. The namespace
 * links to itself, so readers can open the published vocabulary.
 */
function renderVocabularyNamespace ({ prefix, namespace, href = namespace }) {
  const ns = escapeHtml(namespace)
  return [
    '<dl class="vocabulary-namespace" markdown="0">',
    `  <dt>Prefix</dt><dd><code>${escapeHtml(prefix)}:</code></dd>`,
    `  <dt>Namespace</dt><dd><a href="${escapeHtml(href)}"><code>${ns}</code></a></dd>`,
    '</dl>'
  ].join('\n')
}

module.exports = {
  renderTable,
  renderVocabularyTable,
  renderVocabularyNamespace,
  hasHierarchy,
  vocabularyCodeCell,
  vocabularyIdCell,
  HIERARCHY_INDENT,
  HIERARCHY_BRANCH,
  renderMarkdown,
  toViewRow,
  dataTypeCell,
  optionsCell,
  isBooleanRow,
  normalizeOptionsLimit,
  DEFAULT_OPTIONS_LIMIT,
  BOOLEAN_OPTIONS,
  escapeCell,
  escapeHtml,
  vocabularyColumns,
  COLUMNS,
  VOCAB_COLUMNS,
  VOCAB_LABEL_COLUMN,
  VOCAB_ID_COLUMN
}
