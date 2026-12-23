---
layout: publication
title: Children's Social Care Placements Standard Data Model Changes Between v1 and v2
description: Changes made to the Children's Social Care Placements Standard Data Model between versions 1 and 2.
tags:
  - Placements
current_spec: /PUB00_placements_standard
previous_spec: /PUB00_placements_standard_v1
breadcrumbs:
  - Publications
---

{% assign current_page = site.pages | where: "url", page.current_spec | first %}
{% assign previous_page = site.pages | where: "url", page.previous_spec | first %}
{% assign current = current_page.data_model %}
{% assign previous = previous_page.data_model %}

<a href="{{ page.current_spec }}" style="float: right;"><img src="/assets/icon/data-model.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Standard View</a>

This page shows how the current data model differs from the previous version.
<span class="diff-added">Added</span> rows are shown in green,
<del class="diff-removed">removed</del> rows in red with a strike-through, and
changed values as the <del class="diff-old">old value</del> <ins class="diff-new">new value</ins>.

<p>Comparing the <a href="{{ previous_page.url }}">previous specification</a> against the <a href="{{ current_page.url }}">current specification</a>.</p>

## Data Model

### Placement

{% schema_table_diff current previous Placement explain-boolean %}

### PlacementAvailability

{% schema_table_diff current previous PlacementAvailability all explain-boolean %}

### PlacementRequirements

{% schema_table_diff current previous PlacementRequirements all explain-boolean %}

### PlacementRecommendation

{% schema_table_diff current previous PlacementRecommendation all explain-boolean %}

### RiskAssessment

{% schema_table_diff current previous RiskAssessment all explain-boolean %}

* Removed the free-text fields to mitigate Information Governance and data privacy risks. [Issue #19](https://github.com/SocialCareData/standard/issues/19)

### ActualPlacement

{% schema_table_diff current previous ActualPlacement all explain-boolean %}

### QualityAssurance

{% schema_table_diff current previous QualityAssurance all explain-boolean %}

## Vocabularies

### Living Arrangement Vocabulary

{% schema_table_diff current previous livingCompanions code-as-label expanded %}

### Needs Assessment Method Vocabulary

{% schema_table_diff current previous needsAssessmentMethod code-as-label expanded %}

### Non-Preferred Location Reason Vocabulary

{% schema_table_diff current previous nonPreferredLocationReason code-as-label expanded %}

### Placement Source Vocabulary

{% schema_table_diff current previous placementSource code-as-label expanded %}

### Placement Type Vocabulary

{% schema_table_diff current previous placementType code-as-label expanded %}

### Placement Urgency Vocabulary

{% schema_table_diff current previous neededBy code-as-label expanded %}

### Specific Communication Requirement Vocabulary

{% schema_table_diff current previous specificCommunicationRequirement code-as-label expanded %}

### Support Type Vocabulary

{% schema_table_diff current previous additionalSupport code-as-label expanded %}

## Report an issue

{% include report-issue.html %}
