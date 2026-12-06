# DPR Review Assistant - Seeded Evaluation Report

- **Generated at:** 2026-12-06T12:33:13.121925+00:00
- **Status:** `completed`
- **Details:** Pipeline completed successfully
- **Run ID:** `RUN-2c67e5ea` (`ready`)

## Summary Metrics

| Metric | Value | Notes |
|---|---:|---|
| Seeded errors | 9 | Ground-truth labelled defects |
| Observations emitted | 352 | Total observations returned by run |
| Matched (exact `rule_id`) | 4 | Strict rule-level match |
| Matched (fallback `category` + `severity`) | 0 | Explicitly labelled fallback |
| Misses | 5 | Seeded errors with no matching observation |
| False positives (for review) | 348 | Observations matching no seeded error |
| **Overall Recall** | **44.4%** | Exact-only: 44.4% |
| **Precision** | **1.1%** | Exact-only: 1.1% |

## Recall by Severity

| Severity | Seeded | Matched (Exact) | Matched (Fallback) | Missed | Recall |
|---|---:|---:|---:|---:|---:|
| `critical` | 1 | 1 | 0 | 0 | 100.0% |
| `major` | 5 | 3 | 0 | 2 | 60.0% |
| `minor` | 2 | 0 | 0 | 2 | 0.0% |
| `advisory` | 1 | 0 | 0 | 1 | 0.0% |

## Matched Seeded Errors

| Error ID | Type | Expected Rule | Match Type | Observation ID | Observed Rule | Severity |
|---|---|---|---|---|---|---|
| `ERR-001` | `boq_line_arithmetic` | `P2-BOQ-LINE-ARITHMETIC` | `exact_rule_id` | `OBS-RUN-2c67e5ea-0069` | `P2-BOQ-LINE-ARITHMETIC` | `major` |
| `ERR-002` | `boq_total_mismatch` | `P2-BOQ-TOTAL-MISMATCH` | `exact_rule_id` | `OBS-RUN-2c67e5ea-0145` | `P2-BOQ-TOTAL-MISMATCH` | `major` |
| `ERR-004` | `boq_duplicate_code` | `P2-BOQ-DUPLICATE-CODE` | `exact_rule_id` | `OBS-RUN-2c67e5ea-0175` | `P2-BOQ-DUPLICATE-CODE` | `major` |
| `ERR-009` | `struct_missing_in_drawing` | `P1-STRUCT-MISSING-IN-DRAWING` | `exact_rule_id` | `OBS-RUN-2c67e5ea-0001` | `P1-STRUCT-MISSING-IN-DRAWING` | `critical` |

## Misses

| Error ID | Type | Document | Page | Expected Rule | Expected Severity | Description |
|---|---|---|---:|---|---|---|
| `ERR-003` | `unit_mismatch` | `Cost Estimate - Road works (R4) (15.09.2026).xlsx` | 1 | `P1-UNIT-MISMATCH` | `minor` | Changed unit on BOQ item 2 in sheet 'Abs-Furniture' from 'Nos' to incompatible unit 'cum'. |
| `ERR-005` | `chainage_typo` | `NH 753B Draft DPR (Main Report)-R1.pdf` | 9 | `P1-CHAINAGE-MISMATCH` | `minor` | Introduced +45 m chainage typo on page 9 of NH 753B Draft DPR (Main Report)-R1.pdf: '116+670' -> '116+715'. |
| `ERR-006` | `structure_count_mismatch` | `NH 753B Draft DPR (Main Report)-R1.pdf` | 11 | `P1-COUNT-MISMATCH` | `major` | Altered stated structure count for 'Major Bridges' on page 11 of NH 753B Draft DPR (Main Report)-R1.pdf from 1 to 3. |
| `ERR-007` | `span_mismatch` | `NH 753B Draft DPR (Main Report)-R1.pdf` | 33 | `P1-SPAN-DIM-MISMATCH` | `major` | Modified span expression on page 33 of NH 753B Draft DPR (Main Report)-R1.pdf: '9x30' -> '9 x 35'. |
| `ERR-008` | `superseded_code_citation` | `NH 753B Draft DPR (Main Report)-R1.pdf` | 15 | `P5-CODE-EDITION-DRIFT` | `advisory` | Replaced code citation 'IRC: SP:19-2020' with superseded edition 'IRC:SP:19-2001' on page 15 of NH 753B Draft DPR (Main Report)-R1.pdf. |

## False Positives (Observations Matching No Seeded Error)

