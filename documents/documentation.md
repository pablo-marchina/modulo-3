# Predictive Model Documentation - Inteli

## Pathways
### Pathways
#### Anna Castellini, Leonardo Blagevitch, Guilherme Nunes, Maria Clara Bosschart, Matheus Almeida, Oscar Luiggi, Pablo Marchina e Victoria Garcia. 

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
#### 4.1.1.1 Industry Context

While Daiichi Sankyo focuses heavily on innovation in areas such as Cardiology and Oncology, it faces significant competition from other major global pharmaceutical companies operating in the Brazilian market. Three main competitors in these specific therapeutic areas include Roche, which maintains a dominant presence in oncology treatments and targeted therapies; Novartis, which competes directly with a robust portfolio in both cardiovascular health and oncology; and AstraZeneca, a global powerhouse that aggressively disputes market share in the oncology sector. These companies continuously vie for market access, aiming to integrate their specialized treatments into the coverage networks of Brazilian health insurance operators.

Daiichi Sankyo is a global pharmaceutical company of Japanese origin that researches, develops, and supplies innovative medicines for a wide range of medical specialties, with a primary focus on Cardiology and Oncology. In Brazil, its business model relies on supplying these advanced treatments, exporting to the broader Latin American market, and expanding operations through strategic partnerships. A core component of their commercial strategy is the "Market Access" area, which works to understand and predict patient demand within health insurance operators. By transforming raw public data into predictive intelligence, the company effectively guides the distribution of its resources and commercial efforts based on solid statistical evidence, ensuring its technologies reach the specialized healthcare services where they are most needed.

A major trend in the Brazilian supplementary health sector is the shift towards data-driven strategic planning and the use of artificial intelligence to map healthcare consumption. Stakeholders are increasingly abandoning traditional mathematical models in favor of classical Machine Learning techniques to resolve the complexity of demographic, geographic, and infrastructure variables. Furthermore, there is a strong push to leverage public regulatory data from the ANS (Agência Nacional de Saúde Suplementar), such as the TISS and TUSS datasets—to uncover "hidden demand" within non-vertically-integrated health insurance operators. This transparency allows the industry to better anticipate patient volume for specific treatments (like breast cancer protocols) and optimize the allocation of health investments across outpatient and hospital settings.


#### 4.1.1.2 Porter’s Five Forces

##### Competitive rivalry (High, but geographically uneven):
The national operator market is characterized as competitive, and the consolidation trend underway since 2006 has not yet pushed the largest regional markets into even moderate concentration (IESS, [n.d.]). This competitiveness, however, is not uniform: Amapá is the state with the fewest plan options and the highest concentration, and Belo Horizonte sits at the threshold between highly competitive and moderately concentrated (IESS, [n.d.]). Rivalry is most intense between two distinct operator profiles: vertically-integrated giants, such as Hapvida/NotreDame Intermédica, which has more than 15 million beneficiaries and surpassed 815 owned facilities in 2025 (MEDICINA S/A, 2026), or the Unimed System, with more than 20 million beneficiaries and 38% national market share (MEDICINA S/A, 2025), and smaller, non-vertically-integrated operators, which are financially more fragile, 45% of operators with fewer than one million beneficiaries closed 2025 at a loss (MEDICINA S/A, 2026).

##### Bargaining power of suppliers (Moderate to High):
For a non-vertically-integrated operator, "suppliers" are the hospitals, labs, and credentialed networks it depends on without owning them. Hospitals have been restricting credentialing and reducing coverage terms with operators in recent years, which led hospital groups such as Kora, in Vitória, to launch their own operators rather than remain dependent on operator contracts (CQCS, 2025). This "reverse" verticalization, with hospitals taking on the operator role themselves, increases the bargaining power of the provider link specifically over operators without their own network, the target segment of the predictive model.

##### Bargaining power of buyers (Moderate, and rising):
On one hand, regulatory and judicial pressure functions as a proxy for beneficiary power: assistance-related complaints made up 80.8% of ANS NIP complaints recorded between January and October 2025, and lawsuits against operators accelerated between 2020 and 2024 (MIGALHAS, 2026). On the other, the sector's record profitability in 2025, with a total revenue of 391.6 billion Brazilian Reais and net profit of 24.4 billion Brazilian Reais, with an ROE of 16.4% (ANS, 2026), suggests this power has not yet meaningfully compressed margins at the top of the market. Profit concentration is telling: three of the largest operators captured nearly half of the sector's aggregate profit (ANS, 2026), which shows that smaller, non-vertically-integrated operators have thinner margins and less capacity to absorb utilization shocks, making demand forecasting more critical, not less, for this segment.

