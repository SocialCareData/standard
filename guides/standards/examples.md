# Examples and checks

Each standard has a set of example records. CI checks that the valid ones pass validation and the invalid ones fail in the way we expect. This catches mistakes in the model before they are published.

## Where they are

```text
src/_data/model/examples/
  placements/
    valid-placement.jsonld            smallest record that passes
    valid-placement-full.jsonld       every field filled in
    invalid-bad-enum.jsonld           one file per kind of error
    invalid-missing-required.jsonld
    expectations.json                 the errors each invalid file must produce
  person/
    subject-of-care/                  one folder per profile
    connected/
```

## Write an example

- Name it `valid-<what>.jsonld` or `invalid-<reason>.jsonld`.
- Start with the shared context:

```json
{
  "@context": "https://github.com/SocialCareData/ontology/releases/latest/download/context.jsonld",
  "@id": "ex:MINIMAL-001",
  "@type": "Placement",
  "childId": "MINIMAL001"
}
```

- Use made-up data only. Never use real names, addresses or identifiers.
- Keep each invalid file to one kind of error, so a failure is easy to read.

## expectations.json

Every example file has an entry: whether it passes, whether the validator offers it, and the errors it should produce. A valid file has no errors.

```json
{
  "invalid-cost-out-of-range.jsonld": {
    "conforms": false,
    "validatorExample": false,
    "violations": [
      {
        "focus": "ActualPlacement",
        "path": "totalWeeklyCost",
        "constraint": "sh:minInclusive",
        "focusNode": "ex:INVALID-004/actual",
        "resultPath": "pl:totalWeeklyCost",
        "value": { "@value": "50", "@type": "xsd:decimal" }
      }
    ]
  },
  "valid-placement.jsonld": {
    "conforms": true,
    "validatorExample": true,
    "violations": []
  }
}
```

| Field | What it is |
| --- | --- |
| `conforms` | `true` for a `valid-` file, `false` for an `invalid-` one |
| `validatorExample` | `true` if the [validator page](add-to-validator.md) offers this file as an example. Set by hand |
| `violations` | The errors the file produces: none for a valid file. For a CSV file, each has a `row`, `column` and `code` |

Each JSON-LD error has:

| Field | What it is |
| --- | --- |
| `focus` | The type of the record part that failed |
| `path` | The field that failed, as the record writes it |
| `constraint` | The rule that failed, e.g. `sh:minCount` |
| `focusNode` | The failing part's IRI. Left out when it has no `@id` |
| `resultPath` | The field's IRI |
| `value` | The failing value: `{"@id": …}` for a code, `{"@value": …}` for text, numbers and dates. Left out when there is no value, as for a missing field |

IRIs are shortened with the module context's prefixes. The published test manifests (`tests/*.trig` in the ontology repository) are built from these entries; `validatorExample` becomes `sct:validatorExample`.

You don't need to write this by hand. Run the script with `--update`, then check the changes look right. `--update` keeps each `validatorExample` as it is; that is the one field you edit yourself.

## Run the checks

Needs Python 3.11 or later.

```bash
pip install -r src/assets/scripts/requirements.txt
python src/assets/scripts/validate_examples.py            # check
python src/assets/scripts/validate_examples.py --update   # rewrite expectations.json
```

The same check runs as **Examples conform to the shapes** in the **Validate standards** check on every pull request. It builds the shapes from your branch, so it tests your model changes, not the published ones.

## When the check fails

| Error | Likely cause |
| --- | --- |
| `valid-….jsonld: expected to conform` | The model got stricter, or the example is out of date. Fix whichever is wrong. |
| `invalid-….jsonld: expected to fail validation` | The rule it tests was removed or relaxed. |
| `violations differ from …/expectations.json` | The errors changed. If that was intended, run with `--update`. |
| `not in …/expectations.json` | A new invalid file. Run with `--update`. |
| `name must start with valid- or invalid-` | Rename the file. |

The log shows the full validation report under each failing file.

## Keep the page in step

The JSON examples on the standard page should match these files. When you change an example file, update the page too. See [Standard page](standard-page.md#examples).

## Help

- [model-management.md: Validation](../../src/_data/model/model-management.md#validation)
- [JSON-LD playground](https://json-ld.org/playground/): see how a record expands