| Observation ID | Rule ID | Category | Severity | Title | Review Note |
|---|---|---|---|---|---|
| `OBS-RUN-2c67e5ea-0002` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p10-t1 missing from drawings | Structure p10-t1 is listed in the schedule (p. 10) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0003` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p11-t2 missing from drawings | Structure p11-t2 is listed in the schedule (p. 11) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0004` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p12-t1 missing from drawings | Structure p12-t1 is listed in the schedule (p. 12) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0005` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p12-t6 missing from drawings | Structure p12-t6 is listed in the schedule (p. 12) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0006` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p13-t1 missing from drawings | Structure p13-t1 is listed in the schedule (p. 13) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0007` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p13-t3 missing from drawings | Structure p13-t3 is listed in the schedule (p. 13) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0008` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p14-t1 missing from drawings | Structure p14-t1 is listed in the schedule (p. 14) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0009` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p21-t1 missing from drawings | Structure p21-t1 is listed in the schedule (p. 21) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0010` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p21-t2 missing from drawings | Structure p21-t2 is listed in the schedule (p. 21) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0011` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p22-t1 missing from drawings | Structure p22-t1 is listed in the schedule (p. 22) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0012` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p23-t1 missing from drawings | Structure p23-t1 is listed in the schedule (p. 23) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0013` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p27-t1 missing from drawings | Structure p27-t1 is listed in the schedule (p. 27) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0014` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p34-t1 missing from drawings | Structure p34-t1 is listed in the schedule (p. 34) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0015` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p35-t1 missing from drawings | Structure p35-t1 is listed in the schedule (p. 35) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0016` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p38-t1 missing from drawings | Structure p38-t1 is listed in the schedule (p. 38) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0017` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p39-t1 missing from drawings | Structure p39-t1 is listed in the schedule (p. 39) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0018` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p40-t1 missing from drawings | Structure p40-t1 is listed in the schedule (p. 40) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0019` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p41-t3 missing from drawings | Structure p41-t3 is listed in the schedule (p. 41) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0020` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p49-t1 missing from drawings | Structure p49-t1 is listed in the schedule (p. 49) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0021` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p50-t1 missing from drawings | Structure p50-t1 is listed in the schedule (p. 50) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0022` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p51-t1 missing from drawings | Structure p51-t1 is listed in the schedule (p. 51) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0023` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p52-t1 missing from drawings | Structure p52-t1 is listed in the schedule (p. 52) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0024` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p53-t1 missing from drawings | Structure p53-t1 is listed in the schedule (p. 53) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0025` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p54-t1 missing from drawings | Structure p54-t1 is listed in the schedule (p. 54) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0026` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p55-t1 missing from drawings | Structure p55-t1 is listed in the schedule (p. 55) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0027` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p6-t2 missing from drawings | Structure p6-t2 is listed in the schedule (p. 6) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0028` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p7-t3 missing from drawings | Structure p7-t3 is listed in the schedule (p. 7) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0029` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p8-t1 missing from drawings | Structure p8-t1 is listed in the schedule (p. 8) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0030` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p8-t4 missing from drawings | Structure p8-t4 is listed in the schedule (p. 8) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0031` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p9-t1 missing from drawings | Structure p9-t1 is listed in the schedule (p. 9) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0032` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure p9-t5 missing from drawings | Structure p9-t5 is listed in the schedule (p. 9) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0033` | `P1-STRUCT-MISSING-IN-DRAWING` | `cross_document` | `critical` | Structure VUP-20 missing from drawings | Structure VUP-20 (Vehicular Underpass) is listed in the schedule (p. 12) but is missing from the drawings. |
| `OBS-RUN-2c67e5ea-0034` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure B-1 missing from DPR text | Structure B-1 is listed in the schedule (p. 3) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0035` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p10-t1 missing from DPR text | Structure p10-t1 is listed in the schedule (p. 10) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0036` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p11-t2 missing from DPR text | Structure p11-t2 is listed in the schedule (p. 11) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0037` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p12-t1 missing from DPR text | Structure p12-t1 is listed in the schedule (p. 12) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0038` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p12-t6 missing from DPR text | Structure p12-t6 is listed in the schedule (p. 12) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0039` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p13-t1 missing from DPR text | Structure p13-t1 is listed in the schedule (p. 13) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0040` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p13-t3 missing from DPR text | Structure p13-t3 is listed in the schedule (p. 13) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0041` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p14-t1 missing from DPR text | Structure p14-t1 is listed in the schedule (p. 14) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0042` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p21-t1 missing from DPR text | Structure p21-t1 is listed in the schedule (p. 21) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0043` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p21-t2 missing from DPR text | Structure p21-t2 is listed in the schedule (p. 21) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0044` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p22-t1 missing from DPR text | Structure p22-t1 is listed in the schedule (p. 22) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0045` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p23-t1 missing from DPR text | Structure p23-t1 is listed in the schedule (p. 23) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0046` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p27-t1 missing from DPR text | Structure p27-t1 is listed in the schedule (p. 27) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0047` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p34-t1 missing from DPR text | Structure p34-t1 is listed in the schedule (p. 34) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0048` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p35-t1 missing from DPR text | Structure p35-t1 is listed in the schedule (p. 35) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0049` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p38-t1 missing from DPR text | Structure p38-t1 is listed in the schedule (p. 38) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0050` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p39-t1 missing from DPR text | Structure p39-t1 is listed in the schedule (p. 39) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0051` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p40-t1 missing from DPR text | Structure p40-t1 is listed in the schedule (p. 40) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0052` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p41-t3 missing from DPR text | Structure p41-t3 is listed in the schedule (p. 41) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0053` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p49-t1 missing from DPR text | Structure p49-t1 is listed in the schedule (p. 49) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0054` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p50-t1 missing from DPR text | Structure p50-t1 is listed in the schedule (p. 50) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0055` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p51-t1 missing from DPR text | Structure p51-t1 is listed in the schedule (p. 51) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0056` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p52-t1 missing from DPR text | Structure p52-t1 is listed in the schedule (p. 52) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0057` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p53-t1 missing from DPR text | Structure p53-t1 is listed in the schedule (p. 53) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0058` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p54-t1 missing from DPR text | Structure p54-t1 is listed in the schedule (p. 54) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0059` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p55-t1 missing from DPR text | Structure p55-t1 is listed in the schedule (p. 55) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0060` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p6-t2 missing from DPR text | Structure p6-t2 is listed in the schedule (p. 6) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0061` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p7-t3 missing from DPR text | Structure p7-t3 is listed in the schedule (p. 7) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0062` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p8-t1 missing from DPR text | Structure p8-t1 is listed in the schedule (p. 8) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0063` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p8-t4 missing from DPR text | Structure p8-t4 is listed in the schedule (p. 8) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0064` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p9-t1 missing from DPR text | Structure p9-t1 is listed in the schedule (p. 9) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0065` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure p9-t5 missing from DPR text | Structure p9-t5 is listed in the schedule (p. 9) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0066` | `P1-STRUCT-MISSING-IN-TEXT` | `cross_document` | `critical` | Structure VUP-20 missing from DPR text | Structure VUP-20 (Vehicular Underpass) is listed in the schedule (p. 12) but is missing from the DPR text. |
| `OBS-RUN-2c67e5ea-0068` | `P1-STRUCT-MISSING-IN-SCHEDULE` | `cross_document` | `critical` | Structure p33-t1 missing from schedule | Structure p33-t1 appears in DPR text (p. 33) but is missing from the schedule. Source reference: p. 2 (text), p. 4 (t... |
| `OBS-RUN-2c67e5ea-0070` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 223.89 for quantity 223.89 at rate 27090, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0071` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 54211.2 for quantity 54211.2 at rate 62.06, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0072` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 28296 for quantity 28296 at rate 335.43, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0073` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 7 for quantity 7 at rate 751906, differing from quantity x rate beyond the 0.5% or Rs... |
| `OBS-RUN-2c67e5ea-0074` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 7 for quantity 7 at rate 751906, differing from quantity x rate beyond the 0.5% or Rs... |
| `OBS-RUN-2c67e5ea-0075` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 7 for quantity 2 at rate 6, differing from quantity x rate beyond the 0.5% or Rs 1 to... |
| `OBS-RUN-2c67e5ea-0076` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 79147 for quantity 79147 at rate 71.16, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0077` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 8 for quantity 2 at rate 5, differing from quantity x rate beyond the 0.5% or Rs 1 to... |
| `OBS-RUN-2c67e5ea-0078` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 23170 for quantity 23170 at rate 234.67, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0079` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 8 for quantity 2 at rate 5, differing from quantity x rate beyond the 0.5% or Rs 1 to... |
| `OBS-RUN-2c67e5ea-0080` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 1 | BOQ item 1 (p. 1) states amount 8 for quantity 2 at rate 5, differing from quantity x rate beyond the 0.5% or Rs 1 to... |
| `OBS-RUN-2c67e5ea-0081` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 10 | BOQ item 10 (p. 1) states amount 2422.37 for quantity 2422.37 at rate 1825.12, differing from quantity x rate beyond ... |
| `OBS-RUN-2c67e5ea-0082` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 10 | BOQ item 10 (p. 1) states amount 4050.93 for quantity 4050.93 at rate 1425, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0083` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 10 | BOQ item 10 (p. 1) states amount 814 for quantity 814 at rate 9871.14, differing from quantity x rate beyond the 0.5%... |
| `OBS-RUN-2c67e5ea-0084` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 10 | BOQ item 10 (p. 1) states amount 44889 for quantity 44889 at rate 571.5, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0085` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 10 | BOQ item 10 (p. 1) states amount 44889 for quantity 44889 at rate 571.5, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0086` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 11 | BOQ item 11 (p. 1) states amount 31607.6 for quantity 31607.6 at rate 37.11, differing from quantity x rate beyond th... |
| `OBS-RUN-2c67e5ea-0087` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 11 | BOQ item 11 (p. 1) states amount 75524.1 for quantity 75524.1 at rate 67.31, differing from quantity x rate beyond th... |
| `OBS-RUN-2c67e5ea-0088` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 12 | BOQ item 12 (p. 1) states amount 5664.31 for quantity 5664.31 at rate 4995.4, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0089` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 13 | BOQ item 13 (p. 1) states amount 999924 for quantity 999924 at rate 11.41, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0090` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 14 | BOQ item 14 (p. 1) states amount 39997 for quantity 39997 at rate 9871.14, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0091` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 15 | BOQ item 15 (p. 1) states amount 1553.6 for quantity 1553.6 at rate 9871.14, differing from quantity x rate beyond th... |
| `OBS-RUN-2c67e5ea-0092` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 16 | BOQ item 16 (p. 1) states amount 3360 for quantity 3360 at rate 3104.17, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0093` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 17 | BOQ item 17 (p. 1) states amount 6720 for quantity 6720 at rate 7689.32, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0094` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 582907 for quantity 582907 at rate 42.48, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0095` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 371235 for quantity 371235 at rate 42.48, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0096` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 10330 for quantity 10330 at rate 4995.4, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0097` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 1060 for quantity 1060 at rate 29093.6, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0098` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 1060 for quantity 1060 at rate 29093.6, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0099` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 2196.99 for quantity 2196.99 at rate 4995.4, differing from quantity x rate beyond th... |
| `OBS-RUN-2c67e5ea-0100` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 5948 for quantity 5948 at rate 4995.4, differing from quantity x rate beyond the 0.5%... |
| `OBS-RUN-2c67e5ea-0101` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 2 | BOQ item 2 (p. 1) states amount 1325 for quantity 1325 cum at rate 4995.4, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0102` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 698555 for quantity 698555 at rate 71.84, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0103` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 334112 for quantity 334112 at rate 47.6, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0104` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 30739.1 for quantity 30739.1 at rate 6101.1, differing from quantity x rate beyond th... |
| `OBS-RUN-2c67e5ea-0105` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 134.35 for quantity 134.35 at rate 84387.2, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0106` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 927 for quantity 927 at rate 1561.09, differing from quantity x rate beyond the 0.5% ... |
| `OBS-RUN-2c67e5ea-0107` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 49275 for quantity 49275 at rate 6144.47, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0108` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 129358 for quantity 129358 sqm at rate 1738.03, differing from quantity x rate beyond... |
| `OBS-RUN-2c67e5ea-0109` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 3 | BOQ item 3 (p. 1) states amount 889 for quantity 889 at rate 11355, differing from quantity x rate beyond the 0.5% or... |
| `OBS-RUN-2c67e5ea-0110` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount -86398.6 for quantity -86398.6 at rate 148.77, differing from quantity x rate beyond ... |
| `OBS-RUN-2c67e5ea-0111` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 5325 for quantity 5325 at rate 3242.53, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0112` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 2287.5 for quantity 2287.5 at rate 1811.39, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0113` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 8061 for quantity 8061 at rate 1561.09, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0114` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 2710.12 for quantity 2710.12 at rate 86052.1, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0115` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 264558 for quantity 264558 sqm at rate 664, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0116` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 2477.37 for quantity 2477.37 at rate 68210, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0117` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 4 | BOQ item 4 (p. 1) states amount 2477.37 for quantity 2477.37 at rate 68210, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0118` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 591267 for quantity 591267 at rate 148.77, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0119` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 1005.9 for quantity 1005.9 at rate 4738, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0120` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 1005.9 for quantity 1005.9 at rate 4738, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0121` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 1005.9 for quantity 1005.9 at rate 4738, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0122` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 135222 for quantity 135222 at rate 168.24, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0123` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 5 | BOQ item 5 (p. 1) states amount 67169.6 for quantity 67169.6 cum at rate 1561.09, differing from quantity x rate beyo... |
| `OBS-RUN-2c67e5ea-0124` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 2011.8 for quantity 2011.8 at rate 9031, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0125` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 2011.8 for quantity 2011.8 at rate 9031, differing from quantity x rate beyond the 0.... |
| `OBS-RUN-2c67e5ea-0126` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 36015.5 for quantity 36015.5 at rate 1809.05, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0127` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 28378 for quantity 28378 at rate 1028.35, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0128` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 31449 for quantity 31449 at rate 1561.09, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0129` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 6 | BOQ item 6 (p. 1) states amount 578446 for quantity 578446 cum at rate 271.24, differing from quantity x rate beyond ... |
| `OBS-RUN-2c67e5ea-0130` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 660856 for quantity 660856 at rate 168.24, differing from quantity x rate beyond the ... |
| `OBS-RUN-2c67e5ea-0131` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 39200.7 for quantity 39200.7 at rate 1811.39, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0132` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 48199.4 for quantity 48199.4 at rate 2126.04, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0133` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 573790 for quantity 573790 cum at rate 168.24, differing from quantity x rate beyond ... |
| `OBS-RUN-2c67e5ea-0134` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 607.5 for quantity 607.5 at rate 14017, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0135` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 607.5 for quantity 607.5 at rate 14017, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0136` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 7 | BOQ item 7 (p. 1) states amount 607.5 for quantity 607.5 at rate 14017, differing from quantity x rate beyond the 0.5... |
| `OBS-RUN-2c67e5ea-0137` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 8 | BOQ item 8 (p. 1) states amount 239392 for quantity 239392 at rate 1811.39, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0138` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 8 | BOQ item 8 (p. 1) states amount 30604.6 for quantity 30604.6 at rate 3104.17, differing from quantity x rate beyond t... |
| `OBS-RUN-2c67e5ea-0139` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 8 | BOQ item 8 (p. 1) states amount 25230 for quantity 25230 m at rate 12957.2, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0140` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 9 | BOQ item 9 (p. 1) states amount 261753 for quantity 261753 at rate 1825.12, differing from quantity x rate beyond the... |
| `OBS-RUN-2c67e5ea-0141` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item 9 | BOQ item 9 (p. 1) states amount 46927 for quantity 46927 at rate 7689.32, differing from quantity x rate beyond the 0... |
| `OBS-RUN-2c67e5ea-0142` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item Abs-Lighting:r6 | BOQ item Abs-Lighting:r6 (p. 1) states amount 88 for quantity 88 at rate 18393.1, differing from quantity x rate beyo... |
| `OBS-RUN-2c67e5ea-0143` | `P2-BOQ-LINE-ARITHMETIC` | `arithmetic` | `major` | BOQ arithmetic mismatch on item Abs-Lighting:r8 | BOQ item Abs-Lighting:r8 (p. 1) states amount 972 for quantity 972 at rate 34545.9, differing from quantity x rate be... |
| `OBS-RUN-2c67e5ea-0144` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 2 (p. 58) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0146` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 0 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0147` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 790.08 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0148` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 790.08 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0149` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1014.22 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0150` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 991.62 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0151` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1064.34 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0152` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 83.62 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0153` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1252.58 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0154` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 851 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0155` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 0 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0156` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 790.08 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0157` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 790.08 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0158` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1014.22 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0159` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 991.62 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0160` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 83.62 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0161` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1179.86 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0162` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 191593080 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0163` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 19.16 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0164` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 526926550 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0165` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 878180530 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0166` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 4 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0167` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 8444.55 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0168` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 8444.55 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0169` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 8444.55 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0170` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 129358 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0171` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 234.67 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0172` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 234.67 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0173` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 1 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0174` | `P2-BOQ-TOTAL-MISMATCH` | `arithmetic` | `major` | BOQ stated total does not match sum of line amounts | Stated BOQ total 35025.8 (p. 1) does not equal the sum of BOQ line amounts within the Rs 1 tolerance. |
| `OBS-RUN-2c67e5ea-0176` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0177` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0178` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 29.31 (p. 1). |
| `OBS-RUN-2c67e5ea-0179` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 54211.2 (p. 1). |
| `OBS-RUN-2c67e5ea-0180` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 28296 (p. 1). |
| `OBS-RUN-2c67e5ea-0181` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 7 (p. 1). |
| `OBS-RUN-2c67e5ea-0182` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 7 (p. 1). |
| `OBS-RUN-2c67e5ea-0183` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 1525 (p. 1). |
| `OBS-RUN-2c67e5ea-0184` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 12092 (p. 1). |
| `OBS-RUN-2c67e5ea-0185` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 980.56 (p. 1). |
| `OBS-RUN-2c67e5ea-0186` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0187` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 79147 (p. 1). |
| `OBS-RUN-2c67e5ea-0188` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 15958 (p. 1). |
| `OBS-RUN-2c67e5ea-0189` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0190` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 23170 (p. 1). |
| `OBS-RUN-2c67e5ea-0191` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0192` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0193` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 70072 (p. 1). |
| `OBS-RUN-2c67e5ea-0194` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 1 with conflicting quantities | BOQ item code 1 appears with quantity 0 (p. 1) and again with quantity 70072 (p. 1). |
| `OBS-RUN-2c67e5ea-0195` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 50 (p. 1). |
| `OBS-RUN-2c67e5ea-0196` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 50 (p. 1). |
| `OBS-RUN-2c67e5ea-0197` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 50 (p. 1). |
| `OBS-RUN-2c67e5ea-0198` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 2422.37 (p. 1). |
| `OBS-RUN-2c67e5ea-0199` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 4050.93 (p. 1). |
| `OBS-RUN-2c67e5ea-0200` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 814 (p. 1). |
| `OBS-RUN-2c67e5ea-0201` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 44889 (p. 1). |
| `OBS-RUN-2c67e5ea-0202` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 44889 (p. 1). |
| `OBS-RUN-2c67e5ea-0203` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 18.9 (p. 1). |
| `OBS-RUN-2c67e5ea-0204` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 10 with conflicting quantities | BOQ item code 10 appears with quantity 1 (p. 1) and again with quantity 75 (p. 1). |
| `OBS-RUN-2c67e5ea-0205` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 11 with conflicting quantities | BOQ item code 11 appears with quantity 2 (p. 1) and again with quantity 31607.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0206` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 11 with conflicting quantities | BOQ item code 11 appears with quantity 2 (p. 1) and again with quantity 75524.1 (p. 1). |
| `OBS-RUN-2c67e5ea-0207` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 11 with conflicting quantities | BOQ item code 11 appears with quantity 2 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0208` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 11 with conflicting quantities | BOQ item code 11 appears with quantity 2 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0209` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 12 with conflicting quantities | BOQ item code 12 appears with quantity 0 (p. 1) and again with quantity 20837.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0210` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 12 with conflicting quantities | BOQ item code 12 appears with quantity 0 (p. 1) and again with quantity 5664.31 (p. 1). |
| `OBS-RUN-2c67e5ea-0211` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 13 with conflicting quantities | BOQ item code 13 appears with quantity 999924 (p. 1) and again with quantity 51120 (p. 1). |
| `OBS-RUN-2c67e5ea-0212` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 13 with conflicting quantities | BOQ item code 13 appears with quantity 999924 (p. 1) and again with quantity 24 (p. 1). |
| `OBS-RUN-2c67e5ea-0213` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 13 with conflicting quantities | BOQ item code 13 appears with quantity 999924 (p. 1) and again with quantity 24 (p. 1). |
| `OBS-RUN-2c67e5ea-0214` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 14 with conflicting quantities | BOQ item code 14 appears with quantity 39997 (p. 1) and again with quantity 38840 (p. 1). |
| `OBS-RUN-2c67e5ea-0215` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 14 with conflicting quantities | BOQ item code 14 appears with quantity 39997 (p. 1) and again with quantity 88 (p. 1). |
| `OBS-RUN-2c67e5ea-0216` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 14 with conflicting quantities | BOQ item code 14 appears with quantity 39997 (p. 1) and again with quantity 88 (p. 1). |
| `OBS-RUN-2c67e5ea-0217` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 15 with conflicting quantities | BOQ item code 15 appears with quantity 3360 (p. 1) and again with quantity 1553.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0218` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 15 with conflicting quantities | BOQ item code 15 appears with quantity 3360 (p. 1) and again with quantity 452 (p. 1). |
| `OBS-RUN-2c67e5ea-0219` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 15 with conflicting quantities | BOQ item code 15 appears with quantity 3360 (p. 1) and again with quantity 452 (p. 1). |
| `OBS-RUN-2c67e5ea-0220` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 16 with conflicting quantities | BOQ item code 16 appears with quantity 3360 (p. 1) and again with quantity 124 (p. 1). |
| `OBS-RUN-2c67e5ea-0221` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 16 with conflicting quantities | BOQ item code 16 appears with quantity 3360 (p. 1) and again with quantity 124 (p. 1). |
| `OBS-RUN-2c67e5ea-0222` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 16 with conflicting quantities | BOQ item code 16 appears with quantity 3360 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0223` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 16 with conflicting quantities | BOQ item code 16 appears with quantity 3360 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0224` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 17 with conflicting quantities | BOQ item code 17 appears with quantity 6720 (p. 1) and again with quantity 32133 (p. 1). |
| `OBS-RUN-2c67e5ea-0225` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 17 with conflicting quantities | BOQ item code 17 appears with quantity 6720 (p. 1) and again with quantity 32133 (p. 1). |
| `OBS-RUN-2c67e5ea-0226` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 582907 (p. 1). |
| `OBS-RUN-2c67e5ea-0227` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 3353 (p. 1). |
| `OBS-RUN-2c67e5ea-0228` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 3353 (p. 1). |
| `OBS-RUN-2c67e5ea-0229` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 3353 (p. 1). |
| `OBS-RUN-2c67e5ea-0230` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0231` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0232` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0233` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 371235 (p. 1). |
| `OBS-RUN-2c67e5ea-0234` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 10330 (p. 1). |
| `OBS-RUN-2c67e5ea-0235` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 10328 (p. 1). |
| `OBS-RUN-2c67e5ea-0236` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 20 (p. 1). |
| `OBS-RUN-2c67e5ea-0237` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 1060 (p. 1). |
| `OBS-RUN-2c67e5ea-0238` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 1060 (p. 1). |
| `OBS-RUN-2c67e5ea-0239` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 17130 (p. 1). |
| `OBS-RUN-2c67e5ea-0240` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 2196.99 (p. 1). |
| `OBS-RUN-2c67e5ea-0241` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 107340 (p. 1). |
| `OBS-RUN-2c67e5ea-0242` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 5948 (p. 1). |
| `OBS-RUN-2c67e5ea-0243` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 1325 (p. 1). |
| `OBS-RUN-2c67e5ea-0244` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 238 (p. 1). |
| `OBS-RUN-2c67e5ea-0245` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 238 (p. 1). |
| `OBS-RUN-2c67e5ea-0246` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 5703 (p. 1). |
| `OBS-RUN-2c67e5ea-0247` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 2 with conflicting quantities | BOQ item code 2 appears with quantity 0 (p. 1) and again with quantity 5703 (p. 1). |
| `OBS-RUN-2c67e5ea-0248` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 698555 (p. 1). |
| `OBS-RUN-2c67e5ea-0249` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 67.4 (p. 1). |
| `OBS-RUN-2c67e5ea-0250` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 67.4 (p. 1). |
| `OBS-RUN-2c67e5ea-0251` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 67.4 (p. 1). |
| `OBS-RUN-2c67e5ea-0252` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0253` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0254` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 223.89 (p. 1). |
| `OBS-RUN-2c67e5ea-0255` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 334112 (p. 1). |
| `OBS-RUN-2c67e5ea-0256` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 30739.1 (p. 1). |
| `OBS-RUN-2c67e5ea-0257` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 22808 (p. 1). |
| `OBS-RUN-2c67e5ea-0258` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 12762.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0259` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0260` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 134.35 (p. 1). |
| `OBS-RUN-2c67e5ea-0261` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 927 (p. 1). |
| `OBS-RUN-2c67e5ea-0262` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 49275 (p. 1). |
| `OBS-RUN-2c67e5ea-0263` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 129358 (p. 1). |
| `OBS-RUN-2c67e5ea-0264` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 635 (p. 1). |
| `OBS-RUN-2c67e5ea-0265` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 635 (p. 1). |
| `OBS-RUN-2c67e5ea-0266` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 889 (p. 1). |
| `OBS-RUN-2c67e5ea-0267` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 635 (p. 1). |
| `OBS-RUN-2c67e5ea-0268` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 35391 (p. 1). |
| `OBS-RUN-2c67e5ea-0269` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 3 with conflicting quantities | BOQ item code 3 appears with quantity 0 (p. 1) and again with quantity 35391 (p. 1). |
| `OBS-RUN-2c67e5ea-0270` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0271` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0272` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0273` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity -86398.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0274` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 461.09 (p. 1). |
| `OBS-RUN-2c67e5ea-0275` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 5325 (p. 1). |
| `OBS-RUN-2c67e5ea-0276` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 2287.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0277` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 1050 (p. 1). |
| `OBS-RUN-2c67e5ea-0278` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 8061 (p. 1). |
| `OBS-RUN-2c67e5ea-0279` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 1545 (p. 1). |
| `OBS-RUN-2c67e5ea-0280` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 2710.12 (p. 1). |
| `OBS-RUN-2c67e5ea-0281` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 264558 (p. 1). |
| `OBS-RUN-2c67e5ea-0282` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 68 (p. 1). |
| `OBS-RUN-2c67e5ea-0283` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 68 (p. 1). |
| `OBS-RUN-2c67e5ea-0284` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 2477.37 (p. 1). |
| `OBS-RUN-2c67e5ea-0285` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 4 with conflicting quantities | BOQ item code 4 appears with quantity 1005.9 (p. 1) and again with quantity 2477.37 (p. 1). |
| `OBS-RUN-2c67e5ea-0286` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 591267 (p. 1). |
| `OBS-RUN-2c67e5ea-0287` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 1005.9 (p. 1). |
| `OBS-RUN-2c67e5ea-0288` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 1005.9 (p. 1). |
| `OBS-RUN-2c67e5ea-0289` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 1005.9 (p. 1). |
| `OBS-RUN-2c67e5ea-0290` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0291` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0292` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 82.72 (p. 1). |
| `OBS-RUN-2c67e5ea-0293` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 135222 (p. 1). |
| `OBS-RUN-2c67e5ea-0294` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 2287.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0295` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 52415 (p. 1). |
| `OBS-RUN-2c67e5ea-0296` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 67169.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0297` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 400 (p. 1). |
| `OBS-RUN-2c67e5ea-0298` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 400 (p. 1). |
| `OBS-RUN-2c67e5ea-0299` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0300` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 2 (p. 1). |
| `OBS-RUN-2c67e5ea-0301` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 15330 (p. 1). |
| `OBS-RUN-2c67e5ea-0302` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 5 with conflicting quantities | BOQ item code 5 appears with quantity 0 (p. 1) and again with quantity 15330 (p. 1). |
| `OBS-RUN-2c67e5ea-0303` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 2011.8 (p. 1). |
| `OBS-RUN-2c67e5ea-0304` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 2011.8 (p. 1). |
| `OBS-RUN-2c67e5ea-0305` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 1215 (p. 1). |
| `OBS-RUN-2c67e5ea-0306` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 1215 (p. 1). |
| `OBS-RUN-2c67e5ea-0307` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 1215 (p. 1). |
| `OBS-RUN-2c67e5ea-0308` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 36015.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0309` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 28378 (p. 1). |
| `OBS-RUN-2c67e5ea-0310` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 18250 (p. 1). |
| `OBS-RUN-2c67e5ea-0311` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 31449 (p. 1). |
| `OBS-RUN-2c67e5ea-0312` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 578446 (p. 1). |
| `OBS-RUN-2c67e5ea-0313` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 22 (p. 1). |
| `OBS-RUN-2c67e5ea-0314` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 22 (p. 1). |
| `OBS-RUN-2c67e5ea-0315` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 70 (p. 1). |
| `OBS-RUN-2c67e5ea-0316` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 70 (p. 1). |
| `OBS-RUN-2c67e5ea-0317` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 12775 (p. 1). |
| `OBS-RUN-2c67e5ea-0318` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 6 with conflicting quantities | BOQ item code 6 appears with quantity 0 (p. 1) and again with quantity 12775 (p. 1). |
| `OBS-RUN-2c67e5ea-0319` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 20 (p. 1). |
| `OBS-RUN-2c67e5ea-0320` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 20 (p. 1). |
| `OBS-RUN-2c67e5ea-0321` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0322` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0323` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0324` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 39200.7 (p. 1). |
| `OBS-RUN-2c67e5ea-0325` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 48199.4 (p. 1). |
| `OBS-RUN-2c67e5ea-0326` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 18250 (p. 1). |
| `OBS-RUN-2c67e5ea-0327` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 573790 (p. 1). |
| `OBS-RUN-2c67e5ea-0328` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 607.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0329` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 607.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0330` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 7 with conflicting quantities | BOQ item code 7 appears with quantity 660856 (p. 1) and again with quantity 607.5 (p. 1). |
| `OBS-RUN-2c67e5ea-0331` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 10 (p. 1). |
| `OBS-RUN-2c67e5ea-0332` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0333` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0334` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0335` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 30604.6 (p. 1). |
| `OBS-RUN-2c67e5ea-0336` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0337` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 25230 (p. 1). |
| `OBS-RUN-2c67e5ea-0338` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 496 (p. 1). |
| `OBS-RUN-2c67e5ea-0339` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 496 (p. 1). |
| `OBS-RUN-2c67e5ea-0340` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 8 with conflicting quantities | BOQ item code 8 appears with quantity 239392 (p. 1) and again with quantity 496 (p. 1). |
| `OBS-RUN-2c67e5ea-0341` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 8 (p. 1). |
| `OBS-RUN-2c67e5ea-0342` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 8 (p. 1). |
| `OBS-RUN-2c67e5ea-0343` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0344` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0345` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 5 (p. 1). |
| `OBS-RUN-2c67e5ea-0346` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 46927 (p. 1). |
| `OBS-RUN-2c67e5ea-0347` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0348` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 18250 (p. 1). |
| `OBS-RUN-2c67e5ea-0349` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0350` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 0 (p. 1). |
| `OBS-RUN-2c67e5ea-0351` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 960 (p. 1). |
| `OBS-RUN-2c67e5ea-0352` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 960 (p. 1). |
| `OBS-RUN-2c67e5ea-0353` | `P2-BOQ-DUPLICATE-CODE` | `arithmetic` | `major` | Duplicate BOQ item code 9 with conflicting quantities | BOQ item code 9 appears with quantity 261753 (p. 1) and again with quantity 960 (p. 1). |

## Unlabelled Drawing Findings (Excluded from Seeded Metric)

_Count: 1 observation(s) originating on unlabelled drawings (NH 753B - Plan & Profile.pdf, Netrang Road Furniture Drawing.pdf)._

| Observation ID | Rule ID | Category | Severity | Title |
|---|---|---|---|---|
| `OBS-RUN-2c67e5ea-0067` | `P1-STRUCT-MISSING-IN-SCHEDULE` | `cross_document` | `critical` | Structure B-10 missing from schedule |

## B-1 Verification on Full Run

- **Present:** `True` (`count=3`)
  - `OBS-RUN-2c67e5ea-0001` (`P1-STRUCT-MISSING-IN-DRAWING`, `critical`): Structure B-1 missing from drawings
  - `OBS-RUN-2c67e5ea-0034` (`P1-STRUCT-MISSING-IN-TEXT`, `critical`): Structure B-1 missing from DPR text
  - `OBS-RUN-2c67e5ea-0067` (`P1-STRUCT-MISSING-IN-SCHEDULE`, `critical`): Structure B-10 missing from schedule

## Out-of-Scope Files / Units

- `evidence:EV-DOC-2402caaa-00001:p1` (`out_of_scope`)
- `evidence:EV-DOC-cf09db14-00001:p1` (`out_of_scope`)
