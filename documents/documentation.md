# Predictive Model Documentation - Inteli

## Solution Name
### Group Name
#### (fill in the names of the members here, in alphabetical order, separated by commas)

## Table of Contents
[1. Introduction](#1-introduction)  
[2. Objectives and Justification](#2-objectives-and-justification)  
[3. Methodology](#3-methodology)  
[4. Development and Results](#4-development-and-results)  
[5. Conclusions and Recommendations](#5-conclusions-and-recommendations)  
[6. References](#6-references)  
[Attachments](#attachments)

## <a name="c1"></a>1. Introduction
Daiichi Sankyo is a Japanese multinational pharmaceutical company with more than 100 years of operating history and a presence in more than 20 countries worldwide, employing approximately 16,000 people globally (1). The company is the second-largest pharmaceutical company in Japan by revenue, having reported revenue exceeding JPY 1.278 trillion in 2022 (2). In Brazil and across Latin America, the company maintains consolidated operations focused on the development and commercialization of innovative therapies, with a primary focus on oncology and cardiovascular disease (1). Through continuous investment in research, strategic partnerships, and regional expansion, the company seeks to broaden patient access to advanced healthcare solutions while consolidating its competitive position in the pharmaceutical market.

One of the company's central strategic challenges concerns estimating the potential demand for specialized healthcare services among patients covered by non-vertically integrated health insurance operators. Whereas demand can be reasonably estimated within vertically integrated healthcare networks — in which the insurance operator and the service provider belong to the same structure — visibility into patient allocation is considerably more limited when operators and specialized providers function independently. This gap in direct information hinders the accurate estimation of the number of patients likely to require specific treatments, reducing the effectiveness of the company's market planning, resource allocation, and access strategies. Addressing this challenge therefore requires a more reliable approach to anticipating potential patient demand based on available historical and demographic data.

**References**

1. Daiichi Sankyo, Inc. Company profile [Internet]. Basking Ridge (NJ): Daiichi Sankyo US; 2026 [cited 2026 Aug 3]. Available from: https://daiichisankyo.us/corporate-information
2. Wikipedia. Daiichi Sankyo [Internet]. San Francisco: Wikimedia Foundation; 2026 [cited 2026 Aug 3]. Available from: https://en.wikipedia.org/wiki/Daiichi_Sankyo


## <a name="c2"></a>2. Objectives and Justification
### 2.1 Objectives
```
Briefly describe the general and specific objectives of your business partner.

Remove this block at the end
```

### 2.2 Proposed Solution
```
Briefly describe your predictive model proposal and how it intends to solve the problem while meeting the objectives.

Remove this block at the end
```

### 2.3 Justification
```
Provide a brief rationale for your proposed solution, its potential, benefits, and how it stands out.

Remove this block at the end
```

## <a name="3-methodology"></a>3. Methodology
```
Describe the CRISP-DM methodology and its development stages, citing theoretical references.
You should only list the methods without yet describing how they were applied or the results obtained.

Remove this block at the end
```

## <a name="c4"></a>4. Development and Results
### 4.1. Problem Understanding
#### 4.1.1. Industry Context
```
Describe the main players, business models, and trends regarding predictive models.

Remove this block at the end
```
#### 4.1.2. SWOT Analysis
```
Insert your SWOT analysis here.

Remove this block at the end
```

#### 4.1.3. General Solution Planning
```
a) What data is available (source and content – e.g. Purchasing department data describing suppliers).
b) What is the proposed solution (may be a summary of Section 2.2).
c) How the proposed solution will be used.
d) What benefits the proposed solution brings.
e) What will be the success criteria.

Remove this block at the end
```

#### 4.1.4. Value Proposition Canvas
```
Insert your canvas here.

Remove this block at the end
```

#### 4.1.5. Risk Matrix

<div align="center">
  <img src="../assets/risk_matrix.png">
</div>

<div align="center">
  <strong>Figure 2 — Risk Matrix.</strong><br><em>Source: own elaboration.</em>
</div>


#### 4.1.5.1 Probability scale

&emsp;  The project heatmap defines the following probability levels:

| Probability | Level |
|---:|---|
| 10% | Very Low |
| 30% | Low |
| 50% | Moderate |
| 70% | High |
| 90% | Very High |

&emsp;  Probability refers to the chance that the **risk event will materially affect the project** (or that an opportunity benefit will be materially realized), not merely to the existence of its underlying cause. A structural limitation may therefore be certain while the associated risk event has a lower probability because controls or alternative methods can reduce its effect.

#### 4.1.5.2 Impact scale

&emsp;  Impact is assessed according to its effect on model validity, patient/provider estimates, project delivery, scalability and decision usefulness.

| Impact | Interpretation |
|---|---|
| Very Low | Negligible effect on project objectives. |
| Low | Limited effect and minor rework. |
| Moderate | Relevant effect, but the MVP remains viable. |
| High | Material effect on validity, delivery or business usefulness. |
| Very High | Threatens the project's central inference or may lead to materially misleading decisions. |

#### 4.1.5.3 Classification and response criteria

&emsp;  The supplied project heatmap is the controlling classification method. Threat responses follow **Avoid, Mitigate, Accept** or **Transfer/Share** strategies. Opportunity responses follow **Exploit, Enhance, Accept** or **Share** strategies.

&emsp;  After screening the complete preliminary inventories, the ten threats and ten opportunities below were retained as the **final project baseline** because they represent the material uncertainties selected for active management. Each item explicitly includes its type, description, probability and justification, impact and justification, priority classification, response plan and responsible role.

#### 4.1.5.4 Risk Register

| ID | Risk | Type | Description | Probability | Probability justification | Impact | Impact justification | Classification | Response plan | Responsible |
|---|---|---|---|---:|---|---|---|---|---|---|
| **R01** | **Market-share ambiguity may cause incorrect provider allocation** | Real / observed ambiguity | The denominator, weighting and aggregation logic of the supplied market-share variable are not formally validated, which may lead to incorrect allocation logic. | 50% | the denominator and weighting logic are currently unresolved, and the TAPI explicitly states that the regional market-share percentages probably **do not sum to 100%** because they were originally calculated against the entire country. | High | Incorrect interpretation can materially distort provider-level estimates and rankings, although the project can still proceed using alternative allocation logic. | **High Priority** | **Prevention:** obtain and approve the field definition before target/allocation logic is frozen. **Mitigation:** preserve raw and normalized values, validate totals by operator/plan/geography and run sensitivity tests. **Contingency:** if semantics remain unresolved, exclude the variable as an authoritative allocation rule and use it only as a documented exploratory proxy. | Data Lead + Business/Domain Lead |
| **R02** | **Claims-to-patient conversion may materially bias patient estimates** | Real / structural | TISS records billed healthcare events and procedures rather than identified unique patients, creating a structural conversion problem between claims volume and patient volume. | 90% | The conversion issue is unavoidable whenever unique patients are estimated, and no direct patient identifier is available in the selected source. | Very High | Patient potential is the project's core unit of analysis; a biased conversion changes the target itself and propagates through all downstream predictions and rankings. | **High Priority** | **Prevention:** prohibit one-claim/one-patient assumptions and define the conversion methodology before modeling. **Mitigation:** distinguish claims, procedures, treatment episodes and estimated patients; use evidence-based utilization ranges and validate against demographic/epidemiological constraints. **Contingency:** if unique-patient estimation cannot be defended, report a relative demand/potential index instead of literal patient counts. | ML Lead + Clinical/Domain Lead |
| **R03** | **Treatment eligibility may be materially misestimated due to unavailable biomarkers** | Real / structural | TISS/ANS claims do not directly contain laboratory results such as HER2 status, so treatment-specific eligibility must be inferred indirectly. | 70% | Biomarker absence is certain, but validated clinical proxies and external prevalence evidence can reduce the chance that this limitation materially distorts the final estimate. | Very High | If eligibility is materially misestimated, the addressable patient population can be substantially overstated or understated, affecting every treatment-specific forecast and prioritization decision. | **High Priority** | **Prevention:** define and validate eligibility proxies with clinical guidelines and the Daiichi Sankyo business/domain team before target construction. **Mitigation:** classify criteria as observed, proxy-derived or unavailable; use justified external prevalence ranges and propagate uncertainty. **Contingency:** if eligibility cannot be defensibly estimated, restrict the MVP to disease-potential estimation and explicitly exclude drug-specific eligibility claims. | Clinical/Domain Lead + ML Lead |
| **R04** | **Model validity may not be reliably demonstrated due to the absence of ground truth** | Real / observed | The true provider-level number and allocation of potential patients in the non-verticalized market are not directly observed, limiting conventional supervised validation. | 90% | No validated provider-level target is currently available, and this limitation directly affects model evaluation throughout the project. | Very High | A model may achieve strong internal metrics against an inadequate proxy while failing to represent real patient potential, undermining both scientific credibility and business use. | **High Priority** | **Prevention:** define the validation protocol and acceptance criteria before final model selection. **Mitigation:** triangulate temporal/geographic holdouts, epidemiological benchmarks, beneficiary constraints, simple baselines and expert/business plausibility. **Contingency:** if provider-level truth remains unavailable, position the product as an estimation/decision-support framework with triangulated validity rather than an exact-patient predictor. | ML/Validation Lead |
| **R05** | **Patient mobility may cause incorrect provider-level allocation** | Real / structural | Oncology patients may travel between municipalities and specialized providers, so residence-based or fixed-share allocation may not reflect real treatment flows. | 50% | Mobility is common, but its material effect varies by geography and can be reduced through distance, access and referral-flow modeling. | High | Incorrect flow assumptions can materially distort provider rankings, but they do not necessarily invalidate regional patient totals or the entire demand-estimation component. | **High Priority** | **Prevention:** avoid deterministic residence-to-provider rules as the default allocation method. **Mitigation:** incorporate distance/travel time, network access, specialization and probabilistic allocation where reliable; validate against known referral patterns. **Contingency:** if provider flow cannot be validated, keep predictions at the geographic level where evidence is defensible and label provider allocation as a secondary estimate. | Data Science Lead |
| **R06** | **Data integration errors may bias the analytical dataset** | Potential, with observed precursors | Combining ANS/TISS, beneficiary, operator and provider datasets with different keys, granularities and periods may create duplicates, unmatched records or silent data loss. | 70% | Multiple heterogeneous sources must be joined and inconsistent export coverage has already been observed, making integration errors more likely than not. | High | Integration failures can bias features and predictions and create significant rework, although robust quality controls can usually detect and correct them. | **High Priority** | **Prevention:** define canonical grains, keys, expected cardinalities and data contracts before integration. **Mitigation:** automate row-count, uniqueness, unmatched-key, temporal-alignment and schema tests; maintain lineage. **Contingency:** block downstream training when critical tests fail and use the last validated snapshot until the source/export is corrected. | Data Engineering Lead |
| **R07** | **The North-region model may not generalize to Brazil** | Potential | The North-region MVP may learn relationships that do not transfer to other regions with different demographics, provider density, insurer structures and care flows. | 30% | The North was selected mainly for computational feasibility rather than national representativeness, so a material generalization gap is plausible. | Very High | Unsupported nationwide extrapolation can generate materially incorrect patient estimates and provider rankings across Brazil. | **High Priority** | **Prevention:** communicate the first validated solution explicitly as a North-region MVP and avoid national claims. **Mitigation:** parameterize geography, use state-level holdouts, monitor performance and feature stability by state and define external-region validation gates. **Contingency:** if transfer performance is poor, recalibrate/retrain or maintain regional/hierarchical models rather than one national model. | ML Lead |
| **R08** | **Computational constraints may materially limit data coverage or model iteration** | Real / observed | Large historical TISS/provider datasets may exceed available memory or runtime, potentially restricting geography, history, feature richness or modeling iterations. | 50% | Resource limitations exist, but efficient storage, processing and aggregation can substantially reduce the chance that they prevent an adequate MVP. | Moderate | If they become binding, compute limits can reduce coverage, experimentation and reproducibility and consume time needed for validation. | **High Priority** | **Prevention:** benchmark representative workloads and design for efficient processing before full-scale runs. **Mitigation:** use Parquet, partitioning, column pruning, efficient engines, caching and incremental processing; track runtime and peak memory. **Contingency:** if the full scope remains infeasible, reduce time window or granularity through a documented and statistically justified strategy rather than ad hoc truncation. | Data Engineering/Platform Lead |
| **R09** | **Scope ambiguity may compromise delivery of the validated predictive core** | Real / observed ambiguity | The brief combines classical demand prediction with provider allocation/optimization involving distance, capacity and technology compatibility within a ten-week project. | 30% | The ambiguity exists, but it is strongly controllable through explicit prioritization, scope gates and partner decisions. | High | If unmanaged, scope expansion can divert effort from target definition and validation, resulting in incomplete or weakly validated core deliverables. | **High Priority** | **Prevention:** formalize **P0 Demand Estimation**, **P1 Provider Allocation** and **P2 Optimization** with separate Definitions of Done. **Mitigation:** freeze P0 before advanced P2 work and require explicit approval for scope changes. **Contingency:** if time/data deteriorate, remove P2 first and preserve a fully validated P0/P1 solution. | Project Lead / Product Owner |
| **R10** | **Model outputs may be interpreted with false precision** | Potential | Because outputs are inferred from incomplete and indirect evidence, exact-looking point estimates may be interpreted as observed patient counts. | 30% | Misinterpretation is plausible but can be substantially reduced if uncertainty communication is designed into the dashboard from the beginning. | Moderate | Overconfident interpretation can turn a technically reasonable estimate into poor commercial or strategic decisions, especially when provider rankings are close. | **High Priority** | **Prevention:** define uncertainty communication as a dashboard requirement from the start. **Mitigation:** display intervals/scenario ranges, confidence/evidence indicators, reference period and data lag; distinguish observed, estimated and inferred values. **Contingency:** where valid statistical intervals are unavailable, use conservative/base/upper scenarios and qualitative confidence rather than unsupported precise counts. | ML Lead + UX/Data Visualization Lead |

#### 4.1.5.5 Opportunity Register

| ID | Opportunity | Type | Description | Probability | Probability justification | Impact | Impact justification | Classification | Response and realization plan | Responsible |
|---|---|---|---|---:|---|---|---|---|---|---|
| **O01** | **Validated market-share normalization methodology** | Real / available | Formalizing the market-share semantics and normalization can convert an ambiguous source variable into a reusable provider-participation method. | 70% | The technical normalization is controllable, but realization still depends on obtaining or validating the field semantics. | High | A validated method improves provider-allocation consistency and can be reused for future network snapshots and regions. | **High Priority** | **Exploit:** resolve denominator/weighting, normalize at the correct grain, preserve raw and normalized values, automate total/coverage tests and document/version the methodology. | Data Lead + Business/Domain Lead |
| **O02** | **Claims-to-patient estimation methodology** | Potential | Clinical pathways and utilization evidence may allow a transparent estimation of unique-patient demand from procedure patterns instead of reporting only claims volume. | 50% | Relevant evidence can support estimation, but the absence of patient identifiers makes a sufficiently defensible conversion uncertain within the project. | Very High | If achieved, the methodology directly solves one of the project's central analytical gaps and can become a reusable asset. | **High Priority** | **Enhance:** map relevant TUSS codes to treatment pathways, estimate utilization ranges, calibrate against epidemiological constraints, perform sensitivity analysis and implement the conversion as an independent testable module. | ML Lead + Clinical/Domain Lead |
| **O03** | **Biomarker-adjusted patient eligibility estimation** | Potential | External clinical and epidemiological evidence may refine disease-level estimates into a probabilistic treatment-addressable population. | 30% | Population-level biomarker evidence may be available, but applicability to the specific insured population, indication and treatment line is uncertain. | Very High | A defensible treatment-addressable estimate would substantially increase strategic and commercial usefulness. | **High Priority** | **Enhance:** define indication-specific criteria, identify observed/proxy/unavailable variables, use justified prevalence ranges and propagate eligibility uncertainty into final estimates. | Clinical/Domain Lead + ML Lead |
| **O04** | **Multi-source validation framework without direct ground truth** | Potential / strategic | The lack of one perfect label can be addressed through structured triangulation of independent statistical, epidemiological and business-validation sources. | 70% | Several validation layers are available and can be designed by the team, although their agreement and completeness cannot be guaranteed. | Very High | A successful framework can make the model scientifically defensible despite the lack of exact provider-level labels. | **High Priority** | **Exploit:** combine temporal and geographic holdouts, epidemiological benchmarks, beneficiary constraints, simple baselines and expert plausibility; establish acceptance gates before selecting the final model. | ML/Validation Lead |
| **O05** | **Geospatial patient-flow modeling** | Potential | Patient travel may be modeled as a predictive signal using provider location, network access, travel time and specialization instead of being treated only as allocation noise. | 30% | Realization depends materially on the completeness and quality of provider-location, network and referral information. | High | If validated, flow modeling can improve provider-level allocation and access insights, but it is an enhancement rather than a prerequisite for the core demand estimate. | **High Priority** | **Enhance:** geocode providers, derive distance/travel-time features, compare local/nearest/probabilistic baselines and retain added complexity only when validation or business plausibility improves. | Data Science Lead |
| **O06** | **Reusable automated healthcare-data integration pipeline** | Real / available | A validated data pipeline can turn recurring ANS/TISS updates into a reproducible process rather than a one-off notebook workflow. | 90% | Pipeline architecture, quality checks and parameterization are largely under direct team control and can be implemented within the project. | High | Reusability reduces manual effort and integration risk while enabling future model and dashboard refreshes. | **High Priority** | **Exploit:** implement Raw → Validated → Standardized → Integrated → Features → Model → Dashboard stages; automate data-quality tests; parameterize geography/time; version data and transformations. | Data Engineering Lead |
| **O07** | **North-region MVP becomes a scalable national framework** | Potential / strategic | A geography-agnostic MVP can serve as a controlled pilot for future national expansion without rebuilding the analytical architecture. | 30% | Technical portability can be designed now, but proving that the framework works nationally requires data and validation beyond the North-region MVP. | Very High | A validated national expansion path would multiply project value and substantially reduce future redevelopment effort. | **High Priority** | **Enhance:** avoid hard-coded states, use national identifiers, isolate regional features, store geography-specific metadata and define external-validation gates and minimum onboarding requirements for new regions. | ML Lead + Data Engineering Lead |
| **O08** | **Compute-efficient architecture enables larger datasets** | Real / available | Resource constraints can be converted into an engineering requirement that increases the amount of data and number of experiments supported by the same hardware. | 70% | Major efficiency gains are feasible, but the extent to which they expand the usable dataset depends on workload characteristics and implementation results. | Moderate | Efficiency can expand temporal/geographic coverage and accelerate iteration, strengthening both the MVP and future scalability. | **High Priority** | **Exploit:** benchmark runtime/memory, use columnar formats and pruning/partitioning, introduce caching and incremental processing and track efficiency per processed data volume. | Data Engineering/Platform Lead |
| **O09** | **Modular prediction + optimization architecture** | Real / available | Separating demand estimation, provider allocation and optimization into independent stages can protect the core MVP while preserving a path for advanced capabilities. | 90% | Modularization is primarily an architectural and scope-management decision under direct control of the project team. | High | separating prediction, allocation and optimization protects the MVP and lowers future extension cost, while preserving a path to **distance-, capacity- and technological-compatibility-aware optimization**. | **High Priority** | **Exploit:** implement P0, P1 and P2 as separate stages with explicit interfaces and independent validation; ensure P0 remains fully usable if P1/P2 are postponed. | Project Lead + ML Lead |
| **O10** | **Uncertainty-aware decision support improves prioritization** | Real / available | Explicit uncertainty can allow users to prioritize not only by expected patient potential but also by the confidence and evidence supporting each estimate. | 90% | Uncertainty calculation and communication are predominantly under team control through modeling, scenario analysis and interface design. | Very High | Confidence-aware prioritization can reduce misuse, increase trust and produce more informed commercial decisions than point-estimate ranking alone. | **High Priority** | **Exploit:** provide ranges/scenarios, confidence and data-quality indicators, reference periods and limitations; support ranking by both expected potential and confidence; validate user understanding through usability testing. | ML Lead + UX/Data Visualization Lead |

#### 4.1.5.6 Risk–Opportunity Traceability

&emsp;  Opportunities do not cancel their related threats. They show how the same uncertainty can generate additional project value when actively managed.

| Risk | Related opportunity | Relationship |
|---|---|---|
| R01 | O01 | Resolve market-share ambiguity and convert it into a validated normalization method. |
| R02 | O02 | Reduce claims-to-patient estimation bias by creating an evidence-based conversion method. |
| R03 | O03 | Reduce eligibility misestimation through transparent, probabilistic biomarker-adjusted population estimates. |
| R04 | O04 | Strengthen evidence of model validity through triangulated validation despite missing ground truth. |
| R05 | O05 | Transform patient mobility from an allocation-error source into a potential predictive signal. |
| R06 | O06 | Convert integration complexity into a validated and reusable data pipeline. |
| R07 | O07 | Use the North as a controlled pilot for a nationally portable architecture. |
| R08 | O08 | Turn computational limitations into an efficiency and scalability requirement. |
| R09 | O09 | Resolve scope ambiguity through independently valid analytical stages. |
| R10 | O10 | Convert unavoidable uncertainty into better decision-support information. |

#### 4.1.6. Personas
```
Insert your Personas here (indicate whether they are users of the model and/or affected by the model).

Remove this block at the end
```

#### 4.1.7. User Journeys
```
Insert your user journey maps here for model users.

Remove this block at the end
```

#### 4.1.8. Privacy Policy
```
Insert your privacy policy here in accordance with LGPD (Brazilian Data Protection Law).

Remove this block at the end
```

### 4.2. Data Understanding

#### 4.2.1. Data Exploration
```
Present basic descriptive statistics for each column, identify whether the column is numeric or categorical. Include at least 3 graphs showing relationships between selected columns.

Remove this block at the end
```

#### 4.2.2. Data Preprocessing
```
Describe which cleaning actions were taken (e.g. handling of missing values and outlier removal) and what transformations were applied (e.g. normalization and encoding).
If there are outliers, state which ones and what corrections will be applied.

Remove this block at the end
```

#### 4.2.3. Hypotheses
```
Describe at least three hypotheses about the relationship between the data and the problem.
Justify each of them.

Remove this block at the end
```

### 4.3. Data Preparation and Modeling
```
If your project is a Supervised Model, present:
a) Data organization (training, validation, and test sets)
b) Problem modeling (feature proposal with full explanation of your reasoning)
c) Model metrics (at least 3)
d) First candidate model and a discussion on its results (metric analysis)

If your project is an Unsupervised Model, present:
a) Problem modeling (feature proposal with full explanation of your reasoning)
b) First candidate model for the problem
c) Justification for the K definition in the model
d) Choice of recommendation system type and justification

Remove this block at the end
```

### 4.4. Model Comparison
```
* Describe and justify the evaluation metric based on what is most important for assessing model quality
* Describe at least three candidate models, their respective algorithms, hyperparameter tunings, and achieved metrics

Remove this block at the end
```

### 4.5. Evaluation
```
* Describe the final predictive model solution and justify its selection. Align your reasoning with Section 4.1, referencing business understanding and personas.
* Describe a contingency plan in case the model fails.
* Discuss model explainability (if applicable) and test the hypotheses.
* Use equations, tables, and visualizations where applicable to support your arguments.

Remove this block at the end
```

## <a name="c5"></a>5. Conclusions and Recommendations
```
Summarize the main results of your project and provide formal recommendations to your business partner regarding the use of the model. You may include suggestions for extra materials such as a detailed user manual in the “Attachments” section.
Also consider people potentially affected by the model’s decisions and provide strategic and ethical recommendations for handling them.

Remove this block at the end
```

## <a name="c6"></a>6. References
```
Include the main references used in your project so that your business partner can look into them if interested.
Remember to format references according to Vancouver standards.

Remove this block at the end
```

## <a name="attachments"></a>Attachments
```
Use this section optionally to attach materials such as user manuals or large supporting documents that do not fit in the main text.

Remove this block at the end
```
