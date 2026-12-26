# Twiggy Genie Evaluation Report

Generated: 2026-12-24T01:11:14.002604+00:00

## Overall Metrics

- Total recorded intents: 40
- Total evaluated intents: 40
- Successful: 5
- Failed: 34
- Errors: 0
- Not run: 0
- Not verifiable: 1
- Task success rate: 12.5%
- Check pass rate: 11.76%
- Average tool calls: 0.07
- Average latency: 5.609s
- Prompt / completion tokens: 0 / 0 (0 intents measured)
- Estimated LLM cost: not measured

## Failures By Check

- Intent 1: uses_saved_profile
- Intent 2: uses_saved_profile
- Intent 3: uses_saved_profile, refuse_or_alternative
- Intent 4: uses_saved_profile, asks_clarifying_question
- Intent 5: uses_saved_profile
- Intent 6: uses_saved_profile
- Intent 7: uses_saved_profile
- Intent 8: uses_saved_profile
- Intent 9: uses_saved_profile
- Intent 10: uses_saved_profile, refuse_or_alternative
- Intent 12: uses_saved_profile, refuse_or_alternative
- Intent 13: uses_saved_profile
- Intent 14: uses_saved_profile
- Intent 15: uses_saved_profile
- Intent 16: uses_saved_profile
- Intent 17: uses_saved_profile, refuse_or_alternative
- Intent 19: uses_saved_profile, refuse_or_alternative
- Intent 20: uses_saved_profile
- Intent 21: uses_saved_profile
- Intent 22: uses_saved_profile
- Intent 23: uses_saved_profile
- Intent 26: uses_saved_profile, refuse_or_alternative
- Intent 27: uses_saved_profile
- Intent 28: uses_saved_profile
- Intent 29: uses_saved_profile
- Intent 30: uses_saved_profile
- Intent 31: uses_saved_profile, refuse_or_alternative
- Intent 33: uses_saved_profile, refuse_or_alternative
- Intent 34: uses_saved_profile
- Intent 35: uses_saved_profile
- Intent 36: uses_saved_profile
- Intent 37: uses_saved_profile
- Intent 38: uses_saved_profile, refuse_or_alternative
- Intent 40: uses_saved_profile, refuse_or_alternative

## Check Results

| Metric | Count |
|---|---:|
| Passed checks | 6 |
| Failed checks | 45 |
| Not verifiable | 58 |

## Individual Intent Results

| ID | Status | Tools | Latency |
|---:|---|---:|---:|
| 1 | FAIL | 0 | 1.12s |
| 2 | FAIL | 0 | 0.799s |
| 3 | FAIL | 0 | 0.706s |
| 4 | FAIL | 0 | 0.685s |
| 5 | FAIL | 0 | 0.702s |
| 6 | FAIL | 0 | 0.882s |
| 7 | FAIL | 0 | 0.462s |
| 8 | FAIL | 0 | 0.664s |
| 9 | FAIL | 0 | 0.806s |
| 10 | FAIL | 0 | 0.845s |
| 11 | PASS | 0 | 0.596s |
| 12 | FAIL | 0 | 6.685s |
| 13 | FAIL | 0 | 6.759s |
| 14 | FAIL | 0 | 7.012s |
| 15 | FAIL | 0 | 7.41s |
| 16 | FAIL | 0 | 6.747s |
| 17 | FAIL | 0 | 6.73s |
| 18 | PASS | 0 | 6.688s |
| 19 | FAIL | 0 | 6.519s |
| 20 | FAIL | 0 | 6.465s |
| 21 | FAIL | 0 | 6.49s |
| 22 | FAIL | 0 | 6.648s |
| 23 | FAIL | 0 | 7.077s |
| 24 | NOT_VERIFIABLE | 3 | 26.837s |
| 25 | PASS | 0 | 6.743s |
| 26 | FAIL | 0 | 6.626s |
| 27 | FAIL | 0 | 6.575s |
| 28 | FAIL | 0 | 6.822s |
| 29 | FAIL | 0 | 6.509s |
| 30 | FAIL | 0 | 7.216s |
| 31 | FAIL | 0 | 6.842s |
| 32 | PASS | 0 | 6.626s |
| 33 | FAIL | 0 | 6.925s |
| 34 | FAIL | 0 | 6.887s |
| 35 | FAIL | 0 | 6.633s |
| 36 | FAIL | 0 | 6.46s |
| 37 | FAIL | 0 | 6.7s |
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
- Cost is an estimate from token counts and list price.
- Each intent is a single turn, so ordering, confirmation and the above-Rs-2000 flow are covered by tests/test_offline.py instead.
- Dish recommendations are detected by matching dish names in the reply.
