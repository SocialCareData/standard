---
layout: publication
title: Children's Social Care Placements Standard
description: The children's social care placements standard helps regions answer their sufficiency questions by establishing a common data model to gather data about placements.
breadcrumbs:
  - Publications
related_pages:
  max_links: 3
tags:
  - Placements
  - Publication
reference: PUB00
version: latest
status: beta
data_model: src/_data/model/placements/placements-standard.yaml
editors:
  - name: Ivjyot S. Oberoi
    organisation: Social Finance
  - name: Disha Javur
    organisation: Social Finance
  - name: Neil Majithia
    organisation: Open Data Institute
  - name: Huseyin Kir
    organisation: Open Data Institute
other_formats:
  - label: Table view
    url: /PUB00_placements_standard_table
  - label: Ontology
    url: https://github.com/SocialCareData/ontology/blob/main/placements/placements-standard.trig
  - label: SHACL
    url: https://github.com/SocialCareData/ontology/blob/main/placements/placements-standard-shape.trig
changelog:
  - Removed unused quality assurance fields
  - Added data validation rules
  - Updated reporting spreadsheet
  - Added CSV format
  - "Removed text fields: RiskAssessment.riskOther, RiskAssessment.riskToOthersOther, PlacementAvailability.outOfLAReasonOther, PlacementRequirements.additionalSupportOther, PlacementRequirements.culturalNeedsOther and PlacementRequirements.specificCommunicationRequirementOther"
  - Added needsAssessmentMethod, placementSource, uascStatus and placementStartDate properties
  - Removed properties PlacementAvailability.isPreferredLocationLocal and PlacementAvailability.outOfLAReason
  - Renamed QualityAssurance.placementDate to placementDateAdmin
  - Placement.qualityAssurance is made optional
data_model_diff: /PUB00_placements_standard_diff_v1_v2
non_technical_summary: |
  The market for children’s social care placements -- that is, the accommodation and support provided to children when they are taken into the care of the local authority -- has been described by the Local Government Association as '[broken](https://www.local.gov.uk/about/news/childrens-social-care-placements-costing-ps10000-plus-rise-sharply-five-years-new-lga)'. Many children in residential care nationally are currently placed more than 20 miles from home.

  Managing this market – essentially ensuring that the right provision is available in the right place and at the right notice – requires market intelligence. Local authorities must have a clear picture of supply and demand in order to be able to tell providers what new provision they would be likely to pay for, or to make decisions about where to invest their own funds, or to guarantee payments.

  But every local authority is different: key items like child needs, determinants of placement availability, services provided, and costs of placements tend to recorded in different ways, making it hard to answer fundamental questions about regional placement sufficiency. There is a lack of a shared data ‘language’ between neighbouring authorities that would enable 'like-for-like' comparison and analysis of regional -- and national -- placements.

  This Placement Standard seeks to solve this issue by standardising some of the data collected about children in care at the point they are referred for placement and the point where a placement is agreed. The goal of this standard is to support better analysis of placement sufficiency at the local and regional level, tackle high costs in the care market and improve outcomes for children in care.
---

<a href="/PUB00_placements_standard_table" style="float: right;"><img src="/assets/icon/table-view.svg" alt="" aria-hidden="true" style="width: 1em; height: 1em; vertical-align: text-bottom; margin-right: 0.35rem;">Table View</a>

## Introduction

The children's social care placements standard helps regions to answer their sufficiency questions by establishing a common data model to gather data about placements.


## Data Model

The following diagram illustrates the elements of the Children's Social Care Placements data model.

<p class="data-model-diagram"><img src="/assets/img/placements/placements-data-model-2026-12-17.svg" alt="Placements Data Model" title="Placements Data Model"/></p>

A `Placement` is the top-level record covering the full lifecycle of a placement instance. It aggregates six sub-components: the referral availability, the social-worker recommendation, the requirements describing the child's needs, the risk assessment, optionally the actual placement that was arranged, and quality-assurance metadata about who recorded each part and when.


### Placement

The top-level record. Captures the unique child identifier and links the placement sub-components together.

#### Properties

<span id="placement-childId">childId</span>
: Identifier unique to each child within the local authority, allowing linking between multiple referrals for the same child. _String_.

<span id="placement-placementId">placementId</span>
: Optional unique identifier of the placement record. _String_.

