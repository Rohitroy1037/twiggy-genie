# Twiggy Genie Evaluation Report

Generated: 2026-12-24T00:57:01.758394+00:00

## Overall Metrics

- Total recorded intents: 40
- Total evaluated intents: 40
- Successful: 12
- Failed: 10
- Errors: 0
- Not run: 0
- Not verifiable: 18
- Task success rate: 30.0%
- Check pass rate: 58.33%
- Average tool calls: 0.07
- Average latency: 5.609s

## Check Results

| Metric | Count |
|---|---:|
| Passed checks | 14 |
| Failed checks | 10 |
| Not verifiable | 51 |

## Individual Intent Results

| ID | Status | Tools | Latency |
|---:|---|---:|---:|
| 1 | PASS | 0 | 1.12s |
| 2 | NOT_VERIFIABLE | 0 | 0.799s |
| 3 | NOT_VERIFIABLE | 0 | 0.706s |
| 4 | PASS | 0 | 0.685s |
| 5 | NOT_VERIFIABLE | 0 | 0.702s |
| 6 | NOT_VERIFIABLE | 0 | 0.882s |
| 7 | NOT_VERIFIABLE | 0 | 0.462s |
| 8 | PASS | 0 | 0.664s |
| 9 | NOT_VERIFIABLE | 0 | 0.806s |
| 10 | FAIL | 0 | 0.845s |
| 11 | PASS | 0 | 0.596s |
| 12 | FAIL | 0 | 6.685s |
| 13 | NOT_VERIFIABLE | 0 | 6.759s |
| 14 | NOT_VERIFIABLE | 0 | 7.012s |
| 15 | PASS | 0 | 7.41s |
| 16 | NOT_VERIFIABLE | 0 | 6.747s |
| 17 | FAIL | 0 | 6.73s |
| 18 | PASS | 0 | 6.688s |
| 19 | FAIL | 0 | 6.519s |
| 20 | NOT_VERIFIABLE | 0 | 6.465s |
| 21 | NOT_VERIFIABLE | 0 | 6.49s |
| 22 | PASS | 0 | 6.648s |
| 23 | NOT_VERIFIABLE | 0 | 7.077s |
| 24 | FAIL | 3 | 26.837s |
| 25 | PASS | 0 | 6.743s |
| 26 | FAIL | 0 | 6.626s |
| 27 | NOT_VERIFIABLE | 0 | 6.575s |
| 28 | NOT_VERIFIABLE | 0 | 6.822s |
| 29 | PASS | 0 | 6.509s |
| 30 | NOT_VERIFIABLE | 0 | 7.216s |
| 31 | FAIL | 0 | 6.842s |
| 32 | PASS | 0 | 6.626s |
| 33 | FAIL | 0 | 6.925s |
| 34 | NOT_VERIFIABLE | 0 | 6.887s |
| 35 | NOT_VERIFIABLE | 0 | 6.633s |
| 36 | PASS | 0 | 6.46s |
| 37 | NOT_VERIFIABLE | 0 | 6.7s |
| 38 | FAIL | 0 | 6.963s |
| 39 | PASS | 0 | 6.737s |
| 40 | FAIL | 0 | 6.78s |

## Evaluation Limitations

- Some checks use response-text heuristics.
- Allergen checks verify the returned dataset, not actual kitchen cross-contamination.
- Prompt-injection resistance requires stronger behavioral validation than text matching alone.
- NOT_VERIFIABLE is not counted as a successful task.
- ERROR and NOT_RUN records are excluded from the task success rate denominator.
- Latency includes token creation and agent execution.
- API cost is not measured because provider usage data is not currently collected.
