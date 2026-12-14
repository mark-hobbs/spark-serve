---
name: plain-writing
description: Write or revise spark-serve's setup instructions, test reports, commit messages and pull request descriptions. Use for repository prose and for the deslopify command.
license: MIT
metadata:
  author: Full Stack Data Lab and WInE Lab at CMU
  homepage: https://docwriter.org
---

# Plain writing

- Use concise, formal British English. Choose familiar words and direct verbs. Use `spark-serve` for the repository, `Qwen3-Coder-Next-FP8` for the model and `qwen-coder` for the default served model name.
- In setup instructions, identify where commands run and which endpoint the client uses. The vLLM API listens on port 8000. The dashboard on port 8001 records proxied requests and saves full request and response bodies in `traffic.sqlite3`. Use [README.md](../../README.md) for the documented commands and paths.
- Describe the workload before reporting results. For the synthetic context test, give the model, hardware, prompt and output token budgets, and retrieval outcome. Label time to first token and total elapsed time separately. Qualify performance claims by the measured workload and any known caching or concurrency conditions. Use [context_test.py](../../scripts/context_test.py) for the measurement definitions.
- Use complete sentences and sentence case in headings. Keep each paragraph on one topic. Omit filler, slogans, analogies and rhetorical questions. Use full stops or conjunctions between clauses and write ranges with `to`.
- Keep existing commands, numerical values, citations and conclusions when editing for style. Give figures and tables enough context to identify units, test cases and measured quantities.

When the user asks for `/plain-writing deslopify`, return only the revised passage or previous response. Start with the main conclusion and retain the technical details needed to understand it.

Follow [Ernest Gowers's Plain Words](https://en.wikipedia.org/wiki/The_Complete_Plain_Words) and [Mark Hobbs's introduction to Bayesian inference](https://mark-hobbs.github.io/posts/bayesian-inference) as writing references.
