# CrossCodeEval: second-model replication (declared before running)

Question: does the Layer 6 result (HeadsUp vs the official vector RAG) hold with a different model?

- Model: gpt-6.3-astra, reasoning effort low (Layer 6 used gpt-6.1-sol, low).
- Everything else is unchanged from PREREG_CCEVAL.md: the same 400 official test tasks (data/cceval/test400.json),
  the same saved contexts (eval/layer6/ctx_test), the same prompt, token cap, scoring and paired statistics.
- Arms: vector and headsup only. No tuning, no reruns of individual tasks, no task is dropped.
- Run file: eval/layer6/runs_test_gpt_63_astra.jsonl. Result: eval/results/layer6_cceval_gpt_63_astra.json.
- Reported whatever the outcome, including a smaller gain or a loss.

Command: `python eval/run_cceval.py run --model gpt-6.3-astra --effort low` then `report` with the same flags.
