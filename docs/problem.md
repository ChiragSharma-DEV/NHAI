# Problem Statement — DPR Review Assistant (NHAI Hackathon 8.0)

**Source**: [docs/source/Hackathon Notice.pdf](source/Hackathon%20Notice.pdf) (3 pages; extracted via `pymupdf` as `pdftotext` is not installed on Windows `PATH`).

---

## Official Problem Statement & Requirements (Word for Word)

### Objective

> To identify innovative, AI-enabled solutions for automating checks involved in the review and validation of Detailed Project Reports (DPRs) for National Highway projects with a view to improving the efficiency, consistency and traceability of DPR appraisal by NHAI.

### Details of Problem Statement

> A DPR for a National Highway project typically runs into several thousand pages of reports, drawings, technical schedules, Bills of Quantities (BOQs), cost estimates, survey data and investigation reports. Review of DPRs involves verification of completeness, consistency and compliance with applicable technical requirements, and is at present largely manual. As a result:
>
> - the volume of a submission cannot always be examined exhaustively and review tends to be sample-based;
> - the quality and consistency of observations depend on the experience and workload of the reviewing officer;
> - compliance with IRC Codes, MoRTH Specifications and NHAI/Ministry circulars is verified manually against a continuously evolving body of references and
> - quantities and cost estimates are checked arithmetically on a sample basis, so that errors, duplicated items and inconsistencies often surface only at the execution stage.
>
> NHAI accordingly invites innovative solutions using Artificial Intelligence (AI), Machine Learning (ML), document intelligence, Computer Vision and related technologies to automate aspects of DPR review. The proposed solutions may address the following areas:
>
> i. Automated information extraction: Extraction of relevant information from DPR reports, technical schedules, tables, drawings, General Arrangement Drawings (GADs), BOQs and cost estimates.
>
> ii. Technical validation: Verification of design parameters, including geometric design parameters, against applicable IRC Codes, MoRTH requirements and other relevant technical provisions.
>
> iii. Technical schedule validation: Cross-checking of technical schedules against DPR reports, design chapters, drawings and other supporting documents to identify inconsistencies in chainages, structure details, dimensions and other relevant parameters.
>
> iv. Completeness and consistency checks: Identification of missing information, discrepancies and inconsistencies across DPR documents, schedules, drawings and estimates.
>
> v. Automated generation of review observations: Generation of structured observations identifying potential deficiencies, supporting evidence, source-document references and applicable technical requirements, wherever relevant.

### Expected characteristics of the solution

> The focus shall be on the reliability, explainability and practical utility of the validation results, rather than on a general-purpose document chatbot alone. Solutions should preferably:
>
> - link every observation to its evidence – the document, chapter, page, table or drawing reference, the value extracted from the DPR, and the code clause or requirement relied upon – together with a suggested compliance action;
> - classify observations by severity, for example Critical (affecting approval), Major, Minor and Advisory;
> - confine generated content to what is supported by the source documents and cited references, without unsupported assertions; and
> - assist, and not replace, NHAI’s Principal and Domain Experts and Appraisal Committees, with all machine-generated findings clearly marked for review by the officer.

### Deliverables of the Hackathon

> Participants shall develop and demonstrate a working prototype or proof of concept addressing the above problem statement using the sample material provided. The submission shall comprise:
>
> 1. A concept note describing the proposed solution, methodology, technology stack and intended application.
> 2. Demonstration of the working prototype or proof of concept for technical schedule validation and cross-document consistency checking.
> 3. Sample outputs identifying detected discrepancies, with references to the relevant source documents, pages, tables or drawings and supporting evidence.
> 4. Technical documentation describing the solution architecture, validation logic, performance/accuracy assessment, limitations and potential for further development.
> 5. Source code of the developed prototype along with the necessary technical documentation.

### Evaluation Criteria

> All submitted solutions will be evaluated by a panel of experts based on the following parameters:
>
> - Innovation level – 30 marks
> - Feasibility – 30 marks
> - Scalability & Sustainability – 20 marks
> - Presentation & Documentation – 20 marks

### Terms & Notes

> - Teams must bear all expenses related to developing their solution or PoC.
> - The sample DPR material is provided solely for the purpose of this Hackathon. It shall not be shared, published or used for any other purpose.
> - Participation in or the result of this Hackathon shall not confer any right or preference in any procurement by NHAI.
> - NHAI reserves the right to cancel the Hackathon event at any stage without assigning any reason.
> - NHAI reserves the right to disqualify any team at any stage.

---

## Project Scope Lock (from [CONTRACT.md](../CONTRACT.md) Section 0)

- **MUST**: 1) Create a run and upload DPR pack; 2) Extract facts with evidence (page, bbox, table row); 3) Reconcile technical schedules against DPR text, drawings and BOQ; 4) At least 5 technical rules whose clause references come from the reference documents in the sample pack; 5) Observations with evidence links, severity, suggested action, `ai_generated = true`; 6) Officer workbench with highlight, accept/reject/override, approver-only critical gate; 7) Tamper-evident audit ledger with verify action; 8) Coverage certificate; 9) Annexure export in PDF and XLSX.
- **SHOULD**: Precedent memory (`rule_id` and `structure_type`).
- **COULD (cut first)**: Revision diff and closure tracker; benchmark outlier radar.