##### Threat of substitutes (Moderate):
The most direct substitute to the traditional operator-intermediation model is the health plan launched directly by hospitals, such as Kora (CQCS, 2025), Hospital Sagrada Família, and Rede (SEGS, 2025), which capture the beneficiary directly without needing an intermediary operator. SUS (the public system) remains a structural backstop substitute, though it's less preferred by those who can afford private coverage. This substitution risk hits non-vertically-integrated operators asymmetrically, since the market's own largest players are the ones building the vertically-integrated substitute.

##### Threat of new entrants (Low to Moderate):
Regulatory barriers are significant: operators must meet ANS capital reserve and financial guarantee requirements, which have become harder for small companies to satisfy, accelerating their exit from the market (IESS, [n.d.]). Capital intensity also raises the barrier, especially given the verticalization trend, which requires hospital and lab infrastructure investment that a new entrant can hardly replicate (CLAUDINO, 2019). The main entry threat, however, doesn't come from new traditional operators, but from providers (hospitals) migrating into the operator model themselves (CQCS, 2025; SEGS, 2025).




#### 4.1.2. SWOT Analysis

<div align="center">
  <img src="../assets/swot-analysis.png">
</div>
<div align="center">
  <strong>Image 1 — SWOT Analysis</strong><br><em>Source: own elaboration.</em>
</div>

#### Strengths:
 &emsp;  With regard to the strengths identified, Brazil stands out as one of Daiichi Sankyo's three largest markets globally. Since 2022, oncology has been the company's main growth driver in the country, helping the Brazilian subsidiary reach R$2.1 billion in revenue, supported by a diversified portfolio spanning cardiology, psychiatry, and oncology [1]. These figures reflect the strength of the company's position in Brazil and its broader influence within the pharmaceutical market. To reinforce this position, Daiichi Sankyo has invested R$420 million to expand local manufacturing, with the goal of doubling revenue to R$1.8 billion within five years, an investment that also increases the company's production capacity [2]. Another key strength is the company's strong local R&D commitment, which generates Brazil-specific clinical data to support regulatory approvals and reinforces its institutional reputation in the market [3].

#### Weaknesses:
 &emsp;  On the other hand, weaknesses were also identified. Brazil represents only between 2.5% and 3% of Daiichi Sankyo's global sales [2], showing that the country holds a relatively low market share within the company's global portfolio. This limits the operation's ability to benefit from broader economies of scale and may reduce its strategic priority relative to larger markets. According to the commercial strategist RWE leader from Daiichi Sankyo, this low percentage can be partly explained by the company’s pricing strategy, where they priced their drugs at more accessible levels to maintain market access, given Brazilians' comparatively lower purchasing power. Additionally, the company shows a heavy reliance on the private segment rather than on guaranteed public-system revenue, representing a structural weakness since most of the company's Brazilian revenue depends on private insurers and hospitals, while sales to Brazil's public health system (SUS) currently account for only about 10% of activity [2]. Furthermore, there is limited visibility into patient demand from non-vertically-integrated health insurance operators, restricting accurate market sizing within the private segment and limiting the company's ability to reach this segment as effectively as it could [4].


#### Opportunities:
 &emsp;  Turning to the external factors Daiichi Sankyo should take into account, starting with opportunities, one significant opportunity is the substantial unmet oncology demand in Brazil, as breast cancer alone affects more than 66,000 women in the country [5]. Additionally, the company's plans to expand distribution across Latin America from its Brazilian manufacturing base, as well as to incorporate Daiichi Sankyo medicines into SUS [2], represent further opportunities that could help the company grow, gain greater market share, meet existing demand, and expand its geographical reach. Furthermore, the company's two established global alliances, with AstraZeneca and MSD, may enable upcoming oncology product launches in Brazil [2], allowing it to serve customers more efficiently and further diversify its portfolio.

#### Threats:
 &emsp;  Finally, competing pharmaceutical companies such as Roche, a global leader in oncology, represent a major threat to Daiichi Sankyo by directly competing for the same patient base [6]. Another threat is that a major hospital network in Brazil, which is a large purchaser of Daiichi Sankyo's antibody-drug Enhertu, is currently facing a financial crisis that has stalled treatments and purchases, potentially affecting patient access and complicating demand forecasting [7]. In addition, the yen has weakened against the dollar and the euro, inflating costs and posing further financial challenges in the future [7]. Lastly, the 2026 Brazilian elections may introduce further uncertainty, as there is concern that new political pressure on health insurance plans could extend to the regulation of hospitals, clinics, medicines, and medical devices [2].

