---
layout: publication
title: Safeguarding Standard Tabular View
description: Tabular view of the Safeguarding Standard, a common data model for recording the services, professionals, organisations, service episodes and life events involved in safeguarding and promoting the wellbeing of a person, to support multi-agency information sharing.
tags:
  - MAIS
  - Safeguarding
data_model: src/_data/model/safeguarding/safeguarding-standard.yaml
breadcrumbs:
  - Publications
---

<a href="/PUB02_safeguarding_standard" style="float: right;"><img src="/assets/icon/data-model.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Standard View</a>

## Data Model

### Organisation

{% schema_table page.data_model Organisation %}

### Service

{% schema_table page.data_model Service %}

### Professional

{% schema_table page.data_model Professional %}

### ServiceEpisode

{% schema_table page.data_model ServiceEpisode %}

### LifeEvent

{% schema_table page.data_model LifeEvent %}

### SubjectPerson

{% schema_table page.data_model SubjectPerson %}

### RelatedProfessional

{% schema_table page.data_model RelatedProfessional %}

### Timing

{% schema_table page.data_model Timing %}

### Finding

{% schema_table page.data_model Finding %}

### Observation

{% schema_table page.data_model Observation %}

### Measurement

{% schema_table page.data_model Measurement %}

### LinkedRecord

{% schema_table page.data_model LinkedRecord %}

## Shared objects

### Identifier

See [Person.Identifier](PUB01_person_standard_table#identifier)

### Name

See [Person.Name](PUB01_person_standard_table#name)

### Address

See [Person.Address](PUB01_person_standard_table#address)

### Contact

See [Person.Contact](PUB01_person_standard_table#contact)

## Taxonomies

### Organisation Code Taxonomy

{% schema_table page.data_model OrganisationCode no-label %}

### Service Code Taxonomy

{% schema_table page.data_model ServiceCode no-label %}

### Service Cost Frequency Taxonomy

{% schema_table page.data_model ServiceCostFrequency no-label %}

### Service Delivery Taxonomy

{% schema_table page.data_model ServiceDelivery no-label %}

### Episode Code Taxonomy

{% schema_table page.data_model EpisodeCode no-label %}

### Episode Outcome Taxonomy

{% schema_table page.data_model EpisodeOutcome no-label %}

### Event Code Taxonomy

{% schema_table page.data_model EventCode no-label %}

### Observation Type Taxonomy

{% schema_table page.data_model ObservationType no-label %}

### Measurement Type Taxonomy

{% schema_table page.data_model MeasurementType no-label %}

### Measurement Unit Taxonomy

{% schema_table page.data_model MeasurementUnit no-label %}

### Record Type Taxonomy

{% schema_table page.data_model RecordTypeCode no-label %}

### Record Relationship Type Taxonomy

{% schema_table page.data_model RecordRelationshipCode no-label %}

