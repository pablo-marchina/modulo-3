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
##### Persona 1: Data Analyst

![Value Proposition Canvas: Persona 1](../assets/ValuePropositionCanvas-Persona1.png)

Lucas Moreira is a 33 year old Senior Commercial Data Analyst, working within a partner pharmaceutical company (Daiichi Sankyo), where he serves as the operational data steward between technical developers and business stakeholders. With a bachelor’s degree in Statistics and an MBA in Business Intelligence, his role on the company is to evaluate incoming structured datasets, review output metrics from classical Machine Learning (e.g., regression coefficients, tree feature importance, error margins) models, prepare integrated dashboard views and summary tables for Product Managers and Market Access Teams and validate operator classification rules, to confirm whether an operator is non-vertically integrated or vertically integrated. In other words, Lucas is the persona who takes raw datasets and turns them into validated, defensible insights that leadership can act on. 

His main pain and frustration come from the fact that he deals with incomplete or inconsistent third-party datasets, which forces him into hours of manual rework, being responsible for reformatting Excel and CSV spreadsheets. On the other hand, he struggles with pressure from non-technical commercial leaders, who want exact point predictions and fail to understand confidence intervals and baseline regression variance, meaning that he constantly has to defend statistical subtlety to an audience that wants certainty. His main goal is to automate parts of data validation while preserving and strengthening his ability to explain why the model produced a given result. 

This is where our predictive model comes in: it cuts down the manual data-wrangling with automated checks and standardized tables, and gives him a clear trail to back up every number, which he can point to when a commercial leader asks why a specific non-vertical operator received a particular demand score, eliminating the need to defend the statistical variations that executives were quick to dismiss. This way, by generating regional demand forecasts for medications, treatments, and healthcare technologies using interpretable classical ML approaches, such as regression and decision trees, the solution directly addresses his biggest pains. 

In short, the biggest gain creator and the problem it solves for him will be that our predictive model reviews automated tabular pipeline outputs from Decision Tree/Regression models, verifying accuracy before releasing validated demand rankings to commercial teams, as opposed to before, in which he had to manually calculate static demand estimates in large spreadsheets, using basic historical averages, leading to high error rates and slow turnarounds. This gives Lucas the interpretability and traceability he needs to do his job with confidence in front of people who don't think in statistical terms. 

##### Persona 2: Project Manager

![Value Proposition Canvas: Persona 2](../assets/ValuePropositionCanvas-Persona2.png)

Mariana Costa is a 41 year-old product manager at Daiichi Sankyo, with a bachelor’s degree in pharmacology and an MBA in Healthcare Management. She spent 8 years at Pharma Market Access at the company, most recently as a strategy lead for treatment access expansion and resource allocation, with a focus on the intersection of commercial strategy and health economics, such as cost-effectiveness, ANS supplementary health dynamics, operator typologies and market tendencies. As the strategic owner in the AI and Machine Learning (ML) chain, her job is to take demand estimates and turn them into commercial market access strategies that leadership can greenlight, apart from evaluating non-vertical operator demand forecasts to decide where to prioritize market entry and where to place specialized technologies, assess cost-effectiveness and opportunity scores to allocate commercial budgets across Brazilian regions and act as the bridge between business outcomes, executive budget approvals, and what actually happens in the field.

Her main pain comes from the fact that she lacks visibility, because non-vertically integrated health plans don't come with the same clear allocation data that vertical networks do, which leave blind spots in her commercial planning. Furthermore, she suffers from constantly having to explain model assumptions to non-technical executives, that are comparing different underlying demands, and from the fear of misallocating expensive pharmaceutical resources because the market size estimate was incorrect. 

With that, her main desire is to uncover hidden patient demand in non-vertical operators before competitors do, maximizing access to innovative therapies and technologies, all while optimizing the return on investment (ROI). Apart from that, she wants the commercial strategies grounded in transparent, repeatable demand modeling built on official ANS data, and not subjective impressions or stale reports, and she needs to present clear, evidence-based proposals and opportunity score matrices, to expose in meetings with the executive level committee. 

Our predictive model does exactly that: offers dashboards that  she can filter dynamically, by state, municipality, sex, age group, operator, or technology, to generate heatmaps and opportunity rankings, by engaging with the tool weekly,through executive dashboards, scenario modeling, and exportable strategic summaries. Furthermore, with the adoption of our model, Mariana will make proactive, data-backed decisions using dynamic demand estimates generated by classical ML algorithms that infer patient volume from regional demographic profiles. Finally, exportable strategic summaries are provided, for regional budget allocation and market access proposals. 

In short, the predictive demand models let her see through the lack of visibility in non-vertical operators, showing exactly where specialized technologies are needed most to expand patient access. And that’s exactly the gap that our ML model closes for her, by creating a defensible way to point commercial resources at where the real demand is. 

##### Persona 3: Marketing and Key Account Strategist

![Value Proposition Canvas:Persona 3](../assets/ValuePropositionCanvas-Persona3.png)

Roberto Alves is a 36 year old Marketing Specialist, with a BA in Marketing & Communications. Alves has been, in the last 4 years, at Daiichi-Sankyo working as an account strategist, messenger and campaign planner, meaning that he needs clear and reliable rankings that show who to target and why, without having to use the model himself. Furthermore, his daily functions are developing commercial value propositions and accounts, made specifically to target non-vertical operators based on predicted medication volume, running account strategy meetings with important account managers and matching sales efforts to expected demand, tracking results, and sharing feedback with the data team.

His main struggles are that he doesn’t understand predictive modeling, statistical terminology or complex ANS data structures and, because of that, gets frustrated when code or jargon are present. This causes him to lose credibility with operator clients when he shows up with inaccurate or unorganized demand leads, and because every account is listed as “high priority”, he can’t prioritize them. 

With that, to relieve his pains, clear lists of health plans ranked by demand (High, Medium and Low) should be created, accompanied by brief explanations as to why they were ranked that way, on top of replacing confusing model metrics with intuitive parameters like age, sex, and location to make score explanations instant and foolproof. Apart from that,Roberto also wants to  save research time, in order to increase his chances of winning proposals. 

And that’s exactly what our predictive model provides him: an interactive dashboard with clear visual indicators, opportunity rankings,clear, natural language demand drivers, such as high female 40–60 density for Breast Cancer pathways, ready for client pitches and the key demographic drivers behind each score, on top of pre-made and summarized Excel and CSV exports from monthly account plannings. That’s exactly what he needs, the non-vertical operators, separated by demand and priority, so that he can turn the data presented to him into a client-facing pitch. 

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
