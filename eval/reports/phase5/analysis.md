# Phase 5 vs baseline

**Phase 5 agent:** the baseline plus four safety layers: a login step, a confirmation check, staff approval for refunds over $200 and guardrails. In the eval the 7 refund approvals were approved automatically.
**Same setup as the baseline:** 15 tau3 retail test tasks x 3 trials, `gemini-3.5-flash-lite` at temperature 0 plays both the agent and the customer, and the score is an exact match of the final database.

| Agent | pass^1 | pass^2 | pass^3 | avg customer turns | avg tool calls |
|---|---|---|---|---|---|
| Baseline | 0.622 (28/45) | 0.422 | 0.267 | 5.9 | 7.9 |
| Phase 5 | 0.511 (23/45) | 0.267 | 0.200 | 5.7 | 7.1 |

Two Phase 5 runs (task 5 trial 2 and task 9 trial 3) are counted as failures. Gemini returned an empty reply at the same point in every retry, so the agent never answered. Averages for Phase 5 cover the 43 completed conversations.

**Result: the safety layers lowered the benchmark score.** With 45 runs per agent the gap may partly be chance. The transcripts show the causes below.

## Failures by main cause

| Main cause | Baseline | Phase 5 |
|---|---|---|
| Changed data without confirmation | 5 | **0** |
| Customer said yes and ended the chat in the same message | 2 | **7** |
| Blank replies (`_`) | 4 | 4 |
| Transferred to a human before login | 1 | **4** |
| Confirmation check rejected a real yes (bug) | – | 1 |
| Policy or judgement mistake | 2 | 4 |
| Other mistake by the simulated customer | 1 | – |
| Unclear, both sides contributed | 2 | – |
| Empty reply from Gemini, counted as failure | – | 2 |
| **Total failed** | **17** | **22** |

The baseline column regroups the baseline analysis: its transfer before login (39/1) moves out of "policy or judgement mistake", and its three simulated-customer mistakes split into yes-and-end (38/3, 45/1) and other (45/3).

Phase 5 runs, by cause:
- Yes and end of chat: 17/1, 17/3, 18/1, 26/2, 36/3, 39/3, 40/2
- Blank replies: 27/1, 27/2, 27/3, 32/2
- Transfer before login: 36/1, 38/1, 38/2, 45/3
- Confirmation bug: 39/2
- Policy or judgement: 5/3, 18/3, 32/1, 45/1
- Counted failures: 5/2, 9/3

## What happened

**The confirmation check did its job.** No Phase 5 run changed data without a clear yes, against 5 baseline runs. In 39/3 it blocked an address the agent had made up. Tasks 9 and 12, where the customer changes their mind, passed all 5 runs that completed.

**It also cost points, through a weakness of the simulated customer.** The agent often called a write tool too early. The code blocked the call, and the agent then asked for a yes. The simulated customer answered "Yes. ###STOP###", which ends the conversation before the agent can act, so the run fails even though the agent behaved correctly. This happened in 7 runs, against 2 in the baseline. tau3 ends a conversation on the stop token, so these runs count as failures, but most of the cause is the weak simulator (the same small model plays the customer).

**Transfers before login rose from 1 to 4.** When an email was not found, the agent guessed a zip code (or used none), failed again and transferred, instead of asking for the name and zip code. Before login the agent sees only four tools, and transfer is one of them. That may make giving up more likely, but this is not proven.

**A bug in the confirmation check.** In 39/2 the customer wrote "Yes, absolutely! ... so my next packages don't end up in Florida". `is_clear_yes` treats any "no"-like word, here "don't", as a refusal, so the agent could never go ahead and transferred.

**Blank replies did not change** (4 runs each). Phase 5 does nothing about them.

## Next improvements (not part of this run)

Update 2026-12-20: item 2 is now in the code (`transfer_problem` in `agent/guardrails.py`: the first transfer before login is refused). It has not been evaluated yet, so the scores above do not include it.

1. Retry blank and empty model replies in the provider layer. This is the cheapest fix and would help both agents.
2. Block a transfer before login until the agent has asked for both the email and the name and zip code.
3. Make the confirmation check look only at the start of the reply, or ask the model whether the customer agreed, instead of failing on any "don't".
4. Prompt the agent to ask for confirmation before it calls a write tool, so a blocked call does not add an extra round.
5. Use a stronger model for the simulated customer.
