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

<div align="center">
  <strong>Image 1 — SWOT Analysis</strong><br><em>Source: Victória Santos.</em>
</div>
<div align="center">
  <img src="../assets/swot-analysis.png">
</div>

#### Strengths:
 &emsp;  With regard to the strengths identified, Brazil stands out as one of Daiichi Sankyo's three largest markets globally. Since 2022, oncology has been the company's main growth driver in the country, helping the Brazilian subsidiary reach R$2.1 billion in revenue, supported by a diversified portfolio spanning cardiology, psychiatry, and oncology [1]. These figures reflect the strength of the company's position in Brazil and its broader influence within the pharmaceutical market. To reinforce this position, Daiichi Sankyo has invested R$420 million to expand local manufacturing, with the goal of doubling revenue to R$1.8 billion within five years, an investment that also increases the company's production capacity [2]. Another key strength is the company's strong local R&D commitment, which generates Brazil-specific clinical data to support regulatory approvals and reinforces its institutional reputation in the market [3].

#### Weaknesses:
 &emsp;  On the other hand, weaknesses were also identified. Brazil represents only between 2.5% and 3% of Daiichi Sankyo's global sales [2], showing that the country holds a relatively low market share within the company's global portfolio. This limits the operation's ability to benefit from broader economies of scale and may reduce its strategic priority relative to larger markets. Additionally, the company shows a heavy reliance on the private segment rather than on guaranteed public-system revenue, representing a structural weakness since most of the company's Brazilian revenue depends on private insurers and hospitals, while sales to Brazil's public health system (SUS) currently account for only about 10% of activity [2]. Furthermore, there is limited visibility into patient demand from non-vertically-integrated health insurance operators, restricting accurate market sizing within the private segment and limiting the company's ability to reach this segment as effectively as it could [4].


#### Opportunities:
 &emsp;  Turning to the external factors Daiichi Sankyo should take into account, starting with opportunities, one significant opportunity is the substantial unmet oncology demand in Brazil, as breast cancer alone affects more than 66,000 women in the country [5]. Additionally, the company's plans to expand distribution across Latin America from its Brazilian manufacturing base, as well as to incorporate Daiichi Sankyo medicines into SUS [2], represent further opportunities that could help the company grow, gain greater market share, meet existing demand, and expand its geographical reach. Furthermore, the company's two established global alliances, with AstraZeneca and MSD, may enable upcoming oncology product launches in Brazil [2], allowing it to serve customers more efficiently and further diversify its portfolio.

#### Threats:
 &emsp;  Finally, competing pharmaceutical companies such as Roche, a global leader in oncology, represent a major threat to Daiichi Sankyo by directly competing for the same patient base [6]. Another threat is that a major hospital network in Brazil, which is a large purchaser of Daiichi Sankyo's antibody-drug Enhertu, is currently facing a financial crisis that has stalled treatments and purchases, potentially affecting patient access and complicating demand forecasting [7]. In addition, the yen has weakened against the dollar and the euro, inflating costs and posing further financial challenges in the future [7]. Lastly, the 2026 Brazilian elections may introduce further uncertainty, as there is concern that new political pressure on health insurance plans could extend to the regulation of hospitals, clinics, medicines, and medical devices [2].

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
##### Persona 1: Data Analyst

![Value Proposition Canvas: Persona 1](../assets/ValuePropositionCanvas-Persona1.png)

Lucas Moreira is a 32-year-old Senior Commercial Data Analyst working within a partner pharmaceutical company (Daiichi Sankyo), where he serves as the operational data steward between technical developers and business stakeholders. With a bachelor’s degree in Statistics and an MBA in Business Intelligence, his role in the company is to evaluate incoming structured ANS datasets (beneficiary counts, TISS, TUSS), review output metrics from classical Machine Learning models (e.g., regression coefficients, tree feature importance, error margins, RMSE), prepare integrated dashboard views and summary tables for Product Managers and Market Access Teams, and validate operator classification rules to confirm whether an operator is non-vertically or vertically integrated. In other words, Lucas is the persona who takes raw datasets and turns them into validated, defensible insights that leadership can act on.
His main pains and frustrations come from dealing with incomplete or inconsistent third-party datasets, which forces him into hours of manual rework reformatting Excel and CSV spreadsheets. On the other hand, he struggles with pressure from non-technical commercial leaders who want exact point predictions and fail to understand confidence intervals and baseline regression variance—meaning he constantly has to defend statistical subtlety to an audience that demands certainty. His main goal is to automate parts of data validation while preserving and strengthening his ability to explain why the model produced a given result.
This is where our predictive model comes in: it cuts down manual data-wrangling with automated checks and standardized tables, giving him a clear audit trail to back up every number when a commercial leader asks why a specific non-vertical operator received a particular demand score. By generating regional demand forecasts for medications, treatments, and healthcare technologies using interpretable classical ML approaches (such as regression and decision trees), the solution directly addresses his biggest pain points.
In short, the biggest gain creator and problem solver for Lucas is that our predictive model reviews automated tabular pipeline outputs from Decision Tree/Regression models, verifying accuracy before releasing validated demand rankings to commercial teams. This replaces his previous workflow of manually calculating static demand estimates in large spreadsheets using basic historical averages, which led to high error rates and slow turnarounds. This gives Lucas the interpretability and traceability he needs to do his job with confidence in front of stakeholders who do not think in statistical terms. 

