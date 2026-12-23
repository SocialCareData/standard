---
layout: publication
title: Care Needs Assessments and Care Plans Tabular View
description: A tabular view of the Assessments and Plans standard, a common data model for Care Needs Assessments and Care Plans, designed to standardise the back-end fields of information shared between agencies and services without compromising front-end customisation by local authorities.
tags:
  - Joined Up Care
data_model: src/_data/model/assessments-and-plans/assessments-and-plans-standard.yaml
breadcrumbs:
  - Publications
---

<a href="/PUB05_assessments_and_plans_standard" style="float: right;"><img src="/assets/icon/data-model.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Standard View</a>

## Data Model

### CareNeedsAssessment

{% schema_table page.data_model CareNeedsAssessment %}

### CarePlan

{% schema_table page.data_model CarePlan %}

### Review

{% schema_table page.data_model Review %}

### CareAssessmentQuestion

{% schema_table page.data_model CareAssessmentQuestion %}

### CareComponent

{% schema_table page.data_model CareComponent %}

### CareActor

{% schema_table page.data_model CareActor %}

### Timing

{% schema_table page.data_model Timing %}

### CareActivity

{% schema_table page.data_model CareActivity %}

## Shared objects

### Identifier

See [Person.Identifier](PUB01_person_standard_table#identifier)

## Taxonomies

### Care Document Status Taxonomy

{% schema_table page.data_model DocumentStatus %}

### Question Category Taxonomy

{% schema_table page.data_model QuestionCategory %}

### Answer Type Taxonomy

{% schema_table page.data_model AnswerType %}

### Care Actor Type Taxonomy

{% schema_table page.data_model CareActorType %}

### Care Act Outcome Taxonomy

{% schema_table page.data_model CareActOutcome %}

### Statutory Question ID Taxonomy

{% schema_table page.data_model StatutoryQuestionId %}

### Client Funding Status Taxonomy

{% schema_table page.data_model ClientFundingStatus %}

### Care Act Eligibility Status Taxonomy

{% schema_table page.data_model CareActEligibilityStatus %}
