---
layout: publication
title: Standards Versioning and Status
description: How our standards are versioned and what each status means.
breadcrumbs:
  - Publications
tags:
  - Interoperability
  - Programme
  - Publication
reference: PUB07
publication_group: guide
status: draft
version_number: "0.1.0"
editors:
  - name: Matthieu Bosquet
    organisation: Open Data Institute
---

## Versioning

We use [Semantic Versioning](https://semver.org/). The first version of a standard is `0.1.0`.


## Status

1. **Draft**: The model is being designed. Entities, attributes and relationships are still being worked out, and it may only exist as a diagram or a draft schema, anything can change. Nobody should use the model.
1. **Alpha**: The model is being tested and refined. Its structure can change without notice, breaking changes are expected. Nobody should depend on the model.
1. **Beta**: The model is being piloted. Changes are still possible but are announced in advance, quality assurance and documentation are being finalised. Pilot projects depend on the model.
1. **Release Candidate**: The model structure is frozen and no new entities or attributes are added. It is time for final reviews and sign-off, only critical fixes are allowed. Early adopters can depend on the model.
1. **Stable**: The model is ready for production use. Changes follow semantic versioning and a change-control process is in place, breaking changes need a new major version. Adopters can depend on the model.
1. **Deprecated**: The model is still available but it might be superseded or obsoleted. It shouldn't be used for new work and receives only critical fixes. Existing projects can depend on the model but should plan for a migration.
1. **Archived**: The model is now read-only and only kept for future reference. Nobody should use the model.
