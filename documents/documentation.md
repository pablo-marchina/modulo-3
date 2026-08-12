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
#### 4.1.1.1 Industry Context
```
Describe the main players, business models, and trends regarding predictive models.

Remove this block at the end
```

#### 4.1.1.2 Porter’s Five Forces

- ##### Competitive rivalry (High, but geographically uneven):
The national operator market is characterized as competitive, and the consolidation trend underway since 2006 has not yet pushed the largest regional markets into even moderate concentration (IESS, [n.d.]). This competitiveness, however, is not uniform: Amapá is the state with the fewest plan options and the highest concentration, and Belo Horizonte sits at the threshold between highly competitive and moderately concentrated (IESS, [n.d.]). Rivalry is most intense between two distinct operator profiles: vertically-integrated giants, such as Hapvida/NotreDame Intermédica, which has more than 15 million beneficiaries and surpassed 815 owned facilities in 2025 (MEDICINA S/A, 2026), or the Unimed System, with more than 20 million beneficiaries and 38% national market share (MEDICINA S/A, 2025), and smaller, non-vertically-integrated operators, which are financially more fragile, 45% of operators with fewer than one million beneficiaries closed 2025 at a loss (MEDICINA S/A, 2026).

- ##### Bargaining power of suppliers (Moderate to High):
For a non-vertically-integrated operator, "suppliers" are the hospitals, labs, and credentialed networks it depends on without owning them. Hospitals have been restricting credentialing and reducing coverage terms with operators in recent years, which led hospital groups such as Kora, in Vitória, to launch their own operators rather than remain dependent on operator contracts (CQCS, 2025). This "reverse" verticalization, with hospitals taking on the operator role themselves, increases the bargaining power of the provider link specifically over operators without their own network, the target segment of the predictive model.

- ##### Bargaining power of buyers (Moderate, and rising):
On one hand, regulatory and judicial pressure functions as a proxy for beneficiary power: assistance-related complaints made up 80.8% of ANS NIP complaints recorded between January and October 2025, and lawsuits against operators accelerated between 2020 and 2024 (MIGALHAS, 2026). On the other, the sector's record profitability in 2025, with a total revenue of 391.6 billion Brazilian Reais and net profit of 24.4 billion Brazilian Reais, with an ROE of 16.4% (ANS, 2026), suggests this power has not yet meaningfully compressed margins at the top of the market. Profit concentration is telling: three of the largest operators captured nearly half of the sector's aggregate profit (ANS, 2026), which shows that smaller, non-vertically-integrated operators have thinner margins and less capacity to absorb utilization shocks, making demand forecasting more critical, not less, for this segment.

- ##### Threat of substitutes (Moderate):
The most direct substitute to the traditional operator-intermediation model is the health plan launched directly by hospitals, such as Kora (CQCS, 2025), Hospital Sagrada Família, and Rede (SEGS, 2025), which capture the beneficiary directly without needing an intermediary operator. SUS (the public system) remains a structural backstop substitute, though it's less preferred by those who can afford private coverage. This substitution risk hits non-vertically-integrated operators asymmetrically, since the market's own largest players are the ones building the vertically-integrated substitute.

- ##### Threat of new entrants (Low to Moderate):
Regulatory barriers are significant: operators must meet ANS capital reserve and financial guarantee requirements, which have become harder for small companies to satisfy, accelerating their exit from the market (IESS, [n.d.]). Capital intensity also raises the barrier, especially given the verticalization trend, which requires hospital and lab infrastructure investment that a new entrant can hardly replicate (CLAUDINO, 2019). The main entry threat, however, doesn't come from new traditional operators, but from providers (hospitals) migrating into the operator model themselves (CQCS, 2025; SEGS, 2025).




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
