'use strict'

const { test } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')

const { generateTable } = require('../lib/generate')

const REPO_ROOT = path.resolve(__dirname, '..', '..', '..', '..', '..')
const MODEL = 'src/_data/model/placements/placements-standard.yaml'

test('integration: PlacementRequirements property table against the real model', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'PlacementRequirements', rootDir: REPO_ROOT })

  assert.match(md, /\| Field name \| Cardinality \| Data Type \| Description \| Options \|/)
  // enum-ranged slot -> Categorical + taxonomy link (no page headings => always linked)
  assert.match(md, /\| `communicationNeeds` \| 1\.\.1 \| Categorical \|/)
  assert.match(md, /\[Specific Communication Requirement Taxonomy\]\(#specific-communication-requirement-taxonomy\): ESOL, BSL, Makaton …/)
  // required multivalued -> 1..*
  assert.match(md, /\| `specificCommunicationRequirement` \| 1\.\.\* \| Categorical \|/)
  // datatype slot
  assert.match(md, /\| `homeAdaptationRequired` \| 0\.\.1 \| Boolean \|/)
  // property table keeps its class IAL
  assert.match(md, /\n\{: \.schema-table\}$/)
})

test('integration: Placement links sub-entities in the Data Type column', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'Placement', rootDir: REPO_ROOT })
  assert.match(md, /\| `placementAvailability` \| 1\.\.1 \| \[PlacementAvailability\]\(#placementavailability\) \|/)
  assert.match(md, /\| `actualPlacement` \| 0\.\.1 \| \[ActualPlacement\]\(#actualplacement\) \|/)
  assert.match(md, /\| `childId` \| 1\.\.1 \| String \|/)
})

test('integration: ActualPlacement datatype + cardinality mapping', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'ActualPlacement', rootDir: REPO_ROOT })
  assert.match(md, /\| `totalWeeklyCost` \| 1\.\.1 \| Decimal \|/)
  assert.match(md, /\| `siblingsPlacedTogether` \| 1\.\.1 \| Integer \|/)
})