##### Persona 2: Project Manager

![Value Proposition Canvas: Persona 2](../assets/ValuePropositionCanvas-Persona2.png)

Camila Nakamura is a 41-year-old Product Manager at Daiichi Sankyo with a bachelor’s degree in Pharmacology and an MBA in Healthcare Management. She spent 8 years in Pharma Market Access at the company, most recently as a strategy lead for treatment access expansion and resource allocation, focusing on the intersection of commercial strategy and health economics (such as cost-effectiveness, ANS supplementary health dynamics, operator typologies, and market tendencies). As the strategic owner in the AI/ML value chain, her job is to take demand estimates and turn them into commercial market access strategies that leadership can greenlight, evaluate non-vertical operator demand forecasts to prioritize market entry and place specialized technologies (specifically in Oncology and Cardiology), assess cost-effectiveness and opportunity scores to allocate commercial budgets across Brazilian regions, and act as the bridge between business outcomes, executive budget approvals, and field implementation.
Her main pain stems from a lack of market visibility because non-vertically integrated health plans do not come with the same clear allocation data that vertical networks do, leaving blind spots in her commercial planning. Furthermore, she suffers from constantly having to explain model assumptions to non-technical executives comparing different underlying demands, alongside the fear of misallocating expensive pharmaceutical resources due to inaccurate market size estimates.
Because of this, her main desire is to uncover hidden patient demand in non-vertical operators before competitors do, maximizing access to innovative therapies and technologies while optimizing return on investment (ROI). She requires commercial strategies grounded in transparent, repeatable demand modeling built on official ANS data—not subjective impressions or stale reports—and needs to present clear, evidence-based proposals and opportunity score matrices during executive committee meetings.
Our predictive model provides dynamic executive dashboards that she can filter by state (UF), municipality, sex, age group, operator, or technology to generate heatmaps and opportunity rankings through weekly scenario modeling and exportable strategic summaries. Furthermore, with the adoption of our model, Camila can transition from relying on intuition and delayed annual market reports to making proactive, data-backed decisions driven by classical ML algorithms that infer patient volume from regional demographic profiles.
In short, the predictive demand models remove the visibility blind spots in non-vertical operators, showing exactly where specialized technologies are needed most to expand patient access and creating a defensible framework to direct commercial resources toward true market demand. 

##### Persona 3: Marketing and Key Account Strategist

![Value Proposition Canvas: Persona 3](../assets/ValuePropositionCanvas-Persona3.png)

Roberto Alves is a 36-year-old Marketing Specialist with a BA in Marketing & Communications. For the last 4 years at Daiichi Sankyo, Alves has worked as an account strategist, messenger, and campaign planner—meaning he needs clear and reliable rankings that show who to target and why, without having to execute the model himself. His daily functions include developing commercial value propositions and account plans tailored to non-vertical operators based on predicted medication volume, running account strategy meetings with key account managers (KAMs) and pricing teams, matching sales efforts to expected demand, tracking conversion results, and sharing qualitative field feedback with the internal data team.
His main struggles stem from not understanding predictive modeling, statistical terminology, or complex ANS data structures, causing him to get frustrated when raw code or technical jargon are present. This leads to lost credibility with operator clients when presenting unorganized or inaccurate demand leads; additionally, when every account is labeled as "high priority," he cannot effectively prioritize them.
To relieve his pains, our solution provides clear lists of health plans ranked by demand (High, Medium, and Low), accompanied by brief explanations detailing why they were ranked that way. It replaces confusing model metrics with intuitive parameters like age, sex, and location to make score explanations instant and foolproof, saving him research time and increasing proposal conversion rates.
This is precisely what our predictive model provides: an interactive desktop dashboard with clear visual indicators, opportunity rankings, dropdown filters (operator, region, age group, specialty), and clear, natural-language demand drivers (such as high female 40–60 density driving demand for Breast Cancer Technology) ready for client pitches. Supported by pre-computed, downloadable Excel and CSV exports for monthly account planning, this delivers exactly what Roberto needs—non-vertical operators separated by demand priority—so he can seamlessly convert raw data into high-impact, client-facing pitches. 

```

#### 4.1.5. Risk Matrix
```
Insert your matrix here.

Remove this block at the end
```

```
#### 4.1.6. Personas

##### Persona Choice Justification

Our selection of Lucas Moreira, Camila Nakamura, and Roberto Alves establishes the minimum viable persona set required to span the end-to-end decision lifecycle identified during alignment sessions with Daiichi Sankyo. Rather than modeling every enterprise stakeholder, these three roles were explicitly chosen because they represent the critical handoff points where data risk, strategic translation, and field adoption typically break down.

<img src="../assets/lucasMoreira.png">

###### Lucas Moreira (Data Steward & Senior Commercial Data Analyst) — Technical Verification & Governance:

