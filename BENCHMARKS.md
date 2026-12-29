# Groundcheck evaluation

On **60 new support claims**, the model-enabled checker returned **56 correct verdicts (93.3%)**, up from 40 (66.7%). It caught 19 of 20 contradictions, up from nine. No ungrounded claim in that set was approved. On a new public numerical benchmark, accuracy improved by 6.8 percentage points but remained low at 56.3%.

These are separate tasks. The policy cases are project diagnostics, not a production accuracy estimate.

## New evaluations

The checker was frozen before scoring these two sets. Both versions used the same source/answer pairs, labels and model files. I wrote the new policies after implementation, so they reflect knowledge of the checker. NewsNLI is the independent check. Neither set was used for tuning.

| Set | Verdicts | Previous rules | Current rules | Previous with model | Current with model |
| --- | ---: | ---: | ---: | ---: | ---: |
| [New policies](fresh_cases.json) | 3 | 38/60 (63.3%) | 52/60 (86.7%) | 40/60 (66.7%) | **56/60 (93.3%)** |
| [EQUATE NewsNLI](https://github.com/AbhilashaRavichander/EQUATE) | 2 | 479/968 (49.5%) | 479/968 (49.5%) | 479/968 (49.5%) | **545/968 (56.3%)** |

### New policy cases

There are 20 short policies, each with one supported claim, one contradiction and one claim the policy leaves open. The new cases share no exact policies or answer strings with [the original set](policy_cases.json). Rows below are expected verdicts. Columns show the model-enabled app's predictions.

| Expected | Supported | Contradicted | Unsupported |
| --- | ---: | ---: | ---: |
| Supported | 17 | 0 | 3 |
| Contradicted | 0 | 19 | 1 |
| Unsupported | 0 | 0 | 20 |

The four errors all went to “unsupported.” The checker missed three valid paraphrases about weekday consultations, class duration and pets in the cabin. It also failed to detect the conflict between 14-day backup retention and retention under a week. These examples remain in the set. The separate binary decision to approve or flag a claim was right 57/60 times (95%). Zero false approvals in 40 negatives gives limited evidence about deployment risk.

### NewsNLI

Of 491 supported claims, the previous app recognized two and the updated app recognized 78. The updated app also wrongly approved 10 of 477 negative cases. Always predicting the majority class would get 50.7%. Numerical facts in news often depend on several entities or facts in a longer sentence. A short policy template is easier to compare.

## Previously examined sets

The following sets were available during development. Treat them as regression checks. Scores count exact verdicts, using the task's own number of classes.

| Set | Verdicts | Previous with model | Current with model | Current rules alone | Majority |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Original policies](policy_cases.json) | 3 | 47/60 (78.3%) | 58/60 (96.7%) | 55/60 (91.7%) | 33.3% |
| [BEGIN, Wizard of Wikipedia](https://github.com/google/BEGIN-dataset/tree/6e65f0d5a1ed1b9574643a7640ff1678d4e979b5/wow) | 2 | 2,413/3,601 (67.0%) | 2,755/3,601 (76.5%) | 65.3% | 61.3% |
| [EQUATE RTE-Quant](https://github.com/AbhilashaRavichander/EQUATE) | 2 | 96/166 (57.8%) | 102/166 (61.4%) | 57.8% | 57.8% |
| [EQUATE RedditNLI](https://github.com/AbhilashaRavichander/EQUATE) | 3 | 85/250 (34.0%) | 95/250 (38.0%) | 34.0% | 58.4% |

The original set helped identify missing rules. Its score is optimistic. RedditNLI still performs below the majority baseline. On the original policies, the two remaining mistakes concern warranty exclusions and a closing time expressed using a pronoun.

## Cost of accepting more paraphrases

Precision counts correct approvals among all approvals. Recall measures how many supported claims the app recognizes. False approvals are counted over all negative cases, combining unsupported and contradicted labels. Macro F1 averages F1 across the labels of each task.

| Set | Current precision | Current recall | Current macro F1 | False approvals before | False approvals now |
| --- | ---: | ---: | ---: | ---: | ---: |
| New policies | 100% | 85.0% | 93.4% | 0/40 | 0/40 |
| NewsNLI | 88.6% | 15.9% | 47.9% | 0/477 | 10/477 |
| Original policies | 100% | 100% | 96.7% | 0/40 | 0/40 |
| BEGIN | 91.0% | 43.5% | 71.2% | 18/2,209 | 60/2,209 |
| RTE-Quant | 68.8% | 15.7% | 49.8% | 0/96 | 5/96 |
| RedditNLI | 76.5% | 8.9% | 25.7% | 0/104 | 4/104 |

On BEGIN, the update recognized 606 supported replies, up from 222. False approvals rose from 0.8% to 2.7%. For comparison, using just the model on the whole source and answer in one direction at 0.95 reached 84.6% accuracy but falsely approved 237/2,209 replies (10.7%). That baseline offers no claim-level evidence.

## How the checker changed

- **Meaning and scope.** The previous model required high scores in both directions for every paraphrase. The update checks protected qualifiers and conditions first. Strong one-way support needs a shared content word and a score of at least 0.98, or 0.97 with at least two shared words covering 75% of the claim's content vocabulary. Other paraphrase matches require 0.95 in both directions. These scores are heuristics.
- **Quantities.** Python normalizes units and compares bounds. For differently phrased measurements, the optional model can compare both contexts with the same substituted amount, requiring scores of 0.95 forward and 0.90 backward. Python compares the original values. Unparsed counts can pass only with matching numeric anchors and comparison checks. The [interval diagnostic](test_benchmark.py) passed all 1,225 ordered pairs of 35 duration expressions with fixed wording.
- **Contradictions.** English rules normalize auxiliary negatives, opposites such as mandatory and optional, and incompatible exact quantities. The model may flag unresolved opposite statements with a shared word, a negative cue and contradiction scores of at least 0.99 forward and 0.98 backward. Explicit rule decisions take priority.

## Protocol and reproduction

The [BEGIN dataset](https://aclanthology.org/2022.tacl-1.62/) supplies the knowledge and response without the conversational message. The Wizard of Wikipedia test file contains 3,607 rows. Six generic responses were excluded. Fully attributable means supported. The 430 development examples are separate. [EQUATE](https://aclanthology.org/K19-1033/) supplies sentence pairs. Entailment means supported, neutral means unsupported and contradiction maps to contradicted. Published rows, including repetitions, were retained. Neither new set duplicated any case-insensitive source/answer pair from another evaluated set.

All extracted claims must be supported to approve a response. On a three-way task, a contradiction takes precedence over an unsupported claim. The binary tasks combine both negative labels. These scores do not measure evidence selection or omitted facts.

From the project folder, run the [tests](test_checker.py) and [benchmark runner](benchmark.py). The first two commands use the default checker without a model. For the full comparison, follow the [model setup](README.md#optional-paraphrase-model) first.

```sh
python -m unittest -v
python benchmark.py --datasets fresh policy
python benchmark.py --datasets fresh news policy begin rte reddit --models --skip-direct
```

Omit `--skip-direct` to also run the whole-response baseline. Add `dev` to the dataset list for the development split. Downloaded files are pinned by version and verified by SHA-256. The ignored `.bench/` directory contains the datasets, predictions by row ID in CSV, and summary metrics including confusion matrices in JSON. Commands reproduce current scores. Historical scores came from the saved pre-update checker and are included here for comparison.

The runs used Python 3.13.5, ONNX Runtime 1.24.2, Tokenizers 0.22.2 and the same quantized [DeBERTa v3 xsmall cross-encoder](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall). The model ran on the CPU. No customer data was sent to an external inference service.