#### 4.1.3. General Solution Planning
##### The data provided


The project uses two primary sources of data. First, we use the public data from the ANS Open Data Repository, which contains the TISS dataset giving details on the consumption of healthcare resources in the outpatient and hospital one. It also contains health plan details, consolidated beneficiary demographics, and TUSS terminology mappings. The second source of the data is provided by our partner via a specific Google Drive link containing market share distributions of health insurance plans and medical providers for the North Region (Região Norte) of Brazil. This dataset uses July 2025 (202507) as its time horizon baseline for the referral network, serving as our temporal anchor for comparability across analyses.


##### The proposed solution


To address the challenge of estimating patient demand in non-vertically integrated structures, we will develop a Machine Learning predictive model capable of predicting the potential demand of patients needing specialized healthcare technologies, using an initial clinical scope focused on oncology and the breast cancer treatment journey.


##### How it will be used


We will produce a user-friendly dashboard fed by structured data files (Excel/CSV) generated by our model, clearly listing the estimated number of potential patients allocated per specialized service and region. The application, designed for decision-makers within Daiichi Sankyo’s Market Access and Pricing teams, will equip them with data-backed statistical evidence to negotiate more effectively with hospitals and healthcare providers. This will allow them to prioritize commercial efforts where demand is highest and ultimately accelerate patient access to critical, life-saving oncology treatments.


##### The benefits


The solution will allow Daiichi Sankyo to predict the demand in the non-vertically-integrated market. As a result, strategic and marketing decisions can be improved and supported by real evidence.


##### The success criteria


- MVP Deliverables: Successfully delivering a prototype consisting of documented Google Colab notebooks (detailing the treatment of the ANS dataset), structured prediction files (Excel/CSV) detailing allocated patient volumes, and an interactive dashboard with dynamic geographic and demographic filters.  


- Model Accuracy & Evaluation: Achieving high predictive precision and low error metrics using classical supervised Machine Learning algorithms (such as Random Forest or Decision Trees) to estimate non-vertically integrated patient demand.  


- Strategic Utility: Providing actionable prioritization metrics, such as opportunity rankings or high/medium/low potential segmentations, to directly support commercial decision-making for Daiichi Sankyo's Market Access and Pricing teams.



#### 4.1.4. Value Proposition Canvas
##### Persona 1: Data Analyst

![Value Proposition Canvas: Persona 1](../assets/ValuePropositionCanvas-Persona1.png)

 &emsp;Lucas Moreira is a 33 year old Senior Commercial Data Analyst, working within a partner pharmaceutical company (Daiichi Sankyo), where he serves as the operational data steward between technical developers and business stakeholders. With a bachelor’s degree in Statistics and an MBA in Business Intelligence, his role on the company is to evaluate incoming structured datasets, review output metrics from classical Machine Learning (e.g., regression coefficients, tree feature importance, error margins) models, prepare integrated dashboard views and summary tables for Product Managers and Market Access Teams and validate operator classification rules, to confirm whether an operator is non-vertically integrated or vertically integrated. In other words, Lucas is the persona who takes raw datasets and turns them into validated, defensible insights that leadership can act on. 

 &emsp;His main pain and frustration come from the fact that he deals with incomplete or inconsistent third-party datasets, which forces him into hours of manual rework, being responsible for reformatting Excel and CSV spreadsheets. On the other hand, he struggles with pressure from non-technical commercial leaders, who want exact point predictions and fail to understand confidence intervals and baseline regression variance, meaning that he constantly has to defend statistical subtlety to an audience that wants certainty. His main goal is to automate parts of data validation while preserving and strengthening his ability to explain why the model produced a given result. 

 &emsp;This is where our predictive model comes in: it cuts down the manual data-wrangling with automated checks and standardized tables, and gives him a clear trail to back up every number, which he can point to when a commercial leader asks why a specific non-vertical operator received a particular demand score, eliminating the need to defend the statistical variations that executives were quick to dismiss. This way, by generating regional demand forecasts for medications, treatments, and healthcare technologies using interpretable classical ML approaches, such as regression and decision trees, the solution directly addresses his biggest pains. 

 &emsp;In short, the biggest gain creator and the problem it solves for him will be that our predictive model reviews automated tabular pipeline outputs from Decision Tree/Regression models, verifying accuracy before releasing validated demand rankings to commercial teams, as opposed to before, in which he had to manually calculate static demand estimates in large spreadsheets, using basic historical averages, leading to high error rates and slow turnarounds. This gives Lucas the interpretability and traceability he needs to do his job with confidence in front of people who don't think in statistical terms. 