test('integration: a controlled-vocabulary property renders a vocabulary table', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'communicationNeeds', rootDir: REPO_ROOT })

  assert.match(md, /^<details>\n<summary markdown="span">See vocabulary<\/summary>/)
  assert.match(md, /<\/details>$/)
  assert.match(md, /\| Code \| Label \| Definition \|/)
  const codes = md.split('\n').filter(l => /^\| `/.test(l))
  assert.deepEqual(codes, [
    '| `Yes` | Yes | The child has communication, language or learning needs. |',
    '| `No` | No | The child has no communication, language or learning needs. |',
    '| `Not specified` | Not specified | It is not specified whether the child has communication, language or learning needs. |'
  ])
  assert.match(md, /\{: \.table-bordered\}/)
  assert.doesNotMatch(md, /\.schema-table/)
})

test('integration: a vocabulary table can lead with the ID from each meaning', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'neededBy', rootDir: REPO_ROOT, collapsible: false, codeAsLabel: true, showId: true })
  assert.match(md, /^\| ID \| Label \| Definition \|/)
  assert.match(md, /\| `pu:WithinFiveDays` \| `< 5 days` \| Placement is needed within five days\. \|/)
})

test('integration: a vocabulary table can be preceded by its prefix and namespace', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'neededBy', rootDir: REPO_ROOT, collapsible: false, codeAsLabel: true, showId: true, showNamespace: true })
  assert.match(md, /^<dl class="vocabulary-namespace" markdown="0">\n {2}<dt>Prefix<\/dt><dd><code>pu:<\/code><\/dd>\n/)
  // Shows the namespace, links to the vocabulary's IRI (its enum_uri).
  assert.match(md, /<a href="https:\/\/ns\.socialcaredata\.io\/PlacementUrgency"><code>https:\/\/ns\.socialcaredata\.io\/PlacementUrgency\/<\/code><\/a>/)
  assert.match(md, /<\/dl>\n\n\| ID \| Label \| Definition \|/)
  // Off unless asked for.
  assert.doesNotMatch(generateTable({ modelPath: MODEL, entity: 'neededBy', rootDir: REPO_ROOT }), /vocabulary-namespace/)
})

test('integration: an enum name also renders a vocabulary table', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'RiskLevel', rootDir: REPO_ROOT })
  assert.match(md, /^<details>/)
  assert.match(md, /\| `No known risk` \| No known risk \| There is no known risk\. \|/)
})

test('integration: collapsible:false renders a vocabulary table without the details wrapper', () => {
  const md = generateTable({ modelPath: MODEL, entity: 'RiskLevel', rootDir: REPO_ROOT, collapsible: false })
  assert.doesNotMatch(md, /<details>|<summary/)
  assert.match(md, /^\| Code \| Label \| Definition \|/)
  assert.match(md, /\{: \.table-bordered\}/)
})

test('integration: Options links present taxonomies and inlines absent ones', () => {
  // A page with a "Specific Communication Requirement Taxonomy" section but no
  // "Communication Needs" one -> the two properties must differ.
  const md = generateTable({
    modelPath: MODEL,
    entity: 'PlacementRequirements',
    rootDir: REPO_ROOT,
    pageHeadings: ['Specific Communication Requirement Taxonomy']
  })
  const row = name => md.split('\n').find(l => l.includes(`\`${name}\``))

  assert.match(row('specificCommunicationRequirement'),
    /\[Specific Communication Requirement Taxonomy\]\(#specific-communication-requirement-taxonomy\): ESOL, BSL, Makaton …/)
  assert.match(row('communicationNeeds'), /\| Yes, No, Not specified \|$/)
  assert.doesNotMatch(row('communicationNeeds'), /\]\(#/)
})

test('integration: with empty page headings every taxonomy is inlined', () => {
  const md = generateTable({
    modelPath: MODEL,
    entity: 'PlacementRequirements',
    rootDir: REPO_ROOT,
    pageHeadings: []
  })
  const row = name => md.split('\n').find(l => l.includes(`\`${name}\``))
  assert.match(row('specificCommunicationRequirement'), /\| ESOL, BSL, Makaton, Other, None \|$/)
  assert.doesNotMatch(row('specificCommunicationRequirement'), /\]\(#/)
})

test('throws a helpful error for an unknown entity', () => {
  assert.throws(
    () => generateTable({ modelPath: MODEL, entity: 'Nope', rootDir: REPO_ROOT }),
    /No class, and no controlled-vocabulary property or enum, matching "Nope"/
  )
})

// The two failure modes of a dropped cross-module import, against the real model:
// a shared class that cannot be found at all, and — quieter, so worth pinning
// down — a slot whose range resolves to nothing and renders a blank Data Type.

test('integration: a Person profile reaches the common module through the top-level importmap', () => {
  // person-subject-of-care -> person-standard -> https://…/common, resolved via
  // src/_data/model/imports.json, which sits above the module directories.
  const md = generateTable({
    modelPath: 'src/_data/model/person/person-subject-of-care.yaml',
    entity: 'Identifier',
    rootDir: REPO_ROOT
  })
  assert.match(md, /\| Field name \| Cardinality \| Data Type \| Description \| Options \|/)
  assert.match(md, /\| `value` \| 1\.\.1 \| String \|/)
  assert.match(md, /\| `system` \| 1\.\.1 \| String \|/)
})

test('integration: a slot ranged on an imported class links it instead of rendering a blank type', () => {
  const md = generateTable({
    modelPath: 'src/_data/model/safeguarding/safeguarding-standard.yaml',
    entity: 'Organisation',
    rootDir: REPO_ROOT
  })
  assert.match(md, /\| `identifier` \| 1\.\.\* \| \[Identifier\]\(#identifier\) \|/)
  assert.match(md, /\| `address` \| 0\.\.\* \| \[Address\]\(#address\) \|/)
})

test('integration: an is_a subclass inherits the imported parent\'s slots and narrows them', () => {
  // CareAssessmentQuestion is_a the common AssessmentQuestion and restricts its
  // open-string category to the assessments-and-plans QuestionCategory enum.
  const md = generateTable({
    modelPath: 'src/_data/model/assessments-and-plans/assessments-and-plans-standard.yaml',
    entity: 'CareAssessmentQuestion',
    rootDir: REPO_ROOT
  })
  for (const slot of ['questionId', 'category', 'questionText', 'answer', 'answerType', 'required']) {
    assert.match(md, new RegExp('\\| `' + slot + '` \\|'))
  }
  assert.match(md, /\| `category` \| 1\.\.1 \| Categorical \| .*\[Question Category Taxonomy\]/)
})