<span id="placement-placementAvailability">placementAvailability</span>
: The placement availability / referral details. See [PlacementAvailability](#placementavailability).

<span id="placement-placementRequirements">placementRequirements</span>
: The child's needs the placement must accommodate. See [PlacementRequirements](#placementrequirements).

<span id="placement-placementRecommendation">placementRecommendation</span>
: The social worker's suitability judgement for each placement category. See [PlacementRecommendation](#placementrecommendation).

<span id="placement-riskAssessment">riskAssessment</span>
: The risk assessment for the child. See [RiskAssessment](#riskassessment).

<span id="placement-actualPlacement">actualPlacement</span>
: The actual placement arranged for the child (optional - a referral may exist without yet having an actual placement). See [ActualPlacement](#actualplacement).

<span id="placement-qualityAssurance">qualityAssurance</span>
: Metadata about who recorded each part and when (optional). See [QualityAssurance](#qualityassurance).

#### Example

<div class="example">
  <h5 id="example-placement">Example - Placement (top level)</h5>
{% highlight json %}
{
  "@context": "https://socialcaredata.github.io/_data/model/placements/context.jsonld",
  "@id": "ex:ABCD2012-001",
  "@type": "Placement",
  "childId": "ABCD2012",
  "placementAvailability":   { "see PlacementAvailability example"   },
  "placementRequirements":   { "see PlacementRequirements example"   },
  "placementRecommendation": { "see PlacementRecommendation example"   },
  "riskAssessment":          { "see RiskAssessment example"   },
  "actualPlacement":         { "see ActualPlacement example"   },
  "qualityAssurance":        { "see QualityAssurance example"   }
}
{% endhighlight %}
</div>

### PlacementAvailability

The referral request: how urgently the child needs to be placed and how many siblings to be placed alongside.

#### Properties

<span id="availability-neededBy">neededBy</span>
: By when does the child need to find a home/ be placed by? Captures urgency rather than an absolute date. Allowed values are: `'Today'`, `'< 5 days'`, `'> 5 days'`.  See the [Placement Urgency Vocabulary](#placement-urgency-vocabulary).

<span id="availability-siblingCount">siblingCount</span>
: How many siblings should the child be placed together with? If child has no siblings/ does not need to be placed with siblings then input 0. _Integer_.

<span id="availability-uascStatus">uascStatus</span>
: Is the child an unaccompanied asylum-seeking child (UASC)? Allowed values are: `'Yes'`, `'No'`, `'Not Applicable'`. See the [UASC Status Vocabulary](#uasc-status-vocabulary).

#### Example

<div class="example">
  <h5 id="example-availability">Example - PlacementAvailability</h5>
{% highlight json %}
{
  "@type": "PlacementAvailability",
  "neededBy": "< 5 days",
  "siblingCount": 2,
  "uascStatus": "No"
}
{% endhighlight %}
</div>

### PlacementRequirements

The child's needs that the placement must accommodate: communication, cultural, living companions, pets, additional support, deprivation of liberty, and home adaptation.

#### Properties

<span id="requirements-communicationNeeds">communicationNeeds</span>
: Whether the child has any communication, language or learning needs.  Allowed values are: `'Yes'`, `'No'`, `'Not Specified'`. See the [Communication Needs Vocabulary](#communication-needs-vocabulary).

<span id="requirements-specificCommunicationRequirement">specificCommunicationRequirement</span>
: Specific communication or language requirements such as `'ESOL'`, `'BSL'` etc. and use `'None'` if not applicable. Multi-valued. See the [Specific Communication Requirement Vocabulary](#specific-communication-requirement-vocabulary).

<span id="requirements-homeAdaptationRequired">homeAdaptationRequired</span>
: Whether adaptations to the home are required to accommodate the child's needs. _Boolean_.

<span id="requirements-culturalNeeds">culturalNeeds</span>
: Whether the placement must accommodate specific cultural needs (e.g. access to places of worship, religious activities).  Allowed values are: `'Required'`, `'Not Required'`, `'Not Known'`, `'Other'`. See the [Cultural Need Vocabulary](#cultural-need-vocabulary).

<span id="requirements-livingCompanions">livingCompanions</span>
: Are there any restrictions on who else can live in the same home? Or, would it help to have them living with other young people? See the [Living Arrangement Vocabulary](#living-arrangement-vocabulary).

<span id="requirements-pets">pets</span>
: Whether the child can live in a home with pets / animals. Allowed values are: `'Yes-must'`, `'Yes-can'`, `'No'`, `'Not known'`. See the [Pets Allowance Vocabulary](#pets-allowance-vocabulary).

<span id="requirements-additionalSupport">additionalSupport</span>
: Additional support provision required. Multi-valued. Some allowed values are: `'Additional supervision'`, `'Therapeutic support'`, `'A worker for respite'`, `'Taxis to school'` etc.  See the [Support Type Vocabulary](#support-type-vocabulary).

<span id="requirements-deprivationOfLiberty">deprivationOfLiberty</span>
: Whether the child has a Deprivation of Liberty Order (DOL). _Boolean_.

<span id="requirements-needsAssessmentMethod">needsAssessmentMethod</span>
: How were the child's needs assessed? Allowed values are: `'BERRI'`, `'CANS'`, `'Other formalised tool'`, `'Other social worker assessment'`. See the [Needs Assessment Method Vocabulary](#needs-assessment-method-vocabulary).

#### Example

<div class="example">
  <h5 id="example-requirements">Example - PlacementRequirements</h5>
{% highlight json %}
{
  "@type": "PlacementRequirements",
  "communicationNeeds": "Not Specified",
  "homeAdaptationRequired": true,
  "specificCommunicationRequirement": ["ESOL"],
  "culturalNeeds": "Required",
  "livingCompanions": "Only With Other younger children",
  "pets": "No",
  "additionalSupport": ["TaxisToSchool"],
  "deprivationOfLiberty": true,
  "needsAssessmentMethod": "BERRI"
}
{% endhighlight %}
</div>

### PlacementRecommendation

The social worker's judgement of how suitable each placement category (foster, residential, supported accommodation) is for the child.

#### Properties

<span id="recommendation-fosterCareSuitability">fosterCareSuitability</span>
: Is foster care the most preferred home for the child as deemed by the SW? Allowed values are: `'Preferred'`, `'Suitable but not preferred'`, `'Unsuitable'`, `'Not specified'`. See the [Suitability Level Vocabulary](#suitability-level-vocabulary).

<span id="recommendation-residentialCareSuitability">residentialCareSuitability</span>
: Is residential care the most preferred home for the child as deemed by the SW? Allowed values are: `'Preferred'`, `'Suitable but not preferred'`, `'Unsuitable'`, `'Not specified'`. See the [Suitability Level Vocabulary](#suitability-level-vocabulary).

<span id="recommendation-supportedAccommodationSuitability">supportedAccommodationSuitability</span>
: Is supported home care the most preferred home for the child as deemed by the SW? Allowed values are: `'Preferred'`, `'Suitable but not preferred'`, `'Unsuitable'`, `'Not specified'`. See the [Suitability Level Vocabulary](#suitability-level-vocabulary).

#### Example

<div class="example">
  <h5 id="example-recommendation">Example - PlacementRecommendation</h5>
{% highlight json %}
{
  "@type": "PlacementRecommendation",
  "fosterCareSuitability": "Preferred",
  "residentialCareSuitability": "Suitable but not preferred",
  "supportedAccommodationSuitability": "Unsuitable"
}
{% endhighlight %}
</div>


### RiskAssessment

Records the risks the child is exposed to (six categories) and the risks the child poses to others or property (five categories). Each risk is recorded as `No known risk` or `Risk present` (see the [Risk Level Vocabulary](#risk-level-vocabulary)). The QA sheet requires every risk category to be populated even when the value is "No known risk".

#### Properties

##### Risks to the child

<span id="risk-riskSelfHarm">riskSelfHarm</span>
: Risk of self-harm. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskCriminalExploitation">riskCriminalExploitation</span>
: Risk of criminal exploitation. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskDrugAlcohol">riskDrugAlcohol</span>
: Risk of drug and alcohol use. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskEatingDisorder">riskEatingDisorder</span>
: Risk of an eating disorder. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskMissing">riskMissing</span>
: Risk of going missing. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskSexualExploitation">riskSexualExploitation</span>
: Risk of sexual exploitation.

##### Risks to others or property

<span id="risk-riskToOthersPhysical">riskToOthersPhysical</span>
: Risk of physical harm to others. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskToOthersSexual">riskToOthersSexual</span>
: Risk of sexual harm to others. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskToOthersFire">riskToOthersFire</span>
: Risk of fire-setting. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskToOthersAnimals">riskToOthersAnimals</span>
: Risk of harm to animals. Allowed values are: `'No known risk'`, `'Risk present'`.

<span id="risk-riskToOthersCriminal">riskToOthersCriminal</span>
: Risk of criminal exploitation for others in the home. Allowed values are: `'No known risk'`, `'Risk present'`.

#### Example

<div class="example">
  <h5 id="example-risk">Example - RiskAssessment</h5>
{% highlight json %}
{
  "@type": "RiskAssessment",
  "riskSelfHarm":             "Risk present",
  "riskCriminalExploitation": "No known risk",
  "riskDrugAlcohol":          "No known risk",
  "riskEatingDisorder":       "No known risk",
  "riskMissing":              "Risk present",
  "riskSexualExploitation":   "No known risk",
  "riskToOthersPhysical":     "No known risk",
  "riskToOthersSexual":       "No known risk",
  "riskToOthersFire":         "No known risk",
  "riskToOthersAnimals":      "No known risk",
  "riskToOthersCriminal":     "No known risk"
}
{% endhighlight %}
</div>


### ActualPlacement

The placement that was actually arranged. Optional - a `Placement` may not (yet) have an `ActualPlacement`. Captures the type of placement, provider, location, sibling co-placement, education continuity and weekly cost.

#### Properties

<span id="actual-totalWeeklyCost">totalWeeklyCost</span>
: Total weekly cost (actual weekly fee paid)

What is the total weekly fee associated with the placement? (excluding VAT). _Integer_.

<span id="actual-costIncludesAdditionalPackages">costIncludesAdditionalPackages</span>
: Does this placement cost include additional packages?

Indicates whether the total weekly cost includes charges for support or services beyond the core placement fee, such as additional staffing (e.g. 2:1 or waking night cover), therapeutic or clinical input, education provision, or other bespoke support agreed for the child. _Boolean_.

<span id="actual-placementLocation">placementLocation</span>
: First 3-4 characters of the postcode for the actual placement location (e.g. `TA3`, `BS10`). Captured in addition to the provider URN to ensure location is recorded for non-registered placements. _String_.

<span id="actual-isLocationPreferred">isLocationPreferred</span>
: Whether the actual placement location was a preferred location. _Boolean_.

<span id="actual-nonPreferredLocationReason">nonPreferredLocationReason</span>
: If the placement was not found in the preferred location, the reason why. Use `'Not applicable'` when the placement was in the preferred location. See the [Non-Preferred Location Reason Vocabulary](#non-preferred-location-reason-vocabulary).

<span id="actual-isEducationContinuous">isEducationContinuous</span>
: Was child's education disrupted as a result of this placement? _Boolean_.

<span id="actual-providerURN">providerURN</span>
: Provider URN linked to Ofsted registration. _String_.

<span id="actual-siblingsPlacedTogether">siblingsPlacedTogether</span>
: How many siblings were actually placed together. _Integer_.

<span id="actual-placementType">placementType</span>
: Record the type of placement the child received either foster, residential or supported accommodation. See the [Placement Type Vocabulary](#placement-type-vocabulary).

<span id="actual-placementStartDate">placementStartDate</span>
: The date the placement started. _Date_.

<span id="actual-placementSource">placementSource</span>
: How was the placement sourced? Allowed values are: `'RCC contract'`, `'Other regional contract'`, `'Direct award off framework'`, `'Local contract or framework'`, `'Block contract'`, `'Remand'`, `'Secure Welfare Hub'`. See the [Placement Source Vocabulary](#placement-source-vocabulary).

#### Example

<div class="example">
  <h5 id="example-actual">Example - ActualPlacement</h5>
{% highlight json %}
{
  "@type": "ActualPlacement",
  "totalWeeklyCost": "4500.00",
  "costIncludesAdditionalPackages": true,
  "placementLocation": "N18",
  "isLocationPreferred": true,
  "nonPreferredLocationReason": "Not applicable",
  "isEducationContinuous": false,
  "providerURN": "ABCD10293002",
  "siblingsPlacedTogether": 1,
  "placementType": "Residential",
  "placementStartDate": "2024-03-21",
  "placementSource": "Block contract"
}
{% endhighlight %}
</div>

<div class="note">
  <h5 id="note-actual">Note - cost sense-check</h5>
  <p>The SHACL shape flags <code>totalWeeklyCost</code> outside the £100 - £100,000 range as a Warning (not a hard violation), per the QA sheet's "&lt;£100 or &gt;£100,000 likely incorrect" sense-check.</p>
</div>


### QualityAssurance

LA-internal metadata about who recorded each part of the placement record (referral, placement, cost) and when. LAs can choose whether to collect this information, so a `Placement` may not have a `QualityAssurance` record. Supports LA-internal review of data-entry practices; not intended to be shared beyond the recording LA.

#### Properties

<span id="qa-referralOfficerName">referralOfficerName</span>
: Name of officer recording information related to the referral. Optional. _String_.

<span id="qa-referralDate">referralDate</span>
: Date of when referral was captured on the Case Management System. Optional. _Date_.

<span id="qa-placementOfficerName">placementOfficerName</span>
: Name of the officer who recorded the actual placement information. Optional. _String_.

<span id="qa-placementDateAdmin">placementDateAdmin</span>
: Date of agreed placement start captured on the Case Management System. Optional. _Date_.

<span id="qa-costOfficerName">costOfficerName</span>
: Name of the officer who recorded the placement cost data. Optional. _String_.

<span id="qa-costDate">costDate</span>
: Date when placement cost data was captured on the Case Management System. Optional. _Date_.

#### Example

<div class="example">
  <h5 id="example-qa">Example - QualityAssurance</h5>
{% highlight json %}
{
  "@type": "QualityAssurance",
  "referralOfficerName":  "Alex Brown",
  "referralDate":         "2024-02-12",
  "placementOfficerName": "Beth Green",
  "placementDateAdmin":        "2024-03-21",
  "costOfficerName":      "Casey White",
  "costDate":             "2024-03-25"
}
{% endhighlight %}
</div>


## Vocabularies

The model is parameterised by fourteen SKOS controlled vocabularies.

### Communication Needs Vocabulary

Whether the child has any communication, language or learning needs.

{% schema_table page.data_model communicationNeeds expanded code-as-label id namespace %}

Used by [`communicationNeeds`](#requirements-communicationNeeds) on [PlacementRequirements](#placementrequirements).

### Cultural Need Vocabulary

Whether a placement must accommodate specific cultural needs, such as access to places of worship or religious activities.

{% schema_table page.data_model culturalNeeds expanded code-as-label id namespace %}

Used by [`culturalNeeds`](#requirements-culturalNeeds) on [PlacementRequirements](#placementrequirements).

### Living Arrangement Vocabulary

Recommendations for who the child can be cared for alongside in a placement.

{% schema_table page.data_model livingCompanions expanded code-as-label id namespace %}

Used by [`livingCompanions`](#requirements-livingCompanions) on [PlacementRequirements](#placementrequirements).

### Needs Assessment Method Vocabulary

How the child's needs were assessed.

{% schema_table page.data_model needsAssessmentMethod expanded code-as-label id namespace %}

Used by [`needsAssessmentMethod`](#requirements-needsAssessmentMethod) on [PlacementRequirements](#placementrequirements).

### Non-Preferred Location Reason Vocabulary

The reason a placement was not found in the preferred location. Used on `ActualPlacement` by `nonPreferredLocationReason`.

{% schema_table page.data_model nonPreferredLocationReason expanded code-as-label id namespace %}

Used by [`nonPreferredLocationReason`](#actual-nonPreferredLocationReason) on [ActualPlacement](#actualplacement).

### Pets Allowance Vocabulary

Whether the child can, or must, live in a home with pets or animals.

{% schema_table page.data_model pets expanded code-as-label id namespace %}

Used by [`pets`](#requirements-pets) on [PlacementRequirements](#placementrequirements).

### Placement Source Vocabulary

How the placement was sourced.

{% schema_table page.data_model placementSource expanded code-as-label id namespace %}

Used by [`placementSource`](#actual-placementSource) on [ActualPlacement](#actualplacement).

### Placement Type Vocabulary

The type of placement the child receives.

{% schema_table page.data_model placementType expanded code-as-label id namespace %}

Used by [`placementType`](#actual-placementType) on [ActualPlacement](#actualplacement).

### Placement Urgency Vocabulary

How urgently the child needs to be placed. Captures urgency rather than an absolute date.

{% schema_table page.data_model neededBy expanded code-as-label id namespace %}

Used by [`neededBy`](#availability-neededBy) on [PlacementAvailability](#placementavailability).

### Risk Level Vocabulary

Whether a particular risk is present. Every risk category in a risk assessment is recorded with one of these values, including when there is no known risk.

{% schema_table page.data_model RiskLevel expanded code-as-label id namespace %}

Used by every risk property on [RiskAssessment](#riskassessment): [`riskSelfHarm`](#risk-riskSelfHarm), [`riskCriminalExploitation`](#risk-riskCriminalExploitation), [`riskDrugAlcohol`](#risk-riskDrugAlcohol), [`riskEatingDisorder`](#risk-riskEatingDisorder), [`riskMissing`](#risk-riskMissing), [`riskSexualExploitation`](#risk-riskSexualExploitation), [`riskToOthersPhysical`](#risk-riskToOthersPhysical), [`riskToOthersSexual`](#risk-riskToOthersSexual), [`riskToOthersFire`](#risk-riskToOthersFire), [`riskToOthersAnimals`](#risk-riskToOthersAnimals) and [`riskToOthersCriminal`](#risk-riskToOthersCriminal).

### Specific Communication Requirement Vocabulary

Specific communication and language requirements a child may have. Multi-valued: enter all that apply, or `None` if not applicable.

{% schema_table page.data_model specificCommunicationRequirement expanded code-as-label id namespace %}

Used by [`specificCommunicationRequirement`](#requirements-specificCommunicationRequirement) on [PlacementRequirements](#placementrequirements).

### Suitability Level Vocabulary

How suitable a placement category is for the child, as judged by their social worker.

{% schema_table page.data_model SuitabilityLevel expanded code-as-label id namespace %}

Used by [`fosterCareSuitability`](#recommendation-fosterCareSuitability), [`residentialCareSuitability`](#recommendation-residentialCareSuitability) and [`supportedAccommodationSuitability`](#recommendation-supportedAccommodationSuitability) on [PlacementRecommendation](#placementrecommendation).

### Support Type Vocabulary

Additional support provision required alongside a placement. Multi-valued: select all that apply.

{% schema_table page.data_model additionalSupport expanded code-as-label id namespace %}

Used by [`additionalSupport`](#requirements-additionalSupport) on [PlacementRequirements](#placementrequirements).

### UASC Status Vocabulary

Whether the child is an unaccompanied asylum-seeking child (UASC).

{% schema_table page.data_model uascStatus expanded code-as-label id namespace %}

Used by [`uascStatus`](#availability-uascStatus) on [PlacementAvailability](#placementavailability).


## Ontology and validation

This standard is also published as machine-readable files in the [SocialCareData/ontology](https://github.com/SocialCareData/ontology) repository:

- [placements-standard.trig](https://github.com/SocialCareData/ontology/blob/main/placements/placements-standard.trig) - the ontology (OWL, in TriG): classes, properties and controlled vocabularies.
- [placements-standard-shape.trig](https://github.com/SocialCareData/ontology/blob/main/placements/placements-standard-shape.trig) - the SHACL shape: the rules a record must meet, such as required fields, allowed values and formats.
- [context.jsonld](https://github.com/SocialCareData/ontology/blob/main/placements/context.jsonld) - the JSON-LD context, which maps the field names in a JSON record to the ontology.
- [csv-metadata.json](https://github.com/SocialCareData/ontology/blob/main/placements/csv-metadata.json) - CSV on the Web metadata, which maps CSV columns to the same fields.

To check your data:

- **[Web validator](/validator?example=https://github.com/SocialCareData/ontology/blob/main/examples/placements/valid-placement.jsonld)** - experiment the standart on your browser.
- **[Command-line validator](/validator_cli)** - runs on your own machine, so it suits live data, large files and automated checks:

```bash
npx --yes @theodi/data-standard-validator \
  -s https://raw.githubusercontent.com/SocialCareData/ontology/main/placements/placements-standard-shape.ttl \
  -c https://raw.githubusercontent.com/SocialCareData/ontology/main/placements/context.jsonld \
  yourdata.jsonld
```

For CSV, use `--csv-metadata https://raw.githubusercontent.com/SocialCareData/ontology/main/placements/csv-metadata.json` in place of `-c`.

## Standard Placement Reporting Spreadsheet

Use the [National Placement Standard spreadsheet template (v2.0)](/assets/spreadsheet/National-Placement-Standard-v2.0.xlsx) for reporting placements data.


## Report an issue

{% include report-issue.html %}


## Changelog

{% include changelog.html %}