Solves the upstream trust deficit by auditing feature pipelines (ANS and demographic inputs) and model error distributions. Lucas acts as the gatekeeper, ensuring that automated operator classifications meet internal compliance and accuracy baselines before outputs are exposed to commercial teams.

<img src="../assets/camilaNakamura.png">

###### Camila Nakamura (Product Manager) — Tactical Planning & Market Access Strategy:

Bridges data insights and resource allocation. Camila operates under strategic time constraints, requiring dynamic cohort filtering (UF, municipality, age, sex, technology) to evaluate non-vertical operator potential and construct market access proposals for Oncology and Cardiology pathways without manual SQL/data engineering overhead.

<img src="../assets/robertoAlves.png">

###### Roberto Alves (Marketing & Key Account Strategist) — Field Execution & B2B Account Planning:

Overcomes the cognitive barrier of complex ML outputs during client-facing negotiations. Roberto relies on simplified explainability features that translate model logic into visual priority tiers (High/Medium/Low) alongside actionable clinical drivers, allowing him to conduct targeted B2B account planning without needing to interpret raw feature weights or code.

###### Note:
Most of the material used as reference for the confection of the personas was actually obtained from the two meetings that were held with Daiichi Sankyo. The references cited in the personas' visual representations were used as a way to further solidify the decision of choosing the roles that were chosen.

Here's the link to the notes that were taken during the meetings (mostly roughly transcripted phrases and observations): https://docs.google.com/document/d/1HKkvP6CMckQ85PoDXeXbnmfhCszMlvLvd2d0OGgUlgo/edit?usp=sharing 

##### Closed-Loop Integration:
These personas do not operate in a vacuum; they form an operational feedback loop. Upstream governance by Lucas provides the trusted foundation for Camila's tactical targeting. As Roberto executes in the field, qualitative account outcomes and operator responses are fed back into the workflow to audit model utility, informing Camila's next planning cycle and triggering Lucas's pipeline re-evaluations.

##### Stakeholder Map and Power / Interest Matrix
A stakeholder map takes the projects stakeholders (set that also contains the key personas that were chosen) and organizes them by operational proximity to the platform. The different "levels" would be: core hands-on users, direct internal/field contributors, and the indirect external ecosystem. That shows who is actually touching the system day to day. A power/interest matrix then reclassifies the same stakeholders by organizational authority versus reliance on the model's output, to determine how much engagement effort each one warrants, from close collaboration to simple monitoring. Together, they turn the persona profiles into a plan for where to focus communication and involvement as the project moves forward. In sum, these visual schemes build on the personas above by mapping how the existent stakeholders relate to the predictive demand-modeling platform and to each other.

<img src="../assets/circularStakeholderMap.png">

<img src="../assets/powerInterestMatrix.png">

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
1. Daiichi Sankyo Co., Ltd. Daiichi Sankyo [Internet]. Tokyo: Daiichi Sankyo Co., Ltd.; [citado em 2026 Ago 11]. Disponível em: https://www.daiichisankyo.com/
2. Futuro da Saúde. Daiichi Sankyo expande fábrica no Brasil e planeja incorporação de medicamentos ao SUS [Internet]. Futuro da Saúde; 2025 Fev 11 [citado em 2026 Ago 11]. Disponível em: https://futurodasaude.com.br/daiichi-sankyo-expande-fabrica-no-brasil/
3. Medicina S/A. Daiichi Sankyo aposta na oncologia para crescer no Brasil [Internet]. Medicina S/A; 2021 [citado em 2026 Ago 11]. Disponível em: https://medicinasa.com.br/daiichi-sankyo-oncologia/
4. Roche Brasil. Roche Brasil [Internet]. Roche; [citado em 2026 Ago 11]. Disponível em: https://www.roche.com.br/
5. BigGo Finance. Daiichi Sankyo Lifts Revenue Target to ¥2.34tn on Enhertu Boom, but Inventory Loss and Governance Gaffes Cloud Outlook [Internet]. BigGo Finance; 2026 Jul 31 [citado em 2026 Ago 11]. Disponível em: https://finance.biggo.com/news/JP_4568.T_2026-07-31
6. BigGo Finance. Daiichi Sankyo FY2026 Q1 Earnings Briefing [Internet]. BigGo Finance; 2026 Jul 31 [citado em 2026 Ago 11]. Disponível em: https://finance.biggo.com/quote/4568.T/earnings-call/JP_4568.T_2026-07-31
7. BioSpace. Daiichi's pipeline falls behind rivals as cash flow nears peak: analysts [Internet]. BioSpace; 2026 [citado em 2026 Ago 11]. Disponível em: https://www.biospace.com/business/daiichis-pipeline-falls-behind-rivals-as-cash-flow-nears-peak-analysts
8. Project Assignment Term (TAPI): Prediction Logic with AI – Daiichi Sankyo T24 [Internet]. São Paulo: Inteli; 2026.

## <a name="attachments"></a>Attachments
```
Use this section optionally to attach materials such as user manuals or large supporting documents that do not fit in the main text.

Remove this block at the end
```
