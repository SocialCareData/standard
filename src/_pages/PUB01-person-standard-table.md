---
layout: publication
title: Person Standard Tabular View
description: Tabular view of the Person Standard, a common data model for identifying and describing a person across social care systems, designed to unblock multi-agency information sharing and single-view use cases.
tags:
  - Person
data_model: src/_data/model/person/person-subject-of-care.yaml
breadcrumbs:
  - Publications
---

<a href="/PUB01_person_standard" style="float: right;"><img src="/assets/icon/data-model.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Standard View</a>



## Data Model

### Person

{% schema_table page.data_model Person %}

### Identifier

{% schema_table page.data_model Identifier %}

### Name

{% schema_table page.data_model Name all %}

### Address

{% schema_table page.data_model Address all %}

### Contact

{% schema_table page.data_model Contact %}

### PersonRelationship

{% schema_table page.data_model PersonRelationship 5 %}

### PartialDate

{% schema_table page.data_model PartialDate %}

### Communication

{% schema_table page.data_model Communication %}

### Language

{% schema_table page.data_model Language %}

## Vocabularies

### Name Use Code Vocabulary

{% schema_table page.data_model nameUseCode %}

### Address Use Code Vocabulary

{% schema_table page.data_model addressUseCode %}

### Gender Code Vocabulary

{% schema_table page.data_model genderCode %}

### Phenotypic Sex Code Vocabulary

{% schema_table page.data_model phenotypicSexCode %}

### Ethnicity Code Vocabulary

{% schema_table page.data_model ethnicityCode %}

### Date Accuracy Indicator Code Vocabulary

{% schema_table page.data_model dateAccuracyIndicatorCode %}

### Person Relationship Code Vocabulary

{% schema_table page.data_model personRelationshipCode %}
