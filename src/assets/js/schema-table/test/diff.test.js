'use strict'

const { test } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')

const { loadModel } = require('../lib/linkml')
const { diffClassProperties, diffVocabulary, renderDiffTable, renderDiffVocabularyTable } = require('../lib/diff')
const { generateDiffTable } = require('../lib/generate')

const REPO_ROOT = path.resolve(__dirname, '..', '..', '..', '..', '..')
const CURRENT = 'src/_data/model/placements/placements-standard.yaml'
const PREVIOUS = 'src/_data/model/placements/placements-standard-v1.yaml'

// Two hand-built versions of one class exercising every row status.
const CUR = loadModel(`
name: cur
default_range: string
classes:
  Thing: { slots: [a, b, c, d] }
  OnlyNew: { slots: [x] }
slots:
  a: { range: string, required: true, description: alpha }
  b: { range: string, description: bravo NEW }
  c: { range: string, description: charlie }
  d: { range: string, description: delta }
  x: { range: string, description: xray }
enums:
  Vocab:
    title: Vocab
    permissible_values:
      Keep: { title: Keep, description: kept }
      Edit: { title: Edit, description: new text }
      Fresh: { title: Fresh, description: brand new }
`)

const PREV = loadModel(`
name: prev
default_range: string
classes:
  Thing: { slots: [a, b, d, e] }
  OnlyOld: { slots: [y] }
slots:
  a: { range: string, required: true, description: alpha }
  b: { range: string, description: bravo OLD }
  d: { range: string, description: delta }
  e: { range: string, description: echo }
  y: { range: string, description: yankee }
enums:
  Vocab:
    title: Vocab
    permissible_values:
      Keep: { title: Keep, description: kept }
      Edit: { title: Edit, description: old text }
      Gone: { title: Gone, description: removed value }
`)

test('diffClassProperties: statuses and unified order', () => {
  const { classStatus, rows } = diffClassProperties(CUR, PREV, 'Thing')
  assert.equal(classStatus, 'present')
  // e (removed) is re-inserted after its surviving predecessor d.
  assert.deepEqual(rows.map(r => [r.key, r.status]), [
    ['a', 'unchanged'],
    ['b', 'changed'],
    ['c', 'added'],
    ['d', 'unchanged'],
    ['e', 'removed']
  ])
})

test('diffClassProperties: explainBoolean lists Yes, No for boolean properties', () => {
  const cur = loadModel(`
name: cur
classes:
  T: { slots: [flag, note] }
slots:
  flag: { range: boolean }
  note: { range: string }
`)
  const prev = loadModel(`
name: prev
classes:
  T: { slots: [flag, note] }
slots:
  flag: { range: string }
  note: { range: string }
`)
  const optionsOf = (rows, key) => rows.find(r => r.key === key).cells[4]
  const plain = diffClassProperties(cur, prev, 'T').rows
  assert.equal(optionsOf(plain, 'flag').html, '')

  const explained = diffClassProperties(cur, prev, 'T', null, undefined, true).rows
  const flag = optionsOf(explained, 'flag')
  // string -> boolean, so the options appear as a change.
  assert.equal(flag.changed, true)
  assert.match(flag.html, /Yes, No/)
  assert.equal(optionsOf(explained, 'note').html, '')
})

test('diffClassProperties: a changed cell carries old + new html', () => {
  const { rows } = diffClassProperties(CUR, PREV, 'Thing')
  const b = rows.find(r => r.key === 'b')
  const descCell = b.cells[3] // Description column
  assert.equal(descCell.changed, true)
  assert.match(descCell.html, /bravo NEW/)
  assert.match(descCell.oldHtml, /bravo OLD/)
  // unchanged cells on the same row are not flagged
  assert.equal(b.cells[0].changed, false)
})

