# Groundcheck

Groundcheck checks each claim in a support answer against a policy. It quotes the matching passage, explains the verdict and can flag required facts the answer missed. All decisions run locally in Python.

![Groundcheck reviews three claims and highlights the two-day refund promise against the five-day policy.](docs/groundcheck.png)

## Run it

Use Python 3.10 or newer. The default checker needs only the standard library. From the repository folder, run the mixed example with one command.

```sh
python groundcheck.py
```

To try the browser interface, run `python groundcheck.py --web` and open [localhost](http://127.0.0.1:8765/). Press Ctrl+C in the terminal to stop the server. The page sends text only to the local Python process. Opening the HTML file directly won't start Python.

In the browser, open a UTF-8 `.txt` policy or paste text, then press **Ctrl+Enter** (⌘+Enter on Mac) to check the answer. Choose a verdict count to filter the results. Choose it again to show all claims. Select a policy quote to jump to that passage. **Copy review** copies the complete report, including hidden claims and missing facts.

On smaller screens, switch between **Inputs** and **Claim review**. Trying an example keeps your custom text under **Your draft** until you close or reload the page.

### Why three verdicts?

Run `python groundcheck.py --example ranges`. The policy says **Delivery takes 3–5 days.**

| Answer claim | Verdict | Reason |
| --- | --- | --- |
| Your order will arrive within five days. | Supported | Every possible delivery time fits within five days. |
| Delivery takes exactly 4 days. | Unsupported | Four days is possible, but the policy doesn't guarantee it. |
| Delivery takes at least 6 days. | Contradicted | Six days or more falls outside the policy range. |

The other [examples](examples.json) are `mixed`, `supported`, `unsupported`, `paraphrase`, `limits`, `contradiction`, `omission` and `unrelated`.

## Check your own answer

Use the browser, pass two UTF-8 files, or call the function directly.

```sh
python groundcheck.py policy.txt answer.txt
python groundcheck.py policy.txt answer.txt --required facts.txt --json
```

```python
from checker import check

report = check(
    reference="Orders ship within 48 hours. Pickup is free.",
    answer="Orders are dispatched within two days.",
    required=["Pickup is free."],
)
print(report["results"][0]["verdict"])  # supported
print(report["missing"])                # ['Pickup is free.']
```

Each result contains the original claim, verdict, evidence and reason. Optional required facts go one per line. Groundcheck reports a fact under `missing` only if the policy supports it and the supported parts of the answer fail to cover it. Requirements the policy can't verify go under `unverified`.

## How it works

1. [checker.py](checker.py) splits the text into sentences and simple clauses. It keeps explicit conditions together, [normalizes common English support phrases](language.py), and compares each claim with individual policy passages. It retains the original text for citations. Conflicting passages trigger review.
2. [quantities.py](quantities.py) checks the surrounding words and units, then compares decimal intervals. It handles exact values, open and closed bounds, currency, percentages, durations, storage, counts and whole-hour clock times. It converts hours, days and weeks using 24-hour days. Business days stay separate. Delivery guarantees and eligibility rules run in opposite directions. A 30-day return window permits a return within 14 days. A 14-day promise doesn't establish a 30-day window.
3. [inference.py](inference.py) uses the [optional local model](semantic.py) for unresolved claims. It checks for changed conditions, audience, tier and other qualifiers. For comparable quantities, it substitutes a common example amount to check whether the two passages describe the same thing. Python then compares the real amounts. The app keeps the original policy wording as evidence.

## Optional paraphrase model

The core already recognizes common phrases like “working days” and “business days.” For less predictable wording, such as “Your package can be tracked online” and “You can monitor your parcel on the internet,” use the optional English [DeBERTa cross-encoder](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall).

On a fresh machine, run the first two commands once in a Python environment with compatible packages. Tested on Windows x64 with Python 3.13. The second command downloads about 96 MB from Hugging Face, verifies both files and saves them in the Git-ignored `.model/` folder. After setup the model runs offline on the CPU.

```sh
python -m pip install -r requirements-semantic.txt
python semantic.py
python groundcheck.py --semantic --web
```

Add `--semantic` to the CLI for file inputs as well. A short claim can follow from a longer passage, so strong matches with shared words may pass in the policy-to-answer direction alone. Weaker matches need reverse confirmation. Negation and quantities have separate checks. See the [evaluation notes](BENCHMARKS.md) for thresholds and trade-offs.

## Testing

```sh
python -m unittest -v
```

There are 25 core tests including [policy regressions](test_policy.py), six [evaluation checks](test_benchmark.py) and six optional model tests. The latter skip when model files or libraries are absent. The [suite](test_checker.py) checks all nine examples, original quotes, dropped conditions, strict bounds, overlap, unit conversions, missing facts and UTF-8 CLI files.

## Benchmark results

On [20 new policies](fresh_cases.json) with three claims each, the default checker got **52 of 60 verdicts right (86.7%)**. With the optional model it got **56 of 60 right (93.3%)**, up from 40 with the previous version. It caught 19 of 20 contradictions and approved none of the 40 incorrect or unverified claims. It missed three valid paraphrases and marked one contradiction as unsupported.

I wrote these cases after freezing the checker. The sample is small and reflects my knowledge of the rules. On NewsNLI, an independent test of numerical claims in news, the model recognized only 78 of 491 supported claims.

| Evaluation | Cases | Labels | Default accuracy | With model | False approvals with model |
| --- | ---: | ---: | ---: | ---: | ---: |
| New policies | 60 | 3 | 86.7% | 93.3% | 0/40 |
| EQUATE NewsNLI | 968 | 2 | 49.5% | 56.3% | 10/477 |
| [Original policies](policy_cases.json) | 60 | 3 | 91.7% | 96.7% | 0/40 |
| BEGIN (Wizard of Wikipedia) | 3,601 | 2 | 65.3% | 76.5% | 60/2,209 |
| EQUATE RTE-Quant | 166 | 2 | 57.8% | 61.4% | 5/96 |
| EQUATE RedditNLI | 250 | 3 | 34.0% | 38.0% | 4/104 |

The first two sets were new to this evaluation. The other four were examined during development. Three-label tasks distinguish unsupported claims from contradictions. Two-label tasks group them together. The last column counts cases the checker wrongly approved out of all cases it should have flagged.

The model recognized more paraphrases, but false approvals on BEGIN rose from 0.8% to 2.7% compared with the previous model-enabled version. On RedditNLI, always choosing the most common label would score 58.4%.

Run both policy sets with the default checker using only Python.

```sh
python benchmark.py --datasets fresh policy
```

See the [full benchmark report](BENCHMARKS.md) for dataset sources, model setup, commands to reproduce all six results, and examples of mistakes.

## Design notes and limits

I used the claim-by-claim approach described in [FActScore](https://aclanthology.org/2023.emnlp-main.741/) and the passage-level comparisons explored in [SummaC](https://aclanthology.org/2022.tacl-1.10/). [EQUATE](https://aclanthology.org/K19-1033/) and [a 2025 numeracy evaluation](https://aclanthology.org/2025.findings-naacl.467/) motivated keeping numerical reasoning separate from language matching. These papers informed the design. Their benchmark results don't measure this checker.

This is a small English policy checker. It can miss claims split across sentences, implicit exceptions and unfamiliar wording. It compares one measured quantity per claim and treats bare durations as exact. It doesn't calculate dates or combine multiple conditions. The optional model can still make mistakes.

**Next improvement** — Check more replies against independently labeled customer policies, especially borderline cases where a missing restriction changes the answer. Use those results to reduce false approvals while retaining paraphrase coverage.

The interface review used [Unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