##### Persona 2: Project Manager

![Value Proposition Canvas: Persona 2](../assets/ValuePropositionCanvas-Persona2.png)

 &emsp;Mariana Costa is a 41 year-old product manager at Daiichi Sankyo, with a bachelor’s degree in pharmacology and an MBA in Healthcare Management. She spent 8 years at Pharma Market Access at the company, most recently as a strategy lead for treatment access expansion and resource allocation, with a focus on the intersection of commercial strategy and health economics, such as cost-effectiveness, ANS supplementary health dynamics, operator typologies and market tendencies. As the strategic owner in the AI and Machine Learning (ML) chain, her job is to take demand estimates and turn them into commercial market access strategies that leadership can greenlight, apart from evaluating non-vertical operator demand forecasts to decide where to prioritize market entry and where to place specialized technologies, assess cost-effectiveness and opportunity scores to allocate commercial budgets across Brazilian regions and act as the bridge between business outcomes, executive budget approvals, and what actually happens in the field.

 &emsp;Her main pain comes from the fact that she lacks visibility, because non-vertically integrated health plans don't come with the same clear allocation data that vertical networks do, which leave blind spots in her commercial planning. Furthermore, she suffers from constantly having to explain model assumptions to non-technical executives, that are comparing different underlying demands, and from the fear of misallocating expensive pharmaceutical resources because the market size estimate was incorrect. 

 &emsp;With that, her main desire is to uncover hidden patient demand in non-vertical operators before competitors do, maximizing access to innovative therapies and technologies, all while optimizing the return on investment (ROI). Apart from that, she wants the commercial strategies grounded in transparent, repeatable demand modeling built on official ANS data, and not subjective impressions or stale reports, and she needs to present clear, evidence-based proposals and opportunity score matrices, to expose in meetings with the executive level committee. 

 &emsp;Our predictive model does exactly that: offers dashboards that  she can filter dynamically, by state, municipality, sex, age group, operator, or technology, to generate heatmaps and opportunity rankings, by engaging with the tool weekly,through executive dashboards, scenario modeling, and exportable strategic summaries. Furthermore, with the adoption of our model, Mariana will make proactive, data-backed decisions using dynamic demand estimates generated by classical ML algorithms that infer patient volume from regional demographic profiles. Finally, exportable strategic summaries are provided, for regional budget allocation and market access proposals. 

 &emsp;In short, the predictive demand models let her see through the lack of visibility in non-vertical operators, showing exactly where specialized technologies are needed most to expand patient access. And that’s exactly the gap that our ML model closes for her, by creating a defensible way to point commercial resources at where the real demand is. 

##### Persona 3: Marketing and Key Account Strategist

![Value Proposition Canvas:Persona 3](../assets/ValuePropositionCanvas-Persona3.png)

 &emsp;Roberto Alves is a 36 year old Marketing Specialist, with a BA in Marketing & Communications. Alves has been, in the last 4 years, at Daiichi-Sankyo working as an account strategist, messenger and campaign planner, meaning that he needs clear and reliable rankings that show who to target and why, without having to use the model himself. Furthermore, his daily functions are developing commercial value propositions and accounts, made specifically to target non-vertical operators based on predicted medication volume, running account strategy meetings with important account managers and matching sales efforts to expected demand, tracking results, and sharing feedback with the data team.

 &emsp;His main struggles are that he doesn’t understand predictive modeling, statistical terminology or complex ANS data structures and, because of that, gets frustrated when code or jargon are present. This causes him to lose credibility with operator clients when he shows up with inaccurate or unorganized demand leads, and because every account is listed as “high priority”, he can’t prioritize them. 

 &emsp;With that, to relieve his pains, clear lists of health plans ranked by demand (High, Medium and Low) should be created, accompanied by brief explanations as to why they were ranked that way, on top of replacing confusing model metrics with intuitive parameters like age, sex, and location to make score explanations instant and foolproof. Apart from that,Roberto also wants to  save research time, in order to increase his chances of winning proposals. 

 &emsp;And that’s exactly what our predictive model provides him: an interactive dashboard with clear visual indicators, opportunity rankings,clear, natural language demand drivers, such as high female 40–60 density for Breast Cancer pathways, ready for client pitches and the key demographic drivers behind each score, on top of pre-made and summarized Excel and CSV exports from monthly account plannings. That’s exactly what he needs, the non-vertical operators, separated by demand and priority, so that he can turn the data presented to him into a client-facing pitch. 

