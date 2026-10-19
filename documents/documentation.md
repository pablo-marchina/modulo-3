# Predictive Model of Potential Patient Demand: Documentation - Inteli

## Pathways - Group 03
Anna Castellini, Leonardo Blagevitch, Guilherme Nunes, Maria Clara Bosschart, Matheus Almeida, Oscar Luiggi, Pablo Marchina and Victoria Garcia.

## Table of Contents
[1. Introduction](#1-introduction)
[2. Objectives and Justification](#2-objectives-and-justification)
[3. Methodology](#3-methodology)
[4. Development and Results](#4-development-and-results)
[5. Conclusions and Recommendations](#5-conclusions-and-recommendations)
[6. References](#6-references)
[Attachments](#attachments)

## <a name="c1"></a>1. Introduction
Daiichi Sankyo is a Japanese multinational pharmaceutical company with more than 100 years of operating history and a presence in more than 20 countries worldwide, employing approximately 16,000 people globally [1]. The company is the second-largest pharmaceutical company in Japan by revenue, having reported revenue exceeding JPY 1.278 trillion in 2022 [2,3]. In Brazil and across Latin America, the company maintains consolidated operations focused on the development and commercialization of innovative therapies, with a primary focus on oncology and cardiovascular disease [1]. Through continuous investment in research, strategic partnerships, and regional expansion, the company seeks to broaden patient access to advanced healthcare solutions while consolidating its competitive position in the pharmaceutical market.

One of the company's central strategic challenges concerns estimating the potential demand for specialized healthcare services among patients covered by non-vertically integrated health insurance operators. Whereas demand can be reasonably estimated within vertically integrated healthcare networks - in which the insurance operator and the service provider belong to the same structure - visibility into patient allocation is considerably more limited when operators and specialized providers function independently. This gap in direct information hinders the accurate estimation of the number of patients likely to require specific treatments, reducing the effectiveness of the company's market planning, resource allocation, and access strategies. Addressing this challenge therefore requires a more reliable approach to anticipating potential patient demand based on available historical and demographic data.


## <a name="c2"></a>2. Objectives and Justification
### 2.1 Objectives

**General objective.** Estimate, from historical ANS data, the claims-based utilization proxy for specialized healthcare technologies among health insurance operators that are not vertically integrated with the provider network, closing the visibility gap Daiichi Sankyo already resolves for vertically integrated operators through direct data access.

**Specific objectives**, as defined in the project's assignment term:
1. Structure and clean the relevant ANS datasets (TISS claims, beneficiary demographics, TUSS terminology) and identify correlations between patient profile (sex, age), geography, and service utilization.
2. Train a supervised, classical Machine Learning model (Regression, Decision Tree, or Random Forest, explicitly excluding deep learning) that predicts demand per specialized service, region, and patient profile (sex, age) for non-vertically-integrated operators.
3. Present the model's output through a decision-maker-facing visualization with filters by service, region, and patient profile.

### 2.2 Proposed Solution

The team develops an estimator of potential demand for specialized healthcare services among non-vertically-integrated operators, built from ANS/TISS claims data and the ANS beneficiary census. A transparent stratified-rate table is the reference, and classical Machine Learning models are compared against it. The partner's market-share exports are confidential and are not a model input. The clinical scope is narrowed to oncology, specifically the breast cancer treatment journey, and the geographic scope of the MVP to Brazil's North Region (the seven states AC, AM, AP, PA, RO, RR and TO), as detailed in Section 4.1.3.

#### What the model predicts

TISS records billed claims, not identified unique patients, so a literal one-claim-to-one-patient count cannot be defended (risk **R02**, Section 4.1.5.4). Consistent with R02's own contingency plan, the target is `rate_per_1000`: the number of distinct healthcare events billed for a profile, divided by the active beneficiary links of its municipality, age and sex cell (one exposure value shared by the five services) and multiplied by 1,000. It is a claims-based utilization proxy for demand. The deliverable reports it, and the expected number of events it implies for a given exposure (`rate_per_1000 / 1000 x exposure`), as a relative demand and potential index. It is never reported as a count of patients. Exposure is the number of active medical-plan beneficiary links living in the municipality, so the estimate is tied to where beneficiaries live and not to where the provider is.

#### At what grain

The model works at the grain of beneficiary municipality x service x age bucket x sex. The five services are breast imaging, biopsy and diagnostics, radiotherapy, hormonal and targeted therapy, and other procedures; the age buckets are under 40, 40-49, 50-59, 60-69, 70 and over, and unknown. The July 2025 reference table covers 450 North Region municipalities, 357 of them used for development and 93 held out by a deterministic split, and every profile with positive exposure stays in the table even when it has no billed event.

#### How the final model is chosen

The candidates are a transparent stratified-rate table, which serves as the benchmark, and five tuned classical models (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson and Gradient Boosting), plus one champion from a classical-learners-only automatic search. The held-out municipalities were already used once in the model comparison of Section 4.4, so they cannot choose the final model. The final model is therefore chosen by a pre-registered, one-shot out-of-time test on the months August to December 2025. The candidates, the fit scope, the metric, the decision rule and its numeric margin were committed before any of those months was scored (`assets/final_model/preregistration_art8.json`), and the first run of the test is its official result (a second, disclosed run is reported in §4.5.2). Section 4.5 reports the evaluation and the choice; the test confirmed the stratified-rate table as the final model.

#### What the project delivers

The MVP delivers three components within the project's 10-week cycle: a structured prediction base (Excel/CSV) listing the estimated rate and expected events per municipality, service, age bucket and sex, with flags that mark where the estimate has little or no training support; a basic interactive dashboard with region and patient-profile filters, fed by the model's output; and documented source code (the Jupyter/Colab notebook `8_final_model.ipynb`) covering the final model, its evaluation and how to use the outputs. The prediction base and `8_final_model.ipynb` were completed after the final model was chosen (§4.5), and the dashboard was built in parallel against the same outputs.

### 2.3 Justification

The classical ML approach (Regression, Decision Tree, Random Forest) is required by the project's assignment term rather than chosen freely, but it also fits the actual decision-making context described in Section 4.1.6's personas: commercial stakeholders such as Roberto (Marketing Specialist) need rankings they can act on without understanding the model itself, while data stewards such as Lucas need to defend the model's output to non-technical leadership. Tree-based and regression models keep that explanation tractable in a way a deep learning model would not, without giving up the predictive power the task needs. The automatic search is restricted to classical learners (no deep learning), so it widens the search for a better model without leaving that constraint.

The clinical scope narrows to breast cancer at the partner's own suggestion, given the clinical and strategic relevance of that patient journey, using the Brazilian Society of Clinical Oncology's treatment guidelines as the clinical reference [4]. The North Region MVP lets the team validate the full pipeline, from ANS/TISS ingestion through a trained model to a working dashboard, against one region before deciding whether to extend geographic coverage. The municipality grain gives the partner a result at the level where a service is actually located and where a decision to expand access is made, which a state-level figure would hide.

The out-of-time test is the design choice that most needs defending. A model that is tuned on the same held-out data it is later judged on cannot be trusted, and the project's held-out municipalities had already been used once. Writing the rule down before scoring, scoring once, and keeping the simple rate table as the default unless a challenger clearly beats it means a more complex model is chosen only when the evidence supports it, and not because it looks better in one comparison.

If successful, the model turns raw ANS data into actionable predictive intelligence: it lets Daiichi Sankyo anticipate demand in the non-vertically-integrated market with statistical evidence rather than manual estimation, supporting the strategic access-expansion and resource-allocation decisions described in Section 4.1.3's success criteria.

## <a name="3-methodology"></a>3. Methodology

The methodology used is CRISP-DM (Cross-Industry Standard Process for Data Mining), an industry-standard framework that separates the data mining process into six phases [5]. Although these phases follow a logical order, their sequence is not rigid, and moving back and forth between them is often necessary throughout a project [6]. The six phases are outlined below in the order the framework presents them, and Section 4 reports how this project worked through them.

### 3.1. Business Understanding
The Business Understanding phase establishes the foundation of a CRISP-DM project by translating a project's business context into concrete objectives and requirements before any data is examined. It involves determining the business objectives and success criteria, assessing available resources and constraints, and converting these into specific data mining goals and a project plan [5].

### 3.2. Data Understanding
In the Data Understanding phase, the initial data collection happens, examining the data to identify quality problems such as missing values and duplicate records [5]. It also enables the team to become more familiar with the data and to uncover first insights that may inform the later stages of the process.

### 3.3. Data Preparation
The largest phase, covering approximately 80% of the project, Data Preparation encompasses all the activities needed to construct the final dataset that will be fed to the modeling tool. This phase generally includes five tasks: selecting, cleaning, constructing, integrating and formatting data [5,7].

### 3.4. Modeling
This phase builds and assesses several models based on different modeling techniques, calibrating their parameters to optimal values [5]. Its main tasks are selecting the modeling techniques, generating a test design, building the models and assessing them [7], and since some techniques impose specific requirements on the form of the data, stepping back to the Data Preparation phase is often necessary.

### 3.5. Evaluation
In the Evaluation phase, the models are assessed from a business perspective rather than a purely technical one, checking whether they meet the success criteria defined at the start of the project [6]. Its key objective is to determine whether any important business issue has not been sufficiently considered, and to decide whether to move on to deployment, iterate further, or start a new project [5].

### 3.6. Deployment
The Deployment phase involves integrating the resulting models into an organization's decision-making processes, so that the knowledge gained becomes accessible and usable by the customer [5]. It usually encompasses planning the deployment, planning monitoring and maintenance, producing a final report and reviewing the project, and its complexity can range from generating a simple report to implementing a repeatable process across the enterprise [7].


## <a name="c4"></a>4. Development and Results
### 4.1. Problem Understanding
#### 4.1.1. Market and Industry Analysis
##### 4.1.1.1 Industry Context

While Daiichi Sankyo focuses heavily on innovation in areas such as Cardiology and Oncology, it faces significant competition from other major global pharmaceutical companies operating in the Brazilian market. Three main competitors in these specific therapeutic areas include Roche, which maintains a dominant presence in oncology treatments and targeted therapies; Novartis, which competes directly in both cardiovascular health and oncology; and AstraZeneca, which competes for market share in oncology. These companies continuously vie for market access, aiming to integrate their specialized treatments into the coverage networks of Brazilian health insurance operators.

Daiichi Sankyo is a global pharmaceutical company of Japanese origin, with a primary focus on Cardiology and Oncology. In Brazil, its business model relies on supplying these treatments, exporting to the broader Latin American market, and expanding operations through strategic partnerships. Its "Market Access" area works to understand and predict patient demand within health insurance operators, using public data to guide where the company directs resources and commercial effort.

A major trend in the Brazilian supplementary health sector is the shift towards data-driven strategic planning and the use of artificial intelligence to map healthcare consumption. Stakeholders are increasingly abandoning traditional mathematical models in favor of classical Machine Learning techniques to resolve the complexity of demographic, geographic, and infrastructure variables. Companies also increasingly use public regulatory data from the ANS (Agência Nacional de Saúde Suplementar), such as the TISS and TUSS datasets, to uncover "hidden demand" within non-vertically-integrated health insurance operators, which lets the industry better anticipate patient volume for specific treatments (like breast cancer protocols) and optimize the allocation of health investments across outpatient and hospital settings.


##### 4.1.1.2 Porter’s Five Forces

###### Competitive rivalry (High, but geographically uneven):
The national operator market is characterized as competitive, and the consolidation trend underway since 2006 has not yet pushed the largest regional markets into even moderate concentration [8]. This competitiveness, however, is not uniform: Amapá is the state with the fewest plan options and the highest concentration, and Belo Horizonte sits at the threshold between highly competitive and moderately concentrated [8]. Rivalry is most intense between two distinct operator profiles: vertically-integrated giants, such as Hapvida/NotreDame Intermédica, which has more than 15 million beneficiaries and surpassed 815 owned facilities in 2025 [9], or the Unimed System, with more than 20 million beneficiaries and 38% national market share [10], and smaller, non-vertically-integrated operators, which are financially more fragile, 45% of operators with fewer than one million beneficiaries ended 2025 at a loss [9].

###### Bargaining power of suppliers (Moderate to High):
For a non-vertically-integrated operator, "suppliers" are the hospitals, labs, and credentialed networks it depends on without owning them. Hospitals have been restricting credentialing and reducing coverage terms with operators in recent years, which led hospital groups such as Kora, in Vitória, to launch their own operators rather than remain dependent on operator contracts [11]. This "reverse" verticalization, with hospitals taking on the operator role themselves, increases the bargaining power of the provider link specifically over operators without their own network, the target segment of the predictive model.

###### Bargaining power of buyers (Moderate, and rising):
On one hand, regulatory and judicial pressure functions as a proxy for beneficiary power: assistance-related complaints made up 80.8% of ANS NIP complaints recorded between January and October 2025, and lawsuits against operators accelerated between 2020 and 2024 [12]. On the other, the sector's record profitability in 2025, with a total revenue of 391.6 billion Brazilian Reais and net profit of 24.4 billion Brazilian Reais, with an ROE of 16.4% [13], suggests this power has not yet meaningfully compressed margins at the top of the market. Profit concentration is telling: three of the largest operators captured nearly half of the sector's aggregate profit [13], which shows that smaller, non-vertically-integrated operators have thinner margins and less capacity to absorb utilization shocks, making demand forecasting more critical, not less, for this segment.

###### Threat of substitutes (Moderate):
The most direct substitute to the traditional operator-intermediation model is the health plan launched directly by hospitals, such as Kora [11], Hospital Sagrada Família, and Rede [11], which capture the beneficiary directly without needing an intermediary operator. SUS (the public system) remains a structural backstop substitute, though it's less preferred by those who can afford private coverage. This substitution risk hits non-vertically-integrated operators asymmetrically, since the market's own largest players are the ones building the vertically-integrated substitute.

###### Threat of new entrants (Low to Moderate):
Regulatory barriers are significant: operators must meet ANS capital reserve and financial guarantee requirements, which have become harder for small companies to satisfy, accelerating their exit from the market [8]. Capital intensity also raises the barrier, especially given the verticalization trend, which requires hospital and lab infrastructure investment that a new entrant can hardly replicate [14]. The main entry threat, however, doesn't come from new traditional operators, but from providers (hospitals) migrating into the operator model themselves [11].




#### 4.1.2. SWOT Analysis

<div align="center">
 <img src="../assets/swot-analysis.png">
</div>
<div align="center">
 <strong>Figure 1 - SWOT Analysis</strong><br><em>Source: own elaboration.</em>
</div>

#### Strengths:
 &emsp; Brazil is one of Daiichi Sankyo's three largest markets globally. Since 2022, oncology has been the company's main growth driver in the country, helping the Brazilian subsidiary reach R$2.1 billion in annual revenue by July 2025, supported by a diversified portfolio spanning cardiology, psychiatry, and oncology [15]. These figures reflect the strength of the company's position in Brazil and its broader influence within the pharmaceutical market. To reinforce this position, Daiichi Sankyo announced in December 2024 an investment of R$420 million to expand local manufacturing, with the goal at that time of doubling revenue to R$1.8 billion within five years, an investment that also increases the company's production capacity [16]. Another key strength is the company's strong local R&D commitment, which generates Brazil-specific clinical data to support regulatory approvals and reinforces its institutional reputation in the market [17].

#### Weaknesses:
 &emsp; Brazil represents only between 2.5% and 3% of Daiichi Sankyo's global sales [16], a relatively low share of the company's global portfolio that limits its ability to benefit from broader economies of scale and may reduce its strategic priority relative to larger markets. According to the commercial strategist RWE leader from Daiichi Sankyo, this low percentage can be partly explained by the company's pricing strategy, pricing drugs at more accessible levels to maintain market access given Brazilians' comparatively lower purchasing power. The company also relies heavily on the private segment rather than on guaranteed public-system revenue: most of its Brazilian revenue depends on private insurers and hospitals, while sales to Brazil's public health system (SUS) currently account for only about 10% of activity [16]. Limited visibility into patient demand from non-vertically-integrated health insurance operators compounds this, restricting accurate market sizing within the private segment and limiting the company's ability to reach it effectively [18].


#### Opportunities:
 &emsp; A significant opportunity is the substantial unmet oncology demand in Brazil, as breast cancer alone affects more than 66,000 women in the country [19]. The company's plans to expand distribution across Latin America from its Brazilian manufacturing base, and to incorporate Daiichi Sankyo medicines into SUS [16], could help it grow, gain greater market share, meet existing demand, and expand its geographical reach. Its two established global alliances, with AstraZeneca and MSD, may also enable upcoming oncology product launches in Brazil [16], letting it serve customers more efficiently and diversify its portfolio further.

#### Threats:
 &emsp; Competing pharmaceutical companies such as Roche, a global leader in oncology, represent a major threat to Daiichi Sankyo by directly competing for the same patient base [20]. A major hospital network in Brazil, a large purchaser of Daiichi Sankyo's antibody-drug Enhertu, is currently facing a financial crisis that has stalled treatments and purchases, potentially affecting patient access and complicating demand forecasting [21]. The yen has also weakened against the dollar and the euro, inflating costs and posing further financial challenges [21]. The 2026 Brazilian elections may introduce further uncertainty too, as there is concern that new political pressure on health insurance plans could extend to the regulation of hospitals, clinics, medicines, and medical devices [16].

#### 4.1.3. General Solution Planning
##### The data provided


The project uses two primary sources of data. First, it uses public data from the ANS Open Data Repository, which contains the TISS dataset detailing healthcare-resource consumption in outpatient and hospital settings, together with health-plan information, consolidated beneficiary demographics, and TUSS terminology mappings. The second source is supplied by the project partner through the authorized Drive workspace and contains market-share distributions of health-insurance plans and medical providers for Brazil's North Region (Região Norte). July 2025 (202507) is the temporal baseline for the referral network and the anchor for comparability across analyses.


##### The proposed solution


To address the challenge of estimating potential demand for specialized care in non-vertically integrated structures, the project develops a machine-learning predictive model that estimates claims-based utilization of specialized healthcare services (billed events per 1,000 beneficiaries) as a proxy for that demand, with an initial clinical scope focused on oncology and the breast-cancer treatment journey.


##### How it will be used


The project produces a dashboard fed by structured data files (Excel/CSV) generated by the model, listing estimated utilization by specialized service and region. The application, designed for decision-makers within Daiichi Sankyo's Market Access and Pricing teams, provides data-backed statistical evidence for negotiations with hospitals and healthcare providers and helps prioritize commercial efforts where estimated utilization is highest.


##### The benefits


The solution lets Daiichi Sankyo estimate where specialized care is likely to be used in the non-vertically-integrated market, so strategic and marketing decisions can rest on evidence from claims data rather than guesswork.


##### The success criteria


- MVP Deliverables: Successfully delivering a prototype consisting of documented Google Colab notebooks (detailing the treatment of the ANS dataset), structured prediction files (Excel/CSV) detailing estimated demand per service and region, and an interactive dashboard with dynamic geographic and demographic filters.


- Model Accuracy & Evaluation: Achieving high predictive precision and low error metrics using classical supervised Machine Learning algorithms (such as Random Forest or Decision Trees) to estimate non-vertically integrated demand.


- Strategic Utility: Providing actionable prioritization metrics, such as opportunity rankings or high/medium/low potential segmentations, to directly support commercial decision-making for Daiichi Sankyo's Market Access and Pricing teams.



#### 4.1.4. Value Proposition Canvas
##### Persona 1: Data Analyst

![Value Proposition Canvas: Persona 1](../assets/ValuePropositionCanvas-Persona1.png)

 &emsp;Lucas Moreira is a 33 year old Senior Commercial Data Analyst, working within a partner pharmaceutical company (Daiichi Sankyo), where he serves as the operational data steward between technical developers and business stakeholders. With a bachelor’s degree in Statistics and an MBA in Business Intelligence, his role at the company is to evaluate incoming structured datasets, review output metrics from classical Machine Learning (e.g., regression coefficients, tree feature importance, error margins) models, prepare integrated dashboard views and summary tables for Product Managers and Market Access Teams and validate operator classification rules, to confirm whether an operator is non-vertically integrated or vertically integrated. In other words, Lucas is the persona who takes raw datasets and turns them into validated, defensible insights that leadership can act on.

 &emsp;His main pain and frustration come from the fact that he deals with incomplete or inconsistent third-party datasets, which forces him into hours of manual rework, being responsible for reformatting Excel and CSV spreadsheets. On the other hand, he struggles with pressure from non-technical commercial leaders, who want exact point predictions and fail to understand confidence intervals and baseline regression variance, meaning that he constantly has to defend statistical subtlety to an audience that wants certainty. His main goal is to automate parts of data validation while preserving and strengthening his ability to explain why the model produced a given result.

 &emsp;The predictive model reduces manual data-wrangling through automated checks and standardized tables and provides a clear trail supporting every number when a commercial leader asks why a specific non-vertical operator received a particular demand score. By generating regional demand forecasts using interpretable classical ML approaches such as regression and decision trees, the solution addresses his biggest pains directly.

 &emsp;Before, Lucas had to manually calculate static demand estimates in large spreadsheets using basic historical averages, leading to high error rates and slow turnarounds. Now he reviews automated tabular pipeline outputs from Decision Tree/Regression models, verifying accuracy before releasing validated demand rankings to commercial teams. This gives him the interpretability and traceability he needs to do his job with confidence in front of people who don't think in statistical terms.

##### Persona 2: Project Manager

![Value Proposition Canvas: Persona 2](../assets/ValuePropositionCanvas-Persona2.png)

 &emsp;Camila Nakamura is a 41 year-old product manager at Daiichi Sankyo, with a bachelor’s degree in pharmacology and an MBA in Healthcare Management. She spent 8 years at Pharma Market Access at the company, most recently as a strategy lead for treatment access expansion and resource allocation, with a focus on the intersection of commercial strategy and health economics, such as cost-effectiveness, ANS supplementary health dynamics, operator typologies and market tendencies. As the strategic owner in the AI and Machine Learning (ML) chain, her job is to take demand estimates and turn them into commercial market access strategies that leadership can greenlight, apart from evaluating non-vertical operator demand forecasts to decide where to prioritize market entry and where to place specialized technologies, assess cost-effectiveness and opportunity scores to allocate commercial budgets across Brazilian regions and act as the bridge between business outcomes, executive budget approvals, and what actually happens in the field.

 &emsp;Her main pain comes from lacking visibility: non-vertically integrated health plans don't come with the same clear allocation data that vertical networks do, leaving blind spots in her commercial planning. She also has to constantly explain model assumptions to non-technical executives comparing different underlying demands, and fears misallocating expensive pharmaceutical resources because a market size estimate was wrong.

 &emsp;Her main desire is to uncover hidden patient demand in non-vertical operators before competitors do, maximizing access to innovative therapies and technologies while optimizing return on investment (ROI). She wants commercial strategies grounded in transparent, repeatable demand modeling built on official ANS data, not subjective impressions or stale reports, and needs clear, evidence-based proposals and opportunity score matrices to present to the executive committee.

 &emsp;The predictive model offers dashboards that can be filtered dynamically by state, municipality, sex, age group, operator, or technology, generating heatmaps and opportunity rankings; the workflow supports weekly use through executive dashboards, scenario modeling, and exportable strategic summaries for regional budget allocation and market-access proposals. This lets her make proactive, data-backed decisions using utilization estimates from classical ML models trained on regional demographic profiles.

 &emsp;The predictive models give her visibility into non-vertical operators by estimating where specialized care is most likely to be used, a defensible starting point for directing commercial resources and expanding patient access.

##### Persona 3: Marketing and Key Account Strategist

![Value Proposition Canvas: Persona 3](../assets/ValuePropositionCanvas-Persona3.png)

 &emsp;Roberto Alves is a 36 year old Marketing Specialist, with a BA in Marketing & Communications. He has spent the last 4 years at Daiichi Sankyo working as an account strategist, messenger, and campaign planner, so he needs clear and reliable rankings that show who to target and why, without having to use the model himself. His daily work includes developing commercial value propositions and accounts targeting non-vertical operators based on predicted medication volume, running account strategy meetings with account managers, matching sales efforts to expected demand, tracking results, and sharing feedback with the data team.

 &emsp;His main struggles are that he doesn't understand predictive modeling, statistical terminology, or complex ANS data structures, and gets frustrated when code or jargon are present. This causes him to lose credibility with operator clients when he shows up with inaccurate or unorganized demand leads, and because every account is listed as "high priority," he can't prioritize them.

 &emsp;To relieve his pains, clear lists of health plans ranked by demand (High, Medium, Low) should be created, with brief explanations for the ranking, replacing confusing model metrics with intuitive parameters like age, sex, and location so score explanations are instant and foolproof. Roberto also wants to save research time, to increase his chances of winning proposals.

 &emsp;The predictive model provides an interactive dashboard with clear visual indicators, opportunity rankings, natural-language demand drivers (such as high female 40–60 density for breast-cancer pathways) suitable for client pitches, the main demographic drivers behind each score, and summarized Excel and CSV exports for monthly account planning, with non-vertical operators separated by estimated demand and priority.

#### 4.1.5. Risk Matrix

<div align="center">
 <img src="../assets/risk_matrix.png">
</div>

<div align="center">
 <strong>Figure 2 - Risk Matrix.</strong><br><em>Source: own elaboration.</em>
</div>


#### 4.1.5.1 Probability scale

&emsp; The project heatmap defines the following probability levels:

| Probability | Level |
|---:|---|
| 10% | Very Low |
| 30% | Low |
| 50% | Moderate |
| 70% | High |
| 90% | Very High |

&emsp; Probability refers to the chance that the **risk event will materially affect the project** (or that an opportunity benefit will be materially realized), not merely to the existence of its underlying cause. A structural limitation may therefore be certain while the associated risk event has a lower probability because controls or alternative methods can reduce its effect.

#### 4.1.5.2 Impact scale

&emsp; Impact is assessed according to its effect on model validity, patient/provider estimates, project delivery, scalability and decision usefulness.

| Impact | Interpretation |
|---|---|
| Very Low | Negligible effect on project objectives. |
| Low | Limited effect and minor rework. |
| Moderate | Relevant effect, but the MVP remains viable. |
| High | Material effect on validity, delivery or business usefulness. |
| Very High | Threatens the project's central inference or may lead to materially misleading decisions. |

#### 4.1.5.3 Classification and response criteria

&emsp; The supplied project heatmap is the controlling classification method. Threat responses follow **Avoid, Mitigate, Accept** or **Transfer/Share** strategies. Opportunity responses follow **Exploit, Enhance, Accept** or **Share** strategies.

&emsp; After screening the complete preliminary inventories, the ten threats and ten opportunities below were retained as the **final project baseline** because they represent the material uncertainties selected for active management. Each item explicitly includes its type, description, probability and justification, impact and justification, priority classification, response plan and responsible role.

#### 4.1.5.4 Risk Register

| ID | Risk | Type | Description | Probability | Probability justification | Impact | Impact justification | Classification | Response plan | Responsible |
|---|---|---|---|---:|---|---|---|---|---|---|
| **R01** | **Market-share ambiguity may cause incorrect provider allocation** | Real / observed ambiguity | The denominator, weighting and aggregation logic of the supplied market-share variable are not formally validated, which may lead to incorrect allocation logic. | 50% | The denominator and weighting logic are currently unresolved, and the TAPI explicitly states that the regional market-share percentages probably **do not sum to 100%** because they were originally calculated against the entire country. | High | Incorrect interpretation can materially distort provider-level estimates and rankings, although the project can still proceed using alternative allocation logic. | **High Priority** | **Prevention:** obtain and approve the field definition before target/allocation logic is frozen. **Mitigation:** preserve raw and normalized values, validate totals by operator/plan/geography and run sensitivity tests. **Contingency:** if semantics remain unresolved, exclude the variable as an authoritative allocation rule and use it only as a documented exploratory proxy. | Data Lead + Business/Domain Lead |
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
| **O09** | **Modular prediction + optimization architecture** | Real / available | Separating demand estimation, provider allocation and optimization into independent stages can protect the core MVP while preserving a path for advanced capabilities. | 90% | Modularization is primarily an architectural and scope-management decision under direct control of the project team. | High | Separating prediction, allocation and optimization protects the MVP and lowers future extension cost, while preserving a path to **distance-, capacity- and technological-compatibility-aware optimization**. | **High Priority** | **Exploit:** implement P0, P1 and P2 as separate stages with explicit interfaces and independent validation; ensure P0 remains fully usable if P1/P2 are postponed. | Project Lead + ML Lead |
| **O10** | **Uncertainty-aware decision support improves prioritization** | Real / available | Explicit uncertainty can allow users to prioritize not only by expected patient potential but also by the confidence and evidence supporting each estimate. | 90% | Uncertainty calculation and communication are predominantly under team control through modeling, scenario analysis and interface design. | Very High | Confidence-aware prioritization can reduce misuse, increase trust and produce more informed commercial decisions than point-estimate ranking alone. | **High Priority** | **Exploit:** provide ranges/scenarios, confidence and data-quality indicators, reference periods and limitations; support ranking by both expected potential and confidence; validate user understanding through usability testing. | ML Lead + UX/Data Visualization Lead |

#### 4.1.5.6 Risk–Opportunity Traceability

&emsp; Opportunities do not cancel their related threats. They show how the same uncertainty can generate additional project value when actively managed.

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

##### Persona Choice Justification

Lucas Moreira, Camila Nakamura, and Roberto Alves were chosen because, together, they span the decision lifecycle identified during alignment sessions with Daiichi Sankyo, rather than trying to model every stakeholder. Each represents a point in that lifecycle where data risk, strategic translation, or field adoption tends to break down.

![alt text](../assets/lucasMoreiraProfile.png)

###### Lucas Moreira (Data Steward & Senior Commercial Data Analyst): Technical Verification & Governance

Audits feature pipelines (ANS and demographic inputs) and model error distributions, closing the upstream trust gap. Lucas acts as the gatekeeper, ensuring automated operator classifications meet internal compliance and accuracy baselines before outputs reach commercial teams.

![CamilaNakamura](../assets/camilaNakamuraProfile.png)

###### Camila Nakamura (Product Manager): Tactical Planning & Market Access Strategy

Bridges data insights and resource allocation. Working under time pressure, Camila needs dynamic cohort filtering (state, municipality, age, sex, technology) to evaluate non-vertical operator potential and build market access proposals for Oncology and Cardiology pathways without manual SQL or data-engineering work.

![alt text](../assets/robertoAlvesProfile.png)

###### Roberto Alves (Marketing & Key Account Strategist): Field Execution & B2B Account Planning

Needs model outputs he can use in client-facing negotiations without interpreting raw feature weights or code, so he relies on simplified explainability features that translate model logic into visual priority tiers (High/Medium/Low) alongside actionable clinical drivers for targeted B2B account planning.

###### Note:
Most of the material used as reference for the confection of the personas was actually obtained from the two meetings that were held with Daiichi Sankyo. The references cited in the personas' visual representations were used as a way to further solidify the decision of choosing the roles that were chosen.

The meeting notes (mostly roughly transcribed phrases and observations) are kept outside this repository.

##### Closed-Loop Integration:
These personas do not operate in a vacuum; they form an operational feedback loop. Upstream governance by Lucas provides the trusted foundation for Camila's tactical targeting. As Roberto executes in the field, qualitative account outcomes and operator responses are fed back into the workflow to audit model utility, informing Camila's next planning cycle and triggering Lucas's pipeline re-evaluations.

##### Stakeholder Map and Power / Interest Matrix
A stakeholder map takes the project's stakeholders, a set that also includes the personas above, and organizes them by operational proximity to the platform: core hands-on users, direct internal/field contributors, and the indirect external ecosystem, showing who actually touches the system day to day. A power/interest matrix then reclassifies the same stakeholders by organizational authority versus reliance on the model's output, to determine how much engagement effort each one warrants, from close collaboration to simple monitoring. Together, they turn the persona profiles into a plan for where to focus communication and involvement as the project moves forward.

![circularStakeholderMap](../assets/stakeholderMapCircular.png)

![PowerInterest](../assets/stakeholderMapPowerInterestMatrix.png)


#### 4.1.7. User Journeys

Within the project, the user-journey framework is applied as follows: an as-is map is created for each of the three personas, while a single to-be map is developed for Lucas Moreira. This choice reflects that Lucas's to-be journey captures many of the concepts and pain points present across all three personas' as-is journeys. To illustrate each persona's pains more clearly, the overall journey is divided into before- and after-solution stages, with the to-be map representing the complete process once the solution is in use. Below are the three as-is journey maps, each representing a persona's process before the solution.

<div align="center">
 <img src="../assets/camilaNakamuraJourneyMap1.png">
 <img src="../assets/camilaNakamuraJourneyMap2.png">
</div>

<div align="center">
 <strong>Figure 3 - Camila Nakamura's User Journey (As-Is)</strong><br><em>Source: own elaboration.</em>
</div>

##### Phase 1: GATHER
Camila starts by pulling together whatever exists: a months-old annual report, fragmented beneficiary counts, and historical data borrowed from vertically-integrated operators as a rough proxy. The gap is structural, not just inconvenient: non-vertical operators aren't required to report the same ANS beneficiary breakdowns that vertical operators are, so no single source actually covers the population she needs to estimate. That specific gap is what makes the eventual proposal hard to defend as data-driven rather than assumed.

Emotion: anticipatory discouragement. She senses, before she's even started analyzing, that the material won't hold up.

##### Phase 2: INTERPRET
Without direct allocation data for that population, Camila cross-references the fragments she has and fills the rest with intuition and domain experience, effectively guessing where breast cancer demand concentrates, with no repeatable method to fall back on if questioned later.

Emotion: quiet anxiety and isolation. She's deciding alone, with no way to check whether she's right.

##### Phase 3: BUILD
She turns that interpretation into a preliminary regional ranking and a budget-allocation draft. Without a formal score behind it, each number is also a personal bet, one she starts pre-justifying before anyone has even asked a question.

Emotion: vulnerability. This is the peak tension point: she's about to put her name on numbers she can't fully back with evidence.

##### Phase 4: PRESENT
She brings the proposal to the executive committee within the week and, when challenged on the numbers, has no audit trail to point to, only her own reasoning, delivered live, in front of the people deciding.

Emotion: exposure and exhaustion. The dominant feeling is public vulnerability rather than confidence.

##### Camila's Expectations
The four opportunities present on the journey map point directly to what Camila brings into the scenario as expectations. She expects the underlying data to be as complete for non-vertical operators as it already is for vertical ones, the gap the Gather phase exposes. And she expects to walk into the committee meeting with a traceable rationale she can cite on the spot, rather than one she has to reconstruct under pressure, the gap the Present phase exposes.

<div align="center">
 <img src="../assets/LucasMoreiraJourneyMap1.png">
 <img src="../assets/LucasMoreiraJourneyMap2.png">
</div>

<div align="center">
 <strong>Figure 4 - Lucas Moreira's User Journey (As-Is)</strong><br><em>Source: own elaboration.</em>
</div>
<br>
The quote attached to each phase records the persona's own voice at that moment of the process, while the opportunities band below the map states what the solution would change in that specific phase. Every action described here traces back to a pain documented in Section 4.1.4, rather than representing a general inconvenience.

##### Phase 1: GATHER
Lucas begins the cycle by receiving structured and semi-structured datasets from third parties and internal areas, in Excel and CSV, with no standardized schema, and complements them with ANS public records such as TISS/TUSS, beneficiary demographics and market share. He also has to check by hand whether each operator is vertically or non-vertically integrated, applying classification rules he keeps in memory and in past spreadsheets. The structural problem of this phase is that nothing validates the files before he opens them: missing columns, duplicated records and inconsistent identifiers only surface once he is already working inside each file.

Emotion: guarded caution. Experience has taught him the files will be incomplete, so he starts the week expecting problems he cannot see yet.

##### Phase 2: INTERPRET
Preparation consumes the analysis window. Lucas reformats spreadsheets by hand, renaming columns, fixing encodings and standardizing municipality and operator identifiers, and reconciles the same operator appearing under different names across different sources. Decisions about missing and outlier values are made case by case, with no documented rule that can be repeated in the next cycle, which means the same work is redone from scratch every time the ANS data is updated.

Emotion: frustration. This is the lowest point of his journey, hours of rework that produce no analytical insight and leave no reusable trace.

##### Phase 3: BUILD
With the time that remains, Lucas builds static demand estimates in large spreadsheets, using historical averages as the main method. A structural limitation appears here: TISS records billed events and procedures rather than identified unique patients, so converting procedures into an implied patient count depends on an assumption he has no defensible method to support. He then assembles summary tables and dashboard views for Product Managers and Market Access, formatting each one manually, and closes the estimate with a wide error margin and no room for a second pass.

Emotion: unease. He is focused on the analysis, but aware that the method is weaker than the commercial decision it will support.

##### Phase 4: PRESENT
Lucas presents the estimates to non-technical commercial leaders who expect a single exact figure. When he tries to explain confidence intervals and baseline variance, the audience reads uncertainty as weak analysis rather than as honest measurement. Worse, if asked why a given non-vertical operator received a particular demand score, he cannot point to a stored trail, because the reasoning lives in formulas he built ad hoc for that cycle. In practice he ends up defending a point estimate he does not fully trust.

Emotion: exposure. His statistical caution is interpreted as a lack of answers, and the credibility of the analysis rests on him personally rather than on a documented method.

##### Lucas's Expectations
The four opportunities on the map correspond directly to what Lucas brings into this scenario as expectations. He expects inputs that arrive standardized and automatically validated, so that data preparation stops consuming the analysis window, and a classification of vertical versus non-vertical operators that is documented and repeatable rather than dependent on memory. He also expects an estimation method that is defensible in front of non-technical leadership, not only fast, and a traceable path from each demand score back to the variables that produced it, which is precisely what the Present phase exposes as missing today.

<div align="center">
 <img src="../assets/RobertoAlvesJourneyMap1.png">
 <img src="../assets/RobertoAlvesJourneyMap2.png">
</div>

<div align="center">
 <strong>Figure 5 - Roberto Alves's User Journey (As-Is)</strong><br><em>Source: own elaboration.</em>
</div>
<br>
Roberto is the downstream persona of the chain: he consumes the model's output without ever operating the model himself. His map therefore shows what happens when a prediction reaches someone who cannot interpret it in its technical form, and each phase below connects back to a pain documented in Section 4.1.4.

##### Phase 1: GATHER
Roberto receives the demand tables produced by the analytics team, in Excel and CSV, with no ranking he can act on. To make them usable he searches for complementary information about each operator manually, consulting public ANS pages, past proposals and notes from previous cycles, and sends follow-up questions to the data team by e-mail, then waits, because the tables arrive without the context he needs. A large share of the commercial cycle is therefore spent on research rather than on selling.

Emotion: neutral start with underlying impatience. He knows the cycle will begin with work that is not his own.

##### Phase 2: INTERPRET
This is where the journey breaks. Roberto opens the file and finds every account labeled high priority, which makes the label meaningless as a decision tool. He skips over the model metrics, since feature weights and error margins mean nothing to him and no plain-language equivalent is provided, and falls back on proxies he can understand, such as operator size, existing relationship and last year's results. The consequence is that he ends up reading the data through intuition and history rather than through the model.

Emotion: frustration. The instrument built to guide his decision is the one part of the material he cannot use.

##### Phase 3: BUILD
Roberto assembles the target account list ordered by criteria he can explain to himself but cannot trace to evidence, and writes a value proposition for each operator by hand, reusing material from previous cycles. He prepares the material for the account strategy meetings with key account managers with no shared source of truth behind the numbers, and cannot state, in a single sentence, why each operator made the list.

Emotion: quiet insecurity. He is building a commercial strategy on instinct while presenting it as data-driven.

##### Phase 4: PRESENT
He runs the account strategy meetings and takes the proposal to the operator, presenting demand arguments he cannot fully substantiate when the client asks where the number comes from. When the leads turn out to be inaccurate or poorly organized in front of the operator, the cost is his own credibility, not the model's. Afterwards he sends feedback to the data team informally, with no structured way to record which predictions matched reality, so the next cycle starts from the same undifferentiated list. This is the point at which the operational loop described in Section 4.1.6 currently fails.

Emotion: exposure followed by resignation. What he learns in the field has nowhere to go, and the same problem returns in the following cycle.

##### Roberto's Expectations
The opportunities mapped for Roberto follow directly from what he expects when he receives the model's output. He expects operators ranked into clear tiers, High, Medium and Low, instead of a flat list where everything is urgent, and a short, plain-language reason behind each ranking, phrased in terms he can repeat to a client. He also expects demand drivers expressed through intuitive parameters such as age, sex and location rather than model metrics, and evidence solid enough to survive a client's follow-up question without improvisation, which is what the Present phase shows he lacks today.

<div align="center">
 <img src="../assets/lucasMoreiraJourneyMapToBe1.png">
 <img src="../assets/lucasMoreiraJourneyMapToBe2.png">
</div>

<div align="center">
 <strong>Figure 6 - Lucas Moreira's User Journey (To-Be)</strong><br><em>Source: own elaboration.</em>
</div>

##### Phase 1: RECEIVE
Lucas starts the cycle by uploading the ANS dataset and setting its scope (North region, breast cancer pathway, non-vertical operators), and then simply waits for the validation report instead of opening each file to see what's inside. Behind the scenes, the system ingests TISS/TUSS records, beneficiary demographics, and market share, automatically checking the schema and flagging missing columns, duplicates, and inconsistent identifiers before any analysis begins. This directly resolves his as-is pain of spending hours re-verifying fragmented, dirty public datasets case by case.

Emotion: relief. He no longer has to brace for a day of manual data cleaning; the problems surface in minutes.

This phase also closes a loop with Roberto: structured field feedback re-enters the cycle here, instead of being lost the way it is today.

##### Phase 2: TRUST
Lucas reviews the flagged records and applies the documented treatment rule instead of deciding case by case, then approves the treated dataset for the cycle. The system standardizes municipality and operator identifiers, reconciles duplicate operator names, and applies the stored rule separating vertical from non-vertical operators, work that used to consume hours of his manual reformatting.

Emotion: growing confidence. The classification no longer depends on his memory or ad hoc judgment call by call.

The standardized base built here feeds directly into Camila's Gather phase, replacing the fragmented regional counts she has to assemble herself today.

##### Phase 3: REVIEW
Lucas runs the utilization estimate and explores it by state, municipality, age band, and sex, comparing scenarios before choosing which numbers to take forward. The system applies interpretable classical models (regression, decision trees) and returns the estimate with its error metrics, displaying in plain language the variables that drove each score, addressing his pain of executives treating predictive models as an unexplainable "black box."

Emotion: engagement. He's finally doing analytical work instead of spreadsheet work.

The preliminary ranking generated here feeds Camila's Build phase, replacing the unscored drafts she currently has to assemble on her own.

##### Phase 4: CONFIRM
Lucas opens the reasoning behind each operator's score, checks whether the drivers make sense, and chooses how to present uncertainty (range, scenario, or confidence interval). The system shows that uncertainty as a range instead of a single number, resolving the pain he flagged in his own persona quote: needing to trust the data lineage and interpretable logic behind every prediction before presenting it to commercial leads.

Emotion: security. The reasoning is stored, not buried in improvised formulas he'd have to reconstruct from memory.

The plain-language reasoning built here feeds both Camila's and Roberto's Present phases, since it's what she defends to the committee and what he repeats to the client.

##### Phase 5: RELEASE
Lucas publishes the estimate on the dashboard and can answer "why this operator" live, during the meeting itself, then hands the prioritized list to the commercial team without reformatting anything. The system versions the release, linking dataset, treatment rules, and model version, and generates the dashboard views and ready-made exports the commercial team needs.

Emotion: recognition. He experiences himself as an analyst defending a number he trusts, not a spreadsheet operator hoping it holds up.

This closes the loop by feeding Roberto's Gather phase: the prioritized list arrives ready for him to act on, ending his manual research cycle.

#### 4.1.8. Privacy Policy

**Project:** TAPI: Predictive Model of Potential Patient Demand (Pathways, Group 03)

**1. General Information**

This privacy policy explains how the TAPI project, developed by Group 03 (Pathways) in partnership with Daiichi Sankyo, processes the data used by the solution. It complies with Law No. 13.709/2018, the Brazilian General Data Protection Law (LGPD) [22]. The project is academic, developed within the Artificial Intelligence module at Inteli, and delivers three outputs: a predictive model of claims-based utilization of specialized healthcare services, expressed as events per 1,000 beneficiaries of non-vertically integrated health insurance operators in the North region; a prediction base built from that model; and a dashboard that displays both. The initial clinical scope is oncology, focused on the breast cancer treatment journey.


**2. Collected Data**

The solution does not collect personal data from end users. In terms of the two categories defined by the template:

Directly provided data: none. Using the dashboard does not require registration; no name, email, phone number, or other identifying data is requested from end users. Adding a new month of data is restricted to the team through an API key and takes a table in the project's own format.
Automatically collected data: none by the project. The dashboard's hosting providers (Vercel for the application and Neon for the database) may keep standard technical request logs under their own policies; the project does not use them.

The data actually used by the project consists exclusively of: (i) public and aggregated datasets published by the National Regulatory Agency for Private Health Insurance (ANS) [23], such as TISS/TUSS records and consolidated beneficiary demographics; and (ii) aggregated market-share data provided by the partner (Daiichi Sankyo) through a Google Drive folder, whose handling is set out in item 9. These datasets contain aggregated and anonymized information and do not identify individual patients.

**3. Purpose of Processing**

The data is processed only to build and evaluate the predictive model, the prediction base and the dashboard, which estimate where specialized healthcare services are likely to be used, by municipality, service line, age bucket and sex. The outputs count claims-based healthcare events, not unique patients. They support strategic decisions by Daiichi Sankyo's Market Access and Pricing teams. The data is not used for marketing purposes.

**4. Storage and Retention**

Location: the project's private GitLab repository (code, documentation and aggregated results built from public ANS data), Google Drive (the prediction base, and the partner export in a folder the partner administers), and the dashboard's own hosting, which is Vercel for the application and Neon for the database and holds only PUBLIC_ACADEMIC data (item 9). Access to the repository is restricted to members of the academic team and the supervising professors at Inteli. The partner decides the sharing settings of its own folder; the team's safeguards for the export are set out in item 9. The dashboard itself is public and needs no login, which is why it serves PUBLIC_ACADEMIC data only; adding a month needs the team's API key (item 2).
Duration: the data is retained only for the duration of the project and is deleted or anonymized upon its conclusion.

**5. Data Sharing**

The data provided by Daiichi Sankyo is confidential and will not be shared with third parties. Within the project, only the development team and the supervising professors at Inteli work with it, and how the team handles the export is set out in item 9. Any dataset provided by the partner must not be disclosed through media or any other means of communication, in order to protect the company's business relationships.

**6. Data Security**

To ensure the confidentiality and security of the data, the following measures are adopted:

Access control: only team members and supervising professors have access to the partner data, through institutional accounts.
Private repository: the project's code and committed artifacts are kept in a private repository, not publicly accessible. The only externally reachable surface is the dashboard, which serves PUBLIC_ACADEMIC data only (item 9) and opens without a login; only adding a month requires the team's API key.
Separation by class: the classification in item 9 decides where each artifact may be stored, and `.gitignore` blocks the data file formats and the `data/` tree (the file itself is the list).
Credentials: the Neon connection string, the dashboard API key and the Drive folder link belong to no class and are never published. They live only in each member's git-ignored `.env` file and in Vercel's environment settings, never in a notebook, a tracked file or a merge request.
Confidentiality: the team and the institution are aware of their obligation not to disclose the datasets or any sensitive information to third parties.

**7. Data Subject Rights**

Under the LGPD, data subjects have the right to access, correct, delete, and withdraw consent regarding their personal data [22]. Since this solution does not collect personal data from end users or patients, these rights do not apply directly; should any request arise, it may be addressed to the team and, ultimately, to the National Data Protection Authority (ANPD) [24]. Requests can be sent via email: leonardo.blagevitch@sou.inteli.edu.br.

**8. Data Protection Officer (DPO)**

- Name: Leonardo Guedes Paiva Blagevitch
- Email: leonardo.blagevitch@sou.inteli.edu.br

**9. Data Classification and Publication Rules**

Every output of the final model, the dashboard and the data pipeline carries one of three classes. The class follows from what the artifact was built from, not from where it is stored. Supporting files that the table does not name (tests, the README, environment and CI configuration, templates and the team's figures) are PROJECT_INTERNAL by default.

- PUBLIC_ACADEMIC: built only from the public ANS data [23] (the TISS/TUSS claims, the beneficiary census and the plan registry) or from the project's own code and models. This includes aggregates and model outputs computed from that data, such as the prediction base and the evaluation results. It may be published and may be deployed on the dashboard, which opens without a login.
- PROJECT_INTERNAL: the team's working material (code, configuration, notebooks, documentation and logs). It stays in the private repository and is not published as a data product.
- PARTNER_CONFIDENTIAL: anything built from the partner's market-share export, in whole or in part. Its rows, provider names, provider identifiers and shares are never committed to git, never deployed publicly and never shown on the dashboard. The one exception is a counts-only quality report: aggregate counts with no provider name, no provider identifier and no per-provider share may be committed to the private repository. It keeps the class PARTNER_CONFIDENTIAL and is never deployable.

Aggregates follow one rule. A result that takes the partner's export as an input keeps the class PARTNER_CONFIDENTIAL even when it is aggregated. An aggregate is PUBLIC_ACADEMIC only if it can be recomputed from public ANS data alone.

What may be deployed: only PUBLIC_ACADEMIC data, on the public dashboard. The dashboard application code is PROJECT_INTERNAL and is deployed as code, carrying no data of its own; the data it serves comes from the database and from the bundled files named in the table. Three mechanisms keep the classes apart. First, `.gitignore` keeps data file formats out of git. Second, the dashboard backend's `app/confidentiality.py` is the single place that defines which columns and source paths are partner-confidential, and it refuses them before anything reaches the database (`dashboard/API.md` describes it). Third, merge request review, because the repository has no deploy job that checks a class by itself; the CI jobs `no-private-drive-links` and `no-committed-secrets` only cover links and credentials.

What stays local: the whole `data/` tree and the generated files under `outputs/`. `.gitignore` blocks the data file formats and the whole `data/` tree (see the file for the full list), which keeps raw and partner data out of git. Executed notebook outputs are cleared in the release commit, so that an output showing partner rows is never published.

How the partner export is shared: the partner distributes it through a Drive folder that it administers. The team cannot change that folder's sharing settings, so it protects the export on its own side: the repository contains no link to the folder, the CI job `no-private-drive-links` fails if one is added, and no committed report names a provider. Each team member downloads the zip once into `data/raw/partner/`, which is git-ignored, or, on Colab, reads it through a Drive shortcut named `partner_restricted`.

The table below gives the class of every output of the final model, the dashboard and the data pipeline. Where a path falls under two rows, the more specific row applies: the partner-derived tables in `data/interim/` are PARTNER_CONFIDENTIAL even though the rest of that folder is PUBLIC_ACADEMIC, and the code in `src/` is PROJECT_INTERNAL even where it produces PUBLIC_ACADEMIC outputs.

| Output | Location | Class | Public deployment | Enforced by |
|---|---|---|---|---|
| Raw ANS sources (TISS/TUSS claims, beneficiary census, plan registry) | `data/raw/ans/`, git-ignored | PUBLIC_ACADEMIC | No, kept local | `.gitignore` |
| Partner market-share export (zip and extracted files) | `data/raw/partner/`, git-ignored, and the partner's Drive folder | PARTNER_CONFIDENTIAL | No | `.gitignore`, `confidentiality.py`, `no-private-drive-links` |
| Tables derived from the partner export (market share, market structure, network extract) | `data/interim/market_share_*`, `data/interim/market_structure_*` and `data/interim/network/`, git-ignored | PARTNER_CONFIDENTIAL | No | `.gitignore`; `confidentiality.py` refuses the `market_share_*` and `market_structure_*` paths, while `data/interim/network/` relies on `.gitignore` and merge request review |
| Analysis-ready ANS tables, the V2 modeling table and the monthly 2025 panel | `data/interim/`, git-ignored | PUBLIC_ACADEMIC | Aggregates only, through the dashboard store | `.gitignore` |
| Model results and evidence: pre-registration, AutoML search, metrics by service, uncertainty, segmentation, learning curve, overfitting diagnostics, out-of-time lock, model comparison (including its release manifest and sealed-holdout lock), hypotheses and exploration figures | `assets/final_model/`, `assets/model_comparison/`, `assets/modeling/`, `assets/hypotheses/`, `assets/data_exploration/`, `assets/data_preprocessing/` | PUBLIC_ACADEMIC | Yes | Merge request review |
| Plan by municipality potential (census post-stratification) | `assets/business/` | PUBLIC_ACADEMIC | Yes | Merge request review |
| Prediction base files (CSV and XLSX) and the uncertainty tables | `outputs/` (including `outputs/uncertainty/`), git-ignored, and the team Drive | PUBLIC_ACADEMIC | Yes, through the dashboard upload | `.gitignore`, `confidentiality.py` at upload |
| Dashboard data in the database and API responses (`periods`, `potential`, `segments`, `plan_mix`, `model_card`) | the Neon database | PUBLIC_ACADEMIC | Yes | `confidentiality.py` at ingestion |
| Data bundled with the dashboard backend: model cards, the model-comparison gate snapshot and the synthetic fixture | `dashboard/backend/app/data/*.json`, `dashboard/backend/app/fixtures/synthetic_202507.json` | PUBLIC_ACADEMIC | Yes | Merge request review (the fixture builder states it carries no partner field) |
| Identifier and network gate reports (counts only) | `assets/data_quality/`, committed | PARTNER_CONFIDENTIAL | No | Merge request review of the counts-only rule |
| Any provider-level or allocation output that uses the market share | local only | PARTNER_CONFIDENTIAL | No | `.gitignore`, merge request review |
| Code, configuration and notebooks, including the dashboard application code | `src/`, `scripts/`, `config/`, `notebooks/`, `dashboard/` | PROJECT_INTERNAL | Dashboard application code deploys as code and holds no data; the data it bundles is in the row above | `no-committed-secrets` and `no-private-drive-links` in CI, merge request review |
| Documentation and team logs | `documents/` | PROJECT_INTERNAL | No | Merge request review |

The TAPI project reaffirms its commitment to the ethical and secure use of data, ensuring that it is processed exclusively for the proposed purposes and deleted at the end of the established period.

### 4.2. Data Understanding

#### 4.2.1. Data Exploration

This section explores `breast_cancer_north_202507.csv`, the analysis-ready dataset built from ANS's public claims data [23] by `notebooks/2_data_pipeline.ipynb`. The dataset covers a single reference month (July 2025) and the seven states of Brazil's North Region (AC, AM, AP, PA, RO, RR, TO), and contains **27,162 claim rows across 36 columns**. The full exploration, including every table and chart reproduced below, is implemented in `notebooks/3_data_exploration.ipynb`.

Each row is a claim line item, not a unique patient: a single patient can generate several rows within the one-month window covered here. This limitation recurs throughout the section and is revisited in the known-limitations list at the end.

##### Variable identification and classification

Every column was classified by analytical type independently of its pandas `dtype`, since a numeric `dtype` does not always imply a numeric analytical role (e.g., `CD_PROCEDIMENTO` is a TUSS procedure code stored as an integer, not a quantity). The criteria applied were:

| Analytical type | Definition |
|---|---|
| Numerical - discrete | Numeral representing a count (e.g., item quantity) |
| Numerical - continuous | Numeral representing a continuous measure or monetary value |
| Categorical - nominal | Category with no intrinsic order |
| Categorical - ordinal | Category with a natural order (e.g., age bracket) |
| Categorical - binary | Binary 0/1 flag indicating presence, not quantity |
| Identifier | Unique key, never used in arithmetic operations |
| Temporal | Date or period, treated as categorical since only one month is present |
| Mostly-null categorical | Categorical column with more than 90% missing values |

Applying these criteria to all 36 columns shows that only **4 columns are true numerical variables** (one item-quantity count and three monetary fields); every other column is categorical, an identifier, or temporal, regardless of its stored `dtype`:

| Column | Analytical type | Unique values | Missing (%) | Notes |
|---|---|---|---|---|
| `ID_EVENTO_ATENCAO_SAUDE` | Identifier | 25,967 | 0.00% | Unique event ID; arithmetic is meaningless |
| `CD_PROCEDIMENTO` | Categorical - nominal | 34 | 0.00% | TUSS code; procedure index |
| `CD_TABELA_REFERENCIA` | Categorical - nominal | 2 | 0.00% | Source table: 22 = TUSS, 20 = drug |
| `QT_ITEM_EVENTO_INFORMADO` | **Numerical - discrete** | 25 | 4.54% | Item quantity; a real count |
| `VL_ITEM_EVENTO_INFORMADO` | **Numerical - continuous** | 1,380 | 4.54% | Monetary value per item |
| `VL_ITEM_PAGO_FORNECEDOR` | **Numerical - continuous** | 71 | 4.54% | Amount paid to the provider |
| `IND_PACOTE` | Categorical - binary | 2 | 0.00% | 0 = itemized, 1 = package; a flag, not a count |
| `IND_TABELA_PROPRIA` | Categorical - binary | 1 | 0.00% | 0 = ANS table, 1 = operator's own table |
| `category` | Categorical - nominal | 7 | 0.00% | Semantic cluster of the breast-cancer journey (screening, biopsy, etc.) |
| `ID_PLANO` | Identifier | 1,537 | 0.00% | Plan identifier; not numeric |
| `CD_MODALIDADE` | Categorical - nominal | 5 | 0.00% | Modality code; decoded via `NM_MODALIDADE` |
| `CD_MUNICIPIO_BENEFICIARIO` | Categorical - nominal | 558 | 0.02% | IBGE municipality code |
| `FAIXA_ETARIA` | Categorical - ordinal | 13 | 0.00% | Age brackets with a natural order |
| `SEXO` | Categorical - nominal | 2 | 0.02% | Female / Male |
| `TIPO_ATENDIMENTO` | Categorical - nominal | 10 | 0.08% | Numeric code; decoded via `NM_TIPO_ATENDIMENTO` |
| `REGIME_ATENDIMENTO` | Categorical - nominal | 5 | 0.45% | Numeric code; same code in DET and CONS source files |
| `TIPO_CONSULTA` | Categorical - nominal | 4 | 69.09% | Numeric code; decoded via `NM_TIPO_CONSULTA`; only populated for consultation events |
| `CD_CARATER_ATENDIMENTO` | Categorical - nominal | 2 | 0.07% | Code from ANS table 50/52 |
| `IND_ACIDENTE_DOENCA` | Categorical - nominal | 4 | 0.06% | Code from ANS table 50/52 |
| `DT_REALIZACAO` | Temporal | 1 | 0.00% | Date of the event; a single month (2025-07) in this dataset |
| `UF_PRESTADOR` | Categorical - nominal | 7 | 0.00% | Provider's state abbreviation |
| `UF_BENEFICIARIO_JOURNEY` | Categorical - nominal | 7 | 0.00% | Beneficiary's state |
| `PORTE` | Categorical - nominal | 4 | 0.00% | Provider size: small/medium/large |
| `NM_MODALIDADE` | Categorical - nominal | 5 | 0.00% | Decoded operator modality |
| `NM_TIPO_ATENDIMENTO` | Categorical - nominal | 8 | 0.41% | Decoded attendance type |
| `NM_TIPO_CONSULTA` | Categorical - nominal | 4 | 69.09% | Decoded consultation type |
| `UNIDADE_MEDIDA` | Mostly-null categorical | 7 | 97.46% | Categorical when present, e.g. drug units in `biomarkers_lab` claims |
| `GR_CONTRATACAO` | Categorical - nominal | 3 | 0.00% | Plan contracting group |
| `GR_SGMT_ASSISTENCIAL` | Categorical - nominal | 4 | 0.00% | Plan healthcare segment |
| `ABRANGENCIA_COBERTURA` | Categorical - nominal | 5 | 0.00% | Plan's geographic network reach |
| `TIPO_FINANCIAMENTO` | Categorical - nominal | 4 | 0.00% | Pre- or post-established financing |
| `FATOR_MODERADOR` | Categorical - nominal | 4 | 0.00% | Cost-sharing/deductible structure |
| `ACOMODACAO` | Categorical - nominal | 4 | 0.00% | Accommodation type |
| `VL_TOTAL_REMUNERACAO` | **Numerical - continuous** | 4,886 | 5.33% | Total event value from the remuneration join |
| `CD_MODELO_REMUNERACAO` | Categorical - nominal | 3 | 5.33% | Remuneration model code |
| `NM_MODELO_REMUNERACAO` | Categorical - nominal | 3 | 5.33% | Remuneration model name |

##### Descriptive statistics per column

An all-column profile (analytical type, non-null/missing counts, missing percentage, cardinality, and most frequent value) covers all 36 columns; no field is left out of the exploratory inventory. The two profiles below cover the two analytical groups the classification table separates.

**Numerical columns.** The four true numerical variables were summarized with count, mean, standard deviation, quartiles, extremes, missingness, and skewness:

| Column | N | Mean | Std | Min | Q1 | Median | Q3 | Max | Missing (%) | Skewness |
|---|---|---|---|---|---|---|---|---|---|---|
| `QT_ITEM_EVENTO_INFORMADO` | 25,928 | 3.49 | 18.36 | 1.00 | 1.00 | 1.00 | 1.00 | 534.00 | 4.54% | 13.34 |
| `VL_ITEM_EVENTO_INFORMADO` | 25,928 | 174.17 | 937.69 | 0.00 | 65.66 | 81.23 | 142.69 | 43,186.00 | 4.54% | 20.75 |
| `VL_ITEM_PAGO_FORNECEDOR` | 25,928 | 39.52 | 430.38 | 0.00 | 0.00 | 0.00 | 0.00 | 15,000.00 | 4.54% | 29.48 |
| `VL_TOTAL_REMUNERACAO` | 25,715 | 324.56 | 1,318.25 | 0.00 | 118.25 | 161.83 | 309.51 | 96,147.70 | 5.33% | 36.65 |

`VL_ITEM_EVENTO_INFORMADO` is the variable most relevant to the subsequent preprocessing stage: its maximum (R$ 43,186.00) is approximately 303 times its 75th percentile (R$ 142.69), and its sample skewness (20.75) confirms a strongly right-skewed distribution. Preprocessing (Section 4.2.2) treats this as a genuine outlier candidate; exploration flags it but does not correct it.

The three item-level columns (`QT_ITEM_EVENTO_INFORMADO`, `VL_ITEM_EVENTO_INFORMADO`, `VL_ITEM_PAGO_FORNECEDOR`) share exactly the same 1,234 missing rows (4.54%). Cross-checking these rows against `IND_PACOTE` shows the large majority are package-billed line items (`IND_PACOTE = 1`), whose cost is reported once at the event level in `VL_TOTAL_REMUNERACAO` instead of being itemized per line. This is confirmed by `VL_TOTAL_REMUNERACAO` being populated for nearly all of these rows. This is a structural feature of the ANS billing model, not a data-quality defect, and preprocessing should treat these values as *not applicable* rather than impute or drop them.

**Categorical columns.** Every categorical column received a full frequency table (`value_counts(dropna=False)`); identifiers were excluded from this analysis since they are keys, not categories. The `category` column, the semantic cluster of the breast-cancer journey each claim belongs to, is the most consequential for the rest of this section:

| Category | Count | Share (%) |
|---|---|---|
| `screening_imaging` | 26,285 | 96.77% |
| `hormonal_targeted_therapy` | 691 | 2.54% |
| `radiotherapy` | 86 | 0.32% |
| `biopsy_diagnostic` | 75 | 0.28% |
| `surgery_therapeutic` | 14 | 0.05% |
| `biomarkers_lab` | 7 | 0.03% |
| `reconstruction` | 4 | 0.01% |

`screening_imaging` dominates the dataset almost completely, a class imbalance that shapes every relationship analysis in the next subsection. `SEXO` also has a minority worth keeping rather than filtering out: 741 rows (2.73%) are male, a rare but real presence in this dataset.

##### Relationship analysis and visualizations

Because `screening_imaging` represents 96.77% of rows, a relationship chart built on the complete dataset collapses every other category to a sliver, regardless of which variable is crossed with `category`. This subsection works around that in two ways: absolute counts on a logarithmic y-axis, which keep the dominant category and the minority categories simultaneously visible, and a non-screening subset (877 of 27,162 rows, 3.23% of the dataset) used only in selected charts to show how treatment-stage categories vary by age, state, and plan attributes. No rows are removed from the analytical dataframe; the subset exists only for these visualizations. Seven figures were produced in total, and six of them examine relationships between columns.

**Figure 1: Category distribution (log scale).**

![Distribution of breast-cancer journey categories, logarithmic scale](../assets/data_exploration/01_category_distribution_log.png)

`screening_imaging` accounts for 26,285 of 27,162 rows (96.77%), against 691 rows (2.54%) for the next most frequent category, `hormonal_targeted_therapy`, before any relationship between columns is even examined. The logarithmic scale is what makes the five remaining categories visible at all.

**Figure 2: Age bracket × treatment-stage category (non-screening subset).**

![Treatment-stage category mix by age bracket, non-screening records only](../assets/data_exploration/02_age_bracket_x_treatment_category.png)

Among non-screening records, the largest single age-bracket sample is 60–69 years (n = 218). The dominant treatment-stage category shifts with age: the youngest brackets with any treatment-stage claims (5–19 years) skew toward `radiotherapy` and `biopsy_diagnostic`, the 20–29 bracket toward `biopsy_diagnostic`, and every bracket from 30 years upward is dominated by `hormonal_targeted_therapy`, a pattern consistent with clinical expectations for a hormone-receptor-driven treatment pathway. Several of the younger brackets have very few observations, so these shares should be read alongside the underlying counts rather than as population prevalence.

**Figure 3: Sex × category (complete dataset, log scale).**

![Procedure categories by sex, logarithmic scale](../assets/data_exploration/03_sex_x_category_log.png)

`screening_imaging` is the most frequent category for both recorded sexes and for the small number of rows with a missing `SEXO` value. The chart's real value is what it does not show: male rows are rare (2.73% of the dataset, as noted above) but never drop to zero across the categories, so they were kept rather than filtered out as noise.

**Figure 4: Beneficiary state × treatment-stage category (non-screening subset).**

![Treatment-stage category mix by beneficiary state, non-screening records only](../assets/data_exploration/04_state_x_treatment_category.png)

Non-screening sample sizes vary widely by state, and the dominant treatment-stage category is not uniform across the North Region: some states skew toward `hormonal_targeted_therapy`, while others (notably the smallest-sample states) show a larger relative share of `radiotherapy` or `biopsy_diagnostic`. States with very small non-screening samples require cautious interpretation, since a handful of claims can swing a percentage substantially.

**Figure 5: Reported item value × category (boxplot, log1p scale, each category capped at its own 99th percentile).**

![Reported item value by journey category, log1p-scaled boxplot, each category capped at its own P99](../assets/data_exploration/05_value_x_category_boxplot_p99.png)

Claim value spans two orders of magnitude across categories (median R$ 80.18 for `screening_imaging` versus R$ 15,000.00 for `radiotherapy`), so a single dataset-wide P99 cap is the wrong tool here: it would trim the cheap majority category correctly but silently discard whole high-cost, low-volume categories whose entire range sits above that global threshold (an earlier version of this figure did exactly that, dropping `radiotherapy` from the chart entirely with no indication it had happened). Each category is instead capped at its own 99th percentile (still hiding only 1.00% of rows from this figure; no row is excluded from the underlying statistics, documented in full above), and the y-axis uses a `log1p` transform so categories of very different magnitude remain comparable on one chart, consistent with the `log1p` treatment Section 4.2.2 later applies to this same column. Categories with fewer than 100 observations (`radiotherapy`, `biopsy_diagnostic`, `surgery_therapeutic`, `biomarkers_lab`, `reconstruction`) render as thin or fully collapsed boxes because of small sample size or near-zero within-category spread, not a plotting defect: read them as illustrative only. Median values still differ meaningfully by category, and the gap between typical values and the dataset's overall maximum (R$ 43,186.00) reinforces the outlier-candidate finding from the numerical summary, a case for review during preprocessing, not for deletion during exploration.

A box in a boxplot only has visible height when a category's first and third quartiles differ by a noticeable amount on the chart's scale. `biopsy_diagnostic` is the most extreme case: its Q1, median, and Q3 are all exactly R$ 775.00 (documented in full in Section 4.2.2), so the box has zero height. `biomarkers_lab` shows a milder version of the same effect. Four of its six plotted claims are tied at exactly R$ 1,022.00, and the other two sit at R$ 1,069.20 and R$ 1,262.79, so its quartiles differ by roughly 0.03 log1p units on an axis spanning about seven log1p units end to end: enough spread to exist, not enough to be visible next to `radiotherapy`'s box, whose own Q1-to-Q3 span is about 0.76 log1p units. In both cases the flat line reflects a real property of the data, since many claims within a category are billed at one fixed price point, not a rendering error, and it matches the categories already flagged above as too small to read as stable estimates.

**Figure 6: Network reach (`ABRANGENCIA_COBERTURA`) × category (complete dataset).**

![Share of non-screening claims by plan network reach](../assets/data_exploration/06_network_reach_x_category.png)

`2_data_pipeline.ipynb` (Section 9.1) flagged network reach as directly relevant to the access-barrier interpretation of hidden demand this project addresses. Every network-reach level has thousands of claims, so the comparison below is not a small-sample artifact:

| Network reach | Non-screening | Screening | Total | Non-screening share |
|---|---|---|---|---|
| Nacional | 447 | 13,882 | 14,329 | 3.12% |
| Grupo de municípios | 250 | 7,545 | 7,795 | 3.21% |
| Grupo de estados | 136 | 2,706 | 2,842 | 4.79% |
| Municipal | 29 | 1,741 | 1,770 | 1.64% |
| Estadual | 15 | 411 | 426 | 3.52% |

The non-screening share ranges from 1.64% (`Municipal`) to 4.79% (`Grupo de estados`), but the pattern is not monotonic by reach breadth: `Municipal`, the narrowest category, has the *lowest* non-screening share rather than the highest, and `Nacional`, the broadest, sits in the middle. This is a real but inconclusive signal: a candidate variable for hypothesis formulation, not standalone evidence that broader network reach drives treatment-stage access on its own.

**Figure 7: Cost-sharing structure (`FATOR_MODERADOR`) × category (complete dataset).**

![Share of non-screening claims by cost-sharing structure](../assets/data_exploration/07_cost_sharing_x_category.png)

| Cost-sharing structure | Non-screening | Screening | Total | Non-screening share |
|---|---|---|---|---|
| Ausente | 593 | 14,705 | 15,298 | 3.88% |
| Coparticipação | 245 | 9,550 | 9,795 | 2.50% |
| Franquia + Coparticipação | 32 | 2,006 | 2,038 | 1.57% |
| Franquia | 7 | 24 | 31 | 22.58% |

Among the three well-sampled cost-sharing levels (n ≥ 100), the non-screening share decreases monotonically as cost-sharing increases (3.88% with no cost-sharing, down to 1.57% under the combined franchise-plus-copay structure), a direction consistent with cost-sharing acting as a barrier to follow-up treatment-stage care, though the comparison is correlational and does not control for plan type or operator mix. `Franquia` alone shows a much higher raw share (22.58%) but is excluded from that reading: with only 31 total claims, the estimate is too noisy to interpret reliably.

##### Known limitations

1. **Claims, not unique patients.** A single patient can generate several claim rows within the one-month window covered here; no count or percentage in this section should be read as a patient count.
2. **Severe class imbalance dominates every relationship view.** `screening_imaging` is 96.77% of rows; the non-screening subsetting and normalization used throughout this section keep minority categories visible, but some of them are themselves very small in absolute terms (e.g., only 4 `reconstruction` rows in the entire dataset), so their apparent patterns are more illustrative than statistically stable.
3. **Small subgroups produce noisy percentages.** Age brackets, states, and cost-sharing levels with fewer than roughly 100 claims (e.g., the 31-claim `Franquia` group) should not be read as stable rates.
4. **Network reach and cost-sharing findings are correlational, not causal.** Both differences are real in the data but do not control for plan type, operator mix, or other confounds, and cannot on their own distinguish genuinely lower demand from suppressed or hidden demand.
5. **Missingness in the three item-level columns is structural, not random.** All 1,234 nulls trace to package-billed line items, not a data-quality defect; preprocessing should treat them as not applicable rather than assume they are missing-at-random.
6. **The long right tail in `VL_ITEM_EVENTO_INFORMADO` is real, not noise.** Its skewness (20.75) and ~303×-Q3 maximum flag genuine outlier candidates for the preprocessing stage described next, not values to be corrected during exploration.

#### 4.2.2. Data Preprocessing

This section applies the cleaning, outlier treatment, encoding, and scaling decisions that turn the 36-column exploratory dataset from Section 4.2.1 into a model-ready feature matrix, at the row-level (individual claim) grain this notebook operates at. All of it is implemented in `notebooks/4_data_preprocessing.ipynb`, which loads `breast_cancer_north_202507.csv` fresh and repeats the variable classification from Section 4.2.1 rather than depending on that notebook's in-memory state. This row-level matrix is not itself the input to the supervised model in §4.3: the model trains on a separate, stratum-level `training_table` built in `notebooks/6_modeling.ipynb` (see §4.2.3's "Modeling unit" and §4.3(a)), with its own four-column `ColumnTransformer`. What carries over from this section to modeling is the encoding pattern and the scaler-selection rule (skewness and IQR-outlier thresholds), not this section's own 699-column matrix.

##### Duplicate records

18 exact duplicate rows are dropped before any missing-value analysis, so downstream statistics are not double-counted.

##### Handling missing values

Each affected column, or group of related columns, is treated individually rather than with one blanket rule, because the missingness has different causes in each case. The table below summarizes the decision for every column with any nulls at load time; the rationale for each row follows.

| Column(s) | Missing (%) | Cause | Strategy |
|---|---|---|---|
| `UNIDADE_MEDIDA` | 97.46% | Structurally absent outside lab-test line items | Excluded at load, before it ever occupies memory |
| `TIPO_CONSULTA` / `NM_TIPO_CONSULTA` | 69.07% | Field only exists for consultation-type events | Filled with the structural placeholder `"Não se aplica"` |
| `CD_MODELO_REMUNERACAO` / `NM_MODELO_REMUNERACAO` | 5.33% | Claim did not match a record in the `REM` remuneration file | Filled with the placeholder `"Não Informado"` |
| `VL_TOTAL_REMUNERACAO` | 5.33% | Same failed join as above, but the column is monetary, not text | Binary missingness flag (`VL_TOTAL_REMUNERACAO_MISSING`) added; value left as `NaN` for pipeline imputation |
| `QT_ITEM_EVENTO_INFORMADO`, `VL_ITEM_EVENTO_INFORMADO`, `VL_ITEM_PAGO_FORNECEDOR` | 4.55% | Package-billed line items (`IND_PACOTE = 1`) report cost once at the event level instead of itemizing it | Binary missingness flag (`VL_ITEM_EVENTO_MISSING`) added; values left as `NaN` for pipeline imputation |
| `REGIME_ATENDIMENTO`, `TIPO_ATENDIMENTO`, `CD_CARATER_ATENDIMENTO`, `IND_ACIDENTE_DOENCA`, `SEXO`, `CD_MUNICIPIO_BENEFICIARIO` | < 0.5% each | No structural pattern; ordinary sparse gaps in administrative/demographic fields | Rows dropped (133 rows total) |

The item-level columns' missing share shifts from 4.54% in Section 4.2.1 to 4.55% above for the same 1,234 rows: Section 4.2.1 reports it against the raw 27,162-row dataset, while this section's percentages are computed after the 18 duplicate rows dropped earlier in this section are removed (1,234 / 27,144), the same denominator shift documented for the skewness figure later in this section, not a different count.

`UNIDADE_MEDIDA`'s exclusion and the two structural placeholders together resolve every categorical column to zero missing values. `VL_TOTAL_REMUNERACAO` is a case worth calling out on its own: it is a continuous monetary field whose observed minimum is already 0, so filling missing entries with 0 would make a genuinely missing record indistinguishable from a real zero-remuneration event. A missingness indicator preserves that distinction, and a placeholder like `"Não Informado"` is not an option for a `float64` column in the first place.

For the four columns still carrying genuine numerical gaps, imputation is deliberately deferred to the Scikit-learn pipeline in the next subsection rather than applied here. Computing a fill value now, from the full dataset, would let information from what will later be validation or test rows leak into training. After dropping 18 duplicate rows and 133 negligible-null rows, the cleaned dataset has 27,011 rows and 37 columns (35 loaded, since `UNIDADE_MEDIDA` is excluded at read time, plus the two new missingness flags); `QT_ITEM_EVENTO_INFORMADO`, `VL_ITEM_EVENTO_INFORMADO`, and `VL_ITEM_PAGO_FORNECEDOR` still carry 1,234 nulls each, and `VL_TOTAL_REMUNERACAO` carries 1,416.

##### Outlier detection and treatment

`VL_ITEM_EVENTO_INFORMADO` was flagged in Section 4.2.1 as the main outlier candidate because of its right tail (skewness 20.75 there, on the raw 27,162-row dataset; the 20.90 figure below reflects the same column after the 151 rows dropped earlier in this section (18 duplicates plus 133 negligible-null rows), not a different distribution). A single global threshold is not appropriate here: a radiotherapy claim and a screening exam operate on different legitimate cost scales, so the interquartile-range (IQR) rule is applied **within each `category`** instead, using the conventional inner fences `Q1 − 1.5 × IQR` and `Q3 + 1.5 × IQR` [25]. The resulting fences are a diagnostic flag, not an automatic deletion rule: a value beyond the fence can still be a legitimate expensive procedure [25].

| Category | n | Q1 | Median | Q3 | Max | Outlier rate |
|---|---|---|---|---|---|---|
| `radiotherapy` | 78 | 7,000.00 | 15,000.00 | 15,000.00 | 26,020.21 | 0.00% |
| `reconstruction` | 2 | 4,460.50 | 6,307.00 | 8,153.50 | 10,000.00 | 0.00% |
| `biomarkers_lab` | 7 | 1,022.00 | 1,022.00 | 1,165.99 | 2,040.08 | 14.29% |
| `surgery_therapeutic` | 10 | 473.85 | 789.75 | 921.38 | 2,018.25 | 10.00% |
| `biopsy_diagnostic` | 75 | 775.00 | 775.00 | 775.00 | 2,325.00 | 21.33% |
| `hormonal_targeted_therapy` | 690 | 188.10 | 270.00 | 387.90 | 43,186.00 | 5.80% |
| `screening_imaging` | 24,915 | 65.66 | 80.18 | 137.16 | 2,123.01 | 2.03% |

![Grouped-IQR outlier rate by journey category](../assets/data_preprocessing/01_outlier_rate_by_category.png)

The table and the chart above both need a reliability caveat before either is read at face value. `biopsy_diagnostic`'s Q1, median, and Q3 are all exactly R$ 775.00: most claims in that category share one price point, so its IQR is 0 and the fence collapses to that single value. The resulting 21.33% "outlier" rate is an artifact of zero spread, not genuine extremity. `reconstruction` (n = 2), `biomarkers_lab` (n = 7), and `surgery_therapeutic` (n = 10) all fall far below the n ≥ 100 reliability threshold used elsewhere in this project, so their rates are illustrative only. Only `screening_imaging` and `hormonal_targeted_therapy` have enough volume (n ≥ 500) for the flagged percentage to be read as a reasonably stable estimate. Evaluated this way, the grouped-IQR rule flags 563 of 25,777 rows (2.18%) as candidates; a single global IQR fence would have flagged 1,130 rows (4.38%), which is why category context matters here rather than being a refinement of secondary importance.

**Treatment decision: preserve every row and apply a `log1p` transformation to `VL_ITEM_EVENTO_INFORMADO`.** The grouped-IQR analysis identifies values that are extreme relative to their own category, but it does not prove those values are data-entry errors; in healthcare claims, a high value can represent a legitimate expensive procedure. Dropping such rows would remove real clinical and economic information, and capping them would replace observed values with an arbitrary threshold. A logarithmic transform is a common response to strongly right-skewed biomedical data, but its effect should be verified rather than assumed [26]; `log1p(x) = log(1 + x)` is selected specifically because it keeps every observation, preserves ordering, and accommodates the legitimate zero-valued records already present in this column.

![Effect of the log1p treatment on VL_ITEM_EVENTO_INFORMADO](../assets/data_preprocessing/02_value_before_after_log1p.png)

The effect is large: skewness drops from 20.90 to 2.08, the median falls from R$ 80.62 to 4.40 on the transformed scale, and the maximum from R$ 43,186.00 to 10.67. No row is removed and the original `VL_ITEM_EVENTO_INFORMADO` column in the working dataframe is left untouched; the transformation is applied only inside the Scikit-learn pipeline described next, so the same rule reproduces identically on future data.

##### Feature encoding and scaling pipeline

The pipeline separates features by analytical meaning rather than by pandas dtype, following the same classification established in Section 4.2.1: continuous numerical columns receive median imputation and a distribution-appropriate scaler; nominal categorical columns use `OneHotEncoder(handle_unknown='ignore')`; the two ordinal columns (`FAIXA_ETARIA`, `ABRANGENCIA_COBERTURA`) use `OrdinalEncoder` with an explicit semantic order, never alphabetical; and the two binary missingness flags from the previous subsection pass through unchanged. `ID_EVENTO_ATENCAO_SAUDE` and `ID_PLANO` are identifiers rather than predictive measurements, and `DT_REALIZACAO` carries no temporal variation in a single-month dataset, so all three are excluded from the feature matrix.

Before one-hot encoding runs, nominal columns are checked for cardinality, since a code-like column can otherwise silently produce a very wide, mostly-sparse matrix. `CD_PROCEDIMENTO` stays compact at 31 categories and `CD_MUNICIPIO_BENEFICIARIO` at 554 (Section 4.2.1 reported 34 and 558 respectively, on the raw 27,162-row dataset; both counts drop slightly once the 151 rows removed earlier in this section are gone, not because any category was reclassified). `CD_MUNICIPIO_BENEFICIARIO` alone accounts for roughly 80% of the ~691 one-hot columns the nominal features produce in total. The diagnostic flags it for review; nothing about the feature set is changed at this stage, since that review depends on decisions (grouping, frequency collapsing, or a different encoding) that belong to the modeling stage.

The numerical scaler is chosen from the distribution that will actually reach the model, meaning `VL_ITEM_EVENTO_INFORMADO` is evaluated after `log1p`, not before. A column only qualifies for `StandardScaler` when it is approximately symmetric (`|skewness| ≤ 0.5`) and its residual IQR-outlier share is at most 1%; otherwise `RobustScaler` is used, since it centers on the median and scales by a quantile range rather than the mean and standard deviation [27].

| Column | Skewness | IQR-outlier (%) | Scaler | Quantile range |
|---|---|---|---|---|
| `QT_ITEM_EVENTO_INFORMADO` | 13.30 | 3.22% | `RobustScaler` | (1, 99) |
| `VL_ITEM_EVENTO_INFORMADO` (log1p) | 2.08 | 2.58% | `RobustScaler` | (25, 75) |
| `VL_ITEM_PAGO_FORNECEDOR` | 29.40 | 14.82% | `RobustScaler` | (10, 90) |
| `VL_TOTAL_REMUNERACAO` | 36.61 | 7.97% | `RobustScaler` | (25, 75) |

On this dataset, every one of the four continuous columns is skewed enough to route to `RobustScaler`; the `StandardScaler` branch is implemented and would activate automatically for a future column that qualifies, but nothing currently exercises it. Two columns needed a wider quantile range than the conventional (25th, 75th) pair: `QT_ITEM_EVENTO_INFORMADO` and `VL_ITEM_PAGO_FORNECEDOR` are heavily zero-inflated enough that their default 25th and 75th percentiles are equal, an IQR of 0. Scikit-learn's `RobustScaler` silently falls back to a scale of 1 in that case, which would leave the column effectively unscaled next to features compressed into a small range, a problem for linear or distance-based models even though it would not affect the tree-based models also in scope for this project. A diagnostic widens the quantile range in fixed steps (25/75 → 10/90 → 5/95 → 1/99) until it finds a non-zero spread, and each affected column gets its own `RobustScaler` instance built with the range that actually resolved it, rather than one shared instance for every `RobustScaler` column.

The assembled `preprocessor` `ColumnTransformer` was validated end-to-end on the full cleaned dataset: 27,011 input rows and 34 input feature columns produce a 699-column model-ready matrix with zero remaining null values and no row dropped. This validation only proves the pipeline runs correctly at row grain; it is not a model result, and this 699-column matrix is not what the supervised model in §4.3 trains on (that model uses the separate stratum-level `training_table`, as noted above). Once a train/test split exists at whichever grain a pipeline is actually applied to, the same kind of `preprocessor` object must be fitted on the training rows only, so that imputation statistics, scaler ranges, and one-hot categories are all learned without access to held-out data.

##### Known limitations

1. **Claims, not unique patients.** As throughout this project, a single patient can generate several claim rows; no row count in this section should be read as a patient count.
2. **The grouped-IQR diagnostic degrades for near-constant or very small categories.** `biopsy_diagnostic`'s zero-width IQR and the three categories below n = 100 (`reconstruction`, `biomarkers_lab`, `surgery_therapeutic`) produce outlier rates that should not be read as stable estimates.
3. **Outliers are preserved, not removed.** `log1p` compresses the right tail of `VL_ITEM_EVENTO_INFORMADO` but does not eliminate it, so any model trained on this pipeline's output still needs to tolerate residual spread in that feature.
4. **`CD_MUNICIPIO_BENEFICIARIO` dominates the encoded feature width.** At 554 categories it drives most of the ~691-column one-hot expansion; it is flagged for review here but not resolved, since the right fix depends on modeling choices made later.
5. **The `StandardScaler` branch has never been exercised on real data.** All four continuous columns route to `RobustScaler` on the current snapshot, so the alternative branch is implemented but unverified in practice.
6. **The invalid-age-label safeguard has never had a row to act on.** The handful of raw rows carrying an unidentified age label are already removed by the negligible-missingness step before this stage runs, so the code that would convert such labels to missing is correct by inspection but untested by real data.
7. **Ordinal and nominal vocabularies are validated only against the current snapshot.** An unrecognized `FAIXA_ETARIA` or `ABRANGENCIA_COBERTURA` value in a future data refresh would correctly fail an explicit check, but a new nominal category would be silently absorbed by `OneHotEncoder(handle_unknown='ignore')` instead of flagged.
8. **The automatic quantile-range widening could itself degenerate on a future refresh.** The fallback sequence stops at the 1st-99th percentile; a column more than 99% constant would still produce a zero-width range at every step and silently keep scikit-learn's `scale=1` fallback. This has not happened on the current data, but it is not asserted against the way the vocabulary checks above are.

#### 4.2.3. Hypotheses

The TAPI brief names three axes the predictive model must use: patient profile (sex and age), geography, and service. The three hypotheses below are built one per axis for the first two, plus a third tied directly to the project's core problem statement (vertical integration), rather than three hypotheses clustered on the same axis. Each is tested with a chi-square test of independence [28] in `notebooks/5_hypotheses.ipynb`, over `breast_cancer_north_202507.csv` and the two comparison tables `2_data_pipeline.ipynb` produces (`region_comparison_202507.csv`, `inca_breast_cancer_incidence_2023.csv`).

##### Hypothesis 1: Patient age bracket is associated with treatment-stage category

Because a single claim event can carry more than one `DET` line item, testing at the line-item grain would treat dependent rows as independent observations and inflate the effective sample size. The 877 non-screening line items were first aggregated to 876 unique events (only one event spans more than one category; it is resolved by a fixed, deterministic tie-break). Both axes of the resulting table are also sparse at their original resolution: several of the 13 age brackets have only a handful of events, and `surgery_therapeutic`, `biomarkers_lab`, and `reconstruction` are individually tiny categories, so both axes were grouped into clinically coherent buckets before testing: 5 age buckets (`<40`, `40-49`, `50-59`, `60-69`, `70+`) and 4 category groups, with `other_procedural` combining the three smallest categories. A chi-square test of the resulting 5×4 contingency table returns chi2 = 140.97 (12 degrees of freedom, p = 3.82 × 10⁻²⁴, N = 876 events), with a Cramér's V [29] of 0.232. Only 10% of expected cell counts fall below the conventional reliability threshold of 5, none below 1.78, within Cochran's rule of thumb for a reliable chi-square approximation [30]. A 9,999-shuffle permutation test [31], which does not depend on that asymptotic approximation, independently confirms the result (p = 0.0001).

![Non-screening treatment-stage category mix by age bucket](../assets/hypotheses/01_age_bracket_x_category_h1.png)

The association is statistically significant, and the pattern is clinically coherent: the `<40` age bucket is dominated by `biopsy_diagnostic` (65 of its events), the acute diagnostic phase, while every bucket from `40-49` upward is dominated by `hormonal_targeted_therapy` (174, 198, 218, and 221 events respectively), long-term maintenance therapy for hormone-receptor-positive disease, consistent with the clinical guideline validation already performed in `2_data_pipeline.ipynb` [4]. This supports including age bracket as a categorical feature in the demand model, not merely as a filter, confirmed directly below across the full dataset, not just this non-screening subset.

**Extension: does age predict category across the full dataset, not just the non-screening subset?** The test above establishes an association only within the 876 non-screening events (3.4% of all events), a narrower claim than "age is a useful predictor of category in the demand model," which needs to hold across the full outcome space the model actually predicts, dominated 96.6% by `screening_imaging`. Re-running the same event-grain, 5-bucket test against all 25,961 events with a usable age bracket (6 of 25,967 excluded as `Nao identificado`), with `screening_imaging` included as its own category group, tests the broader claim directly rather than assuming it follows from the narrower one: chi2 = 870.24 (dof = 16, p = 6.37 × 10⁻¹⁷⁵, N = 25,961 events), Cramér's V = 0.0915, a small-to-moderate effect, roughly an order of magnitude larger than Hypothesis 2's negligible 0.0086 but well below the narrower non-screening-only test's own 0.232 above, the expected result of trading a rare, sharply-differentiated event type for the much more common, less-differentiated `screening_imaging` majority. Only 8% of expected cell counts fall below 5 (none below 1.62), comfortably within Cochran's rule [30], so this is not a sparsity-driven artifact.

The pattern is a clean, monotonic dose-response gradient: the screening share falls steadily with age: 99.01% (`<40`), 98.03% (`40-49`), 96.47% (`50-59`), 93.22% (`60-69`), 87.38% (`70+`). Equivalently, the non-screening share rises from 0.99% to 12.62% across the same buckets. A trend that holds monotonically across every bucket, rather than one driven by a single outlier bucket, is a stronger basis for treating age as a real predictive signal than the non-screening-only result alone, since it is demonstrated across the model's actual full-category target, not just the 3.4% treatment-stage slice of it. This closes the scope gap in the conclusion above: age bracket as a categorical feature is now supported by evidence spanning the full outcome space, not only the non-screening subset.

##### Hypothesis 2: North Region's claim rate differs from a comparison sample's

North Region's pooled claim rate is 1.095% (25,967 of 2,371,257 consultations), against 1.384% (207,096 of 14,965,711) in a four-state comparison sample (BA, GO, MG, RS). The difference is statistically significant (chi2 = 1,286.44, N = 17,336,968, p = 9.98 × 10⁻²⁸²) and amounts to a 1.26× gap. That is the full extent of what this test demonstrates: North Region's claim rate is genuinely lower than the comparison sample's. INCA's age-adjusted incidence estimates put the same comparison at 1.65×, 27.73 cases per 100,000 women in the North against a 45.83 mean across the four comparison regions [32], reported here as epidemiological context, not as proof of a residual "hidden demand" component, since the two ratios are methodologically different quantities (claims-per-consultation versus cases-per-100,000) and no test here isolates a demand-versus-capture effect from other reasons a region's claim rate can differ (provider network density, coding practices, plan mix).

![Claims gap vs. incidence gap, indexed to North Region equals 1.0](../assets/hypotheses/02_claims_vs_incidence_gap_h2.png)

With a denominator in the millions, the p-value alone says little about how large this difference actually is: at this sample size, even a trivial rate difference would clear any conventional significance threshold. Cramér's V for this 2×2 table is 0.0086, negligible by any convention, meaning region explains very little of the row-to-row variation in whether a consultation matches a breast-cancer-journey claim. The two readings do not contradict each other: the difference is real, not sampling noise, but small in absolute terms, exactly the kind of signal a demand model should use as one feature among several, not lean on heavily by itself. What this hypothesis supports is treating region as a real predictive signal distinct from a naive incidence-only baseline; establishing that a demand model needs region as a feature is a materially smaller claim than establishing hidden demand, and is the one this test actually licenses.

##### Hypothesis 3: Operator modality (vertical-integration proxy) is associated with treatment-stage capture

This project has no source that directly flags an operator as vertically integrated, so operator modality (`NM_MODALIDADE`) is used instead as a literature-informed proxy [33]: `Seguradora Especializada Em Saúde` maps to "Not integrated" (it is designed to reimburse independently operating providers), `Medicina De Grupo` to "Plausibly integrated" (historically associated with owning its own provider network), and the remaining modalities (`Cooperativa Médica`, `Autogestão`, `Filantropia`) to "Mixed / indeterminate." As in Hypothesis 1, the analysis is run at event grain (27,162 line items aggregate to 25,967 events; an event counts as "screening" only if every one of its line items is `screening_imaging`, so the 5 events that mix a screening and a non-screening line are counted as non-screening):

| Modality proxy | Non-screening | Screening | Total | Non-screening share |
|---|---|---|---|---|
| `Not integrated` | 9 | 1,549 | 1,558 | 0.58% |
| `Mixed / indeterminate` | 291 | 18,328 | 18,619 | 1.56% |
| `Plausibly integrated` | 576 | 5,214 | 5,790 | 9.95% |

A chi-square test of this table against the screening/non-screening split returns chi2 = 992.41 (2 degrees of freedom, p = 3.17 × 10⁻²¹⁶, N = 25,967 events), with a Cramér's V of 0.195.

![Non-screening claim share by vertical-integration proxy](../assets/hypotheses/03_modality_x_category_h3.png)

The association is significant, and its direction matches the hypothesis's causal story exactly: `Not integrated` operators have the lowest non-screening share of any group (0.58%), `Plausibly integrated` operators have the highest (9.95%), and `Mixed / indeterminate` sits in between (1.56%). An operator whose network is its own can capture more of a patient's downstream treatment journey within that network; an operator that only reimburses independent providers structurally sees less of it. This result **provides evidence consistent with**, though it does not prove, this project's premise that non-integrated operators specifically lack visibility into the full treatment journey. The analysis is correlational and the modality proxy is coarse, so it cannot establish the premise outright, nor is it evidence that operator modality itself belongs in the region × service × age × sex modeling grain below, since modality is an operator attribute, not a patient-stratum attribute. Three further caveats temper the finding: the proxy is a modality-level tendency, not a verified per-operator flag; the source study behind that mapping [33] is itself scoped to operators in the São Paulo region, Brazil's largest and most vertically-consolidated insurance market, not the North Region this project analyzes, so the modality-to-integration tendency it documents may not transfer cleanly to a different regional operator mix; and `Not integrated` is also the smallest of the three groups by sample size (1,558 events), so its 0.58% figure carries the same small-sample caution applied throughout this project.

##### Modeling unit

`2_data_pipeline.ipynb`'s Section 10 deferred one decision to this notebook: what the model's target row should represent. A single claim has no meaningful "demand" value on its own, and the project's own MVP deliverable is a prediction base of patients per service and region, a stratum-level quantity, not a per-claim one. The target is therefore an aggregated count or rate per (region × service category × age bracket × sex) stratum, using `beneficiary_links_north_202507.csv` as the per-stratum denominator once the modeling stage begins. The row-level feature matrix from Section 4.2.2 remains useful for feature engineering, but the actual training table is built by aggregating to this stratum grain. Operator modality, the vertical-integration proxy from Hypothesis 3, is deliberately excluded from this grain: Hypothesis 3 validates the *business premise* behind the project, not a feature proposal, since modality is an attribute of the operator, not of the patient stratum being predicted.

The age resolution the stratum should use is resolved directly below by the age-resolution sparsity check, not left open: Hypothesis 1 only reaches a valid chi-square approximation after collapsing `FAIXA_ETARIA`'s 13 native brackets into 5 broader buckets, while `beneficiary_links_north_202507.csv` was instead harmonized to the claims data's native, finer-grained age bands, so stratifying the model at that finer, native resolution would reintroduce the same small-cell sparsity Hypothesis 1 needed to group away to test reliably. The sparsity check compares both options on the real July 2025 cell counts and locks the modeling grain to `SG_UF × category × SEXO × age_bucket`, detailed in §4.3(b).

All three hypotheses are consistent with the same model-family leaning: the predictors involved are categorical, several of the relationships above are non-monotonic (Section 4.2.1's network-reach finding, Hypothesis 1's age pattern), and multiple subgroups throughout this project's data are small. These conditions favor a **Random Forest** as the leading candidate over plain Regression, a hypothesis to validate during modeling, not a decision made here, with Regression and a single Decision Tree kept as required baselines rather than discarded.

##### Known limitations

1. **Claims, not unique patients.** None of the three hypotheses measure patient-level behavior directly, only claim-level patterns, which bears on risk R02 in this document's risk register.
2. **No ground truth.** None of these hypotheses can be validated against a known "true" demand figure; they establish that certain features carry statistically real signal, not that the eventual model's predictions will be accurate, which bears on risk R04.
3. **Correlational, not causal.** All three associations are consistent with, but do not prove, the causal story offered in each hypothesis's interpretation. Hypothesis 3's modality proxy correlating with capture patterns, for example, does not by itself prove that integration status causes the difference; confounds such as operator size or regional footprint are not controlled for.
4. **Small-cell reliability.** Hypotheses 1 and 3 are tested at event grain specifically to avoid inflating N with dependent line items, and Hypothesis 1's age/category table was grouped until only 10% of its expected cells fell below the conventional reliability threshold (none below 1), with a permutation test confirming the result independently of the chi-square approximation. Even so, some buckets remain modest in size (e.g., 65 events in the youngest age bucket), so percentages within them should be read with caution.
5. **The modality proxy is coarse.** A materially better version of Hypothesis 3 would need an external, per-operator integration flag rather than a per-modality tendency, and no source available to this project provides one.
6. **Statistical significance is not practical relevance.** Hypothesis 2's regional claim-rate gap is significant at N in the millions but has a negligible Cramér's V (0.0086); it should inform a demand model as one modest feature among several, not be read as proof of a large suppressed-demand effect.
7. **Comparison-state selection is a convenience sample.** The four-state comparison sample (BA, GO, MG, RS) used in Hypothesis 2 was chosen chiefly to keep data volume manageable, not by a formal per-state representativeness criterion within each region; a different state per region could shift the pooled comparison rate somewhat.
8. **Age-resolution mismatch between Hypothesis 1 and the beneficiary denominator table.** Hypothesis 1's association is validated only after grouping `FAIXA_ETARIA` into 5 buckets, while the beneficiary denominator table retains the finer, native age bands; the modeling stage resolves this by locking to the 5-bucket `age_bucket` (see the age-resolution sparsity check above and §4.3(b)), so the denominator is aggregated to that same resolution before use, not left at its native bands.

### 4.3. Data Preparation and Modeling

**Modeling stage.** This section documents the project's first modeling stage, built on the 143-row stratum-level `training_table` with a random split across strata and `demand_rate` as the target. Section 4.4 rebuilds the problem on a different grain, at beneficiary-residence municipality level with beneficiary exposure as the denominator, municipality-grouped validation and a sealed municipality holdout, and reaches a different conclusion: no tuned candidate clears the predeclared threshold there, and the recommended estimator is the stratified-rate benchmark (§4.4.5). The metrics, figures and model choice below therefore record the first candidate model this project evaluated and the reasoning behind it, not the selection the project carries forward.

#### a) Data organization (training, validation, and test sets)

The dataset used by the supervised model is the stratum-level `training_table` built in `notebooks/6_modeling.ipynb`: 143 rows, one per observed (state × care category × age group × sex) stratum, aggregated from the 27,162-row claims table (`breast_cancer_north_202507.csv`) and the beneficiary census (`beneficiary_links_north_202507.csv`, 170 raw demographic rows, aggregated to 70 age-group-resolution denominator strata), both produced by `2_data_pipeline.ipynb` [34]. Both tables are built from the same July 2025 ANS source files, including the beneficiary files as republished by ANS on 2026-09-04, whose hashes lock the Section 4.4 snapshot, so the two sections differ in grain but not in data vintage. Six claim rows carrying an invalid age label (`Nao identificado` or `Informada Incorretamente`) and two demographic rows lacking a resolvable age group are excluded from the grain rather than silently mapped to a bucket, since neither is a genuine age band; every other row aggregates cleanly into one of the 143 observed strata. The **target variable is `demand_rate`**, computed per stratum in `notebooks/6_modeling.ipynb` as `claim_count / QT_BENEFICIARIO_ATIVO * 1000`: distinct `ID_EVENTO_ATENCAO_SAUDE` claim events per active-beneficiary-link count, scaled to a per-thousand rate so strata of very different sizes stay comparable. This is an observed claims-based rate, not a count of unique patients or a verified measure of true patient demand (risk **R02**, §4.1.5.4); every model built on it in this section should be read as predicting that rate, and the discussion in §4.3(d) returns to what this proxy does and does not establish.

Why a random split, not a chronological one. `training_table` represents a single reference month (July 2025), so there is no time axis a chronological train/test boundary could use; evaluating generalization instead requires a random split across strata.

The split itself. Two successive `train_test_split` calls [35] partition `training_table` into training, validation, and test sets. The first call separates 70% training data from a 30% temporary set; the second splits that 30% temporary set evenly, yielding 15% validation and 15% test. Both calls use `random_state=42` for reproducibility and `stratify=category` so every care category is represented in all three partitions rather than concentrated in one:

| Split | Rows | Share |
|---|---|---|
| Training | 100 | 69.9% |
| Validation | 21 | 14.7% |
| Test | 22 | 15.4% |
| **Total** | **143** | **100%** |

*Row counts and realized share of `training_table` after the two-stage 70/15/15 split.*

Training lands 0.1 points under its 70% target, validation 0.3 points under 15%, and test 0.4 points over 15%, all within the ±2-point tolerance the notebook's own assertions enforce.

Why `category` is grouped before stratifying. Three of the seven original care categories, `surgery_therapeutic` (10 strata), `biomarkers_lab` (4 strata), and `reconstruction` (3 strata), are too sparse on their own for scikit-learn's requirement that a stratification column have at least two members per class once split three ways. `5_hypotheses.ipynb` already groups these same three categories into `other_procedural` for its own chi-square analysis, for the same statistical reason [36]. Applying that grouping upstream, before the split, leaves five categories; the smallest, `other_procedural` itself, still has 12 strata, comfortably above the two-per-class minimum, and every category ends up represented in train, validation, and test rather than concentrated in whichever partition happens to draw the sparse rows.

Purpose of each set. Training fits the parameters of the three candidate models (Regression, Decision Tree, Random Forest; §4.3(c)/(d)). Validation selects hyperparameters without touching test: the Decision Tree's `max_depth` grid is compared on validation MAE alongside the train/validation gap (favoring the depth where the gap is smallest, not just the lowest validation MAE in isolation; §4.3(d)), and the Random Forest's `n_estimators`/`max_depth` grid is compared on validation MAE. Test is held out from every hyperparameter decision and is only scored afterward, first in the model comparison table (§4.3(c)) and again in the predicted-vs-actual diagnostic that follows it, never during model selection itself, which is what makes its numbers a genuine estimate of generalization rather than a result tuned to fit.

Preventing leakage. Three distinct risks are checked directly rather than assumed away, and they are not the same thing. Row-level leakage, the same stratum appearing in more than one split, is ruled out by assertion: the notebook checks that the three splits' row indices are pairwise disjoint. Separately, two representativeness checks confirm the split didn't drop or duplicate anything: the three splits' row counts sum back to the original 143, and all five care categories are present in every partition. Target leakage through the features is prevented structurally: the `ColumnTransformer` only ever sees `NOMINAL_COLUMNS` (`SG_UF`, `category`, `age_bucket`, `SEXO`) and drops every other column, including `claim_count` and `QT_BENEFICIARIO_ATIVO`, the two quantities `demand_rate` is computed from, so the target's own ingredients can never reach the model as inputs. Finally, encoding itself is fit only on the training split: the `OneHotEncoder(handle_unknown='ignore')` [35] learns its category levels from training data alone, and validation/test are transformed with that already-fitted encoder rather than used to refit it.

#### b) Problem modeling and feature proposal

The modeling grain fixed by `5_hypotheses.ipynb`'s "Modeling unit" section [36] is one row per (state × care category × age group × sex) stratum, not a row-level claim, so every feature proposed below is a property of that stratum, not of an individual claim or operator. Four features are retained, mapping directly onto the three axes the TAPI names as required for the predictive model [18]: patient profile, geography, and service. One candidate feature already in the data is deliberately excluded.

`SG_UF` (state) carries the geography axis. North Region's states differ materially in claim volume and provider network density (Section 4.2.1), and Hypothesis 2 confirmed that this geography signal is real rather than assumed: North Region's pooled breast-cancer-journey claim rate (1.095%) is statistically significantly lower than a four-state comparison sample's (1.384%), a difference too large to be sampling noise at a denominator in the millions [36]. That difference is small in absolute effect size (Cramér's V = 0.0086), so `SG_UF` is retained as one signal among several rather than a feature the model should lean on heavily by itself, exactly the role a stratum-level regression needs it to play, distinguishing genuine regional variation from a naive incidence-only baseline without overstating how much of the outcome region alone explains.

`category` (care category) carries the service axis. Hypothesis 1 found that age bracket is significantly associated with which treatment-stage category a non-screening claim event falls into, and that the same categorical, non-monotonic relationship holds across the full dataset, not only the treatment-stage slice of it [36]. That finding matters for feature selection as much as it does for the model-family choice: it shows `category` is associated with age, one of the other proposed features (Hypothesis 1 tests that pairing specifically, not `category` against the proposed feature set as a whole), so a demand model that ignored it would collapse genuinely different types of demand, screening, biopsy, therapy, and other procedural care, into a single undifferentiated rate. Retaining `category` as its own stratum dimension lets the model distinguish between those demand types instead of estimating only one blended figure per state/age/sex combination.

The age dimension is retained as `age_bucket`, not the native `FAIXA_ETARIA`. This is part of the TAPI's patient-profile axis [18], alongside `SEXO`, and the choice of resolution was settled directly on the observed July 2025 cell counts by `5_hypotheses.ipynb`'s age-resolution sparsity check [36]. Holding `SG_UF`, `category`, and `SEXO` fixed, the native `FAIXA_ETARIA` resolution (13 brackets) produced 229 observed strata, 171 of them (74.67%) with fewer than 30 events, against 148 strata for the 5-bucket `age_bucket`, only 103 of them (69.59%) under that same threshold [36]. Age itself was not in question; Hypothesis 1 had already established it as a real predictor of category. What remained open was only the granularity at which the stratum grain should carry it, and the finer native bands would reintroduce exactly the small-cell sparsity that made the underlying chi-square test unreliable at its original resolution, so the coarser bucket is the one that keeps the training table's strata populated enough to be usable.

`SEXO` (sex) completes the patient-profile axis alongside age. It is retained at its native `CONS` resolution because none of the resolution tension that applies to age applies here: sex is already a small, complete, non-sparse categorical field, so there is no equivalent grouping decision to make before it can enter the stratum grain. Its inclusion follows directly from the TAPI's own framing of patient profile as sex and age together [18], not from a dedicated statistical test the way `category` and `SG_UF` are; none of this project's three hypotheses tested `SEXO` specifically, so its case rests on the brief's requirement rather than on fresh evidence produced here.

`NM_MODALIDADE` (operator modality) is deliberately excluded. It is fully populated in the data and used elsewhere in this project, the vertical-integration proxy behind Hypothesis 3, and the classification underlying `2_data_pipeline.ipynb` Section 10 [34], but it does not enter the feature set. Hypothesis 3 found that this proxy is significantly associated with treatment-stage claim capture: operators proxied as `Not integrated` show a markedly lower non-screening claim share (0.58%) than those proxied as `Plausibly integrated` (9.95%), with `Mixed / indeterminate` operators in between (1.56%) [33,36]. That result is evidence for the project's business premise, that non-integrated operators structurally see less of a patient's downstream treatment journey; it is not evidence that modality belongs in this model's feature set. The reason for the exclusion is structural, not statistical: modality is an attribute of the *operator*, not of the (state × care category × age group × sex) *stratum* the model predicts on, and two patients who fall into the exact same stratum can be covered by operators of entirely different modalities. A feature needs a single, well-defined value per row of the training table; `NM_MODALIDADE` does not have one at this grain, so including it would mean redefining the grain itself, a separate design change `5_hypotheses.ipynb` explicitly declines to make on the strength of Hypothesis 3's results alone [36].

#### c) Model metrics

Three metrics are used to evaluate and compare the candidate models: Mean Absolute Error (MAE), Root Mean Squared Error (RMSE), and the coefficient of determination (R²).

**Mean Absolute Error (MAE)** is the average absolute difference between predicted and actual `demand_rate` values, expressed in the same unit as the target. It states, on average, how far a prediction lands from the true value, weighting every error equally regardless of direction, and is not disproportionately sensitive to a handful of large mispredictions.

**Root Mean Squared Error (RMSE)** is the square root of the average squared difference between predicted and actual values, also expressed in the same unit as the target. Squaring the errors before averaging makes RMSE penalize large mispredictions more heavily than small ones, so comparing MAE and RMSE for the same model reveals whether its errors are evenly spread (MAE close to RMSE) or dominated by a few large outliers (RMSE substantially above MAE).

**R² (coefficient of determination)** measures the proportion of variance in `demand_rate` explained by the model, relative to a baseline that always predicts the mean. A value of 1 indicates perfect prediction, 0 indicates performance equivalent to predicting the mean, and negative values indicate performance worse than that baseline.

All three metrics are computed on the training, validation, and test splits for each candidate model, using the shared `compute_metrics` module described in the modeling notebook (`notebooks/6_modeling.ipynb`).

| Model | Train MAE | Val MAE | Test MAE | Train RMSE | Val RMSE | Test RMSE | Train R² | Val R² | Test R² | Train-test MAE gap |
|---------------|-----------|---------|----------|------------|----------|-----------|----------|--------|---------|---------------------|
| Regression | 10.05 | 10.25 | 11.90 | 12.27 | 12.20 | 15.28 | 0.65 | 0.02 | 0.54 | 1.86 |
| Decision Tree | 1.98 | 2.90 | 4.25 | 5.51 | 6.27 | 8.92 | 0.93 | 0.74 | 0.84 | 2.27 |
| Random Forest | 0.95 | 4.01 | 4.18 | 2.57 | 7.11 | 7.34 | 0.98 | 0.67 | 0.89 | 3.23 |

*Train, validation, and test metrics for the three candidate models: Regression, Decision Tree, and Random Forest.*

On the held-out test split, the Regression baseline reaches MAE 11.90, RMSE 15.28, and R² 0.54: it explains just over half of the variance in `demand_rate`, and its RMSE (15.28) is notably larger than its MAE (11.90), consistent with the negative-prediction and systematic-overprediction issues discussed in the Regression baseline results below. The Decision Tree reduces test MAE to 4.25 and RMSE to 8.92, raising R² to 0.84, a substantial improvement attributable to its ability to model non-linear splits across the stratum features rather than a single linear combination. The Random Forest has the best test-set point estimates of the three: MAE 4.18, RMSE 7.34, R² 0.89. Its train-test MAE gap (3.23) is the largest of the three models, reflecting more visible overfitting on the training split than the Decision Tree (2.27) or the Regression baseline (1.86). How much of the difference between the two tree-based models survives a 22-row test split is quantified with bootstrap intervals in §4.3(d).

![Predicted vs Actual, Random Forest, test split: actual demand_rate on the x-axis, predicted demand_rate on the y-axis, with a dashed diagonal marking perfect prediction.](../assets/data_exploration/predicted_vs_actual.png)

*Random Forest's test-split predictions plotted against the actual `demand_rate` values, reproduced from the same test-set predictions `notebooks/6_modeling.ipynb` scores in the table above, so points close to the dashed diagonal are accurate predictions and points far from it are the model's largest test-set misses.*

#### d) First candidate model and results

Random Forest is this project's candidate model, carried forward on the strength of `5_hypotheses.ipynb`'s closing recommendation [36]: the predictors entering the stratum grain are categorical, several of the relationships they carry are non-monotonic (Hypothesis 1's age-bracket × treatment-category association, Section 4.2.1's network-reach finding), and multiple subgroups throughout the data are small, conditions that favor a tree-based ensemble over plain Regression, with Decision Tree and Regression retained as required baselines rather than discarded. The candidate itself is a `RandomForestRegressor` tuned on the validation split alone, over a grid of `n_estimators in {100, 200, 300}` × `max_depth in {None, 5, 10}`; `n_estimators=300, max_depth=10` was selected for the lowest validation MAE of all nine configurations, with the test split held untouched until the three-model comparison in §4.3(c).

On that held-out test split, Random Forest reaches MAE 4.18, RMSE 7.34, and R² 0.89 (§4.3(c)), the best point estimate of the three candidate models on every metric reported there.

Against the Regression baseline, the win is decisive and structurally explainable, not a tuning artifact. Regression's test MAE (11.90) is roughly 2.8× Random Forest's, its RMSE (15.28) is roughly 2.1× Random Forest's, and its R² (0.54) leaves nearly half of `demand_rate`'s test-set variance unexplained against Random Forest's 0.89. `5_hypotheses.ipynb` [36] is the reason this gap was expected before either model was fit: a single linear combination of one-hot dummies has no mechanism for the conditional, non-additive effects that Hypothesis 1's non-monotonic age × category association and Hypothesis 3's modality-dependent capture pattern imply. That structural mismatch is consistent with what the Regression baseline itself shows in `notebooks/6_modeling.ipynb`: systematic overprediction on the validation split (mean residual -5.85, a -0.62 correlation between predicted values and residuals, rather than a patternless error cloud) and predictions below zero for a target, `demand_rate`, that cannot be negative. Random Forest's ensemble of trees can split on exactly the conditional structure the hypotheses evidenced; its test-set numbers reflect that structural advantage rather than incidental noise.

Against the Decision Tree baseline, Random Forest leads on every point estimate, but by a margin the test split cannot confirm. Test MAE is nearly identical (4.1788 vs. 4.2506, a 0.07 difference), while RMSE (7.34 vs. 8.92) and R² (0.89 vs. 0.84) separate more visibly. Because RMSE penalizes large errors more heavily than MAE while MAE weights every error equally (§4.3(c)), that pattern points to Random Forest's advantage coming mainly from a handful of large misses the single tree is more exposed to, not from a broadly sharper typical-case prediction, which is the variance-reduction argument for averaging an ensemble of trees and the same small-subgroup condition `5_hypotheses.ipynb` flagged as favoring an ensemble. Random Forest's train-test MAE gap (3.23) is also the largest of the three models, wider than the Decision Tree's (2.27) and the Regression baseline's (1.86), so it fits its own training split more closely than either baseline does.

How much of these test-set differences is sampling noise was measured with a paired nonparametric bootstrap [37] in `notebooks/6_modeling.ipynb`, section "How much of the test-set gap is sampling noise?": the 22 test strata are resampled with replacement 10,000 times with a fixed seed, every model is rescored on the same resamples, and the 2.5th and 97.5th percentiles give 95% intervals (exported to `assets/data_exploration/test_bootstrap_intervals.md`).

| Model | Test MAE | 95% interval | Test RMSE | 95% interval |
|---|---:|---|---:|---|
| Regression | 11.9022 | 8.1287 to 16.1650 | 15.2829 | 10.5393 to 20.1094 |
| Decision Tree | 4.2506 | 1.4376 to 7.9743 | 8.9151 | 2.7500 to 13.5307 |
| Random Forest | 4.1788 | 1.8808 to 6.8643 | 7.3429 | 3.8823 to 10.1973 |

*Test-set MAE and RMSE with 95% bootstrap intervals (10,000 paired resamples of the 22 test strata).*

The intervals separate the models in one place only. Regression's MAE interval lies entirely above Random Forest's, so the tree-based models' advantage over the linear baseline holds against the size of the test split. Between the two trees it does not: the paired interval for Random Forest's MAE minus the Decision Tree's runs from -2.0192 to +1.6677, and Random Forest comes out lower in only 52.4% of resamples. On RMSE the difference leans toward Random Forest (lower in 78.8% of resamples) but its interval, -4.4480 to +2.7759, still contains zero. Random Forest remains the candidate carried forward because it leads on every point estimate, but these 22 strata cannot show that it generalizes better than a single tree; Section 4.4 takes that question up again with municipality-grouped validation on a much larger table.

Two risks from this project's risk register (§4.1.5.4) temper how this comparison should be read and communicated. **R04** (model validity may not be reliably demonstrated due to the absence of ground truth): `demand_rate` is a claims-based proxy for patient demand, not a verified measure of the underlying quantity, so Random Forest's strong test metrics show it reproduces held-out values of that proxy well, not that its predictions are clinically accurate; the triangulated validation O04 calls for is a separate step this metric comparison does not substitute for. **R10** (model outputs may be interpreted with false precision): the test split has only 22 rows, and the bootstrap above shows that the 0.07 MAE gap separating Random Forest from the Decision Tree sits well inside the range sampling noise alone produces, rather than reflecting a robust, general advantage, the same statistically-real-but-practically-small pattern Hypothesis 2 already warned against when its regional claim-rate gap cleared significance at N in the millions while carrying a negligible Cramér's V (0.0086) [36]. Random Forest is the candidate this project carries forward on the strength of its test-set metrics, but that specific margin over the Decision Tree should not be presented to decision-makers as a settled or precise result.

The two subsections below give the per-baseline detail (residual diagnostics, hyperparameter grid) the comparison above draws on, supporting §4.3(c)'s metrics and §4.3(d)'s discussion rather than introducing a separate lettered item.

##### Regression baseline

The training pipeline is described in the modeling notebook (`notebooks/6_modeling.ipynb`): a stratum-grain table of 143 observed strata with `demand_rate` as target, split 70/15/15 by `stratify=category`, one-hot encoded with `OneHotEncoder(handle_unknown='ignore')`, and scored with the shared `compute_metrics` module.

The first baseline is a plain `LinearRegression` [35], fitted on the encoded training split only:

| Split | MAE | RMSE | R² |
|------------|---------|---------|--------|
| Train | 10.0464 | 12.2729 | 0.6517 |
| Validation | 10.2455 | 12.1991 | 0.0201 |

*Regression baseline metrics on the train and validation splits.*

Because `SG_UF`, `category`, `age_bucket`, and `SEXO` are one-hot encoded without a `drop` argument, the design matrix is rank-deficient (16 of 19 columns), so individual coefficients are not interpretable as isolated effects; this baseline serves as a performance comparison point for the Decision Tree and Random Forest, not as a source of interpretable feature effects. More importantly, plain linear regression has no constraint keeping predictions non-negative, and `demand_rate` cannot be negative: the model predicts a negative value for 25 of 100 training rows and 3 of 21 validation rows, down to -25.26 and -17.26 respectively at the extremes. Validation R² (0.0201) is also not a stable estimate of quality; it is driven almost entirely by a single high-value validation stratum: removing it alone drops R² to -1.2378, and removing the top three drops it to -5.9770, meaning the model performs worse than predicting the mean for 20 of the 21 validation rows.

![Linear Regression validation residuals: predicted demand_rate on the x-axis, residual (actual − predicted) on the y-axis, with a dashed line at y = 0.](../assets/modeling/01_regression_residuals_validation.png)

*Residual diagnostic on the validation split: 15 of 21 strata are overpredicted, 6 underpredicted, mean residual -5.85, with a strong negative predicted-vs-residual correlation (-0.62), indicating systematic overprediction rather than random noise around zero.*

Together with the low validation R² (≈0.02), this indicates the linear baseline is not adequately capturing the structure of the data, motivating comparison with the non-linear Decision Tree and Random Forest models below.

##### Decision Tree baseline

The data preparation pipeline is described in the modeling notebook (`notebooks/6_modeling.ipynb`): a stratum-grain table of 143 observed strata (5 care categories after grouping the sparse categories `surgery_therapeutic`, `biomarkers_lab`, and `reconstruction` into `other_procedural`) with `demand_rate` as target, split 70/15/15 by `stratify=category`, one-hot encoded with `OneHotEncoder(handle_unknown='ignore')`, and scored with the shared `compute_metrics` module.

The second baseline (the first being Regression) is a single `DecisionTreeRegressor(random_state=42)`, fitted on the encoded training split only, with `max_depth` tuned over `[2, 4, 6, 8, None]` and compared on validation MAE:

| `max_depth` | Train MAE | Validation MAE | Overfit gap (val - train) |
|-------------|-----------|----------------|---------------------------|
| 2 | 4.040 | 7.148 | +3.108 |
| **4** | **1.979** | **2.904** | **+0.925** |
| 6 | 1.124 | 3.416 | +2.291 |
| 8 | 0.373 | 2.615 | +2.242 |
| None | 0.000 | 2.870 | +2.870 |

*Decision Tree baseline train and validation MAE across the `max_depth` grid search.*

`max_depth=4` is selected. Below it (depth 2) the tree underfits: validation MAE is the worst in the grid (7.148). From depth 6 upward the tree begins memorizing the training set (by `None`, train MAE and RMSE are exactly 0), and no depth from 6 up keeps the overfit gap below +2.2. Depth 8 reaches the lowest validation MAE of the grid (2.615, 0.289 below depth 4's 2.904), but with a gap of +2.242, more than twice depth 4's. The rule for this baseline favors the depth whose validation error stays closest to its training error, and depth 4 has the smallest gap of any setting (+0.925) at a validation MAE of 2.904; a 0.289 difference measured on 21 validation rows is not enough to prefer a tree that fits its training data almost perfectly. The test split remains untouched, reserved for the final comparison against the Random Forest candidate model.

### 4.4. Model Comparison

This section compares a transparent stratified-rate benchmark with five tuned candidate models on the canonical V2 modeling table, in which each row is one beneficiary municipality, service category, age bucket, and sex, its exposure is the number of active beneficiary links of that cell, and its utilization proxy is the number of observed health-care events. Every number in the section comes from `notebooks/7_model_comparison.ipynb` [38] and the shared evaluation module `src/evaluation/evaluation_benchmark.py` [39], executed on the accepted 19,880-row snapshot for July 2025. Before any model is fit, the notebook checks that snapshot against its committed lock (row counts per split, column order, and SHA-256) and stops if they differ. Subsections 4.4.1 and 4.4.2 fix how models are scored and validated; the subsections after them report the candidates, their tuning, the comparative results, and the explainability evidence.

> Definitions used in this section (utilization proxy, exposure, valid zeros, model selection, partner-facing limitations) are frozen in [evidence_framework_4_4.md](extras/evidence_framework_4_4.md). Reference them there instead of redefining them here.

#### 4.4.1 Evaluation Metrics and Selection Criterion

The target is `rate_per_1000`, the number of observed events per 1,000 active beneficiary links in the reference month. For a row $i$ with event count $c_i$ (`claim_count`) and exposure $e_i$ (`QT_BENEFICIARIO_ATIVO`), the target is $r_i = 1000\,c_i/e_i$, and a hat marks a prediction. The partner's question is quantitative, how many events a group of beneficiaries is expected to generate, so the comparison needs an error expressed in the target's own unit rather than a classification score. Three properties of the V2 table shape the choice of that error. Most rows are zero: 19,066 of the 19,880 rows have no observed event. Exposure differs by several orders of magnitude between cells, so the observed rate of a small cell is mostly noise. The planning cost of an error also depends on how many beneficiaries it applies to, not on how many table rows it touches.

The primary selection metric is therefore the out-of-fold exposure-weighted mean absolute error (MAE) on `rate_per_1000`, computed only on development municipalities held out by the grouped folds of Section 4.4.2:

$$\mathrm{MAE}_e = \frac{\sum_i e_i\,\lvert r_i - \hat r_i\rvert}{\sum_i e_i}$$

Its unit is events per 1,000 active beneficiary links, the unit of the target, so it reads as the typical miss in the rate a planner would use. For scale, the development rows record 2.43 events per 1,000 links. An absolute error is preferred to a squared one because it is not dominated by a small number of extreme cells [40], and the exposure weight gives each cell an influence proportional to the beneficiaries it represents, so a cell with a handful of links cannot count as much as one with thousands. Because $e_i\lvert r_i - \hat r_i\rvert = 1000\,\lvert c_i - \hat c_i\rvert$, the metric is also the total absolute error in events per 1,000 links of the scored population, the aggregate a partner would size services with. This metric alone selects each candidate's hyperparameters and ranks the candidates against the benchmark.

Two secondary metrics are reported next to it, out of fold and on the same folds. Event-count MAE, $\frac{1}{n}\sum_i\lvert c_i - \hat c_i\rvert$ with $\hat c_i = \hat r_i\,e_i/1000$, restates the error in events per cell. On one fixed set of rows it equals the primary metric multiplied by $\sum_i e_i/(1000\,n)$, so within a fold it orders models exactly as the primary metric does; it adds a unit that is easier to communicate, not an independent ranking. Poisson deviance, $\frac{1}{n}\sum_i 2\,[\,r_i\log(r_i/\hat r_i) - (r_i - \hat r_i)\,]$ on the rate scale with predictions floored at $10^{-9}$, scores each prediction as the mean of a count distribution, the standard goodness-of-fit measure for Poisson-type outcomes [41]. It is computed without exposure weights and can therefore order models differently from the primary metric. Neither secondary metric can overturn the primary ranking; both help explain it.

Diagnostics qualify a result without ranking it: the standard deviation of the primary metric across the five folds, the gap between the error on the training folds and on the held-out folds, calibration of predicted against observed rates by predicted-rate bucket, and the rank correlation between predicted and observed municipality totals. A model that leads on the primary metric while varying strongly across folds or fitting its training folds far better than its held-out folds is reported with that caveat. Unweighted MAE, root mean squared error (RMSE), and the coefficient of determination (R²), the metrics used for the earlier state-level table in Section 4.3, are still returned by the shared module for continuity, but they do not rank V2 models; on a table where most rows are zero, R² can be driven by a few large cells [42].

Percentage errors such as the mean absolute percentage error (MAPE) are excluded. MAPE divides each error by the observed value, which is zero in most V2 cells and close to zero in many others, so it is undefined or unstable exactly where the data is sparsest [43].

The five definitions, with formula, unit, and role, are implemented once in `METRIC_DEFINITIONS` and `compute_metrics` of the shared module [39] and printed by the notebook's "Evaluation interface" section [38]. The notebook section "Validation against the real V2 dataset" also verifies the event-count relation above on the real development folds.

#### 4.4.2 Validation Protocol

Rows of the same municipality are not independent observations: they share geography, beneficiaries, providers, and local reporting practice. A random row-level split would place sibling rows of every validation row (other categories, age buckets, and sexes of the same municipality) in the training data, and a model could then score well by recognizing the municipality instead of learning a demand pattern that transfers. That structural leakage inflates every candidate and favors the most flexible ones [44]. The operational question is also municipal: how much demand to expect in a municipality the model has not seen. Validation is therefore grouped by beneficiary municipality at two levels.

The outer split is fixed by the data pipeline [34] before any model exists. Each beneficiary municipality is hashed with SHA-256, municipalities are ordered by that hash within each state, and every fifth one is assigned to `sealed_holdout`, while the rest form `development`. On the accepted snapshot this gives 357 development municipalities with 15,835 rows and 93 sealed municipalities with 4,045 rows. The rule depends only on the source data, so every notebook and script reads the same boundary from the split manifest instead of drawing its own.

Inside `development`, every model is validated with five-fold grouped cross-validation, `GroupKFold(n_splits=5)` from scikit-learn [35], with `CD_MUNICIPIO_BENEFICIARIO` as the group. Each fold holds out whole municipalities, so no municipality appears on both the training and the validation side of a fold; the code checks this for every fold and raises an error instead of scoring a fold that breaks it. The same five folds score the benchmark and every configuration of every candidate, and every reported validation value is out of fold: a model is scored only on municipalities it was not fit on. The municipality is the grouping key but never a model input. The models see only state, service category, age bucket, and sex, so a state-level pattern learned from training municipalities can carry over to a new municipality in the same state, while a municipality-specific idiosyncrasy cannot cross the split. `GroupKFold` involves no random draw and every stochastic estimator uses the fixed seed 42, so the same commit, dataset, and locked environment reproduce the same folds and the same scores on one machine. The one known exception across machines is the Poisson Regression solver, whose validation MAE can differ in the third or fourth decimal with the platform's linear-algebra library and the number of threads it uses (on a single machine, changing only the thread count moved it by about 0.004); the dataset lock records that tolerance for reproducibility checks only, and it never changes a selection.

The sealed municipalities are removed before any development step runs and take no part in fitting, hyperparameter search, model comparison, feature decisions, or the definition of the metrics and the decision rule. The tuning runner re-verifies their absence against the pipeline's split manifest before each candidate family is searched, the benchmark fit refuses any sealed row, and the reproduction command (`pixi run reproduce-art7`) rejects a notebook in which sealed rows reach a prediction or a metric. Choosing a configuration and reporting its error on the same data biases the reported error downward, more so as more configurations are compared [45,46]. Keeping the sealed municipalities out of every decision is what allows them to act, after all development decisions are frozen, as an independent check of the development ranking, reported separately from the development evidence.

The wording in this section follows that separation. "Validation" and "cross-validation validation MAE" always refer to the held-out development folds, and "holdout" refers only to the sealed municipalities. The notebook's tables keep the historical column names `cv_test_mae` for the mean validation MAE across folds and `cv_train_mae` for the mean error on the training folds; both are development-only.

#### 4.4.3 Candidate Models

The comparison scores one transparent reference and five tuned challengers on the same V2 target and the same validation folds. The reference is the **stratified-rate benchmark** (implemented in `evaluation_benchmark.py` [39]): a lookup table of the exposure-weighted mean observed rate per beneficiary state (`SG_UF_BENEFICIARIO`), service category, age bucket, and sex. It has no fitted parameters and no hyperparameters, it is built from development rows only and refuses any `sealed_holdout` row when it is fit, and it is scored out of fold under the same municipality-`GroupKFold` protocol as every candidate, so beating the benchmark is measured on the same development-only evidence. The five tuned challengers, grouped by model family, are described in the rest of this subsection. A stratum the training fold never observed falls back to the lookup table's own unweighted mean rather than raising, so the benchmark can still score a fold it has not seen. One notebook cell also scores the benchmark and all five frozen candidates through the same shared out-of-fold scorer on the same folds, exporting `assets/model_comparison/results/same_metrics_model_comparison_202507.md`, so every entry carries the same metric set.

The first two tuned ML challengers are a Decision Tree Regressor and a Random Forest Regressor [47] (`sklearn.tree.DecisionTreeRegressor`, `sklearn.ensemble.RandomForestRegressor` [35]), fit on the same encoded grain and exposure weighting as the benchmark. §4.2.3's modeling-unit reasoning (categorical predictors, several non-monotonic relationships such as the plan network-reach finding for `ABRANGENCIA_COBERTURA` in Section 4.2.1, and multiple small subgroups throughout the data) already motivated a tree-structured family as the leading candidate at the earlier V1 stage; the V2 roster keeps both members of that family rather than only Random Forest, so the comparison can show whether ensembling many trees earns its added opacity over a single, still-flexible tree. Neither model's configuration is fixed in advance: both are optimized over their own small hyperparameter grid (§4.4.4) inside the same municipality-grouped validation protocol as every other candidate, so their place in the eventual ranking reflects tuned performance rather than a default configuration. Both are defined and registered next to the benchmark in `notebooks/7_model_comparison.ipynb`, section "Hyperparameter-tuning interface" [38].

The Random Forest candidate is tuned end-to-end in the dedicated notebook section [`Random Forest candidate tuning`](../notebooks/7_model_comparison.ipynb), which drives the shared grouped-tuning framework defined earlier in the notebook (`Hyperparameter-tuning interface`, [`Running the framework against the real V2 modeling dataset`](../notebooks/7_model_comparison.ipynb)). By construction, the candidate reuses that framework's protocol rather than redefining it, so the protocol is identical for every candidate: municipality-GroupKFold [35], development folds only, the sealed holdout dropped before any fit and re-verified against the split manifest by `verify_holdout_boundary`, and all metrics computed by the shared `evaluation_benchmark.py` module, with selection on exposure-weighted MAE at the `rate_per_1000` scale.

The candidate is a `RandomForestRegressor` (the same algorithm already carried into the V1 comparison in §4.3(c)–(d)) with its compact, frozen search space fixed by the framework: `max_depth ∈ {5, 8, None}` × `min_samples_leaf ∈ {20, 50}` (6 configurations), `n_estimators = 300`, `random_state = 42`. Every configuration is scored out-of-fold on the development municipalities; the selected configuration is the one with the lowest `cv_test_mae`.

Poisson Regression completes the non-boosting side of the roster: it is a generalized linear model with a log link and Poisson variance, fit with L2 regularization (`sklearn.linear_model.PoissonRegressor` [35]). It is the natural parametric baseline for a non-negative, count-shaped rate, and it is the one challenger whose coefficients are directly interpretable as rate multipliers (`exp(coef)`), so its results carry both a predictive and an explanatory reading. Like every other challenger it is optimized over its own grid (§4.4.4) under the same municipality-grouped protocol, and its search is widened beyond the shared grid in §4.4.4.

The remaining two tuned ML challengers are a pair of gradient-boosting regressors [48] that share the same additive-tree mechanism but differ in loss function: **HGB-Poisson**, a Histogram-based Gradient Boosting Regressor fit with Poisson loss (`sklearn.ensemble.HistGradientBoostingRegressor(loss="poisson")` [35]) and a classical Gradient Boosting Regressor fit with the library's default squared-error loss (`sklearn.ensemble.GradientBoostingRegressor` [35], which does not expose a Poisson option). Comparing this pair isolates one specific modeling choice, whether optimizing directly for a Poisson, count-shaped loss measurably outperforms a general-purpose squared-error boosting model on this rate target, while holding the boosting mechanism itself constant. Both are optimized over their own small hyperparameter grid (§4.4.4) under the same municipality-grouped validation protocol as the rest of the roster, and both are defined and registered in `notebooks/7_model_comparison.ipynb`, section "Hyperparameter-tuning interface" [38].

#### 4.4.4 Hyperparameter Optimization

Every tuned ML challenger (§4.4.3) is optimized through the same procedure, defined once in `notebooks/7_model_comparison.ipynb`, section "Hyperparameter-tuning interface", and carried out by its section "The grouped tuning runner" [38]. The procedure is an exhaustive grid search implemented with `sklearn.model_selection.ParameterGrid`, evaluated with 5-fold municipality-grouped cross-validation using `GroupKFold`:

1. **Search space.** Each candidate family has its own small, fixed grid of hyperparameters, for example tree depth and minimum leaf size for the tree-based challengers, the number of leaf nodes and learning rate for HGB-Poisson, or tree depth and learning rate for Gradient Boosting, enumerated exhaustively rather than sampled, since the framework's shared grids are kept intentionally compact given the session's computation budget. The stratified-rate benchmark has no hyperparameters and is not searched.
2. **Validation strategy.** Every configuration in every grid is scored with municipality-grouped k-fold cross-validation (`sklearn.model_selection.GroupKFold` [35], grouping on the beneficiary municipality), restricted to the `development` portion of the deterministic outer split fixed by the data pipeline (`2_data_pipeline.ipynb` [34]). Grouping on municipality is what keeps a place's rows out of both sides of a fold at once, so a configuration cannot score well by recognizing a municipality it was trained on rather than by generalizing to one it was not. The `sealed_holdout` municipalities never enter this procedure: the runner verifies their absence against the pipeline's own split manifest once per candidate family, before that family's grid search starts, and raises an error rather than proceeding if that boundary cannot be confirmed. A separate check runs inside every fold: it confirms that no municipality appears on both the training and the validation side of that fold, which protects the grouped validation itself rather than the sealed holdout.
3. **Selection criterion.** For each candidate family, the configuration with the lowest mean validation error across folds is kept as that family's tuned configuration. The error measure is exposure-weighted, so a demographic cell with more active beneficiary links counts more toward the score than a cell with very few, consistent with how exposure normalizes the target itself ([evidence_framework_4_4.md](extras/evidence_framework_4_4.md)).
4. **Results.** Each family's search scope and chosen development-only configuration are summarized below. The runner is reached through `tune_from_v2_frame`, every family is scored with the same metrics from `evaluation_benchmark.py` [39], and the per-configuration fold dispersion and train-versus-validation exports are in `assets/model_comparison/results/`.

| Model | Search space | Search type | Configurations | Best (development-only) | Best CV test MAE |
|-------|--------------|-------------|----------------|--------------------------|-----------------:|
| Poisson Regression | 13-value `alpha` grid (`0.0001` … `100`) | grid | 13 | `alpha=0.0001` | 1.1385 ± 0.3694 |
| Decision Tree | `max_depth ∈ {3, 5, 8}` × `min_samples_leaf ∈ {20, 50}` | grid | 6 | `max_depth=8, min_samples_leaf=20` | 1.2541 ± 0.5570 |
| Random Forest | `max_depth ∈ {5, 8, None}` × `min_samples_leaf ∈ {20, 50}` | grid | 6 | `max_depth=None, min_samples_leaf=20` | 1.3503 ± 0.3865 |
| HGB-Poisson | `max_leaf_nodes ∈ {15, 31}` × `learning_rate ∈ {0.05, 0.1}` | grid | 4 | `learning_rate=0.05, max_leaf_nodes=31` | 1.1070 ± 0.4373 |
| Gradient Boosting | `max_depth ∈ {2, 3}` × `learning_rate ∈ {0.05, 0.1}` | grid | 4 | `learning_rate=0.05, max_depth=3` | 1.5407 ± 0.3355 |

*Hyperparameter optimization summary for the five tuned candidate families (development folds only). The stratified-rate benchmark has no hyperparameters and is not tuned (§4.4.3).*

All searches run on development folds only, out-of-fold; the sealed holdout is excluded before the first fit and its boundary re-verified against the split manifest, so no configuration is ever selected or scored on it. The Random Forest's winning configuration is frozen in `assets/model_comparison/results/rf_frozen_config.{json,md}` and refit on the full development folds, ready for the §4.4.5 comparison. The Poisson Regression entry reflects the final locked pixi run (`1.1385 ± 0.3694`); independent locked runs on the same LF-hashed 19,880-row snapshot stay within the platform and thread-count tolerance recorded in the lock (`assets/modeling/manifests/modeling_dataset_v2_202507.expected.json`). That tolerance is for reproducibility QA only and never changes model selection or the reported ranking.

The Decision Tree's declared grid stops at depth 8. A separate diagnostic sweep over depths 1 to 14, in the notebook section "Complexity and overfitting diagnosis" [38], reaches its lowest validation error, 1.0565, at depth 14, well below the frozen configuration's 1.2541 and also below the benchmark's 1.1023. The sweep lies outside the declared search, so it is reported as a diagnostic of the grid rather than used to replace the frozen configuration: choosing a deeper tree now would be selecting a model after seeing its development results (§4.4.7, limitation 9).

| Configuration | CV train MAE | CV test MAE | CV std | Min val | Max val | Val range | Train–val gap |
|---------------|-------------:|------------:|-------:|--------:|--------:|----------:|--------------:|
| `max_depth=None, min_samples_leaf=20` | 0.7198 | **1.3503** | 0.3865 | 0.7050 | 1.7715 | 1.0666 | +0.6305 |
| `max_depth=8, min_samples_leaf=20` | 0.7199 | 1.3503 | 0.3866 | 0.7049 | 1.7717 | 1.0669 | +0.6304 |
| `max_depth=5, min_samples_leaf=20` | 0.7244 | 1.3528 | 0.3848 | 0.7130 | 1.7761 | 1.0631 | +0.6285 |
| `max_depth=5, min_samples_leaf=50` | 0.9798 | 1.4231 | 0.2008 | 1.1914 | 1.7115 | 0.5201 | +0.4432 |
| `max_depth=8, min_samples_leaf=50` | 0.9789 | 1.4231 | 0.2010 | 1.1911 | 1.7113 | 0.5203 | +0.4441 |
| `max_depth=None, min_samples_leaf=50` | 0.9789 | 1.4231 | 0.2010 | 1.1911 | 1.7113 | 0.5203 | +0.4441 |

*Random Forest fold dispersion and train-versus-validation MAE per configuration on the 19,880-row development folds (per `assets/model_comparison/results/rf_tuning_fold_dispersion.md`).*

`max_depth=None, min_samples_leaf=20` is selected (CV test MAE 1.3503; the depth-8 setting rounds to the same mean at four decimals). The three `min_samples_leaf=20` configurations remain clearly ahead of the three at 50 (1.3503–1.3528 versus 1.4231), while depth has little effect inside each leaf-size band. The selected forest still fits its training folds substantially closer than validation (train–validation gap +0.6305), so the development evidence retains a generalization-gap warning. The sealed holdout takes no part in this tuning or in the unified development comparison; it is used only in the dedicated sealed evaluation reported in §4.4.5.

#### 4.4.5 Comparative Results

This subsection reports the comparison in the order the protocol runs it: the six entries on the development folds, the same metrics computed uniformly for every model, the single scoring of the sealed municipality holdout, and the model selection that follows from the predeclared rule.

##### Comparative results on the development folds

The two figures below compare all six entries (the stratified-rate benchmark and every tuned challenger) on the development folds, one showing each candidate's fold-to-fold variability and the other its train-versus-validation gap; the numbers behind them are in the tables above.

![All-candidate fold variability](../assets/model_comparison/figures/ranking_submission_202507_model_variability.png)
*Figure 4.4.5a - All-candidate development-fold variability (mean CV test MAE ± 1 fold std): stratified-rate benchmark, HGB-Poisson, Poisson Regression, Decision Tree, Random Forest, and Gradient Boosting.*

![All-candidate train vs. validation MAE](../assets/model_comparison/figures/overfitting_submission_202507_overfitting_behavior.png)
*Figure 4.4.5b - All-candidate train vs. validation MAE (development folds only): same six candidates as Figure 4.4.5a.*

The table below is the frozen unified development-only comparison produced in `notebooks/7_model_comparison.ipynb`, section "Final model comparison" [38], and exported to `assets/model_comparison/results/unified_development_model_comparison_202507.md` and `.json`. Every row is scored on the same five municipality-grouped development folds of the rebaselined 19,880-row V2 table with the same primary metric, and no row uses the sealed holdout (`sealed_holdout_used: False` throughout). Rows are ordered by the primary metric, which alone decides (§4.4.1).

| Rank | Model | Role | Tuned configuration | CV test MAE (primary) | Fold std | Train–val gap | Δ vs benchmark |
|---:|---|---|---|---:|---:|---:|---:|
| 1 | Stratified-rate benchmark | Benchmark | none (lookup table) | **1.1023** | 0.4071 | +0.7692 | n/a |
| 2 | HGB-Poisson | Challenger | `learning_rate=0.05, max_leaf_nodes=31` | 1.1070 | 0.4373 | +0.7450 | +0.0047 (+0.43%) |
| 3 | Poisson Regression | Challenger | `alpha=0.0001` | 1.1385 | 0.3694 | +0.6380 | +0.0362 (+3.28%) |
| 4 | Decision Tree | Challenger | `max_depth=8, min_samples_leaf=20` | 1.2541 | 0.5570 | +0.8900 | +0.1518 (+13.77%) |
| 5 | Random Forest | Challenger | `max_depth=None, min_samples_leaf=20` | 1.3503 | 0.3865 | +0.6305 | +0.2480 (+22.50%) |
| 6 | Gradient Boosting | Challenger | `learning_rate=0.05, max_depth=3` | 1.5407 | 0.3355 | +0.6584 | +0.4384 (+39.77%) |

*Out-of-fold exposure-weighted MAE on `rate_per_1000` (claim events per 1,000 active beneficiary links), development folds only. Lower is better; a positive Δ is worse than the benchmark.*

Primary metric: the benchmark ranks first, and no tuned challenger beats it. Every challenger's difference from the benchmark is positive.

The closest challenger is tied with the benchmark, not ahead of it or clearly behind it. HGB-Poisson is 0.0047 worse. The unified comparison applies its predeclared fold-variability rule (`NEAR_TIE_STD_FRACTION = 0.10`): a difference smaller than 10% of the challenger's own fold standard deviation, here 0.0437, counts as a practical tie, and 0.0047 falls about ten times inside that threshold. The direction of the difference is not stable either: it favored HGB-Poisson on the snapshot before the rebaseline and favors the benchmark now ([partner_feedback_interpretation.md](extras/partner_feedback_interpretation.md), §3.2). The finding is the tie, not either sign.

The other challengers trail the benchmark by 3.28% to 39.77%. For every challenger except Gradient Boosting, the mean gap is smaller than that challenger's fold-to-fold spread, so the order among them is descriptive. None of them has an advantage over the benchmark that the fold spread could be hiding.

The secondary metrics do not change this reading, although they do not all agree with it. The unified comparison ranks on the primary metric only, and the uniform per-model table below reports event-count MAE and Poisson deviance for every entry on the same out-of-fold protocol. Event-count MAE orders the six entries exactly as the primary metric does, as expected from its definition (§4.4.1). Poisson deviance does not: the benchmark has the highest deviance of the six, and every tuned candidate scores lower on it. Much of the benchmark's deviance comes from held-out cells where the lookup table predicts a zero rate, because the stratum had no event in the training folds, while events do occur; the deviance penalizes such predictions heavily, and the absolute-error metrics do not. It is reported to explain the ranking, not to decide it (§4.4.1).

The diagnostics qualify the challengers but leave the benchmark's lead intact. Every row, the benchmark included, fits its training folds much more closely than its validation folds: the benchmark's gap of +0.7692 is the second widest, after the Decision Tree's +0.8900. A large gap is therefore a property of this problem at this grain, with its many small and noisy cells, rather than something the complex models introduce. HGB-Poisson spreads more across folds than the benchmark (0.4373 against 0.4071), with per-fold scores from 0.5739 to 1.8655, and the Decision Tree has both the widest spread and the widest gap.

The in-sample refit figures are not performance. The gradient-family export also carries refit metrics on the same rows each model was fit on, including the legacy R² (0.0988 for HGB-Poisson, 0.0918 for Gradient Boosting) and RMSE (near 32 for both). They are optimistic by construction, the notebook marks them as reference only, and they play no part in the ranking. They do show that the legacy metrics describe a different quantity: they are not exposure-weighted, so cells with very few beneficiaries carry far more weight in them.

##### Uniform per-model metrics

The primary metric ranks the candidates, and the two secondary metrics complete the picture. To keep the comparison uniform, one notebook cell scores the benchmark and all five frozen configurations through the same shared out-of-fold scorer on the same municipality-grouped folds, so every entry carries the exposure-weighted MAE, its fold standard deviation, the event-count MAE, the Poisson deviance, and the train-validation gap under one protocol. That table is exported to `assets/model_comparison/results/same_metrics_model_comparison_202507.md` by the notebook's "Same metrics for every candidate on the same folds" section and is the row-by-row source for the secondary tier; the ranking still uses only the primary metric (§4.4.1).

| Model | Exposure-weighted MAE (primary) | Fold std | Event-count MAE | Poisson deviance | Train–val gap |
|---|---:|---:|---:|---:|---:|
| Stratified-rate benchmark | **1.1023** | 0.4071 | 0.5109 | 14.1675 | +0.7692 |
| HGB-Poisson | 1.1070 | 0.4373 | 0.5442 | 12.0077 | +0.7450 |
| Poisson Regression | 1.1385 | 0.3694 | 0.5493 | 12.1766 | +0.6380 |
| Decision Tree | 1.2541 | 0.5570 | 0.7071 | 12.2610 | +0.8900 |
| Random Forest | 1.3503 | 0.3865 | 0.7314 | 12.3407 | +0.6305 |
| Gradient Boosting | 1.5407 | 0.3355 | 0.7980 | 12.5306 | +0.6584 |

*Uniform out-of-fold metrics for the benchmark and the five frozen configurations, development folds only (five municipality-grouped folds). Exposure-weighted MAE and its fold standard deviation are in events per 1,000 active beneficiary links, event-count MAE in events per cell, and Poisson deviance on the `rate_per_1000` scale. Lower is better in every column.*

##### Sealed municipality holdout evaluation

The final comparison refits each frozen candidate configuration on **all development municipalities** and scores the candidates together with the strong stratified-rate benchmark on the **sealed municipality holdout** in a single dedicated evaluation. The frozen configurations and the selection rule come from the notebook's [`Final model comparison`](../notebooks/7_model_comparison.ipynb) section; the sealed scoring is a dedicated one-shot evaluation (`scripts/evaluate_sealed_holdout_once.py`, `pixi run evaluate-sealed-holdout`) that runs outside routine reproduction, and the notebook's [`Sealed municipality holdout evaluation`](../notebooks/7_model_comparison.ipynb) section presents its frozen result. Every number is computed by the shared module `evaluation_benchmark.py` [39] as `rate_per_1000` exposure-weighted MAE [40].

Protocol. The sealed rows (4,045 rows across 93 municipalities) are disjoint from the 15,835 development rows and take no part in tuning or selection; the boundary is re-verified against the split manifest before the single scoring pass. The decision rule and the development fold spread it uses are frozen in a committed, immutable pre-holdout artifact (`assets/model_comparison/results/decision_rule_preholdout_202507.json`), committed before the dedicated sealed evaluation ran and only validated, never rewritten, by the development comparison: a candidate is treated as meaningfully better than the benchmark only when it beats the benchmark by more than 10% of its **development** fold standard deviation. Sealed variability never sets or revises that threshold, and no configuration, feature, or metric changes after the sealed score. Routine reproduction never touches the sealed rows: the dedicated one-shot evaluation scores them once, and the notebook only loads and presents the frozen result. Every sealed metric is pinned by a committed lock (`assets/model_comparison/results/sealed_holdout_lock_202507.json`), and the acceptance run fails if any presented metric or the decision differs from it, so the holdout cannot be rescored by re-execution. The same municipality-grouped logic that defined the development folds [44] is what makes the sealed set a genuine spatial holdout rather than a random resample.

Sealed results. The table below is sealed-only: it reports the primary metric first, then the two secondary metrics, then the decision. Development values are kept out of this table and are reported separately in the development comparison above. Lower is better.

| Candidate | Frozen configuration | Sealed exposure-weighted MAE (primary) | Sealed event-count MAE | Sealed Poisson deviance | Sealed delta vs benchmark | Frozen threshold (10% of dev std) | Clears threshold |
|-----------|----------------------|--------------------------------------:|-----------------------:|------------------------:|--------------------------:|----------------------------------:|:----------------:|
| Stratified-rate benchmark | n/a | **0.8088** | 0.2371 | 10.0592 | 0.0000 | n/a | reference |
| Poisson Regression | `alpha=0.0001` | 0.7725 | 0.2264 | 10.1926 | -0.0363 | 0.0369 | no |
| Random Forest | `max_depth=None, min_samples_leaf=20` | 0.8306 | 0.2435 | 10.1451 | +0.0218 | 0.0386 | no |
| HGB-Poisson | `learning_rate=0.05, max_leaf_nodes=31` | 0.8319 | 0.2439 | 9.8845 | +0.0231 | 0.0437 | no |
| Decision Tree | `max_depth=8, min_samples_leaf=20` | 0.9540 | 0.2796 | 10.2036 | +0.1452 | 0.0557 | no |
| Gradient Boosting | `learning_rate=0.05, max_depth=3` | 0.9901 | 0.2902 | 10.7395 | +0.1813 | 0.0336 | no |

Event-count MAE follows the primary ordering, but Poisson deviance does not: HGB-Poisson has the lowest deviance while ranking behind the benchmark on the primary metric, so the secondary metrics do not overturn the primary ranking. The calibration and municipality-ranking diagnostics sit in `assets/model_comparison/results/sealed_holdout_comparison_202507.md` and the notebook output.

![Sealed holdout evaluation: primary metric](../assets/model_comparison/figures/model_comparison_sealed_holdout_primary_metric.png)
*Figure 4.4.5c - Sealed municipality holdout evaluation: primary metric (exposure-weighted MAE).*

![Feature ablation: MAE increase when a group is dropped](../assets/model_comparison/figures/partner_review_feature_ablation.png)
*Figure 4.4.5d - Feature ablation: increase in exposure-weighted MAE when a feature group is dropped.*

Frozen holdout decision. No frozen candidate clears the predeclared threshold, so **no tuned candidate is selected** and the **recommended MVP estimator remains the stratified-rate benchmark** (sealed exposure-weighted MAE 0.8088). Poisson Regression comes closest (0.7725), but its advantage over the benchmark sits just inside its own 0.0369 threshold: a practical near-tie, not a demonstrated improvement. The 0.0369 threshold is read from the pre-holdout artifact rather than recomputed here. The benchmark is a lookup table of observed rates by state, service category, age bucket, and sex, which is also the transparent production baseline the partner can inspect without a model artifact. Had any candidate cleared the threshold, it would have become the recommended estimator, per the same predeclared rule.

Development versus holdout. The sealed ranking differs from the development ranking: on development folds HGB-Poisson led the candidate families (1.1070, a 0.0047 near-tie against the benchmark) while Poisson Regression sat mid-table, yet on the sealed rows Poisson Regression is the strongest candidate and HGB-Poisson slips behind both Poisson and the benchmark. A ranking that survives neither the fold split nor the geographic holdout, and whose best case still lands inside the fold-variability band, is the substantive finding: at this modeling grain the four categorical attributes do not separate a boosted ensemble from an exposure-weighted lookup table. That reordering is also why the protocol forbids post-holdout re-selection. Choosing Poisson Regression now would be selecting on the sealed set rather than on the predeclared evidence, which is the leakage this design exists to prevent [45,46].

Diagnostics and limitations. The sealed evaluation reports the same metrics for every model, shown in the table above, and no separate ranking or calibration diagnostic, so it supports the practical near-tie described above and no statistical claim beyond it. The limitations already stated for the modeling evidence carry over unchanged: the target is an observed claims-based utilization proxy rather than directly observed demand (§4.4.7, risk R04), one reference month cannot support any temporal or seasonal claim, so a time-based split is not possible and the sealed municipality holdout stands in as the generalization check (§4.1.5.5), and the sealed estimate is a single spatial holdout rather than an external validation set. These bounds are what allow the result to be read as an honest generalization estimate for the North Region MVP rather than as a national or causal claim.

##### Model selection: best tuned candidate and recommended MVP estimator

The comparison answers two different questions, and they have different answers.

- **Best tuned ML candidate on the development folds: HGB-Poisson** (`sklearn.ensemble.HistGradientBoostingRegressor(loss="poisson")` [35], `learning_rate=0.05`, `max_leaf_nodes=31`). It is the best of the five tuned challengers on the primary metric (1.1070) and scores better than its gradient-boosting sibling on all five development folds (fold-level table in the notebook's "Gradient-family comparison" section [38]).
- **Recommended MVP estimator: the stratified-rate benchmark** (§4.4.3). This is the model proposed for deployment.

The best tuned candidate and the recommended MVP estimator are different models. No tuned candidate is recommended for deployment, because none beats the benchmark by the predeclared margin, on the development folds or on the sealed holdout.

The decision rule was fixed before the results in `notebooks/7_model_comparison.ipynb`, section "7. Tuned challengers versus the transparent production benchmark" [38]: a challenger is preferred only if it beats the benchmark on the primary metric for held-out municipalities by a margin recorded in advance, the improvement is consistent across folds, and it holds on the sealed holdout. HGB-Poisson fails the first condition before any margin comes into play: it does not beat the benchmark at all, and its 0.0047 shortfall is inside the near-tie threshold. The rule's own fallback then applies: if no challenger clears the bar, the benchmark is the better recommendation, since it is transparent at no measurable cost in accuracy. The same conclusion follows on practical grounds. The benchmark needs no training, no machine-learning infrastructure, and no explainability layer, and every number it produces can be audited against a table. HGB-Poisson is an ensemble of boosted trees that is harder to explain to a partner and spreads more across folds.

The sealed holdout (93 municipalities, 4,045 rows), evaluated in one dedicated pass after this rule was committed, confirms the recommendation: no candidate clears its threshold, and the closest one, Poisson Regression, is a near-tie rather than an improvement (see above). The Decision Tree's diagnostic sweep (§4.4.4) is not grounds to reselect: its deeper trees lie outside the declared search, and using them now would choose a model after seeing the results.

#### 4.4.6 Model Explainability

Explainability is reported for the tuned Random Forest candidate (§4.4.3), through two complementary methods so that neither is trusted on its own. Impurity importance is read directly from the fitted forest [47]: it is free to compute since it falls out of fitting, but it is known to be able to favor attributes with more distinct split points, so it is not relied on alone. Permutation importance measures how much worse the model predicts when one attribute's one-hot encoded block of columns is shuffled together as a unit [49], breaking that attribute's relationship with the target while leaving every other attribute intact; each attribute's block is permuted together, not one indicator column at a time, since permuting single columns would produce rows the encoding cannot represent. Both are computed fold by fold under the same municipality-grouped protocol used for tuning, giving each attribute five independent measurements on held-out municipalities. Reporting is at the level of the four original attributes rather than individual one-hot columns: impurity importance is summed across each attribute's columns, and permutation importance is measured on the whole block at once. These are predictive importances, not causal effects, and should not be read as evidence that changing an attribute would change utilization. The output format is pre-registered in `notebooks/7_model_comparison.ipynb`, section "Explainability interface" [38].

![Random Forest candidate: permutation importance by original attribute](../assets/model_comparison/figures/explainability_feature_importance.png)
*Figure 4.4.6 - Random Forest candidate: permutation importance by original attribute (increase in exposure-weighted MAE when the attribute is shuffled).*

A third view comes from the feature-ablation study, which refits every one of the five candidate families without one attribute group at a time, on the same development folds, and measures how much the exposure-weighted MAE rises. The table below sets the three views side by side, with rank 1 for the attribute each view finds most important. It is built from `assets/model_comparison/results/feature_importance.md`, `explainability_feature_review.md` and `feature_ablation_by_group.md`, all written by the notebook's "Random Forest explainability" and "Feature-ablation study" sections [38].

| Attribute | Impurity rank (Random Forest) | Permutation rank (Random Forest) | Ablation rank (all five families) | Mean MAE increase when dropped | Families worse without it |
|---|---:|---:|---:|---:|---:|
| `category` | 3 | 1 | 1 | +220.29% | 5/5 |
| `SEXO` | 2 | 2 | 2 | +106.23% | 5/5 |
| `age_bucket` | 1 | 3 | 3 | +67.20% | 5/5 |
| `SG_UF_BENEFICIARIO` | 4 | 4 | 4 | +8.35% | 4/5 |

*Attribute importance under three methods, development folds only. Impurity importance is read from the fitted forest; permutation importance and ablation are measured on held-out municipalities. The mean MAE increase is the average relative rise in exposure-weighted MAE across the five candidate families when the attribute group is removed.*

The two out-of-sample views agree on every rank: service category carries most of the predictive signal, then sex, then age bucket, and the beneficiary state contributes least, worsening four of the five families when removed and by far less than any other attribute. Impurity importance is the one view that disagrees, placing age bucket first and service category third. It measures how much each attribute reduces training error inside the fitted trees rather than how much accuracy on unseen municipalities depends on it, so where it diverges, the permutation and ablation ranks are the ones that answer the generalization question; no single ranking is read on its own. All three are predictive, not causal: they describe what the models rely on to reproduce observed utilization, not what drives demand. A low rank for the state does not make geography clinically irrelevant either. It means that, once service category, sex and age are known, the state adds little predictive information at this grain, and differences between municipalities inside a state are not modeled at all, since the municipality is never a feature.

#### 4.4.7 Interpretation, Limitations and Reproducibility

This subsection reads the results for the partner, states what they cannot support, and maps each claim to the code that produces it.

##### Business interpretation

For Daiichi Sankyo, the result is simple: the most straightforward approach works as well as anything more complex that was tried.

- **A table of average rates is enough.** Knowing a group's state, type of care, age range, and sex is enough to estimate how many breast-cancer-related claims to expect per 1,000 insured people in that group. A table of average rates per group estimates this for municipalities it has never seen as accurately as the best machine-learning model tested.
- **How far off it is.** For the month analyzed, the recommended estimator's figure for a group is off by about 1.1 claims per 1,000 insured people on average on the development folds, and about 0.8 on the sealed municipalities it never saw, with larger groups counting more toward that average.
- **Anyone on the team can use and check it.** Because the recommended estimator is a table, the commercial and planning users described in §4.1.6 can see why a number is what it is, check it, and refresh it when new data arrives, without a data-science team or new infrastructure.
- **What drives the numbers.** Type of care matters most, then sex, then age. Once those are known, the state adds little. Planning should start from the type of care and the patient profile; differences between states are a second-order refinement.
- **The complex models were still worth running.** Under the current feature set and evaluation protocol, the tested models did not extract additional predictive value beyond the stratified averages. That is a finding about these five challengers, their search spaces, and the current V2 features, snapshot, and grouped folds, not proof that the data holds no further pattern. With richer data, such as more months or provider-side information, the comparison can be rerun, and a more complex model may then earn its place.

##### Limitations

These limitations constrain how every result above should be read. The first five are partner-facing in the sense frozen in [evidence_framework_4_4.md](extras/evidence_framework_4_4.md); the rest are internal.

1. **The target is a proxy, not verified demand.** The model estimates the *utilization proxy*: billed health-care events, not patients and not true need. Care that never produced a claim is invisible to it, and no external source supplies the true demand to check against, so accuracy here means accuracy against the proxy.
2. **Rates are per beneficiary link in a single month.** *Exposure* counts active beneficiary links in July 2025: a person enrolled in two plans counts twice, so rates are per link rather than per person. With one month of data, nothing here establishes seasonality, trend, or an annual figure.
3. **A zero means zero observed claims.** The V2 domain keeps every profile with positive exposure, including those with no claims (*valid zeros*). Claims data cannot tell "no demand" apart from "demand that was never billed", so a zero is a statement about observed claims only. *Valid zeros* are defined in [evidence_framework_4_4.md](extras/evidence_framework_4_4.md), and every result in this section is computed on this zero-inclusive domain.
4. **Estimates for small groups are noisy.** Weighting the primary metric by exposure keeps small cells from dominating the score, but it does not make their individual estimates reliable, so figures for groups with few beneficiaries should not be quoted precisely. A group the benchmark has not seen falls back to an overall average.
5. **The scope is where beneficiaries live, in the North Region.** Estimates describe the beneficiaries' municipality of residence, not where care is delivered, and nothing here extends to other regions.
6. **The holdout is a single spatial split.** The sealed holdout was never used to fit, tune, or choose a model, but it is one geographic split rather than an external validation set, and the order among the challengers changed between the development folds and the holdout, so no challenger ranking should be read as stable.
7. **The figures depend on the snapshot.** The rebaseline moved every score and reversed the sign of the HGB-Poisson difference from the benchmark. The figures above hold for the rebaselined 19,880-row V2 table and are reproducible with `pixi run reproduce-art7`.
8. **V1 and V2 figures are not comparable.** §4.3 uses a different grain, a different split, and unweighted metrics on the V1 rate target, so its figures cannot be set against this section's.
9. **The Decision Tree search stopped short of its best depth region.** The declared grid ends before the depths where the diagnostic complexity sweep finds lower validation error (§4.4.4). The sweep is diagnostic only and cannot change the frozen configuration after the fact, so the Decision Tree row reflects the declared search.

Text-code integration. Each claim above maps to a specific executed location: the development comparison that writes the pre-holdout rule artifact (`decision_rule_preholdout_202507.json`) to the [`Final model comparison`](../notebooks/7_model_comparison.ipynb) section; the one-time sealed scoring to `scripts/evaluate_sealed_holdout_once.py` (`pixi run evaluate-sealed-holdout`); the boundary re-verification, the frozen decision, and the full sealed metric table to the [`Sealed municipality holdout evaluation`](../notebooks/7_model_comparison.ipynb) section, which loads the frozen comparison and checks it against the pre-holdout rule and `sealed_holdout_lock_202507.json`; the metric definitions and the benchmark lookup to `evaluation_benchmark.py` [39]; and the grouped splits to the tuning framework [38]. The sealed table, the frozen decision, and the figure `assets/model_comparison/figures/model_comparison_sealed_holdout_primary_metric.png` are frozen artifacts written once by that command and presented, not recomputed, by the notebook, so no value in this subsection is entered by hand.

### 4.5. Evaluation

The estimator recommended by the July comparison is the stratified-rate benchmark described in §4.4.3 and §4.4.5. The pre-registered out-of-time test of Section 2.2 confirmed that choice, and §4.5.2 reports the evidence. The estimator is the exposure-weighted mean observed claim rate per beneficiary state, service category, age bucket, and sex, applied as a lookup table: it fits no parameters, needs no machine-learning runtime, and every figure it produces can be audited against the input table. Section 4.4.5 shows why it is the recommended estimator: none of the five tuned challengers beats it by the predeclared margin, on the development folds or on the sealed municipality holdout, and the nearest challenger is a practical tie rather than an improvement.

Why this is the right solution for the business problem. Section 4.1 frames the partner's need as prioritizing municipalities and service categories in a non-vertically-integrated market without a reliable way to observe true patient demand. The benchmark answers that question at the granularity the data supports: it estimates the observed utilization rate per stratum and ranks municipalities by expected claim volume, which is what a planner uses to allocate attention. It keeps the geographic axis, the axis a market-access decision is organized by, transparent enough that a regional lead can read the estimate back to the observed rate and challenge it.

Hypotheses and explainability. Hypothesis 1 (the age and category association) and Hypothesis 2 (the regional claim-rate gap) motivate the categorical axes the benchmark stratifies on; their tests remain in the hypothesis sections. Explainability is reported in Section 4.4, where the Random Forest candidate's permutation importance places service category and sex as the strongest separators in the development evidence, and the development ablation ranks the geographic axis last among the four attributes. The final model needs no separate importance method, because each estimate is the observed rate of one stratum and can be read off the table. Its single-factor effects are reported in [explainability_final.md](../assets/final_model/explainability_final.md) by direct standardization, holding the other three attributes at the July 2025 exposure mix. Against a baseline of 2.4264 claims per 1,000 links, breast imaging stands at 11.9376 (4.9 times the baseline), women at 4.5579 against 0.1427 for men, the 50-59 age bucket at 5.3563 against 0.9947 under 40, and the states range only from 1.5454 (AM) to 3.9535 (RR). The order of the factors (service category and sex first, age next, state last) is the same one the Random Forest evidence of Section 4.4 gives, so the transparent model and the complex candidates agree on what drives demand.

Contingency plan. Because the recommended estimator is a lookup table of observed rates, its failure mode is a data-coverage failure rather than a training failure: a state, category, age bucket, or sex combination the reference month never observed, or a redefinition of the municipality grain. The benchmark falls back to its own overall mean for a stratum it has not seen (§4.4.3), which keeps the estimate defined at the cost of precision. If the partner needs estimates beyond the observed strata, or if the observed rates stop tracking the business reality, the documented fallback is to re-run the candidate comparison (§4.4.5) on a refreshed snapshot and, only if a tuned challenger then clears the predeclared margin, to promote it. The one-shot sealed holdout is never rescored by routine reproduction, so any promotion is a deliberate, documented decision rather than a silent re-execution.

Temporal scope. The July 2025 reference month alone does not allow a time-based split, so the comparison of Section 4.4 estimates generalization with the municipality-grouped cross-validation and the sealed municipality holdout of §4.4.2, which test whether the estimate transfers to municipalities it was never fit on. The pre-registered out-of-time test of Section 2.2 adds the temporal check on August to December 2025. It does not establish a seasonal law. The later months of 2025 also look partly incomplete, since claim volumes fall in November and December, which is consistent with claims still being reported.

#### 4.5.1. From Model Output to Business Output

The recommended estimator answers a narrow question: the expected claims-based utilization rate per 1,000 active beneficiary links in one stratum of state, service category, age bucket and sex. The partner's question is broader: where potential sits, by municipality, by health plan and, eventually, by provider. This subsection describes the layers that carry the model output toward that question and labels what each layer can claim. The terms *utilization proxy*, *exposure* and *valid zeros* follow the frozen definitions in `documents/extras/evidence_framework_4_4.md` and are not redefined here.

##### Evidence types

Every value the system serves carries exactly one evidence type, so a reader can tell a measured number from an estimated or allocated one. The five types are fixed in the scoring contract (`src/final_model/scoring.py`) and the dashboard API contract (`dashboard/API.md`). A row can hold values of different types, for example an observed rate next to a predicted rate, so the type belongs to each value, not to the row.

| Evidence type | Meaning |
|---|---|
| `OBSERVED` | A value read directly from the ANS sources, including valid zeros: an exposed cell with no billed event is an observation, not a missing value. |
| `OBSERVED_DERIVED` | A value computed only from observed values, with no model involved, such as an observed rate aggregated across cells. |
| `MODEL_PREDICTED` | An estimate produced by the fitted rate table. |
| `POST_STRATIFIED` | A model estimate split across a finer grain (health plan) in proportion to observed census exposure, under a stated assumption. |
| `SCENARIO_ALLOCATED` | A value distributed under a scenario whose allocation rule is an assumption, not an observation or a model fit. |

##### Layers, Grain and Status

| Layer | Grain | Evidence type | Status |
|---|---|---|---|
| Observed base | Municipality × service × age bucket × sex, July 2025 | `OBSERVED` (claim count, exposure, observed rate); `OBSERVED_DERIVED` for aggregates of observed values | Built: canonical V2 table, `2_data_pipeline.ipynb`, section "12. Canonical V2 modeling dataset" [34] |
| Rate model | State × service × age bucket × sex | `MODEL_PREDICTED` | Built: `fit_rate_table` in `src/final_model/scoring.py`, the stratified-rate benchmark of §4.4 [38] |
| Municipality potential | Municipality × service × age bucket × sex, ranked by municipality | `MODEL_PREDICTED` | Built: `predict` in `src/final_model/scoring.py`; served by the dashboard's `/potential` and `/rankings` endpoints |
| Plan × city post-stratification | Municipality × operator × plan × service × age bucket × sex | `POST_STRATIFIED` | Built for July 2025: `src/business/post_stratify_plan_potential.py`, summary in `assets/business/plan_city_summary_202507.md`; served by `/plans` only when its gates pass |
| Provider scenario | Plan × provider | `SCENARIO_ALLOCATED` | Not run: the allocation script (`src/business/allocate_provider_potential.py`) stops at its gate, because the network check it depends on returns BLOCK (`assets/data_quality/network_semantics_202507.md`) |

##### Municipality Potential

The rate table is fitted at state grain, so a municipality inherits its state's rate for each service, age bucket and sex. Expected events for a cell are the predicted rate per 1,000 multiplied by the cell's exposure and divided by 1,000. Municipalities therefore differ in potential through the size and age and sex mix of their insured population, not through a municipality-specific rate. This is consistent with the §4.4 ablation, where the state adds little once service, sex and age are known, but it also means the layer cannot show a municipality whose utilization departs from its state's. Rankings order municipalities by expected events rather than by observed rate, so small municipalities are not pushed to the top by the noise of a few events. A stratum the table never saw falls back to the table's mean rate and is flagged as out of support. A total that spans services is reported as service-event equivalents, never as patients.

##### Plan × City Post-Stratification

The ANS beneficiary census records active links at the grain of municipality, operator, plan, age bucket and sex. The layer crosses that census with the five modeled services and scores every cell with the same July rate table, so each plan's expected events are its share of the municipality's exposure times the shared rate, a post-stratification of the municipality estimate [50]. The assumption is written on every row: `plan_behavior_modeled=false` and `post_stratification_assumption=shared_rate_within_profile`. No plan-level model is fitted. Two plans covering the same municipality, service, age bucket and sex carry the same rate, and the split shows where the potential sits across plans, not that one plan's beneficiaries use more care than another's. For July 2025 the run produces 617,180 rows across 456 municipalities and 5,779 plan keys. A conservation check confirms, for all 20,005 profiles, that the plan rows sum back to the municipality potential (maximum absolute deviation 2.842 × 10⁻¹⁴ expected events); the run aborts and writes nothing if the check fails. Three census cells with an unknown age band are counted and kept, not dropped. In the dashboard the layer opens only after the model release is signed off. Each request is then graded on the slice it asks for: the figures are served, with a warning when census strata backed by fewer than 30 members carry more than 5% of the slice's exposure, and the layer returns its reason instead of figures when no plan mix is loaded or the slice matches no stratum.

##### Provider Scenario (Not Run)

The layer distributes plan-level potential across the providers in each operator's network, using the provider shares declared in the partner's network export. Every value it produces would be `SCENARIO_ALLOCATED`, because the declared shares describe network participation, not where patients actually receive care. The partner's data is confidential under §4.1.8, and the dashboard refuses partner-sourced data and market-share columns by construction, so a provider-level figure would be shown only in a form that §4.1.8 allows. The allocation script (`src/business/allocate_provider_potential.py`) runs only when two checks allow it: that plan identifiers in the census match those in the network export, and that the export's declared shares are complete and consistent enough to allocate from. Both checks have run on July 2025 (`assets/data_quality/`). The identifier check returns WARN: 36.9% of census plans, carrying 77.3% of the exposure, match the network export. The network check returns BLOCK: only 2.4% of plan cells declare a provider share, too few to allocate from. On BLOCK the script records the reason and stops, so the layer produces no figures, and this subsection makes no provider-level claim. Its main risks are already registered: market-share ambiguity (R01), patient mobility between municipalities (R05) and scope ambiguity around provider allocation (R09).

##### What the System Observes, Predicts and Cannot Observe

**Observes**
- Billed breast-cancer-journey claim events (distinct healthcare-event identifiers) by the beneficiary's municipality of residence, service category, age bucket and sex, for the reference month.
- Active beneficiary links by municipality, operator, plan, age bucket and sex, from the ANS census.
- Valid zeros: exposed cells with no billed event in the month.
- Each operator's ANS modality.

**Predicts**
- The expected claims-based utilization rate per 1,000 active links for each state × service × age bucket × sex stratum.
- Expected claim events per municipality cell, and the municipality rankings built from them.

**Allocates under a stated assumption**
- Expected events per health plan, by splitting municipality potential in proportion to census exposure (`POST_STRATIFIED`).
- Expected events per provider, once the network check allows the provider scenario to run (`SCENARIO_ALLOCATED`).

**Cannot observe**
- **Unique patients.** Claims are billed events; one patient can generate many events and two events cannot be linked to the same person, so no output is a patient count (R02).
- **HER2 status.** A billed biomarker test can appear in a claim, but its result does not, so the system cannot tell which patients are eligible for a HER2-targeted therapy (R03).
- **Cancer stage.** Claims record procedures, not clinical staging, so service categories stand in for the treatment phase without confirming it.
- **Hospital capacity.** Neither the claims nor the census record beds, treatment slots or oncology capacity, and the partner's network export lists which providers participate, not how much they can absorb.
- **Demand that was never billed.** A valid zero means no observed claim, not no clinical need; care paid out of pocket or delivered in the public system (SUS) is outside the data.

Each layer adds an assumption to the one before it, so its figures carry more uncertainty than the layer it builds on. A `POST_STRATIFIED` or `SCENARIO_ALLOCATED` figure is never more certain than the `MODEL_PREDICTED` value it was split from, and it should not be read with the precision its decimals suggest (R10).

#### 4.5.2. Evaluating the Final Model

This subsection reports the evidence behind the final model. The sealed municipality holdout was used once in §4.4.5, so it cannot also choose the final model. The final choice is therefore made by a pre-registered, one-shot out-of-time test on August to December 2025 [51]. The decision file `assets/final_model/final_model_decision_art8.{json,md}` records the result, and every figure from the test is read from the lock that the test wrote, `assets/final_model/out_of_time_lock_2025.json`. Each paragraph and table below names the asset file its numbers come from. None of them is entered by hand or recomputed for this text.

##### Pre-registration

The test was fixed before any month after July 2025 was scored. `assets/final_model/preregistration_art8.{json,md}` was committed on 2026-09-29. The out-of-time lock was written on 2026-10-05 (`created_utc` 22:31 UTC in the lock) and records the SHA-256 of the pre-registration, the AutoML search file and the sensitivity declaration. All three hashes match the committed files. The pre-registration fixes:

- **Fit scope.** Every candidate is fit once on the July 2025 development rows (15,835 rows, 357 municipalities), as in §4.4, and then frozen. Nothing is refit or tuned on any later month.
- **Candidates.** The stratified rate table is the reference. The challengers are the five frozen §4.4 configurations, read from `decision_rule_preholdout_202507.json`, and one AutoML champion taken from `automl_search_202507.json` as it stood on 2026-09-30.
- **Test scope.** The test covers the months 202508 to 202512, scored by `scripts/evaluate_out_of_time_once.py` (`pixi run evaluate-out-of-time`), whose first run is the official result. The primary population is all North Region municipalities, pooled over the months. The development and sealed municipalities are also reported separately, and those subsets do not decide. A month that fails the ANS completeness check is dropped, never filled with zeros.
- **Decision rule.** A challenger replaces the table only if two conditions hold. First, its pooled exposure-weighted MAE is lower than the table's by more than a **margin of 0.040714**. Second, it is strictly lower in at least 4 of the 5 months. The margin is 0.1 times the table's development fold standard deviation (0.4071). It is one fixed bar for every challenger. In §4.4.5, by contrast, each challenger's bar depended on its own fold spread. The pre-registration also records that the AutoML development gain over the table (0.0485) was already known and is larger than this margin.

A second file, `assets/final_model/sensitivity_declaration_art8.json`, was committed on 2026-10-05, before any candidate was scored on Aug–Dec. It declares two additions, both reported next to the decision and neither able to change it: an Aug–Oct sensitivity analysis and a volume diagnostic per state and month. It also discloses why they were added. The claim volume of the test months had already been seen to fall in November and December, although no model had been scored on them.

The protocol was carried out with one disclosed deviation. `assets/final_model/out_of_time_run_report_2025.md` reports that the script ran a second time, three minutes after the first, on a reviewer's clone that did not yet contain the first lock. The first run's lock is the official record. Both runs select the same model. Five of the seven candidates' results are identical. Poisson Regression and Random Forest differ in 348 of 2,268 metric entries, by at most 0.0255 (in one sealed-subset cell), and the pooled Poisson Regression value differs by 0.0004. Before scoring, the lock also reproduces every §4.4 development score. Six candidates match exactly or within 2.23 × 10⁻⁸. Poisson Regression differs by 0.00031, inside its registered 0.005 tolerance for the platform-dependent solver (§4.4.2).

##### Out-of-time results

All five months pass the completeness gate (19,865 to 19,920 rows each, per the `months` block of the lock), so the rule runs with n = 5 and needs 4 month wins. The tables below are read from the `results` and `decision` blocks of `out_of_time_lock_2025.json` and match `final_model_decision_art8.md`.

| Candidate | 2025-08 | 2025-09 | 2025-10 | 2025-11 | 2025-12 | Pooled Aug–Dec |
|---|---:|---:|---:|---:|---:|---:|
| **Stratified rate table** | **0.4558** | **0.5373** | **0.4957** | 0.7770 | 1.0586 | **0.6652** |
| AutoML champion (`histgb`) | 0.4533 | 0.5451 | 0.5083 | 0.7753 | 1.0603 | 0.6688 |
| HGB-Poisson | 0.4637 | 0.5591 | 0.5325 | 0.7734 | 1.0260 | 0.6712 |
| Decision Tree | 0.4673 | 0.5847 | 0.5397 | 0.8137 | 1.1048 | 0.7023 |
| Poisson Regression | 0.5679 | 0.6532 | 0.6024 | 0.8441 | 1.1194 | 0.7576 |
| Random Forest | 0.7496 | 0.8024 | 0.7869 | 0.8738 | 1.0649 | 0.8556 |
| Gradient Boosting | 0.9304 | 1.0453 | 0.9942 | 1.0880 | 1.3231 | 1.0764 |

*Out-of-time exposure-weighted MAE on `rate_per_1000`, all North Region municipalities (`population = all`, `service = all`), per month and pooled. Every candidate was fit on July 2025 development rows only. Lower is better. Source: `results` in `out_of_time_lock_2025.json`.*

| Challenger | Pooled MAE | Improvement over the table | Months won | Margin met | Wins met | Qualifies |
|---|---:|---:|---:|:---:|:---:|:---:|
| AutoML champion | 0.6688 | −0.0036 | 2 of 5 | no | no | no |
| HGB-Poisson | 0.6712 | −0.0060 | 2 of 5 | no | no | no |
| Decision Tree | 0.7023 | −0.0372 | 0 of 5 | no | no | no |
| Poisson Regression | 0.7576 | −0.0925 | 0 of 5 | no | no | no |
| Random Forest | 0.8556 | −0.1905 | 0 of 5 | no | no | no |
| Gradient Boosting | 1.0764 | −0.4112 | 0 of 5 | no | no | no |

*Application of the pre-registered rule (margin 0.040714, 4 of 5 wins required). A negative improvement means the challenger is worse than the table. Source: `decision.challengers` in `out_of_time_lock_2025.json`, restated in `final_model_decision_art8.md`.*

###### Decision

No challenger qualifies, so the **stratified rate table is the final model** (`decision.selected = stratified_rate_benchmark`). No challenger meets either condition, let alone both. Every challenger's pooled error is higher than the table's, so the margin is never reached. The two closest challengers, the AutoML champion and HGB-Poisson, each win 2 of the 5 months. The AutoML champion wins August and November and HGB-Poisson wins November and December, by margins of 0.0017 to 0.0327 per month. The table wins the other months.

###### Secondary metrics

The secondary metrics are read from the same lock. Pooled event-count MAE ranks the table first (0.3405, against 0.3424 for AutoML and 0.3436 for HGB-Poisson). Pooled Poisson deviance repeats the pattern of §4.4.5: the table's 10.8183 is the second highest, behind only Gradient Boosting's 11.2460, and Random Forest has the lowest at 10.0045. The deviance penalizes the table's zero-rate strata whenever an event occurs in them. It explains part of the ranking and does not decide it.

###### Error over the months

The table's monthly MAE ranges from 0.4558 to 1.0586, a range of 0.6028 (`dispersion_range` in the lock). Every candidate follows the same pattern, low from August to October and rising in November and December. That shared rise is a property of the months, not of any one model.

###### Reported, not deciding

The lock holds three further analyses.

- *Aug–Oct sensitivity.* The registered rule applied to August–October alone (3 of 3 wins required) also selects the table: 0.4963, against 0.5023 for AutoML with 1 month won and 0.5185 for HGB-Poisson with 0 (`reported_not_deciding.sensitivity`). This window was chosen after the November–December drop was seen, so it is a consistency check, not an independent confirmation.
- *Volume diagnostic.* The all-states claim volume per 1,000 links, as a ratio to its own Aug–Oct average, is 1.0004, 0.983, 1.0166, 0.787 and 0.6521 for August to December. Seventeen rows of the diagnostic are flagged below the registered 0.8 threshold. Fifteen are state-months, including Acre from September and Roraima at 0.131 in December, and the other two are the all-states totals for November and December (`reported_not_deciding.volume_diagnostics`). This pattern is consistent with claims for the latest months still being reported. The flags never drop a month, so November and December stay in the decision.
- *Calibration by state.* Pooled over Aug–Dec, the table predicts more events than are observed in every one of the seven states. The ratios run from 1.14 in Pará to 2.46 in Acre and 2.42 in Roraima. Summed over the seven states, it predicts 124,169 events against 102,307 observed, a ratio of 1.21 (`reported_not_deciding.calibration_by_state`). Every challenger shows the same over-prediction in Acre and Roraima, so this is a level shift between the fit month and the test months, not a weakness of one model. The seasonality scan below explains most of it.

##### Comparison with the development and sealed results

The decision file keeps three exposure-weighted MAE values apart, because each answers a different question (`final_model_decision_art8.md`, "Evidence, kept apart"):

| Evidence | Table's MAE | What it measures | Source |
|---|---:|---|---|
| Development, out of fold (§4.4.5) | 1.1023 (fold std 0.4071) | Mean of five fold scores on held-out July development municipalities | `decision_rule_preholdout_202507.json` |
| Sealed municipality holdout (§4.4.5) | 0.8088 | One pooled score on 93 July municipalities never used for fitting or selection | `sealed_holdout_lock_202507.json` |
| Out of time, Aug–Dec 2025 | 0.6652 | One pooled score on five later months, all municipalities | `out_of_time_lock_2025.json` |

These three numbers are not a trend, and a falling sequence does not mean the model improves over time. They differ in population, in month and in statistic. The development figure is a mean of fold scores. `metrics_by_service_202507.md` shows that the same out-of-fold predictions pooled once give 0.9093 instead of 1.1023. The out-of-time figure also mixes two kinds of municipality. The 357 development municipalities were in the July fit, so for them the test is out of time but not out of place. The 93 sealed municipalities are out of both. The lock reports the two subsets separately:

| Candidate | Development municipalities, pooled | Months won (development) | Sealed municipalities, pooled | Months won (sealed) |
|---|---:|---:|---:|---:|
| **Stratified rate table** | **0.6145** | reference | **1.0454** | reference |
| AutoML champion | 0.6222 | 0 of 5 | 1.0180 | 3 of 5 |
| HGB-Poisson | 0.6194 | 2 of 5 | 1.0602 | 1 of 5 |
| Decision Tree | 0.6133 | 2 of 5 | 1.3703 | 0 of 5 |
| Poisson Regression | 0.7213 | 0 of 5 | 1.0303 | 4 of 5 |
| Random Forest | 0.8371 | 0 of 5 | 0.9945 | 2 of 5 |
| Gradient Boosting | 1.0338 | 0 of 5 | 1.3960 | 0 of 5 |

*Out-of-time exposure-weighted MAE by municipality subset, pooled Aug–Dec 2025 (`population = development` and `population = sealed_holdout` in the `results` of `out_of_time_lock_2025.json`). Months won count the months in which the challenger's monthly MAE is strictly lower than the table's within the same subset, using the same lock entries. These subsets are reported, not deciding.*

On the sealed municipalities the table's error rises from 0.8088 in July to 1.0454 out of time. That is the honest figure for a municipality the table has never seen, in a month it has never seen. Three challengers score below the table on this subset, but none would meet both registered conditions there either.

- Random Forest's advantage (0.0509) is larger than the margin. However, it wins only November and December, the two months the volume diagnostic flags, and loses August to October.
- Poisson Regression wins 4 of 5 months, but its pooled advantage of 0.0151 is well inside the margin.
- The AutoML champion's advantage is 0.0274, with 3 months won, so it misses both conditions.

On the development municipalities the Decision Tree is 0.0012 below the table, about thirty times smaller than the margin, and it wins 2 of 5 months.

The ranking of the challengers changes across all three pieces of evidence, while the table keeps its place. In development the table ranks first and HGB-Poisson second, a 0.0047 near-tie. On the sealed holdout Poisson Regression leads, 0.0363 below the table and inside its own threshold. Out of time the table ranks first again, with AutoML and HGB-Poisson closest. Gradient Boosting ranks last every time. Every time, the table is either first or within the predeclared tie band of whichever challenger leads, and no challenger leads in more than one of the three. That pattern supports the table as the final model.

##### Overfitting diagnostics

`assets/final_model/overfitting_diagnostics_202507.md` (`pixi run overfitting-diagnostics`) repeats the generalization checks on the July development rows only.

- **Train–validation gap.** The table's gap is 0.7692 (training 0.3331, validation 1.1023), ranging from 0.2899 to 1.5611 across folds. The Decision Tree has the widest gap at 0.8900. The table fits no parameters beyond stratum means, so its gap cannot come from model flexibility. The report attributes it mostly to estimation noise in strata observed in few municipalities, though it does not test that.
- **Repeated grouped folds.** Over 5 seeds × 5 folds (25 scores per candidate), the three best means are HGB-Poisson at 1.0299, the table at 1.0768 and Poisson Regression at 1.0996. All three lie within 0.070 of each other, while the scores' standard deviation is about 0.35, so the development order among them is not reliable. The out-of-time test is what settles it.
- **Learning curve.** The table's validation MAE falls from 2.5029 with 10% of the training municipalities (29 on average) to 1.1023 with 100% (286). It plateaus after 75% (1.1127), with a change of 0.010 against a threshold of 0.102. With few municipalities the table is the worst candidate, and it catches up from about 50%. The table therefore needs broad municipality coverage, which is a requirement of the refresh plan below.

![Learning curve by number of training municipalities](../assets/final_model/learning_curve_202507.png)
*Figure 4.5.2a - Validation exposure-weighted MAE against the number of training municipalities per fold, July 2025 development rows (`assets/final_model/learning_curve_202507.png`). The bands are one standard deviation.*

![Train vs validation gap by fold](../assets/final_model/overfitting_gap_by_fold_202507.png)
*Figure 4.5.2b - Train-minus-validation gap per fold and candidate (`assets/final_model/overfitting_gap_by_fold_202507.png`).*

##### Metrics by service

The aggregate metric hides very different services. `assets/final_model/metrics_by_service_202507.md` (`pixi run metrics-by-service`) decomposes the pooled out-of-fold development score by service. The out-of-time lock reports the same breakdown for Aug–Dec.

| Service | Share of events (dev) | Dev MAE | Dev MAE ÷ observed rate | Share of aggregate MAE | Out-of-time pooled MAE |
|---|---:|---:|---:|---:|---:|
| `breast_imaging` | 98.40% | 4.2886 | 0.359 | 94.3% | 3.1608 |
| `biopsy_diagnostic` | n/a | 0.0382 | 1.114 | 0.8% | 0.0305 |
| `hormonal_targeted_therapy` | n/a | 0.0977 | 0.892 | 2.1% | 0.0826 |
| `other_procedural` | n/a | 0.0255 | 2.664 | 0.6% | 0.0147 |
| `radiotherapy` | n/a | 0.0965 | 2.351 | 2.1% | 0.0373 |

*The stratified rate table by service. The development columns are pooled out-of-fold scores on July development rows (`metrics_by_service_202507.{md,json}`, `records`), and their aggregate is 0.9093. The out-of-time column is pooled over Aug–Dec 2025 for all municipalities (`results` of `out_of_time_lock_2025.json`, `service ≠ all`). The imaging event share is the `imaging_event_share_pct` in the same JSON.*

There are two readings of this table.

- **Absolute error.** Breast imaging carries 98.40% of the development events but only 20% of the exposure, because every service shares the same exposure by construction (§4.5.1). It therefore accounts for 94.3% of the table's aggregate error. The headline MAE is mostly an imaging MAE, averaged with four services whose rates are close to zero.
- **Error relative to the service's own rate.** Measured this way, imaging is the best-estimated service (0.36). The error exceeds the service's own rate for `other_procedural` (2.66), `radiotherapy` (2.35) and `biopsy_diagnostic` (1.11), and `hormonal_targeted_therapy` is at 0.89. The report finds that both therapy services are estimated worse than imaging under all six estimators. Their figures should be read as orders of magnitude, not planning-grade counts.

The overlap audit (`assets/final_model/service_overlap_202507.md`) finds 5 of 25,967 distinct events (0.02%) counted under two services. All five are shared between biopsy and imaging, and no therapy event is shared, so double counting does not affect the comparison above. Out of time, the table has the lowest error on biopsy, hormonal therapy and radiotherapy. It is narrowly beaten on imaging by AutoML (3.1510 against 3.1608) and on `other_procedural` by Random Forest (0.0127) and Poisson Regression (0.0140), against 0.0147 (`results` in the lock). Imaging is also the service whose error grows across the test months, from 2.1120 in August to 5.1237 in December, which matches the imaging volume drop described under seasonality.

##### Dispersion coverage

Every prediction carries a **dispersion range**, built in `assets/final_model/uncertainty_202507.{md,json}` (`pixi run uncertainty-202507`). The development municipalities are resampled with replacement 200 times (seed 42) [37], the table is refit on each draw, and the 5th and 95th percentiles of each stratum rate become that stratum's range. The resampling unit is the municipality, so the range describes how much the estimated rate moves between municipalities. It is not a confidence or prediction interval, and the documentation never calls it one.

Coverage is checked out of fold: the range and the point prediction are built from each fold's training municipalities and tested on its held-out ones.

- Over all 15,835 development rows, the range contains the observed rate for 83.8% of rows (13,275), or 78.7% weighted by exposure.
- Of those rows, 59.4% have a zero-width range, because their stratum is all zeros in every draw, and they are covered by construction. On the 6,429 rows with a positive-width range, coverage is 61.3% of rows and 74.4% by exposure. That is the figure that shows how much the range carries, and it is below the nominal 90%.
- By service, coverage is lowest for breast imaging: 40.8% of rows and 60.2% by exposure, with a median width of 3.09 per 1,000. Radiotherapy reaches 97.0% and `other_procedural` 99.7%, mostly because of zero-width strata.
- Ten rows fall in strata fed by fewer than 3 municipalities. These are male rows with an unknown age band in Amazonas and Pará, flagged `insufficient_support`, and they are not covered.

On the 93 sealed municipalities, the prediction base reports a coverage of 82.5% (`dispersion_covers_observed_share.SEALED_HOLDOUT` in `assets/final_model/prediction_base_202507.json`), close to the 83.8% out-of-fold figure. Coverage stays below the nominal 90%, most of all for imaging, so the range understates the uncertainty of a single municipality's estimate and should be read as a lower bound on it.

##### AutoML

`assets/final_model/automl_search_202507.{md,json}` (`pixi run automl-search`) records an automatic search that tested whether a wider search would find what the five hand-tuned families missed. FLAML [52] searched 9 classical learners (no deep learning) on the development municipalities only, with the same four features, the same municipality `GroupKFold(5)` and the same primary metric as §4.4. It used seed 42, a 300-second budget and a 90-trial cap. The champion is a `HistGradientBoostingRegressor` with squared-error loss, 49 iterations, `max_leaf_nodes` 925 and `l2_regularization` 126.1. It scored **1.0538** in development, 0.0485 better than the table's 1.1023. LightGBM came second at 1.0674. Two independent runs picked the same champion with an identical leaderboard, and a refit from the saved parameters reproduces 1.053840 exactly.

The development gain was larger than the 0.0407 margin, and the pre-registration records that this was known when the margin was set. The gain did not survive the test. Out of time, the champion's pooled MAE is 0.6688, 0.0036 worse than the table, and it wins 2 of 5 months. On the Aug–Oct window it wins 1 of 3. The champion is the clearest case for the protocol. Of all the challengers it had the largest development advantage, and it was found by the broadest search, which is exactly the situation in which selection on development data overstates performance [45,46]. A test registered before the AutoML champion was scored shows that its advantage was a product of the search, not of the data.

##### Segmentation and seasonality

Neither analysis below feeds any model. Both describe the data that the final model is applied to.

###### Municipality segmentation

`assets/final_model/municipality_segmentation_202507.{md,json}` (`pixi run segment-municipalities`) runs KMeans [53] on 19 municipality features: observed and predicted rate per service, age and sex shares, and log exposure. Scaler, k and centroids are fitted on the 52 development municipalities with at least 1,000 active beneficiaries, and all 450 municipalities are then assigned. k = 3 has the highest silhouette [54], 0.2178, which indicates weak structure: the segments are a useful summary, not natural clusters.

| Segment | Municipalities | Share of exposure | Mean gap (observed − predicted, per 1,000) | Female share |
|---|---:|---:|---:|---:|
| S1 | 144 | 76.07% | +0.1639 | 52.06% |
| S2 | 264 | 16.07% | −1.6276 | 42.10% |
| S3 | 42 | 7.86% | −0.4280 | 53.11% |

*Segment statistics, July 2025 (`municipality_segmentation_202507.md`, "Segment stats"). The labels per municipality are in `municipality_segment_labels_202507.json`.*

For the business the segmentation means two things. First, the 264 smaller municipalities of S2 hold 16% of the exposure, and the table predicts 1.63 more events per 1,000 there than are observed, almost entirely in imaging (−1.64). A planner should treat the potential of small municipalities as an upper estimate. Second, the segments cannot separate on service mix, because exposure is shared equally across the five services, so they separate on size, age and sex mix and rate level. The segment label is joined to the prediction base and served by the dashboard's segments view.

![Municipality segmentation](../assets/final_model/figures/municipality_segmentation_202507.png)
*Figure 4.5.2c - KMeans segmentation of the 450 North Region municipalities, July 2025 (`assets/final_model/figures/municipality_segmentation_202507.png`).*

###### Seasonality

`assets/final_model/seasonality_2025.{md,json}` (`pixi run seasonality-2025`) scans the twelve 2025 months against a constant-rate Poisson null for each service. Breast imaging moves far beyond sampling noise: the ratio of observed to noise standard deviation is 17.85, with φ = 321.74. However, 74.5% of its chi-square comes from November (index 0.836) and December (0.689). From January to October imaging sits on a plateau, with July the highest month of the year (index 1.130). Biopsy (2.66), `other_procedural` (1.54) and hormonal therapy (1.50) move modestly beyond noise. Radiotherapy (1.42) stays within it. Recomputing on development rows alone moves no annual rate by more than 15.8%.

This scan explains the calibration result above. The table was fit on July, the year's highest imaging month, and tested on months that include the year-end drop, so it was bound to over-predict out of time, and imaging accounts for 98% of the events. One year cannot separate a year-end slowdown from a reporting lag. The report notes that hormonal therapy *rises* in December (1.094) while imaging falls, which is hard to explain with a pure reporting lag. No seasonal law is claimed. The seasonal index is offered only as an optional dashboard scenario input, labeled `SCENARIO_ALLOCATED`.

![Seasonal index by service, 2025](../assets/final_model/figures/seasonality_2025.png)
*Figure 4.5.2d - Seasonal index by service, and the breast-imaging rate against its exposure-expected noise band, 2025 (`assets/final_model/figures/seasonality_2025.png`).*

##### Why this is the right solution for the business

The partner needs to know where breast-cancer-journey utilization sits across the North Region, by municipality and service, in a form that a commercial planner can defend (§4.1.3, §4.1.6). The evidence above supports the rate table for that purpose on four grounds.

1. **No challenger is more accurate.** Three separate tests were run: development folds, sealed municipalities and five later months. None of the six challengers, including the broadest automatic search, beat the table by the predeclared margin in any of them, and the order among the challengers changed from one test to the next.
2. **The rule was fixed before the test.** The choice comes from a rule written before the test months were scored and applied once. It was not chosen by looking at the results. If the partner asks whether a more complex model was tried, the answer is yes, under a rule that would have selected it.
3. **Every number can be audited.** Each estimate is an observed rate for a state, service, age bucket and sex, which a regional lead can trace back to the input table (`operational_rate_table_2025.json`). That supports the governance role described in §4.1.6 and the confidentiality limits of §4.1.8, since no opaque model artifact has to be shipped or explained.
4. **The weak points are known and stated.** The table over-predicts small municipalities (segment S2) and the year-end months, and its therapy-service estimates are weak relative to their own rates. Its dispersion ranges cover about three-quarters of the exposure out of fold. These are properties of the data at this grain, shared by every challenger, and they are stated next to every figure rather than hidden behind a lower headline error.

The table supports one use: ranking and sizing municipalities and services by expected billed utilization. It does not produce patient counts, verified clinical demand or month-ahead forecasts, as stated in §4.5.1.

##### Refresh and contingency plan

###### Two versions of the model

The decision file keeps two versions apart (`final_model_decision_art8.md`, "Evaluation version and operational version").

- The **evaluation version** (`202507`) is the table fit on the 15,835 July development rows. It is frozen, and all the evidence above refers to it.
- The **operational version** (`2025`, `prediction_origin = OPERATIONAL`) is the same estimator refit on all 238,220 rows of the twelve 2025 months and all 450 municipalities (`assets/final_model/operational_rate_table_2025.json`). Its fallback rate for an unseen stratum is 3.1221 per 1,000. It feeds the prediction base and the dashboard. It is in-sample by construction, and no performance figure is ever quoted for it.

###### Refresh, which is built

A new month published by ANS enters through `POST /datasets` on the dashboard API, or through the CLI `pixi run -e dashboard-load dashboard-upload-month <file>` (`dashboard/API.md`). The upload is validated: required columns, a single month, known categories, no duplicate keys, no sealed or partner-confidential columns. It is then scored with a rate table fit only on the periods before it, so every new month is itself scored out of time before it joins the base. `pixi run build-final-decision` then rewrites the decision record, the operational rate table and the operational prediction base. It reads the frozen lock and rescores nothing.

###### Refresh, which is planned operating practice

The following rules are proposed for the partner's team and are not automated:

- *Cadence.* Refresh monthly, as ANS publishes. Given the volume diagnostic, treat the latest two months as provisional. A month whose state volume falls below 0.8 of that state's reference average, the registered flag of `sensitivity_declaration_art8.json`, is not used to refit until a later publication restores it.
- *Monitoring.* For each new month, compare the scored month's exposure-weighted MAE with the out-of-time range of the evaluation version (0.4558 to 1.0586), and its predicted-to-observed ratio by state with the calibration ratios above. A month outside that range, or a state that moves well away from its calibration ratio, is reviewed before its figures are used.
- *Re-opening the comparison.* The model comparison is reopened only when the inputs change: a new feature such as provider-side data, a new region, or at least a full additional year of months. A challenger can then replace the table only under a **new** pre-registration with a fresh test window, such as months of 2026 not yet scored. The sealed municipalities and Aug–Dec 2025 have both been used once and cannot choose a model again.

###### Contingency

Because the model is a lookup table, its failures are data failures, not training failures. The responses are as follows.

| Failure | Detection | Response |
|---|---|---|
| A stratum never observed | `fallback_level = table_mean` (10 rows in July, `prediction_base_202507.json`) | Serve the fallback rate, flag the row as out of support, and do not quote it precisely |
| A stratum fed by fewer than 3 municipalities | `dispersion_status = insufficient_support` (`uncertainty_202507.md`) | Show the range, but keep it out of aggregate evidence |
| A month fails the completeness gate | Gate in `scripts/evaluate_out_of_time_once.py` and the upload validation | Block the month and never fill it with zeros |
| A state's volume collapses (e.g. Acre, Roraima at year end) | Volume diagnostic below 0.8 | Keep the month out of the refit and label the state's figures provisional |
| The operational table drifts from new months | Monitoring against the out-of-time range and calibration ratios | Revert to the last accepted operational table, or to the frozen evaluation version `202507`, while the cause is investigated |
| The partner needs a finer or different grain | Request outside §4.5.1's layers | Add it as a new, labeled layer (`POST_STRATIFIED` or `SCENARIO_ALLOCATED`), never by silently changing the table |

Every response keeps the evidence chain intact. The frozen locks are never rescored, a refresh never rewrites the out-of-time evidence, and any change of model goes through a new pre-registration.

## <a name="c5"></a>5. Conclusions and Recommendations

The project set out to estimate potential demand for specialized oncology care on the breast-cancer treatment journey in Brazil's North Region, for a partner that operates in a market without vertical integration. This section states the final model and why it was chosen, gives the final verdict on each hypothesis, and turns the evidence into recommendations. It closes with the limits of that evidence and the work that would extend it. Each claim points to the section or asset file that supports it, and nothing here goes beyond what those sources show.

### 5.1. The Final Model and Why

**The final model is the stratified rate table.** For each combination of beneficiary state, service category, age bucket and sex, it returns the exposure-weighted mean observed claim rate per 1,000 active beneficiary links. It was chosen by a rule that was written down before the test it decides on (§4.5.2).

- **No challenger beat it in any test.** The table was compared with five tuned machine-learning models and with the champion of an automatic search over nine learners. Three independent tests were run: municipality-grouped development folds (§4.4.5), the sealed municipality holdout (§4.4.5), and five later months, August to December 2025, scored under the pre-registered rule with the first run as the official result (§4.5.2). No challenger beat the table by the predeclared margin in any of them.
- **The out-of-time test, which decides, confirms it.** Pooled over the five months, the table's exposure-weighted MAE is 0.6652. The closest challengers are the AutoML champion at 0.6688 and HGB-Poisson at 0.6712. Both are worse than the table, and each wins 2 of 5 months against the 4 required (`assets/final_model/final_model_decision_art8.md`).
- **The challengers' ranking was unstable.** The challenger order changed from one test to the next, while the table stayed first or within the tie band every time. The AutoML champion had the largest development advantage (1.0538 against 1.1023), and that advantage did not hold out of time.

The finding is not that modeling failed. At the grain the data supports, four categorical attributes do not separate a boosted ensemble from an exposure-weighted lookup table. The more accurate estimate available is therefore also the most transparent one: every figure can be traced back to an observed rate in a table the partner can inspect.

### 5.2. Hypothesis Verdicts

Each hypothesis was stated as an association and tested with a chi-square test of independence in `notebooks/5_hypotheses.ipynb` [36] (§4.2.3). **Accepted** means the test rejects the null hypothesis of independence, or of equal rates, at any conventional significance level. The largest p-value among the three tests is the H1 permutation test's 0.0001, which is the smallest value its 9,999 shuffles can report. A verdict does not mean that the causal story offered in §4.2.3 is proven.

| Hypothesis | Verdict | Effect size | What the verdict does not cover |
|---|---|---|---|
| H1: age bracket is associated with treatment-stage category | **Accepted** | Cramér's V = 0.232 (non-screening events), 0.0915 (all events) | Causality; behavior of individual patients |
| H2: the North Region's claim rate differs from a comparison sample's | **Accepted, narrowly** | Cramér's V = 0.0086 (negligible) | Hidden or suppressed demand in the North |
| H3: operator modality is associated with treatment-stage capture | **Accepted as an association** | Cramér's V = 0.195 | Vertical integration as the cause; modality as a model feature |

#### H1, accepted

Age bucket and treatment-stage category are associated.

- Among non-screening events: chi² = 140.97, 12 degrees of freedom, p = 3.82 × 10⁻²⁴, N = 876, V = 0.232. A permutation test agrees (p = 0.0001).
- Across all 25,961 events with a usable age: chi² = 870.24, 16 degrees of freedom, p = 6.37 × 10⁻¹⁷⁵, V = 0.0915. The screening share falls in every age bucket, from 99.01% under 40 to 87.38% at 70 and over [36].
- **Final-model evidence.** The final model stratifies on age bucket. In the feature-ablation study of §4.4.6, removing age raises the exposure-weighted MAE by +67.20% on average and worsens all five candidate families. It ranks third of four attributes, after service category (+220.29%) and sex (+106.23%) (`assets/model_comparison/results/feature_ablation_by_group.md`). The out-of-time test chose the same model as the July comparison, so these figures stand.

#### H2, accepted narrowly

The North Region's claim rate is lower than the comparison sample's, and the difference is not sampling noise.

- The rates are 1.095% (25,967 of 2,371,257 consultations) in the North and 1.384% (207,096 of 14,965,711) in BA, GO, MG and RS, a gap of 1.26×. The test gives chi² = 1,286.44, p = 9.98 × 10⁻²⁸² [36].
- With N above 17 million, the effect size is what matters, and it is negligible: V = 0.0086.
- The INCA incidence gap for the same comparison, 1.65× [32], is context only. It measures cases per 100,000 women, not claims per consultation, and no test here separates demand from network density, coding practice or plan mix.
- **Final-model evidence.** The final model covers the North only, so this contrast is not a model input. Within the North, the beneficiary state is the attribute the models rely on least: removing it raises MAE by +8.35% on average and worsens four of the five families. Out of time, the table over-predicts every state, but unevenly, from 1.14× in Pará to 2.46× in Acre (§4.5.2). That is a calibration finding about the test months, not evidence for or against H2.

#### H3, accepted as an association

The non-screening share of events differs by operator modality, in the direction the premise predicts. It is 0.58% for `Not integrated` (9 of 1,558 events), 1.56% for `Mixed / indeterminate` (291 of 18,619) and 9.95% for `Plausibly integrated` (576 of 5,790).

- The test gives chi² = 992.41, 2 degrees of freedom, p = 3.17 × 10⁻²¹⁶, V = 0.195 [36].
- Against the beneficiary census, Medicina de Grupo holds 42.60% of links with a known modality but 22.30% of events, 673.95 events per 100,000 links against 1,743.27 for the other modalities. Its screening rate is lower (0.35×), while its hormonal-therapy rate (2.74×) and biopsy rate (8.76×) are higher (`assets/model_comparison/results/medicina_grupo_proxy_*_202507.md`).
- So its high non-screening share has two sources, more treatment-stage events and fewer screening events, and should not be read as treatment capture alone.
- The modality is a proxy taken from a study of São Paulo operators [33], the design is correlational, and the `Not integrated` share rests on 9 events. H3 supports the business premise. Modality is an attribute of the operator, not of the stratum, so it is not a feature of the final model.

### 5.3. Recommendations

To Daiichi Sankyo:

1. **Adopt the rate table as the estimator.** Use the operational version (refit on all twelve 2025 months, `assets/final_model/operational_rate_table_2025.json`) to rank and size municipalities and service categories by expected billed utilization. Quote the out-of-time evidence of the frozen evaluation version (§4.5.2) as its accuracy, never the in-sample fit of the operational version.
2. **Plan from service and patient profile first, geography second.** Service category, then sex, then age carry most of the signal. Once these are known, the state adds little (§4.4.6).
3. **Read figures with their stated uncertainty.**
   - Treat the potential of small municipalities (segment S2, which the table over-predicts by 1.63 events per 1,000) as an upper estimate (§4.5.2).
   - Treat therapy-service figures as orders of magnitude, since their error is close to or above their own rate (§4.5.2).
   - Do not quote estimates for strata flagged as out of support or with insufficient support.
4. **Treat the latest months as provisional.** November and December 2025 show the pattern of claims still being reported (all-states volume at 0.787 and 0.6521 of the Aug–Oct average). Refresh monthly and wait for a later publication before relying on a month that the volume diagnostic flags (§4.5.2).
5. **Keep the evidence types visible.** Plan-level figures are `POST_STRATIFIED` under a shared-rate assumption, and a provider figure would be `SCENARIO_ALLOCATED` (§4.5.1). Neither is more certain than the municipality estimate it is split from, and neither should be presented as observed.
6. **Change the model only through a new pre-registration.** The sealed municipalities and Aug–Dec 2025 have each been used once. A future challenger needs a fresh, pre-registered test window (§4.5.2).

#### People affected, and ethics

The people most affected are patients in the North Region, whose access to specialized care is uneven, and the regional teams who act on the prioritization. Because the target is billed utilization, the estimate reflects care that was delivered and claimed, not unmet need. Recommendations built on it should therefore be framed as directing investment toward access, not as rationing it. The estimate describes groups and must not be used to deny care or to make decisions about individuals. The project uses only public ANS data and the partner's own aggregates, and keeps raw and partner-confidential data out of the repository (§4.1.8).

### 5.4. Limits

These limits bound every result in this report.

1. **The target is a claims proxy, not patients.** The model estimates billed claim events per 1,000 active beneficiary links. It does not count patients, because one patient can generate many events and events cannot be linked to a person (R02). It does not measure clinical need either: care that was never billed, paid out of pocket or delivered by SUS is invisible, and a valid zero means no observed claim, not no demand. No source supplies true demand to validate against (R04), so accuracy here means accuracy against the proxy.
2. **Rates are per beneficiary link, not per person.** A person enrolled in two plans counts twice in the exposure.
3. **One year of one source.** The evidence covers January to December 2025 of ANS TISS data. No seasonal law is established, the year-end drop cannot yet be separated from a reporting lag, and nothing is claimed about months after December 2025 (§4.5.2).
4. **The latest test months look incomplete.** November and December stay in the registered decision. The Aug–Oct analysis selects the same model, but that window was chosen after the drop was seen, so it is not independent confirmation.
5. **North Region beneficiaries only, by place of residence.** Nothing extends to other regions. Estimates describe where beneficiaries live, not where they receive care (R05).
6. **No municipality-specific rate.** The table is fitted at state grain. A municipality whose utilization departs from its state's average cannot be seen except through its size and age and sex mix (§4.5.1).
7. **Small groups are noisy.** The dispersion ranges come from resampling municipalities, so they are not confidence intervals. They cover 74.4% of exposure on rows with a positive-width range, and 60.2% for imaging, below the nominal 90% (§4.5.2).
8. **The hypotheses are correlational.** H1 to H3 establish associations in claims data. H2's effect is negligible in size, and H3 rests on a coarse modality proxy taken from outside the region.
9. **The allocation layers rest on assumptions.** The plan layer assumes that every plan in a stratum shares the same rate (`plan_behavior_modeled=false`). The provider layer does not run: the network check it depends on returns BLOCK, so this report makes no provider-level claim (§4.5.1).
10. **One disclosed protocol deviation.** The one-shot out-of-time script was run a second time on another clone. The official lock is the first run, and the decision is identical in both (`assets/final_model/out_of_time_run_report_2025.md`).

### 5.5. Future Work

The partner named five directions. Each one addresses a specific limit above.

1. **More months and 2026 data.** Additional months would allow seasonality to be tested across more than one year. They would also show whether the November–December drop is a reporting lag, by watching whether later ANS publications fill those months in. A fresh window, such as months of 2026 never scored, is also the only way to run a new pre-registered test of any future challenger (limits 3 and 4).
2. **Purchasing-power barriers.** The model sees billed care and nothing else (limit 1). Income or purchasing-power indicators by municipality could help explain where low observed utilization reflects access barriers rather than low need, and would give the North's lower claim rate under H2 a measurable candidate cause instead of an untested one. Daiichi Sankyo has already linked its own Brazilian pricing to purchasing power (§4.1.2).
3. **Provider service capability.** Neither the claims nor the census record oncology capacity (§4.5.1). Data on which providers can deliver imaging, radiotherapy or targeted therapy would let the provider layer move from a declared-share scenario toward a capability-grounded allocation, and would address patient mobility between municipalities (R05).
4. **Unsupervised extensions.** The July segmentation has weak structure (silhouette 0.2178) and cannot separate municipalities on service mix, because exposure is shared equally across services (§4.5.2). Extensions could cluster on several months of rates, on trajectories over time, or on external covariates such as purchasing power and provider capability. Any such segmentation should stay descriptive unless it is tested as a model input under a pre-registered protocol.
5. **A claims-to-operator link.** The modeling table aggregates claims by municipality, service, age and sex without the operator or plan. Linking claims to operator and plan at that grain would let the plan layer estimate plan-specific rates instead of assuming a shared one (limit 9). It would also let H3 be tested per operator rather than per modality, if a per-operator integration flag were available.

Two exploratory studies already point at the first direction. A temporal forecasting extension (`notebooks/9_temporal_forecast.ipynb`, protocol and results in [documents/extras/temporal/](extras/temporal/README.md)) tested local AutoETS and AutoARIMA series models, global count models on a 2023–2024 panel, and a 50/50 ensemble against the stratified-rate table under its own frozen protocol. Its validation gate failed, and the one apparent gain, a pooled 8.9% for the ensemble, did not survive the robustness check: unweighted it was 3.7% worse, and 98% of the pooled gain came from the top 5% of series. The only temporal structure that reproduced is a December low concentrated in breast imaging, with a seasonal index of 0.75 in 2023 and 0.78 in 2024, which the final model ignores. A separate classical benchmark on 18,005 monthly series ([classical_benchmark_18005.md](../assets/final_model/classical_benchmark_18005.md)) reached a weighted MAE of 0.4105 with LightGBM, but under a different protocol and metric, so it is not comparable with the out-of-time result of §4.5.2 and was not promoted. Both results are candidates for the new pre-registered test of item 1 on months never scored, with a December, service-specific adjustment as the most concrete one.

## <a name="c6"></a>6. References

1. Daiichi Sankyo, Inc. Company profile [Internet]. Basking Ridge (NJ): Daiichi Sankyo US; 2026 [cited 2026 Aug 3]. Available from: https://daiichisankyo.us/corporate-information
2. Daiichi Sankyo Co., Ltd. FY2022 financial results presentation [Internet]. Tokyo: Daiichi Sankyo; 2023 Apr 27 [cited 2026 Sep 11]. Available from: https://www.daiichisankyo.com/files/investors/library/quarterly_result/2022/FY2022_Q4_Financial_Results_Presentation_E3.pdf
3. PMLiVE. Top 15 pharma companies headquartered in Japan [Internet]. PMGroup; [cited 2026 Sep 11]. Available from: https://pmlive.com/top_pharma_list/top-15-pharma-japan-hq
4. Sociedade Brasileira de Oncologia Clínica (SBOC). Diretrizes de tratamentos oncológicos: mama – doença localizada adjuvância. São Paulo: SBOC; 2025.
5. Chapman P, Clinton J, Kerber R, Khabaza T, Reinartz T, Shearer C, Wirth R. CRISP-DM 1.0: step-by-step data mining guide [Internet]. Chicago: SPSS Inc.; 2000 [cited 2026 Sep 1]. Available from: https://web.archive.org/web/20220401041957/https://www.the-modeling-agency.com/crisp-dm.pdf
6. Schröer C, Kruse F, Gómez JM. A systematic literature review on applying CRISP-DM process model. Procedia Comput Sci. 2021;181:526-34.
7. Hotz N. What is CRISP DM? [Internet]. Data Science PM; 2024 [cited 2026 Sep 1]. Available from: https://www.datascience-pm.com/crisp-dm-2/
8. Instituto de Estudos de Saúde Suplementar (IESS). A concorrência no setor de saúde suplementar [Internet]. São Paulo: IESS; [cited 2026 Aug 14]. Available from: https://www.iess.org.br/node/1561
9. Medicina S/A. O custo invisível da verticalização e o futuro da Saúde Suplementar [Internet]. Medicina S/A; 2026 May 21 [cited 2026 Aug 14]. Available from: https://medicinasa.com.br/custo-invisivel-verticalizacao/
10. Gastal FL. Saúde Suplementar em 2025: desafios, oportunidades e perspectivas para o setor [Internet]. Medicina S/A; 2025 Feb 27 [cited 2026 Aug 14]. Available from: https://medicinasa.com.br/saude-suplementar-2025/
11. CQCS. Com aumento da verticalização, hospitais investem em seus próprios planos de saúde [Internet]. CQCS; 2025 Sep 3 [cited 2026 Aug 14]. Available from: https://cqcs.com.br/noticia/com-aumento-da-verticalizacao-hospitais-investem-em-seus-proprios-planos-de-saude/
12. Vieira FB. Panorama da saúde suplementar no Brasil em 2025: lucro x conflitos [Internet]. Migalhas; 2026 Jan 10 [cited 2026 Aug 14]. Available from: https://www.migalhas.com.br/depeso/447569/panorama-da-saude-suplementar-no-brasil-em-2025-lucro-x-conflitos
13. CTS Consultoria. ANS 2025: dados econômico-financeiros e lucro recorde [Internet]. 2026 Mar 17 [cited 2026 Aug 14]. Available from: https://ctsconsultoria.com.br/ans-dados-economico-financeiros-2025/
14. Claudino BHC. Impacto da verticalização das operadoras de saúde no Brasil: uma análise do retorno dos ativos do setor [dissertation]. São Paulo: Escola de Economia de São Paulo, Fundação Getulio Vargas; 2019.
15. Giussani D. Esta gigante japonesa aposta em tecnologia para curar o câncer - e inclui o Brasil na estratégia [Internet]. Exame; 2025 Jul 22 [cited 2026 Aug 14]. Available from: https://exame.com/negocios/esta-gigante-japonesa-aposta-em-tecnologia-para-curar-o-cancer-e-inclui-o-brasil-na-estrategia/
16. Machado R. Daiichi Sankyo expande fábrica no Brasil e planeja incorporação de medicamentos ao SUS [Internet]. Futuro da Saúde; 2024 Dec 11 [cited 2026 Aug 14]. Available from: https://futurodasaude.com.br/daiichi-sankyo-expande-fabrica-no-brasil/
17. Medicina S/A. Daiichi Sankyo aposta na oncologia para crescer no Brasil [Internet]. Medicina S/A; 2021 [cited 2026 Aug 11]. Available from: https://medicinasa.com.br/daiichi-sankyo-oncologia/
18. Project Assignment Term (TAPI): Prediction Logic with AI – Daiichi Sankyo T24 [Internet]. São Paulo: Inteli; 2026.
19. Instituto Nacional de Câncer (INCA). INCA lança estimativas de casos novos de câncer para o triênio 2020-2022 [Internet]. Rio de Janeiro: INCA; 2020 Feb 4 [cited 2026 Aug 14]. Available from: https://www.gov.br/inca/pt-br/canais-de-atendimento/imprensa/releases/2020/inca-lanca-estimativas-de-casos-novos-de-cancer-para-o-trienio-2020-2022
20. Roche Brasil. Roche Brasil [Internet]. Roche; [cited 2026 Aug 11]. Available from: https://www.roche.com.br/
21. BigGo Finance. Daiichi Sankyo Lifts Revenue Target to ¥2.34tn on Enhertu Boom, but Inventory Loss and Governance Gaffes Cloud Outlook [Internet]. BigGo Finance; 2026 Jul 31 [cited 2026 Aug 11]. Available from: https://finance.biggo.com/news/JP_4568.T_2026-07-31
22. Brasil. Lei nº 13.709, de 14 de agosto de 2018. Lei Geral de Proteção de Dados Pessoais (LGPD) [Internet]. Brasília: Presidência da República; 2018 [cited 2026 Aug 12]. Available from: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
23. Agência Nacional de Saúde Suplementar (ANS). Dados Abertos [Internet]. Rio de Janeiro: ANS; [cited 2026 Aug 12]. Available from: https://www.gov.br/ans/pt-br
24. Autoridade Nacional de Proteção de Dados (ANPD). Página inicial [Internet]. Brasília: Governo Federal do Brasil; [cited 2026 Aug 12]. Available from: https://www.gov.br/anpd/pt-br
25. National Institute of Standards and Technology (NIST). NIST/SEMATECH e-Handbook of Statistical Methods: What are outliers in the data? [Internet]. Gaithersburg (MD): NIST; [cited 2026 Aug 26]. Available from: https://www.itl.nist.gov/div898/handbook/prc/section1/prc16.htm
26. Feng C, Wang H, Lu N, Chen T, He H, Lu Y, et al. Log-transformation and its implications for data analysis. Shanghai Arch Psychiatry. 2014;26(2):105-109. doi:10.3969/j.issn.1002-0829.2014.02.009.
27. scikit-learn developers. RobustScaler [Internet]. scikit-learn; [cited 2026 Aug 26]. Available from: https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.RobustScaler.html
28. Pearson K. On the criterion that a given system of deviations from the probable in the case of a correlated system of variables is such that it can be reasonably supposed to have arisen from random sampling. Philos Mag Ser 5. 1900;50(302):157-175. doi:10.1080/14786440009463897.
29. Cramér H. Mathematical Methods of Statistics. Princeton: Princeton University Press; 1946.
30. Cochran WG. Some methods for strengthening the common χ² tests. Biometrics. 1954;10(4):417-451. doi:10.2307/3001616.
31. Fisher RA. The Design of Experiments. Edinburgh: Oliver & Boyd; 1935.
32. Instituto Nacional de Câncer (INCA). Estimativa 2023: incidência de câncer no Brasil. Rio de Janeiro: INCA; 2022.
33. Albuquerque GM, Fleury MTL, Fleury AL. Integração vertical nas operadoras de assistência médica privada: um estudo exploratório na região de São Paulo. Produção. 2011;21(1):39-52. doi:10.1590/S0103-65132011005000015.
34. T24 G03. Breast Cancer Journey: Data Pipeline (North Region) [Jupyter notebook]. São Paulo: Inteli; 2026. Available from: notebooks/2_data_pipeline.ipynb.
35. Pedregosa F, Varoquaux G, Gramfort A, Michel V, Thirion B, Grisel O, et al. Scikit-learn: Machine Learning in Python. J Mach Learn Res. 2011;12:2825-2830.
36. T24 G03. Hypothesis Formulation: Breast Cancer Demand (North Region) [Jupyter notebook]. São Paulo: Inteli; 2026. Available from: notebooks/5_hypotheses.ipynb.
37. Efron B, Tibshirani RJ. An Introduction to the Bootstrap. New York: Chapman and Hall; 1993.
38. T24 G03. Model Comparison: Artifact 7 Reproducible Evaluation [Jupyter notebook]. São Paulo: Inteli; 2026. Available from: notebooks/7_model_comparison.ipynb.
39. T24 G03. Shared V2 Evaluation Module [Python module]. São Paulo: Inteli; 2026. Available from: src/evaluation/evaluation_benchmark.py.
40. Willmott CJ, Matsuura K. Advantages of the mean absolute error (MAE) over the root mean square error (RMSE) in assessing average model performance. Clim Res. 2005;30(1):79-82. doi:10.3354/cr030079.
41. McCullagh P, Nelder JA. Generalized Linear Models. 2nd ed. London: Chapman and Hall; 1989.
42. Draper NR, Smith H. Applied Regression Analysis. 3rd ed. New York: Wiley; 1998.
43. Hyndman RJ, Koehler AB. Another look at measures of forecast accuracy. Int J Forecast. 2006;22(4):679-688. doi:10.1016/j.ijforecast.2006.03.001.
44. Roberts DR, Bahn V, Ciuti S, Hartig F, Hauenstein S, Lahoz-Monfort JJ, et al. Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. Ecography. 2017;40(8):913-929. doi:10.1111/ecog.02881.
45. Kohavi R. A study of cross-validation and bootstrap for accuracy estimation and model selection. In: Proceedings of the 14th International Joint Conference on Artificial Intelligence, Vol 2. San Francisco: Morgan Kaufmann; 1995. p. 1137-1143.
46. Cawley GC, Talbot NLC. On over-fitting in model selection and subsequent selection bias in performance evaluation. J Mach Learn Res. 2010;11:2079-2107.
47. Breiman L. Random forests. Mach Learn. 2001;45(1):5-32. doi:10.1023/A:1010933404324.
48. Friedman JH. Greedy function approximation: a gradient boosting machine. Ann Stat. 2001;29(5):1189-1232. doi:10.1214/aos/1013203451.
49. Fisher A, Rudin C, Dominici F. All models are wrong, but many are useful: learning a variable's importance by studying an entire class of prediction models. J Mach Learn Res. 2019;20(177):1-81.
50. Holt D, Smith TMF. Post stratification. J R Stat Soc Ser A. 1979;142(1):33-46. doi:10.2307/2344652.
51. Tashman LJ. Out-of-sample tests of forecasting accuracy: an analysis and review. Int J Forecast. 2000;16(4):437-450. doi:10.1016/S0169-2070(00)00065-0.
52. Wang C, Wu Q, Weimer M, Zhu E. FLAML: a fast and lightweight AutoML library. Proc Mach Learn Syst. 2021;3:434-447.
53. Lloyd SP. Least squares quantization in PCM. IEEE Trans Inf Theory. 1982;28(2):129-137. doi:10.1109/TIT.1982.1056489.
54. Rousseeuw PJ. Silhouettes: a graphical aid to the interpretation and validation of cluster analysis. J Comput Appl Math. 1987;20:53-65. doi:10.1016/0377-0427(87)90125-7.
55. Shapiro SS, Wilk MB. An analysis of variance test for normality (complete samples). Biometrika. 1965;52(3-4):591-611. doi:10.1093/biomet/52.3-4.591.
56. Virtanen P, Gommers R, Oliphant TE, et al. SciPy 1.0: fundamental algorithms for scientific computing in Python. Nat Methods. 2020;17:261-272. doi:10.1038/s41592-019-0686-2.
57. D'Agostino RB, Pearson ES. Tests for departure from normality. Empirical results for the distributions of b2 and sqrt(b1). Biometrika. 1973;60(3):613-622. doi:10.1093/biomet/60.3.613.
58. Anderson TW, Darling DA. A test of goodness of fit. J Am Stat Assoc. 1954;49(268):765-769. doi:10.1080/01621459.1954.10501232.

## <a name="attachments"></a>Attachments

### Glossary

This glossary fixes the meaning of the modeling and dashboard terms used in this document, so every part of the write-up refers to them the same way.

**Stratum.** A single combination of the four grouping columns that define the training table: state (`SG_UF`), care category (`category`), age group, and sex (`SEXO`). For example, *Amazonas · screening_imaging · 50-59 · female* is one stratum. This is distinct from the beneficiary table, which is grouped only by state, sex, and age group (no category) and supplies the population denominator. Demand is estimated per stratum.

**Grain.** The level of detail a single row of the training table represents. In this project the grain is one stratum per row: each row aggregates all claims that share the same state, category, age group, and sex, instead of representing an individual claim or patient.

**Candidate model.** A supervised model trained and evaluated as a possible choice for the delivered solution. The final comparison in Section 4.4 evaluates five candidate families (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, and Gradient Boosting) under the development-only, municipality-grouped validation protocol; the stratified-rate benchmark is the transparent reference they are measured against, not a tunable candidate. The first modeling stage in Section 4.3 compared three models (Regression, Decision Tree, and Random Forest) on the earlier state-level table.

**Age group.** The demographic grouping used inside a stratum. The resolution is the five-bucket `age_bucket`, not the native `FAIXA_ETARIA` brackets; Section 4.3(b) settled this on the observed July 2025 cell counts, since the finer native bands leave too many strata sparsely populated.

**Out-of-time test.** A test on months the model never saw. Every candidate is fit once on the July 2025 development rows (357 municipalities) and frozen, then scored on August to December 2025 from the same ANS TISS source and the same North Region states. The rule for choosing the final model was registered before any of those months was scored (`assets/final_model/preregistration_art8.md`), so the result could not shape the rule.

**Segment.** One of the three groups of municipalities produced by the descriptive segmentation of July 2025 (`assets/final_model/municipality_segmentation_202507.md`). The groups come from KMeans over 19 features computed from the frozen July 2025 modeling dataset, fitted only on development municipalities with at least 1,000 active beneficiaries, with k = 3 chosen by the highest silhouette score. Segments describe municipalities for the business side and the dashboard; they are not an input to any prediction model.

**Post-stratification.** Splitting a municipality's estimated potential across health insurance operators and plans in proportion to each plan's active beneficiaries in the ANS census. Every plan inside the same profile (municipality, service, age group and sex) carries the same rate, so the split redistributes the estimate without modeling plan behavior (`plan_behavior_modeled=false`), and the plan-level expected events add up to the municipality total.

**Evidence type.** The label the dashboard attaches to every value so the reader knows where it comes from: `OBSERVED` (directly observed in the claims, including observed zeros), `OBSERVED_DERIVED` (derived from observed data), `MODEL_PREDICTED` (a model estimate), `POST_STRATIFIED` (split across plans by post-stratification) or `SCENARIO_ALLOCATED` (allocated from a scenario). Each row carries one evidence type for its observed value and one for its predicted value.

**Pareto frontier.** In the dashboard rankings, the rows that no other row beats on both measures at once. A row leaves the frontier when another row has an observed rate per 1,000 and an exposure at least as high, and is strictly higher on one of them.




### Introduction

This section analyzes three quantitative variables: age, number of active medical plan beneficiaries, and billed value per claim item. Age captures who is being treated, the beneficiary count is the population base claim volumes get normalized against, and billed value per claim item measures cost intensity at each point in the breast cancer care journey (screening, diagnosis, active treatment). All three are quantitative, which is what lets them carry through both the normality test below and the scaling decision that follows it; a nominal variable such as the procedure/treatment category column could support neither.

Age and billed value per claim item describe the clinical composition of the observed claims (who is affected, and how cost-intensive their care is), while the beneficiary count supplies the denominator needed to convert claims into comparable rates across operators and states of different sizes, given the wide variation in scale between non-vertically-integrated operators in the North Region. The statistics below characterize each variable's distribution, central tendency, and dispersion individually, before their joint relationships are explored in later sections. One caveat applies throughout: the underlying TISS data records claims, not unique patients, so none of these figures are direct patient counts without the claims-to-patient conversion methodology addressed later in the pipeline.


### Normalcy Test

#### Affirmation to be tested

For each variable, the affirmation under test is that **its values in this sample are drawn from
a normal distribution**:

1. Patient age (`FAIXA_ETARIA` midpoint, event grain) is normally distributed among North Region
 breast-cancer-journey claim events.
2. Active beneficiary counts per (state × sex × age bracket) stratum,
 `QT_BENEFICIARIOS_ATIVOS`, are normally distributed across strata.
3. Billed value per claim item, `VL_ITEM_EVENTO_INFORMADO`, is normally distributed across
 non-null claim-item rows.

#### Hypothesis

This test, executed in `notebooks/normal_distribution_hypothesis_testing.ipynb`, is a test of
**distribution shape** for three quantitative variables individually, not of a relationship or
association between variables (that question is addressed separately, in
`notebooks/5_hypotheses.ipynb`). The three variables, each tied to one of this project's key data
dimensions, are: **patient age** (approximated as the `FAIXA_ETARIA` bracket midpoint at
claim-event grain, the demographic dimension), **active beneficiary count per stratum**
(`QT_BENEFICIARIOS_ATIVOS`, one row per state × sex × age-bracket stratum, the population-base
dimension), and **billed value per claim item** (`VL_ITEM_EVENTO_INFORMADO`, the
procedure/treatment dimension).

The same pair of hypotheses is tested for each variable, applied to that variable's own values:

- **H0 (null hypothesis).** The variable follows a normal distribution; any departure observed
 in the sample is attributable to sampling variation.
- **H1 (alternative hypothesis).** The variable does not follow a normal distribution; the
 observed shape is not attributable to sampling variation alone.

So there are three instances of this same H0/H1 pair to evaluate: one for patient age, one for
active beneficiary count per stratum, and one for billed value per claim item.

#### Significance Level

α = 0.05

The analysis adopts the conventional 5% threshold used across applied statistics and data-science practice.
The normality checks applied to patient age, active beneficiary count per stratum, and billed
value per claim item are a diagnostic, exploratory step: their purpose is to establish whether
downstream statistical procedures on these three variables (choice between parametric and
non-parametric methods, or the validity of assumptions behind certain feature transformations)
can assume normally distributed data. Since:

- none of the three tests feeds a regulatory, clinical, or safety-critical decision, where a
 stricter threshold (e.g. α = 0.01) would be warranted to minimize the risk of a false positive,
 and
- only three variables are tested, so no large family of simultaneous hypothesis tests is being
 run that would call for a multiple-comparisons correction,

there is no methodological reason to deviate from the standard α = 0.05 for any of the three
tests. This value offers a widely accepted balance between the risk of incorrectly rejecting a
true null hypothesis (Type I error, concluding a variable is not normal when it is) and the risk
of failing to detect real non-normality (Type II error).

#### Relation with p-value

α is the threshold committed to **before** running any of the three tests: it represents the
maximum accepted probability of rejecting H0 (the variable follows a normal
distribution) for a given variable when H0 is actually true for that variable. The p-value, by
contrast, is computed **after** each test is run on that variable's sample values: it is the
probability of observing a result at least as extreme as the one obtained, assuming H0 is true.

Comparing the two values produces each test's conclusion, following this decision rule, applied
independently to patient age, active beneficiary count, and billed value per claim item:

- **p-value < α → reject H0** (statistical evidence that the variable is not normally
 distributed).
- **p-value ≥ α → do not reject H0** (not enough statistical evidence to rule out normality).

Fixing α at 0.05 in advance, rather than choosing it after seeing any of the three p-values,
ensures the decision rule for all three variables is defined before their results are known,
keeping each test's conclusion objective and preventing the threshold from being adjusted variable
by variable to fit a desired outcome. This value is used directly in `notebooks/normal_distribution_hypothesis_testing.ipynb`'s test conclusions and in the results table
presented in the "Execution of the test" section below.


### Execution of the test

This section documents the normality test executed in
`notebooks/normal_distribution_hypothesis_testing.ipynb` on the same three variables the
"Hypothesis" section above names: **patient age** (bracket midpoint, event grain), **active
beneficiary count per stratum**, and **billed value per claim item**
(`VL_ITEM_EVENTO_INFORMADO`).

#### Test Used

**Shapiro–Wilk** [55], primarily, but `scipy`'s own documentation [56] flags Shapiro–Wilk's
accuracy as unreliable above roughly N = 5,000, and in this project's environment (`scipy` 1.18.0)
calling it directly on a sample that large crashes the Python process outright rather than raising
a catchable error. The notebook's shared `run_normality_test` helper therefore applies
**Shapiro–Wilk for N ≤ 5,000 and the D'Agostino–Pearson K² test [57] for N > 5,000** (both test the
same H0/H1 pair below), and cross-checks every result with the sample-size-independent
**Anderson–Darling** test [58], so no conclusion here rests on a single test's assumptions:

- **H0 (null hypothesis):** the variable follows a normal distribution.
- **H1 (alternative hypothesis):** the variable does not follow a normal distribution.

Of the three variables, only active beneficiary count per stratum (N = 170) is small enough for
Shapiro–Wilk itself; patient age (N = 25,961) and billed value per claim item (N = 25,928) both
use D'Agostino–Pearson for this reason. The decision rule against **α = 0.05** is the same as
stated in "Relation with p-value" above: `p < α` → reject H0, `p ≥ α` → do not reject H0.

#### Code Used

The excerpt below trims the notebook's `run_normality_test` down to the statistical core;
its `print()` diagnostics and the one `FutureWarning` it silences around `scipy.stats.anderson`
are omitted for readability. The full, executable version lives in
`notebooks/normal_distribution_hypothesis_testing.ipynb`; the histogram against the fitted
normal curve shown below is produced by a separate function, `plot_normality_histogram`, in
that same notebook.

```python
def run_normality_test(values, label, alpha=ALPHA, bins=30):
 """Run the normality workflow for one quantitative variable: descriptive stats, a
 mean-vs-median check, and formal test(s) (with a sample-size-independent
 Anderson-Darling cross-check).
 """
 x = pd.Series(values).dropna().to_numpy(dtype=float)
 n = len(x)
 mean, median, std = x.mean(), np.median(x), x.std(ddof=1)
 skewness, kurtosis = stats.skew(x), stats.kurtosis(x)
 mean_median_gap = mean - median
 mean_median_gap_pct = 100 * mean_median_gap / std if std else float("nan")

 # Shapiro-Wilk is the more powerful test for small-to-moderate N, but scipy's documentation
 # flags its accuracy as unreliable above N ~ 5000; the D'Agostino-Pearson K2 test
 # (skewness + kurtosis based) does not share that limitation and is used instead above that
 # threshold.
 if n <= 5000:
 primary_stat, primary_p = stats.shapiro(x)
 primary_name = "Shapiro-Wilk"
 else:
 primary_stat, primary_p = stats.normaltest(x)
 primary_name = "D'Agostino-Pearson K2"

 anderson_result = stats.anderson(x, dist="norm")
 sig_pct = np.array(anderson_result.significance_level)
 idx_5pct = int(np.argmin(np.abs(sig_pct - alpha * 100)))
 anderson_crit_5pct = anderson_result.critical_values[idx_5pct]
 anderson_rejects = anderson_result.statistic > anderson_crit_5pct

 return {
 "label": label, "n": n, "mean": mean, "median": median, "std": std,
 "skewness": skewness, "kurtosis": kurtosis,
 "primary_test": primary_name, "primary_stat": primary_stat, "primary_p": primary_p,
 "anderson_stat": anderson_result.statistic, "anderson_crit_5pct": anderson_crit_5pct,
 }
```

Applied to each variable (Age is aggregated to claim-event grain and mapped from its
`FAIXA_ETARIA` bracket to a numeric midpoint first, since a single claim event can carry more than
one line item):

```python
age_result = run_normality_test(
 age_events["age_midpoint"].dropna(), "Patient age (bracket midpoint, years)"
)
beneficiary_result = run_normality_test(
 beneficiary_links["QT_BENEFICIARIOS_ATIVOS"], "Active beneficiaries per stratum"
)
billed_value_result = run_normality_test(
 claims["VL_ITEM_EVENTO_INFORMADO"], "Billed value per claim item (R$)"
)
```

#### Result Obtained

| Variable | N | Test used | Statistic | p-value | α | Anderson–Darling (cross-check) | Conclusion |
|---|---:|---|---:|---:|---:|---|---|
| Patient age (bracket midpoint) | 25,961 | D'Agostino–Pearson K² | 44.5633 | 2.1048e-10 | 0.05 | statistic 606.08 > critical 0.75 → reject | `p < α` → **Reject H0** - not normally distributed |
| Active beneficiaries per stratum | 170 | Shapiro–Wilk | W = 0.6348 | 6.7710e-19 | 0.05 | statistic 23.11 > critical 0.75 → reject | `p < α` → **Reject H0** - not normally distributed |
| Billed value per claim item | 25,928 | D'Agostino–Pearson K² | 57,576.27 | ≈0.0000e+00 | 0.05 | statistic 8,304.10 > critical 0.75 → reject | `p < α` → **Reject H0** - not normally distributed |

#### Histograms

Each histogram below plots the same aggregation used by the test in "Code Used" above, with a
normal curve fitted to that variable's own mean and standard deviation overlaid for visual
comparison.

![Histogram of patient age (bracket midpoint), with fitted normal curve](../assets/normal_distribution_hypothesis_testing/01_patient_age_histogram.png)

**Patient age.** The histogram is visually closer to bell-shaped than the other two variables,
consistent with its near-zero sample skewness (0.10). It nonetheless supports the test's
rejection of H0 once looked at more carefully: the bars sit at only 12 distinct positions with
empty gaps between them, a spiky, discretized shape a true continuous normal distribution would
not produce. This matches the "Conclusion" explanation above: age's rejection stems from the
bracket-midpoint construction, not from asymmetry.

![Histogram of active beneficiaries per stratum, with fitted normal curve](../assets/normal_distribution_hypothesis_testing/02_active_beneficiaries_histogram.png)

**Active beneficiaries per stratum.** The histogram shows a clear right skew: most strata cluster
at a low beneficiary count, with a long, thin tail extending out to roughly 89,000. This visibly
contradicts the fitted normal curve, which is far too short and too spread out to match the tall,
narrow peak on the left, and directly supports the Shapiro–Wilk rejection of H0 (p = 6.77e-19).

![Histogram of billed value per claim item, with fitted normal curve](../assets/normal_distribution_hypothesis_testing/03_billed_value_histogram.png)

**Billed value per claim item.** The view is limited to the 99th percentile (R$1,040.67); 259 of the 25,928 points fall further right and aren't shown, since on a full linear scale the extreme right skew (sample skewness 20.75) would compress every visible bar into invisibility. Even within this narrowed window, claims are overwhelmingly concentrated near R$0-200 with a sharp drop-off, while the fitted normal curve (built from the full sample's mean of R$174.17 and standard deviation of R$937.69) is nearly flat across the same range, since the true standard deviation is far too large relative to where the data actually clusters. This mismatch between a sharp real spike and an essentially flat theoretical curve is the clearest visual confirmation of non-normality among the three variables, consistent with it having by far the strongest test statistic (D'Agostino-Pearson K² = 57,576.27).

#### Conclusion

For all three variables `p < α = 0.05`, so H0 is rejected in every case: none of the three is normally distributed.

- Patient age (bracket midpoint): D'Agostino–Pearson K² = 44.5633, p = 2.1048e-10, reject H0.
- Active beneficiaries per stratum: Shapiro–Wilk W = 0.6348, p = 6.7710e-19, reject H0.
- Billed value per claim item: D'Agostino–Pearson K² = 57,576.27, p ≈ 0, reject H0.

Each rejection is confirmed independently by the Anderson–Darling cross-check, whose statistic exceeds its 5% critical value for all three variables (606.08, 23.11 and 8,304.10 against critical values of ≈0.75). No conclusion here rests on a single test's assumptions, or on the large-sample approximation that Shapiro–Wilk itself could not have supported at these sample sizes.

The mechanism differs by variable. Billed value per claim item is driven by extreme right skew (sample skewness 20.75, mean R$174.17 vs. median R$81.23), and active beneficiaries per stratum by more moderate right skew (skewness 2.36, mean ≈ 11,848 vs. median ≈ 4,054); both are genuinely asymmetric quantities. Patient age is different: its sample skewness is near zero (0.10), so it rejects normality not through asymmetry but because the bracket-midpoint approximation collapses every event onto only 12 distinct values, a discreteness no continuous normal curve predicts. Age's rejection is thus partly an artifact of how the variable had to be constructed from `FAIXA_ETARIA`, not evidence that patient age is inherently non-normal in the underlying population.

The three variables were chosen to span structurally different quantities on purpose: a discretized demographic attribute, a bounded-below count aggregated over strata, and an unbounded right-skewed monetary value, precisely because they could plausibly have behaved differently under a normality test. All three rejected H0 anyway. That uniform outcome comes from actually running the test rather than assuming its answer; substituting a worse-fitting variable to produce a "do not reject" row would have made this section less honest, not more complete.

None of these `p < 0.05` results proves the variables' true distributions are non-normal beyond doubt. Each is statistically significant evidence against normality within this sample, consistent with the "Relation with p-value" section above. Two of the three variables carry N in the tens of thousands, where even practically minor departures from normality reach significance, so the size of each p-value should not be read as the size of the departure (the skewness and mean-vs-median figures above describe that); the p-values only answer whether the departure is attributable to sampling variation.

Because no variable in the trio satisfies the symmetry assumption Standard (Z-score) scaling relies on, the scaling decision that follows is now backed by direct test results rather than by analogy: Robust Scaling (median/IQR-based), with `log1p` applied first to the heavily-tailed monetary column. This is developed in the "Scaling" section below.

### Scaling

#### Type of escalation (before testing)

Robust Scaling (median/IQR-based, e.g. scikit-learn's `RobustScaler` [27]), applied per numeric variable rather than a single shared scaler; `log1p` is applied before scaling to the most heavily-tailed monetary column. Standard (Z-score) scaling is not selected.

**Justification.** `VL_ITEM_EVENTO_INFORMADO` (billed value per claim item) is already characterized as strongly right-skewed by two independent analyses on this project's own data: `3_data_exploration.ipynb` §3 reports a sample skewness of 20.75 with a maximum ≈303× the 75th percentile, and `4_data_preprocessing.ipynb` §4.2 scores this column (post-`log1p`) against an explicit symmetry rule (`|skewness| ≤ 0.5` and IQR-outlier share `≤ 1%`) and routes it to `RobustScaler` rather than `StandardScaler`. Standard scaling centers on the mean and divides by the standard deviation, both of which a small number of extreme high-cost claims would dominate; robust scaling (median and IQR) is unaffected by that kind of outlier.

The same symmetry rule, applied to every other continuous numeric column already available (`QT_ITEM_EVENTO_INFORMADO`, `VL_ITEM_EVENTO_INFORMADO`, `VL_ITEM_PAGO_FORNECEDOR`, `VL_TOTAL_REMUNERACAO` in `4_data_preprocessing.ipynb` §4.2), produced the same answer: none qualify for `StandardScaler`, all four route to `RobustScaler`. Active beneficiary count per stratum (`QT_BENEFICIARIOS_ATIVOS`) and patient age (the `FAIXA_ETARIA` bracket midpoint) are structurally similar, a non-negative count and a variable bounded below by zero, and counts in particular tend to concentrate unevenly across strata. Neither is the kind of variable a normal distribution describes well, so Robust Scaling is the safer default for them too, pending their own test execution.

The choice also fits the business requirement without depending on a specific model family: the leading candidate (Random Forest, per `5_hypotheses.ipynb`) is scale-invariant, so no scaling choice is strictly required for it, but the regression baseline and Decision Tree comparison are both sensitive to the outlier-driven distortion Standard Scaling would introduce. Robust Scaling keeps the preprocessing pipeline valid for every candidate model family under comparison, not just the leading one.

This section selects the escalation type only; scaler parameters (e.g. the quantile range per column) are implementation decisions for a later task, already partly demonstrated as a pattern in `4_data_preprocessing.ipynb` but not finalized here.

#### Type of escalation (after testing)

The normality test has now actually been executed on all three variables (see "Execution of the test"). The selection is unchanged, Robust Scaling, applied per numeric variable, `log1p` before scaling the monetary column, Standard scaling not selected, but it is now backed by direct test results rather than by analogy.

**Justification.** Age (bracket midpoint, N = 25,961) rejects H0 with D'Agostino–Pearson K² = 44.5633, p = 2.10e-10, and active beneficiary count (N = 170) rejects H0 with Shapiro–Wilk W = 0.6348, p = 6.77e-19, both well below α = 0.05 and both cross-checked by Anderson–Darling. Billed value per claim item (N = 25,928) is confirmed the same way: D'Agostino–Pearson K² rejects H0 (statistic = 57,576.27, p ≈ 0.0000e+00), cross-checked by Anderson–Darling (statistic = 8,304.10, above its 5% critical value). None of the three variables is normally distributed.

Combined with the four continuous columns `4_data_preprocessing.ipynb` §4.2 already routed to `RobustScaler` (`QT_ITEM_EVENTO_INFORMADO`, `VL_ITEM_EVENTO_INFORMADO`, `VL_ITEM_PAGO_FORNECEDOR`, `VL_TOTAL_REMUNERACAO`), every quantitative variable this project has examined for normality or symmetry, six columns across the two analyses, fails to support `StandardScaler`. As before testing, this also keeps the preprocessing pipeline valid for the regression baseline and Decision Tree comparison, not just the scale-invariant Random Forest candidate.

This section confirms the escalation type only; scaler parameters remain an implementation decision for a later task, not finalized here.

#### Escalation Equation

This section writes out the two classical feature-scaling equations, with the actual constants
computed from this project's own data substituted in, for each of the three variables tested for
normality above, matching the corresponding cells in
`notebooks/normal_distribution_hypothesis_testing.ipynb`'s "Escalation Equation" section. Both
equations are shown for every variable, for completeness; the project's actual selected scaling
method remains **Robust Scaling** (median/IQR-based, see "Type of escalation (after testing)"
above), chosen precisely because all three variables reject the normality assumption
Standardization implicitly relies on, and because Normalization is highly sensitive to the extreme
outliers already documented for these columns (most severely for billed value per claim item).
Constants below are computed on the raw variables, before the `log1p` transform
`4_data_preprocessing.ipynb` §4 additionally applies to billed value per claim item ahead of
scaling.

**Normalization (Min-Max Scaling).** For a value `X`, with the variable's observed minimum `min`
and maximum `max`:

`X' = (X − min) / (max − min)`

**Standardization (Z-score Scaling).** For a value `X`, with the variable's mean `μ` and
**population** standard deviation `σ` (`ddof = 0`, dividing by `N` rather than `N − 1`):

`X' = (X − μ) / σ`

**1. Patient age (bracket midpoint, years).** N = 25,961; min = 0.5; max = 85.0; μ = 47.5741;
σ = 14.0341

- Normalization: `X' = (X − 0.5) / 84.5`
- Standardization: `X' = (X − 47.5741) / 14.0341`

**2. Active beneficiaries per stratum.** N = 170; min = 1; max = 88,867; μ = 11,847.8235;
σ = 18,508.9009

- Normalization: `X' = (X − 1) / 88,866`
- Standardization: `X' = (X − 11,847.8235) / 18,508.9009`

**3. Billed value per claim item (R$).** N = 25,928; min = 0.0; max = 43,186.0; μ = 174.1731;
σ = 937.6767

- Normalization: `X' = (X − 0) / 43,186 = X / 43,186`
- Standardization: `X' = (X − 174.1731) / 937.6767`

Mean and σ are rounded to 4 decimal places above; the notebook cell that computes them holds full
floating-point precision, and every value here is reproducible directly from
`data/interim/breast_cancer_north_202507.csv` and `data/interim/beneficiary_links_north_202507.csv`.

#### Histograms after scaling

The equations above are stated but not yet applied. This section applies them and compares the result against the pre-scaling histograms recorded under "Histograms" earlier, so the before/after comparison can be made directly. Every figure is produced by the "Histograms after scaling" section of `notebooks/normal_distribution_hypothesis_testing.ipynb`, from the same two interim CSVs used throughout, so the images and the commentary below cannot drift apart from the code.

Each figure shows the same variable three ways, over the same observations and bin count: the original unscaled column, the same column after Normalization (Min-Max), and after Standardization (Z-score) using the population σ (`ddof = 0`) stated in the equations above. A normal curve fitted to each panel's own mean and population standard deviation (the same σ the transform uses) is overlaid in red, so the curve, the axis, and the equations above all rest on one definition of σ, and the degree of misfit is comparable before and after. This differs from the pre-scaling histograms earlier in this section, which fit their curve with the sample standard deviation (`ddof = 1`); the two agree to three significant figures for patient age and billed value, and differ in the fourth for active beneficiaries per stratum, where N = 170 makes Bessel's correction material.

Both formulas are affine transformations (`X' = aX + b` with `a > 0`): they shift and rescale the horizontal axis but cannot reorder observations, so they cannot change the distribution's shape, its skewness, modality, or the relative height of its bars. The figures below confirm this, and the skewness table at the end of this subsection states it numerically.

![Patient age before and after scaling: original, Min-Max normalized, and Z-score standardized histograms](../assets/normal_distribution_hypothesis_testing/04_patient_age_histogram_scaled.png)

**Patient age (bracket midpoint).** The shape is preserved exactly against `01_patient_age_histogram.png`: all twelve isolated spikes survive in the same left-to-right order and at the same relative heights, the empty gaps between them remain, and skewness is unchanged at 0.1010 in all three panels. Only the horizontal axis differs: roughly 0.5–85 years originally, exactly 0–1 after normalization, centered on 0 and spanning about −3.35 to +2.67 after standardization. That standardized range is slightly asymmetric because the lowest bracket midpoint (0.5 years) sits further below the mean in standard-deviation units than the highest (85 years) sits above it. The vertical axis changes too, only because a density histogram must integrate to 1 over a narrower axis, making the bars proportionally taller. The discreteness that caused this variable to reject H0 is fully intact after scaling: the fitted normal curve misfits the spiky bars the same way in all three panels.

![Active beneficiaries per stratum before and after scaling: original, Min-Max normalized, and Z-score standardized histograms](../assets/normal_distribution_hypothesis_testing/05_active_beneficiaries_histogram_scaled.png)

**Active beneficiaries per stratum.** The right skew is preserved unchanged against `02_active_beneficiaries_histogram.png`: the tall concentration in the leftmost bin, the rapid decay, and the sparse isolated bars far out in the tail all appear identically, the distribution stays unimodal with its mode in the first bin, and skewness holds at 2.3564 in every panel. The axis changes are again the only difference: 1 to 88,867 beneficiaries originally, exactly 0–1 after normalization, about −0.64 to +4.16 after standardization. Under normalization the data does not spread across the available range: the median stratum lands at just 0.0456, so half the strata are compressed into the leftmost 5% of the axis. Under standardization the range is markedly lopsided, because a count bounded below by 1 cannot fall more than 0.64 standard deviations below its mean while the largest stratum reaches 4.16 above it, where a genuinely normal variable would extend to roughly ±3 on both sides. That asymmetry is only readable after standardization, and it reinforces the scaler choice above: the mean and standard deviation Z-score scaling divides by are themselves inflated by the same long tail median/IQR-based Robust Scaling ignores.

![Billed value per claim item before and after scaling: original, Min-Max normalized, and Z-score standardized histograms](../assets/normal_distribution_hypothesis_testing/06_billed_value_histogram_scaled.png)

**Billed value per claim item.** The extreme right skew is preserved exactly against `03_billed_value_histogram.png`: skewness remains 20.7490 in all three panels, and the sharp concentration of claims just above zero, the abrupt drop-off, and the near-flat fitted normal curve are visually indistinguishable between the original and scaled views. As in the pre-scaling figure the view is limited to the 99th percentile (R$1,040.67, with 259 of 25,928 points beyond it); the same excluded observations are dropped from all three panels, and all statistics are computed on the full column. The axis is where this variable is most informative: originally it runs 0 to R$43,186; after normalization it runs exactly 0–1, but the visible p99 window ends at just 0.0241, meaning 99% of all claim items are squeezed into the first ~2.4% of the 0–1 range, because the single R$43,186 maximum defines the entire upper bound. After standardization it spans −0.19 to +45.87: a R$0.00 claim is only 0.19 standard deviations below a mean the tail has dragged upward, while the maximum sits nearly 46 standard deviations above it, a value effectively impossible under a true normal distribution. Both scaled views preserve the shape faithfully while demonstrating why neither formula is adopted here: normalization concentrates almost the whole dataset into a sliver of its output range, and standardization produces Z-scores far outside any range a normal assumption would justify. Both failure modes trace to the mean, standard deviation, and maximum being dominated by a handful of extreme claims, the exact quantities Robust Scaling replaces with the median and IQR.

**Shape preservation, stated numerically.** Skewness is the summary statistic that would move first
if a transformation altered a distribution's shape. It does not move for any variable under either
formula:

| Variable | Original (unscaled) | Normalized (Min-Max) | Standardized (Z-score) |
|---|---:|---:|---:|
| Patient age (bracket midpoint) | 0.1009920983 | 0.1009920983 | 0.1009920983 |
| Active beneficiaries per stratum | 2.3564264405 | 2.3564264405 | 2.3564264405 |
| Billed value per claim item | 20.7489674549 | 20.7489674549 | 20.7489674549 |

The largest difference between any two panels of the same variable is 7.11 × 10⁻¹⁵, i.e.
floating-point rounding noise rather than a real change. The corresponding axis ranges are:

| Variable | Original range | Normalized range | Standardized range |
|---|---|---|---|
| Patient age (bracket midpoint, years) | 0.5 – 85 | 0 – 1 | −3.3543 – +2.6668 |
| Active beneficiaries per stratum | 1 – 88,867 | 0 – 1 | −0.6401 – +4.1612 |
| Billed value per claim item (R$) | 0 – 43,186 | 0 – 1 | −0.1858 – +45.8706 |

##### Why the scaled histograms look the same as the originals

The resemblance between each pair of before/after histograms is not a coincidence, an artifact of
the plotting settings, or a sign that the scaling failed to apply. It is a mathematical guarantee of
the two formulas themselves, and it holds for any dataset, not just this one. Three properties
explain it.

**1. Both formulas are affine transformations with a positive multiplier.** Each equation can be
rewritten in the form `X' = aX + b` with `a > 0`:

| Formula | As written | In `aX + b` form | Multiplier `a` |
|---|---|---|---|
| Normalization (Min-Max) | `X' = (X − min) / (max − min)` | `a = 1 / (max − min)`, `b = −min / (max − min)` | `1 / (max − min)` |
| Standardization (Z-score) | `X' = (X − μ) / σ` | `a = 1 / σ`, `b = −μ / σ` | `1 / σ` |

Because `max > min` and `σ > 0` for all three variables, `a` is strictly positive in every case.
Multiplying by a positive number stretches or compresses the axis and adding `b` slides it
sideways; neither operation can bend it. A histogram is a picture of how observations are spaced
along that axis, so a uniform stretch-and-slide changes the axis labels and nothing else.

**2. The transformation is strictly increasing, so no observation can overtake another.** If
`X₁ < X₂` then `aX₁ + b < aX₂ + b` whenever `a > 0`. Every observation therefore keeps its rank,
the sort order of the column is untouched, and every percentile maps through the identical formula:
the median of the scaled column is exactly the scaled median of the original. Patient age
demonstrates this directly: the raw median of 44.5 years becomes `(44.5 − 0.5) / 84.5 = 0.5207`
after normalization and `(44.5 − 47.5741) / 14.0341 = −0.2190` after standardization, which are
precisely the median values reported for those panels. Since the bins in each panel span that
panel's own range, the *k*-th bin before scaling and the *k*-th bin after scaling contain the same
observations, so the bars must have the same heights relative to one another. Shape, skewness,
modality, the position of the peak, the length of the tail, is entirely a statement about relative
spacing and ordering, and both survive untouched.

**3. Skewness is a *standardized* moment, so the multiplier cancels out.** Sample skewness is
defined as the third central moment divided by the cube of the standard deviation:

`γ = E[(X − μ)³] / σ³`

Under `X' = aX + b`, the numerator scales by `a³` and the denominator scales by `a³` as well, so
the ratio is unchanged: `γ(X') = a³·E[(X − μ)³] / (a³·σ³) = γ(X)`. This is why the skewness column
in the table above is identical to ten decimal places for every variable, and why the only
discrepancy (about 7 × 10⁻¹⁵) is floating-point rounding rather than any real movement. The same
cancellation applies to kurtosis and to every other standardized moment, which is what "shape" is
measured by.

**What does change, and why it is only cosmetic.** Two things differ visibly between panels, both consequences of the axis change rather than of the data: the x-axis range (the intended effect of scaling, 0–1 under Normalization, centered on 0 with unit standard deviation under Standardization), and the y-axis density values, which move in the opposite direction. These histograms are density-normalized, so the bars must enclose a total area of 1; compressing the axis by a factor `a` multiplies every bar's height by `1 / a` to keep that area fixed. Patient age illustrates the arithmetic exactly: its tallest bar has a density of 0.120755 on the original axis; multiplying by `max − min = 84.5` gives 10.203767, the peak in the normalized panel, and multiplying by `σ = 14.0341` gives 1.694685, the peak in the standardized panel, both matching the plotted figures to six decimal places. The bars are taller, but the ratios between them, which is what the eye reads as shape, are unchanged.

This matters for the deliverable because the similarity confirms the transformation was applied correctly: a scaled histogram with a different shape would have indicated a bug, a mis-specified constant, or a formula applied to the wrong column. It also makes the substantive point that scaling and normality are independent: scaling changes the units a variable is expressed in, not how it is distributed. None of the three variables became any closer to normal, which is why the non-normality established earlier in this section still stands after scaling, and why a shape-changing (non-affine) transformation such as `log1p`, not of the form `aX + b` and therefore able to alter skewness, is the tool `4_data_preprocessing.ipynb` §4 actually uses on billed value per claim item to compress its tail.

### Descriptive statistics for the scaling equations

The two standard scaling formulas need two different sets of inputs, and this section records both
up front so neither has to be recalculated later: **min–max normalization** needs the maximum and
minimum of each variable, and **Z-score standardization** needs the mean and the standard
deviation. All values below are computed over the **full dataset**, at the same grain each
variable is tested at in "Execution of the test" above, not over a sample.

**These are not the parameters the scaler this project selected will actually use.** The escalation
type chosen above is **Robust Scaling**, which centers each variable on its **median** and divides
by its **interquartile range**, deliberately avoiding the mean and standard deviation, because
both are distorted by the heavy right tails documented throughout this section. The four statistics
below are therefore recorded for two reasons: the task requires the inputs to the normalization and
standardization equations to be stated explicitly, and having them alongside the distribution
evidence makes the case for preferring a robust alternative concrete rather than asserted. They
should not be read as a commitment to apply min–max or Z-score scaling.

| Variable | N | Maximum | Minimum | Mean | Population standard deviation |
|---|---:|---:|---:|---:|---:|
| Patient age (bracket midpoint, years) | 25,961 | 85.00 | 0.50 | 47.5741 | 14.0341 |
| Active beneficiaries per stratum | 170 | 88,867 | 1 | 11,847.8235 | 18,508.9009 |
| Billed value per claim item (R$) | 25,928 | 43,186.00 | 0.00 | 174.1731 | 937.6767 |

**Population, not sample, standard deviation.** Every figure in the last column is the *population*
standard deviation (dividing by *N*, i.e. `numpy`'s default `ddof=0`), not the sample standard
deviation (dividing by *N* − 1, Bessel's correction, which is `pandas`' default `ddof=1`). The two
differ as follows:

| Variable | Population (`ddof=0`) | Sample (`ddof=1`) | Difference |
|---|---:|---:|---:|
| Patient age (bracket midpoint, years) | 14.0341 | 14.0344 | 0.0003 |
| Active beneficiaries per stratum | 18,508.9009 | 18,563.5802 | 54.6793 |
| Billed value per claim item (R$) | 937.6767 | 937.6948 | 0.0181 |

The distinction is numerically negligible for the two variables with *N* in the tens of thousands,
where Bessel's correction changes the divisor by less than 0.004%. It is **not** negligible for
active beneficiaries per stratum: at *N* = 170 the correction moves the standard deviation by
roughly 55 beneficiary links. That variable is the reason this criterion is worth stating
explicitly rather than assuming the two are interchangeable.

**Three notes on reading these values.**

1. **The minimum billed value of R$ 0.00 is an observed value, distinct from a missing one.** The
 dataset contains line items whose recorded `VL_ITEM_EVENTO_INFORMADO` is exactly zero; rows
 where that column is *missing* are excluded from the *N* = 25,928 above, per Section 4.2.1's
 finding that the item-level columns share 1,234 structurally missing rows. The distinction
 matters at the scaling stage: min–max normalization maps an observed zero to exactly 0, which
 is the correct treatment for a recorded value, whereas a missing value would have to be handled
 separately rather than scaled. What a zero billed value *means* in the ANS billing model,
 a genuinely zero-cost procedure, an amount reported at event level rather than per line item,
 or a reporting artifact, has **not** been independently validated by this project, so nothing
 beyond "this is a recorded zero, not an absent value" should be inferred from it here.

2. **The maximum and minimum for patient age are bracket midpoints, not observed ages.** 85.00 is
 the midpoint assigned to `80 anos ou mais` and 0.50 the midpoint assigned to `Menos de 1 ano`;
 neither is an age any patient was actually recorded as having. Min–max normalizing this
 variable therefore normalizes the *midpoint scale*, not a true age range, and the resulting
 0–1 values inherit the same discreteness (only 12 distinct levels) that caused this variable to
 reject normality in "Execution of the test" above. Any downstream reading of a normalized age
 value should be treated as a position on the bracket scale rather than a rescaled true age.

3. **For active beneficiaries per stratum the standard deviation exceeds the mean** (18,508.9009
 against 11,847.8235), giving a coefficient of variation above 1. This is consistent with the
 right skew already reported for this variable (skewness 2.36, mean ≈ 11,848 vs.
 median ≈ 4,054): a small number of very large strata sit alongside many small ones. It also
 directly reinforces the Robust Scaling choice recorded above: a mean and standard deviation
 that are this strongly influenced by the upper tail are exactly the statistics Z-score
 standardization would rely on, and exactly the ones median/IQR-based scaling avoids.

### Quantitative variables - first 10 records of the original (unscaled) dataset

This section lists the first 10 records of the three quantitative variables used in the normality and scaling analysis above. Those three variables live at two different grains in two different source files: `age_midpoint` and `VL_ITEM_EVENTO_INFORMADO` both come from `breast_cancer_north_202507.csv` at event grain, one row per claim event, joined by `ID_EVENTO_ATENCAO_SAUDE`, while `QT_BENEFICIARIOS_ATIVOS` comes from `beneficiary_links_north_202507.csv` at stratum grain, one row per state × sex × age-bracket combination. The two files share no join key. Combining all three columns into one table by row position would mix two unrelated grains under a single index, and a feature matrix has to keep one consistent observational grain per table. The two grains are shown as two separate tables below instead.

**Table A - event grain.** The first 10 claim events with both a valid `FAIXA_ETARIA` bracket and a non-null `VL_ITEM_EVENTO_INFORMADO`, deduplicated to one row per `ID_EVENTO_ATENCAO_SAUDE` (first line item kept per event). `age_midpoint` is the midpoint of the event's age bracket, from the same `AGE_BRACKET_MIDPOINT` mapping used throughout this section. 24,830 of the claims table's events have both values present; the other two columns of the table are read directly off the same 10 events, so no positional trick is needed.

| # | ID_EVENTO_ATENCAO_SAUDE | age_midpoint (anos) | VL_ITEM_EVENTO_INFORMADO (R$) |
|---:|---:|---:|---:|
| 0 | 6758574643 | 54,5 | R$ 110,15 |
| 1 | 6758590543 | 44,5 | R$ 178,64 |
| 2 | 6758634877 | 44,5 | R$ 110,15 |
| 3 | 6758634889 | 64,5 | R$ 110,15 |
| 4 | 6758852146 | 64,5 | R$ 156,20 |
| 5 | 6759683954 | 54,5 | R$ 72,16 |
| 6 | 6759723480 | 54,5 | R$ 167,04 |
| 7 | 6759777631 | 54,5 | R$ 154,00 |
| 8 | 6759778383 | 44,5 | R$ 99,00 |
| 9 | 6759948142 | 74,5 | R$ 156,20 |

**Table B - stratum grain.** The first 10 rows of `beneficiary_links_north_202507.csv` (170 rows total), each one state × sex × age-bracket stratum's active beneficiary count.

| # | SG_UF | SEXO | FAIXA_ETARIA | QT_BENEFICIARIOS_ATIVOS |
|---:|---|---|---|---:|
| 0 | AC | Feminino | 1 a 4 anos | 1.096 |
| 1 | AC | Feminino | 10 a 14 anos | 1.564 |
| 2 | AC | Feminino | 15 a 19 anos | 1.374 |
| 3 | AC | Feminino | 20 a 29 anos | 3.074 |
| 4 | AC | Feminino | 30 a 39 anos | 4.475 |
| 5 | AC | Feminino | 40 a 49 anos | 4.346 |
| 6 | AC | Feminino | 5 a 9 anos | 1.995 |
| 7 | AC | Feminino | 50 a 59 anos | 2.791 |
| 8 | AC | Feminino | 60 a 69 anos | 2.287 |
| 9 | AC | Feminino | 70 a 79 anos | 1.502 |

**Formatting.** `age_midpoint` uses one decimal place (bracket-midpoint precision, not an observed measurement). `VL_ITEM_EVENTO_INFORMADO` uses two decimal places in Brazilian reais. `QT_BENEFICIARIOS_ATIVOS` is an integer with a thousands separator, since it counts people. Comma as decimal separator and dot as thousands separator follow Brazilian convention throughout, consistent with the rest of this documentation and with where the partner and the ANS data are based.

These two tables are the **before** reference for the scaled version of the same 20 records, produced in the next sub-section.

### Quantitative variables - first 10 records of the scaled dataset

This sub-section is the **after** counterpart of Tables A and B above: the same 10+10 records, with each raw value replaced by its Min-Max Normalization, Z-Score Standardization, and Robust Scaling result. The constants (minimum, maximum, mean, population standard deviation, median, interquartile range) are the same full-dataset values recorded in "Descriptive statistics for the scaling equations" above, and the same grain split applies, since scaling a variable does not change what grain it lives at.

> **Caveat for `VL_ITEM_EVENTO_INFORMADO` and Robust Scaling.** The preprocessing pipeline (`4_data_preprocessing.ipynb` §4) does not apply Robust Scaling directly to the raw billed value: it first applies a `log1p` transformation, and only then runs the scaler. The actual sequence that reaches the model is `RobustScaler(log1p(VL_ITEM_EVENTO_INFORMADO))`, not `RobustScaler(VL_ITEM_EVENTO_INFORMADO)`. The Robust Scaling column below shows the latter, Robust Scaling applied to the raw value without the preceding `log1p`, to keep a direct one-to-one comparison against Table A. A reader who needs the values that actually feed the model must apply `log1p` to the raw values first, and only then re-scale; the median and IQR used here are computed on the raw distribution, not the `log1p`-transformed one.

**Table A′ - event grain, scaled.**

| # | ID_EVENTO_ATENCAO_SAUDE | age -- norm | age -- zscore | age -- robust | billed -- norm | billed -- zscore | billed -- robust |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6758574643 | 0,6391 | 0,4935 | 0,5000 | 0,0026 | -0,0683 | 0,3754 |
| 1 | 6758590543 | 0,5207 | -0,2190 | 0,0000 | 0,0041 | 0,0048 | 1,2646 |
| 2 | 6758634877 | 0,5207 | -0,2190 | 0,0000 | 0,0026 | -0,0683 | 0,3754 |
| 3 | 6758634889 | 0,7574 | 1,2061 | 1,0000 | 0,0026 | -0,0683 | 0,3754 |
| 4 | 6758852146 | 0,7574 | 1,2061 | 1,0000 | 0,0036 | -0,0192 | 0,9733 |
| 5 | 6759683954 | 0,6391 | 0,4935 | 0,5000 | 0,0017 | -0,1088 | -0,1177 |
| 6 | 6759723480 | 0,6391 | 0,4935 | 0,5000 | 0,0039 | -0,0076 | 1,1140 |
| 7 | 6759777631 | 0,6391 | 0,4935 | 0,5000 | 0,0036 | -0,0215 | 0,9447 |
| 8 | 6759778383 | 0,5207 | -0,2190 | 0,0000 | 0,0023 | -0,0802 | 0,2307 |
| 9 | 6759948142 | 0,8757 | 1,9186 | 1,5000 | 0,0036 | -0,0192 | 0,9733 |

**Table B′ - stratum grain, scaled.**

| # | SG_UF | SEXO | FAIXA_ETARIA | norm | zscore | robust |
|---:|---|---|---|---:|---:|---:|
| 0 | AC | Feminino | 1 a 4 anos | 0,0123 | -0,5809 | -0,2732 |
| 1 | AC | Feminino | 10 a 14 anos | 0,0176 | -0,5556 | -0,2300 |
| 2 | AC | Feminino | 15 a 19 anos | 0,0155 | -0,5659 | -0,2475 |
| 3 | AC | Feminino | 20 a 29 anos | 0,0346 | -0,4740 | -0,0905 |
| 4 | AC | Feminino | 30 a 39 anos | 0,0503 | -0,3983 | 0,0389 |
| 5 | AC | Feminino | 40 a 49 anos | 0,0489 | -0,4053 | 0,0270 |
| 6 | AC | Feminino | 5 a 9 anos | 0,0224 | -0,5323 | -0,1902 |
| 7 | AC | Feminino | 50 a 59 anos | 0,0314 | -0,4893 | -0,1166 |
| 8 | AC | Feminino | 60 a 69 anos | 0,0257 | -0,5166 | -0,1632 |
| 9 | AC | Feminino | 70 a 79 anos | 0,0169 | -0,5590 | -0,2357 |

**Reading the tables.** Row 9 of Table A′ is the largest age value among these 10 events (74,5, not the global maximum of 85,0, which does not appear in the first 10 events with both columns present), so its scaled values sit above the others in the age columns without being pinned to exactly 1,0000/the norm ceiling. The billed-value columns are not dominated by the global maximum (R$ 43.186,00) either, since that value does not appear in these first 10 events; every Robust Scaling value here stays within roughly ±1,3 IQR-units of the median, while a Z-Score column computed the same way would compress those same values closer to 0 because `VL_ITEM_EVENTO_INFORMADO`'s population standard deviation is inflated by the right tail this section's Robust Scaling choice was made to avoid. Table B′ shows every stratum in this sample well below the population mean (all Z-scores negative), consistent with `QT_BENEFICIARIOS_ATIVOS`'s own right skew: a handful of large strata pull the mean well above the median, so ten strata drawn from the start of the file land below it.

**Formatting.** Each scaled value uses four decimal places, the precision needed to verify a formula by hand without rounding ambiguity. Brazilian number conventions apply throughout, as in Tables A and B.
