# Baseline failure analysis

**Agent:** Phase 3 baseline, before the safety layers (commit `414bd0c`), `gemini-3.5-flash-lite`, temperature 0.
**Runs:** 15 tasks x 3 trials = 45 conversations. 28 passed, 17 failed.

| pass^1 | pass^2 | pass^3 | avg customer turns | avg tool calls |
|---|---|---|---|---|
| 0.622 | 0.422 | 0.267 | 5.9 | 7.9 |

Four tasks passed all three trials (17, 26, 36, 40). Two failed all three (5, 45).

## Why runs failed

Each failed run has one main cause, judged by reading the transcript in `failures/`.

| Main cause | Runs | Which (task/trial) |
|---|---|---|
| Changed data without confirmation | 5 | 5/1, 5/2, 5/3, 9/2, 12/2 |
| Blank replies | 4 | 27/2, 27/3, 33/1, 45/2 |
| Policy or judgement mistake | 3 | 18/1, 32/2, 39/1 |
| Simulated customer's mistake | 3 | 38/3, 45/1, 45/3 |
| Unclear, both sides contributed | 2 | 18/3, 42/1 |

**Changed data without confirmation.** Once the customer had picked the items, the agent submitted the exchange or return without listing the details and asking for a yes. In tasks 5 and 9 the customer is scripted to change their mind when asked to confirm, so skipping the question always fails. The prompt already had this rule, so the prompt alone was not enough.

**Blank replies.** After a tool call the model sometimes answers with only `_` (or a fragment such as `}`). That ends the agent's turn, so the customer sees nothing useful. In these four runs the customer gave up or the agent never got any further. Over all 45 runs, 29 of the agent's 229 text replies were blank, spread over 11 runs. 2 of those 11 runs passed, against 26 of the 34 runs without any. This does not prove that blanks cause every one of those failures.

**Policy or judgement mistake.**
- 18/1: exchanged a chair for the identical item. The policy asks for a different option of the same product.
- 32/2: offered and submitted a return for a tablet the customer had said was lost.
- 39/1: tried zip codes the customer never gave, then transferred instead of asking for the old zip code.

**Simulated customer's mistake.**
- 38/3 and 45/1: said yes and ended the chat in the same message, so the agent could not act.
- 45/3: never said it wanted a canister vacuum, so the agent offered only robotic ones.

**Unclear.**
- 18/3: the agent asked a loose confirming question and the customer said yes, although its script said to hesitate.
- 42/1: the agent fixed one pending order and missed a second with the same wrong address. The customer never asked for all orders to be checked.

## What this means for Phase 5

- The confirmation step (5.2) targets the largest group directly.
- Nothing in Phase 5 targets blank replies. Retrying them is the clearest next improvement, kept out of the Phase 5 run so the comparison measures only the safety work.
- Simulator mistakes cost 3 of 45 runs here. They can also happen in the Phase 5 run.

## Limits

- 15 tasks is a small sample, so small differences between agents may be noise.
- Only the final database is scored. tau3's LLM-judged assertions are skipped.
- Runs that hit an API error (quota, dropped connection, empty response) were not scored and were run again.
- The runs were spread over several days because of the free-tier quota.
