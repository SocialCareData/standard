---
layout: publication
title: Children's Social Care Placements Standard Tabular View v1 (superseded)
description: Tabular view of the children's social care placements standard, which helps regions answer their sufficiency questions by establishing a common data model to gather data about placements.
tags:
tags:
  - Placements
data_model: src/_data/model/placements/placements-standard-v1_1.yaml
breadcrumbs:
  - Publications
---

<a href="/PUB00_placements_standard_v1" style="float: right;"><img src="/assets/icon/data-model.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Standard View</a>

## Data Model

### Placement

{% schema_table page.data_model Placement %}

### PlacementAvailability

{% schema_table page.data_model PlacementAvailability all %}

### PlacementRequirements

{% schema_table page.data_model PlacementRequirements all %}

### PlacementRecommendation

{% schema_table page.data_model PlacementRecommendation all %}

### RiskAssessment

{% schema_table page.data_model RiskAssessment all %}

### ActualPlacement

{% schema_table page.data_model ActualPlacement all %}

### QualityAssurance

{% schema_table page.data_model QualityAssurance all %}

## Taxonomies

### Communication Need Taxonomy

{% schema_table page.data_model specificCommunicationRequirement %}

### Living Arrangement Taxonomy

{% schema_table page.data_model livingCompanions %}

### Out of LA Reason Taxonomy

{% schema_table page.data_model outOfLAReason %}

### Placement Type Taxonomy

{% schema_table page.data_model placementType %}

### Placement Urgency Taxonomy

{% schema_table page.data_model neededBy %}

### Support Type Taxonomy

{% schema_table page.data_model additionalSupport %}