test('escapeHtml encodes pipes so cell text cannot break the pipe table', () => {
  const PIPES = loadModel(`
name: pipes
default_range: string
classes:
  T: { slots: [p] }
slots:
  p: { range: string, description: "a | b | c" }
`)
  const html = renderDiffTable(diffClassProperties(PIPES, PIPES, 'T'))
  // description column keeps its 5 pipe-delimited columns (encoded | inside cell)
  assert.match(html, /&#124;/)
  html.split('\n').slice(2).forEach(line => {
    if (line.startsWith('|')) assert.equal(line.split(' | ').length, 5)
  })
})

test('diffClassProperties: whole class added / removed', () => {
  assert.equal(diffClassProperties(CUR, PREV, 'OnlyNew').classStatus, 'added')
  assert.equal(diffClassProperties(CUR, PREV, 'OnlyNew').rows.every(r => r.status === 'added'), true)
  assert.equal(diffClassProperties(CUR, PREV, 'OnlyOld').classStatus, 'removed')
  assert.equal(diffClassProperties(CUR, PREV, 'OnlyOld').rows.every(r => r.status === 'removed'), true)
})

test('diffVocabulary: matches values by code', () => {
  const { rows } = diffVocabulary(CUR, PREV, 'Vocab')
  // 'Gone' (removed) is re-inserted after its surviving predecessor 'Edit',
  // ahead of the newly added 'Fresh'.
  assert.deepEqual(rows.map(r => [r.key, r.status]), [
    ['Keep', 'unchanged'],
    ['Edit', 'changed'],
    ['Gone', 'removed'],
    ['Fresh', 'added']
  ])
})

test('renderDiffTable: emits a Markdown table with inline-HTML diff colouring', () => {
  const md = renderDiffTable(diffClassProperties(CUR, PREV, 'Thing'))
  // a kramdown pipe table tagged with both style classes
  assert.match(md, /^\| Field name \| Cardinality \| Data Type \| Description \| Options \|/)
  assert.match(md, /\n\{: \.schema-table \.schema-diff\}$/)
  // added row: cells wrapped in a green span
  assert.match(md, /<span class="diff-added"><code>c<\/code><\/span>/)
  // removed row: cells struck through
  assert.match(md, /<del class="diff-removed"><code>e<\/code><\/del>/)
  // changed cell: old struck through beside new
  assert.match(md, /<del class="diff-old">bravo OLD<\/del> <ins class="diff-new">bravo NEW<\/ins>/)
})

test('integration: RiskAssessment diff against the real models flags the two removed slots', () => {
  const md = generateDiffTable({ modelPath: CURRENT, previousPath: PREVIOUS, entity: 'RiskAssessment', rootDir: REPO_ROOT })
  assert.match(md, /<del class="diff-removed"><code>riskOther<\/code><\/del>/)
  assert.match(md, /<del class="diff-removed"><code>riskToOthersOther<\/code><\/del>/)
  // everything else is unchanged
  assert.doesNotMatch(md, /diff-added/)
})

test('integration: a controlled-vocabulary property renders a diffed vocabulary table', () => {
  const md = generateDiffTable({ modelPath: CURRENT, previousPath: PREVIOUS, entity: 'placementType', rootDir: REPO_ROOT })
  // reuses the working <details> + Markdown-table wrapper (blank lines let
  // kramdown build the <table>); tagged with the vocabulary + diff classes.
  assert.match(md, /^<details>/)
  assert.match(md, /<summary markdown="span">See vocabulary<\/summary>/)
  assert.match(md, /\| Code \| Label \| Definition \|/)
  assert.match(md, /\{: \.table-bordered \.schema-diff\}/)
  assert.match(md, /<\/details>$/)
})

test('integration: a vocabulary renamed since the previous version still diffs value by value', () => {
  // v1 calls it CommunicationNeed; the current model SpecificCommunicationRequirement.
  const md = generateDiffTable({ modelPath: CURRENT, previousPath: PREVIOUS, entity: 'specificCommunicationRequirement', rootDir: REPO_ROOT, codeAsLabel: true })
  assert.match(md, /ESOL/)
  // Its values are the same in both versions, so nothing shows as added.
  assert.doesNotMatch(md, /diff-added/)
})

// ---------------------------------------------------------------------------
// Hierarchical vocabularies (dot-notation codes)
// ---------------------------------------------------------------------------

const H_CUR = loadModel(`
name: h-cur
enums:
  Tree:
    permissible_values:
      SEND: { title: SEND }
      "SEND.SpLD": { title: SEND SpLD }
      "SEND.MLD": { title: SEND MLD }
`)

const H_PREV = loadModel(`
name: h-prev
enums:
  Tree:
    permissible_values:
      SEND: { title: SEND }
      "SEND.SpLD": { title: SEND SpLD }
`)

test('diffVocabulary decorates a hierarchy the same way the plain table does', () => {
  const { rows } = diffVocabulary(H_CUR, H_PREV, 'Tree')
  assert.deepEqual(rows.map(r => [r.key, r.status]), [
    ['SEND', 'unchanged'], ['SEND.SpLD', 'unchanged'], ['SEND.MLD', 'added']
  ])
  assert.equal(rows[0].cells[0].html, '<strong><code>SEND</code></strong>')
  assert.match(rows[1].cells[0].html, /^(&nbsp;){4}└─ <code>SEND\.SpLD<\/code>$/)
  // The code cell of an unchanged row is not flagged as changed by indentation.
  assert.equal(rows[1].cells[0].changed, false)
  assert.match(renderDiffVocabularyTable({ rows }, { collapsible: false }), /└─/)
})

test('diffVocabulary leaves a flat vocabulary undecorated', () => {
  const { rows } = diffVocabulary(CUR, PREV, 'Vocab')
  assert.equal(rows[0].cells[0].html, '<code>Keep</code>')
})

test('diffVocabulary can head the Code column Label', () => {
  const { rows } = diffVocabulary(CUR, PREV, 'Vocab', { codeAsLabel: true })
  assert.equal(rows[0].cells.length, 2)
  const md = renderDiffVocabularyTable({ rows }, { collapsible: false, codeAsLabel: true })
  assert.match(md, /^\| Label \| Definition \|\n\| :--- \| :--- \|\n/)
})

test('diffVocabulary can omit the Label column', () => {
  const { rows } = diffVocabulary(CUR, PREV, 'Vocab', { showLabel: false })
  assert.equal(rows[0].cells.length, 2)
  assert.equal(rows[0].cells[0].html, '<code>Keep</code>')
  assert.equal(rows[0].cells[1].html, 'kept')
  const md = renderDiffVocabularyTable({ rows }, { collapsible: false, showLabel: false })
  assert.match(md, /^\| Code \| Definition \|\n\| :--- \| :--- \|\n/)
  assert.doesNotMatch(md, /Label/)
  // A changed definition is still reported against the right column.
  const edit = rows.find(r => r.key === 'Edit')
  assert.equal(edit.status, 'changed')
  assert.match(edit.cells[1].html, /new text/)
})