```

#### 4.1.5. Risk Matrix
```
Insert your matrix here.

Remove this block at the end
```

#### 4.1.6. Personas
```
Insert your Personas here (indicate whether they are users of the model and/or affected by the model).

Remove this block at the end
```

#### 4.1.7. User Journeys
```
Insert your user journey maps here for model users.

Remove this block at the end


#### 4.1.8. Privacy Policy

**Project:** TAPI – Predictive Model of Potential Patient Demand (Group 03)

**1. General Information**

This privacy policy explains how the TAPI project, developed by Group 03 in partnership with Daiichi Sankyo, processes the data used during the operation of the solution. It complies with Law No. 13.709/2018 – LGPD (1). The project is academic in nature and aims to develop a Machine Learning predictive model and an interactive dashboard to estimate the potential demand for specialized healthcare services among patients covered by non-vertically integrated health insurance operators, with an initial clinical scope focused on oncology and the breast cancer treatment journey, developed within the Artificial Intelligence module at Inteli.


**2. Collected Data**

The solution does not collect personal data from end users. In terms of the two categories defined by the template:

Directly provided data: none. Using the dashboard does not require registration; no name, email, phone number, or other identifying data is requested from end users.
Automatically collected data: none. The solution does not automatically collect personal data such as IP address, geolocation, or browser type.

The data actually used by the project consists exclusively of: (i) public and aggregated datasets published by the National Regulatory Agency for Private Health Insurance (ANS) (3), such as TISS/TUSS records and consolidated beneficiary demographics; and (ii) aggregated market-share data provided by the partner (Daiichi Sankyo) through a restricted Google Drive link. These datasets contain aggregated and anonymized information and do not identify individual patients.

**3. Purpose of Processing**

The sole purpose of processing this data is the development of a predictive model and a supporting dashboard that estimate the potential number of patients who may require specialized healthcare services per region and service line. This supports strategic, data-driven decisions by Daiichi Sankyo's Market Access and Pricing teams. The data is not used for marketing purposes.

**4. Storage and Retention**

Location: cloud services — the project's private GitLab repository and Google Drive — with access restricted to members of the academic team and the supervising professors at Inteli.
Duration: the data is retained only for the duration of the project and is deleted or anonymized upon its conclusion.

**5. Data Sharing**

The data provided by Daiichi Sankyo is confidential and will not be shared with third parties. Access is limited to the project development team and the supervising professors at Inteli. Any dataset provided by the partner must not be disclosed through media or any other means of communication, in order to protect the company's business relationships.

**6. Data Security**

To ensure the confidentiality and security of the data, the following measures are adopted:

Access control: only team members and supervising professors have access to the data, through institutional accounts.
Private repositories: the project's code and artifacts are kept in private repositories, not publicly accessible.
Confidentiality: the team and the institution are aware of their obligation not to disclose the datasets or any sensitive information to third parties.

**7. Data Subject Rights**

Under the LGPD, data subjects have the right to access, correct, delete, and withdraw consent regarding their personal data (1). Since this solution does not collect personal data from end users or patients, these rights do not apply directly; should any request arise, it may be addressed to the team and, ultimately, to the National Data Protection Authority (ANPD) (2). Requests can be sent via email: leonardo.blagevitch@sou.inteli.edu.br.

**8. Data Protection Officer (DPO)**

- Name: Leonardo Guedes Paiva Blagevitch
- Email: leonardo.blagevitch@sou.inteli.edu.br

The TAPI project reaffirms its commitment to the ethical and secure use of data, ensuring that it is processed exclusively for the proposed purposes and deleted at the end of the established period.

**References**

1- Brasil. Lei nº 13.709, de 14 de agosto de 2018. Lei Geral de Proteção de Dados Pessoais (LGPD) [Internet]. Brasília: Presidência da República; 2018 [cited 2026 Aug 12]. Available from: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm

2- Autoridade Nacional de Proteção de Dados (ANPD). Página inicial [Internet]. Brasília: Governo Federal do Brasil; [cited 2026 Aug 12]. Available from: https://www.gov.br/anpd/pt-br

3- Agência Nacional de Saúde Suplementar (ANS). Dados Abertos [Internet]. Rio de Janeiro: ANS; [cited 2026 Aug 12]. Available from: https://www.gov.br/ans/pt-br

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
