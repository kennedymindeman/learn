# Learner model and scheduling: state of the art (research for issue 4)

Scope: what research and documented practice say about scheduling reviews and modeling what one learner knows. This is not an app design. Checked 2026-10-17. Context: a single-user app using py-fsrs 6.3.x (FSRS-6), an LLM grader that maps answers to ratings, and LLM-generated lessons and cards.

Evidence strength labels: **strong** means a large dataset or several independent sources. **moderate** means one large but non-independent source, or one well-run study. **weak** means a small study, a simulation, or a practitioner claim. **contested** means sources disagree.

## Summary

1. **Keep FSRS-6 on default parameters. Fit personal parameters only behind an accept-if-better check.** In the open benchmark (~10k Anki users), per-user fitting lowers log loss by about 0.020–0.022 (about 6% relative) compared with defaults. That gain is measured on users with large histories. Anki's engine fits from 64 training items, but it keeps the new parameters only if their log loss beats the current ones. py-fsrs simply returns the defaults below 512 cross-day reviews. ([srs-benchmark](https://github.com/open-spaced-repetition/srs-benchmark); [fsrs-rs training.rs](https://github.com/open-spaced-repetition/fsrs-rs/blob/main/src/training.rs); [Anki params.rs](https://github.com/ankitects/anki/blob/main/rslib/src/scheduler/fsrs/params.rs); [py-fsrs optimizer.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/optimizer.py)). Strength: moderate.
2. **Don't score same-session retests as normal reviews under FSRS-6.** When same-day reviews are included, FSRS-6 scores worse than a constant "average retention" predictor (log loss 0.3842 vs 0.3816). FSRS-7 was built for fractional intervals, but as of 2026-10-17 it has not shipped in any tagged fsrs-rs or py-fsrs release. ([srs-benchmark](https://github.com/open-spaced-repetition/srs-benchmark); [fsrs-rs releases](https://github.com/open-spaced-repetition/fsrs-rs/releases)). Strength: moderate.
3. **Use a strict pass/fail grade.** Anki says Hard is a passing grade and Again means you failed. It also says FSRS may be more accurate when only Again and Good are used. That suits an LLM grader. ([Anki FSRS FAQ](https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs); [Anki deck options](https://docs.ankiweb.net/deck-options.html)). Counter-evidence: in the benchmark, collapsing Hard and Easy into Good worsened FSRS-6 for 74.5% of users (log loss +0.0048, AUC −0.018; 03 B6). That analysis collapses grades after the fact rather than studying users who chose two buttons. Strength: contested.
4. **Track concept mastery with simple rules on top of card evidence, not BKT or DKT.** Deep knowledge-tracing models need population data and still need 10–50 responses per student before their predictions are usable. For mastery decisions, which data you use and where you set the threshold matter more than the choice of model. ([Yamkovenko et al. 2025](https://educationaldatamining.org/EDM2025/proceedings/2025.EDM.industry-papers.46/index.html); [Pelánek & Řihák 2017](https://doi.org/10.1145/3079628.3079667); [Gervet et al. 2020](https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451)). Strength: moderate.
5. **Define "learned" as repeated, spaced, successful retrieval, and let it go back down.** Rawson & Dunlosky (533 students, more than 100k responses) recommend 3 correct recalls first, then 3 widely spaced relearning sessions. Dropping an item from testing after one correct recall hurts retention. Khan Academy demotes skills on a miss. ([Rawson & Dunlosky 2011](https://doi.org/10.1037/a0023956); [Karpicke & Roediger 2008](https://doi.org/10.1126/science.1152408); [Khan Academy](https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work)). Strength: strong for the principle. The exact thresholds vary between sources.
6. **Treat credit flowing from cards to concepts as plausible but unproven.** Math Academy's FIRe has "no official academic studies". ALEKS data shows topics with more learned material on top of them are retained better (about 0.8 vs 0.6). That is observational evidence for implicit review. ([Skycak 2023](https://www.justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/); [Cosyn et al. 2021](https://doi.org/10.1016/j.jmp.2021.102512)). Strength: weak to moderate.
7. **Cap new cards relative to reviews, and let FSRS absorb lateness.** Anki's guidance: 20 new cards a day leads to about 200 reviews a day, and the new-card limit should be at least 10 times smaller than the review limit. FSRS computes recall probability from the time that actually elapsed. Which order to clear a backlog in is still contested. ([Anki deck options](https://docs.ankiweb.net/deck-options.html); [deck-config.ftl](https://github.com/ankitects/anki/blob/main/ftl/core/deck-config.ftl)). Strength: moderate (practice).
8. **Use leeches (repeated lapses) as a signal to rewrite the card, not to drill it harder.** Anki tags a card as a leech at 8 lapses and recommends editing it first. ([Anki leeches](https://docs.ankiweb.net/leeches.html); [Bjornstad](https://controlaltbackspace.org/leech/)). Strength: weak to moderate (practice).
9. **Keep history for cosmetic edits and reset for substantive ones. Record which version of the card each review saw.** Anki, Orbit and RemNote all keep scheduling state when a card is edited. Anki's explicit Reset makes FSRS ignore the history before the reset. Transfer of test-enhanced learning is weakest for rearranged stimulus–response items. ([Anki params.rs](https://github.com/ankitects/anki/blob/main/rslib/src/scheduler/fsrs/params.rs); [Orbit](https://github.com/andymatuschak/orbit/blob/master/packages/core/src/eventReducers/taskReducers.ts); [Pan & Rickard 2018](https://doi.org/10.1037/bul0000151)). Strength: weak. No study measures how much memory survives a rewording.
10. **Neural and LLM schedulers predict better but aren't usable here.** RWKV-Instant scores log loss 0.2773 vs FSRS-7's 0.3401. It is trained on 5k users with features from the whole collection, and it can predict recall rising over time. The LLM schedulers so far are either one small online study (KARL, 27 users) or simulation only (LECTOR). Strength: moderate.

## Findings by subtopic

### 1. Spaced-repetition schedulers

**FSRS: current version and status**

| Claim                                                                                                                                                                                                                                                                              | Source                                                                                                                                                                                                                        | Type                  | Data | Metric / effect | Strength                               |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------- | ---- | --------------- | -------------------------------------- |
| FSRS-6 is a difficulty–stability–retrievability model with 21 parameters. The forgetting curve is `R(t,S) = (1 + factor·t/S)^(−w20)` with `factor = 0.9^(−1/w20) − 1`. "S" means the interval at which R = 90%.                                                                    | [FSRS algorithm wiki](https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm)                                                                                                                              | Official doc          | n/a  | n/a             | strong (definition)                    |
| py-fsrs 6.3.2 (2026-08-09) implements FSRS-6. Defaults: desired retention 0.9, learning steps 1 min and 10 min, fuzzing on.                                                                                                                                                        | [py-fsrs README](https://github.com/open-spaced-repetition/py-fsrs); [PyPI](https://pypi.org/project/fsrs/)                                                                                                                   | Official doc + source | n/a  | n/a             | strong                                 |
| FSRS-7 is "finished" (Expertium, 2026-06-24) and is on fsrs-rs `main`: "Empty parameters currently select FSRS-6 even though DEFAULT_PARAMETERS uses FSRS-7" (PR #455, merged 2026-09-18). The latest tagged release is still v6.6.2 (2026-08-28). Anki 26.09 ships fsrs-rs 6.6.2. | [fsrs-rs #428](https://github.com/open-spaced-repetition/fsrs-rs/issues/428); [PR #455](https://github.com/open-spaced-repetition/fsrs-rs/pull/455); [Anki 26.09 notes](https://github.com/ankitects/anki/releases/tag/26.09) | Repo / changelog      | n/a  | n/a             | strong (status as of the date checked) |
| FSRS-7 "has been designed to work with fractional interval lengths. It is the only version that can give realistic predictions of probability of recall for same-day reviews." Its forgetting curve has 8 optimizable parameters, 34 trainable in total.                           | [srs-benchmark README](https://github.com/open-spaced-repetition/srs-benchmark)                                                                                                                                               | Benchmark doc         | n/a  | n/a             | moderate (authors' description)        |

**The open benchmark (srs-benchmark)**

- **Data.** "10 thousand users who use Anki… ~727 million reviews" ([anki-revlogs-10k](https://huggingface.co/datasets/open-spaced-repetition/anki-revlogs-10k)). 349,923,850 reviews are evaluated with same-day reviews excluded, and 519,296,315 with them included.
- **Split.** sklearn `TimeSeriesSplit` with 5 folds: "older reviews are used for training and newer reviews for testing". RWKV is the exception: "trained on 5 thousand users and evaluated on another 5 thousand."
- **Metrics.** Log loss and RMSE(bins) measure calibration. AUC measures discrimination. RMSE(bins) can be gamed: the RMSE-BINS-EXPLOIT row scores the best RMSE (0.01350) with a log loss of 4.608.
- **Baseline rule.** "An algorithm that doesn't outperform AVG cannot be considered good."

Without same-day reviews (unweighted mean ± 99% CI, current README):

| Model                                  | Params    | Log loss   | RMSE(bins) | AUC    |
| -------------------------------------- | --------- | ---------- | ---------- | ------ |
| RWKV-Instant                           | 2,762,884 | 0.2773     | 0.0250     | 0.8329 |
| GRU (Reptile, pretrained on 100 users) | 503       | 0.3328     | 0.0549     | 0.7324 |
| LSTM                                   | 8,869     | 0.3332     | 0.0538     | 0.7329 |
| FSRS-7 recency                         | 34        | 0.3370     | 0.0593     | 0.7220 |
| **MOVING-AVG** (baseline)              | 0         | **0.3369** | 0.0592     | 0.7001 |
| FSRS-7                                 | 34        | 0.3401     | 0.0634     | 0.7167 |
| SBD                                    | 7         | 0.3410     | 0.0602     | 0.7152 |
| FSRS-6                                 | 21        | 0.3460     | 0.0653     | 0.7034 |
| FSRS-7 deck (per-deck params)          | 34        | 0.3489     | 0.0719     | 0.7104 |
| FSRS-7 default params                  | 0         | 0.3620     | 0.0910     | 0.7029 |
| DASH                                   | 9         | 0.3682     | 0.0838     | 0.6311 |
| AVG (baseline)                         | 0         | 0.3945     | 0.1034     | 0.4997 |
| ACT-R                                  | 5         | 0.4033     | 0.1074     | 0.5225 |
| HLR (Duolingo)                         | 3         | 0.4694     | 0.1275     | 0.6369 |
| Ebisu v2                               | 0         | 0.4989     | 0.1627     | 0.6051 |

SM-2 no longer appears in the current tables. The README as of [commit 2e1a76a (2025-05-29)](https://github.com/open-spaced-repetition/srs-benchmark/blob/2e1a76a5d66d5e245a68d0140b9c80a0965016e2/README.md) had these unweighted rows:

| Model                 | Log loss | AUC    |
| --------------------- | -------- | ------ |
| SM-2                  | 0.722    | 0.6026 |
| Anki-SM-2             | 0.616    | 0.6133 |
| FSRS-6                | 0.3455   | 0.7069 |
| FSRS-6 default params | 0.3714   | 0.7006 |

What the benchmark supports:

- **FSRS beats SM-2, HLR, ACT-R and Ebisu by a wide margin on Anki data.** Strength: moderate-strong. The data is large, but the FSRS team runs the benchmark.
- **Neural models predict better.** RWKV-Instant has about 18% lower log loss than FSRS-7. But RWKV-Instant "may output unintuitive predictions, for example, it may never predict 100% or predict that the probability of recall will increase over time." That makes it unusable for computing intervals. Strength: moderate.
- **Per-user fitting helps, and per-deck splitting hurts.** On average, fitting FSRS-7 to the user lowers log loss by 0.022 (6%); FSRS-6 by 0.020 (5.6%; 0.3664 − 0.3460, better for 80.3% of users). Giving each deck its own FSRS-7 parameters is worse than one global set (0.3489 vs 0.3401). Per-preset parameters give no gain. Strength: moderate.
- **Same-day reviews.** With same-day reviews evaluated, FSRS-6 scores 0.3842, worse than AVG at 0.3816. FSRS-7 scores 0.3206. Strength: moderate.

**SuperMemo**

- **SM-2 (1990):** "I(1):=1… I(2):=6… I(n):=I(n-1)_EF". "EF':=EF+(0.1-(5-q)_(0.08+(5-q)*0.02))", with EF starting at 2.5 and a floor of 1.3. "If the quality response was lower than 3 then start repetitions for the item from the beginning". ([SM-2](https://super-memory.com/english/ol/sm2.htm)). Official doc; strong as a definition.
- **The two-component model of memory:** [Woźniak et al. 1995](https://doi.org/10.55782/ane-1995-1090), a short theoretical/empirical paper.
- **SM-20:** described only as "the latest version"; it uses machine learning and targets about 90% recall. No public benchmark. ([SuperMemo method](https://www.supermemo.com/en/supermemo-method)).
- **FSRS vs SuperMemo, run by the FSRS team:**
  - [fsrs-vs-sm15](https://github.com/open-spaced-repetition/fsrs-vs-sm15): 16 users, 257k repetitions. Log loss 0.3812 (FSRS) vs 0.4325 (SM-15).
  - [fsrs-vs-sm17](https://github.com/open-spaced-repetition/fsrs-vs-sm17): 19 users, 688k repetitions. Universal Metric 0.0287 (FSRS-6) vs 0.0435 (SM17). FSRS-6 _default_ scored 0.0820, worse than AVG at 0.0598.
  - Strength: weak to moderate. Few users, run by FSRS authors, and SM-18/20 could not be exported.

**Duolingo HLR, DASH and ACT-R**

- **HLR:** "reducing error by 45%+ compared to several baselines… improve Duolingo daily student engagement by 12% in an operational user study" ([Settles & Meeder 2016](https://aclanthology.org/P16-1174/)). Peer-reviewed; Duolingo data; moderate. In the open benchmark it is now beaten by FSRS (0.4694 vs 0.3460).
- **DASH:** "personalized review yielded a 16.5% boost in course retention over… massed study and a 10.0% improvement over a one-size-fits-all strategy for spaced study" ([Lindsey et al. 2014](https://doi.org/10.1177/0956797613504302)). Classroom study over one semester (middle-school foreign-language course); moderate.
- **ACT-R spacing model:** [Pavlik & Anderson 2005](https://doi.org/10.1207/s15516709cog0000_14). In the open benchmark it scores worse than AVG (0.4033).
- **MEMORIZE:** the optimal review rate turns out to be proportional to recall probability. A Duolingo natural experiment favored it over heuristic schedules ([Tabibian et al. 2019, PNAS](https://doi.org/10.1073/pnas.1815156116)). Observational; moderate.
- **SSP-MMC (FSRS's origin):** built on 220M MaiMemo memory-behavior logs ([Ye, Su & Cao, KDD 2022](https://doi.org/10.1145/3534678.3539081); [repo](https://github.com/maimemo/SSP-MMC)). Follow-up: [Su et al., TKDE 2023](https://doi.org/10.1109/TKDE.2023.3251721). I could not read the full texts.

**Neural, content-aware and LLM schedulers, 2023–2026**

- **KARL** ([Shu et al., EMNLP 2024](https://arxiv.org/abs/2402.12291)) combines DKT, retrieval and BERT on card text, trained on 123,143 study logs. It reports better AUC and calibration than history-only models. Its online study had 27 users and 32 study paths. Weak to moderate.
- **LECTOR** ([arXiv 2508.03275](https://arxiv.org/abs/2508.03275)) is LLM-scored semantic interference, tested only in simulation (100 simulated learners). 90.2% vs 88.4% success compared with SSP-MMC. The authors credit an AI agent system as primary contributor. Weak.
- **SBD** ([Schill, arXiv 2610.10548, Sept 2026](https://arxiv.org/abs/2610.10548)): "more interpretable and 80% smaller than the current state of the art at nearly the same accuracy" (benchmark log loss 0.3410 with 7 parameters). The paper also warns: "available data are produced by existing schedulers, and new solutions must extrapolate beyond them." Moderate.
- **DAS3H** ([Choffin et al. 2019](https://arxiv.org/abs/1905.06873)) models forgetting at the skill level over time windows, with skill-specific curves. It beats other educational data mining models on 3 datasets. Moderate.

### 2. How many reviews before personal fitting helps, and good defaults

| Claim                                                                                                                                                                                                                                                                                                                                                      | Source                                                                                                                                                                                                                               | Type               | Strength                                     |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------ | -------------------------------------------- |
| py-fsrs: `if num_reviews < mini_batch_size: return list(DEFAULT_PARAMETERS)`, with `mini_batch_size = 512`, and "only non-same-day reviews count". Computing optimal retention raises an error below 512 ReviewLogs.                                                                                                                                       | [optimizer.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/optimizer.py)                                                                                                                                        | Source code        | strong                                       |
| fsrs-rs (Anki's engine): fewer than 8 training items returns defaults. FSRS-6 then pretrains only the initial stabilities. Fewer than 64 items returns only that pretraining. Full training starts at 64 or more. FSRS-7 trains from the defaults with no pretraining.                                                                                     | [training.rs](https://github.com/open-spaced-repetition/fsrs-rs/blob/main/src/training.rs) (lines ~679–718)                                                                                                                          | Source code        | strong                                       |
| Anki compares in-sample log loss and keeps the current parameters "if current_log_loss <= optimized_log_loss".                                                                                                                                                                                                                                             | [params.rs](https://github.com/ankitects/anki/blob/main/rslib/src/scheduler/fsrs/params.rs)                                                                                                                                          | Source code        | strong                                       |
| "In Anki 24.06.3 (and newer versions), the optimizer can be used with any number of reviews." The manual's health check flags "Low number of reviews (less than a few hundred)". It also says to optimize "once every month". Some UI strings still mention "1000+ reviews" and "at least 400 reviews", but I found no code path that uses the 400 string. | [FSRS FAQ](https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs); [deck options](https://docs.ankiweb.net/deck-options.html); [deck-config.ftl](https://github.com/ankitects/anki/blob/main/ftl/core/deck-config.ftl) | Official doc       | moderate (the docs disagree with each other) |
| Expertium: "RMSE is strongly correlated with the number of reviews, logloss is strongly correlated with retention." No review count is published at which fitting reliably beats defaults.                                                                                                                                                                 | [Anki forum, 2024-12-18](https://forums.ankiweb.net/t/how-many-reviews-for-accurate-optimization/53320)                                                                                                                              | Named practitioner | weak                                         |
| Default desired retention is 0.9. "Above 90% the workload increases very quickly, and above 97% the workload can be overwhelming."                                                                                                                                                                                                                         | [deck options](https://docs.ankiweb.net/deck-options.html)                                                                                                                                                                           | Official doc       | moderate                                     |
| The official Python bindings to fsrs-rs, `fsrs-rs-python` 0.9.3 (2026-08-31), exist. I did not confirm that the 64-item threshold applies through the bindings.                                                                                                                                                                                            | [fsrs-rs-python](https://github.com/open-spaced-repetition/fsrs-rs-python)                                                                                                                                                           | Repo               | moderate                                     |

Verdict: nobody has published a dose-response curve for one user. The 8, 64 and 512 thresholds are engineering choices, not research findings.

### 3. Knowledge tracing

| Claim                                                                                                                                                                                                                                                         | Source                                                                                                                                                                      | Type / data                      | Metric                   | Strength                     |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- | ------------------------ | ---------------------------- |
| BKT is a two-state hidden Markov model per skill.                                                                                                                                                                                                             | [Corbett & Anderson 1995](https://doi.org/10.1007/BF01099821)                                                                                                               | Original paper                   | n/a                      | strong (definition)          |
| The usual BKT mastery threshold is P(known) ≥ 0.95.                                                                                                                                                                                                           | Secondary only (Cognitive Tutor / DataShop documentation)                                                                                                                   | n/a                              | n/a                      | weak (original not verified) |
| PFA is a logistic model that counts prior successes and failures per skill.                                                                                                                                                                                   | [Pavlik, Cen & Koedinger 2009](https://doi.org/10.3233/978-1-60750-028-5-531)                                                                                               | Paper                            | n/a                      | moderate                     |
| "Logistic regression - with the right set of features - leads on datasets of moderate size"; "Deep Knowledge Tracing leads on datasets of large size"; "Markov process methods, like Bayesian Knowledge Tracing, lag behind."                                 | [Gervet et al. 2020, JEDM](https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451)                                                                          | Multi-dataset benchmark          | AUC                      | moderate-strong              |
| BKT extended for recency, context, skill similarity and ability is "indistinguishable from that of DKT."                                                                                                                                                      | [Khajah, Lindsey & Mozer 2016](https://arxiv.org/abs/1604.02416)                                                                                                            | Benchmark                        | AUC                      | moderate                     |
| "the improvement of many DLKT approaches is minimal compared to the very first DLKT model"; leakage "generally leads to performance inflation." In its table AKT wins most datasets, e.g. ASSIST2009 AUC 0.7853 vs DKT 0.7541.                                | [pyKT, Liu et al. 2022](https://arxiv.org/abs/2206.11460); [AKT](https://doi.org/10.1145/3394486.3403282)                                                                   | Benchmark, 7 datasets, 10 models | AUC                      | strong                       |
| simpleKT, a Rasch-style model with plain attention, ranks in the top 3. Record: 57 wins, 3 ties, 16 losses against 12 baselines (the paper body says 55/3/18).                                                                                                | [Liu et al., ICLR 2023](https://arxiv.org/abs/2302.06881)                                                                                                                   | Benchmark                        | AUC                      | moderate                     |
| On LSTM and SAKT models at "a large education technology platform in the US" (the authors are Khan Academy staff): "a student would need to complete at least 10 to 20 responses before a model prediction should be used" (10–50 in the paper's discussion). | [Yamkovenko et al., EDM 2025](https://educationaldatamining.org/EDM2025/proceedings/2025.EDM.industry-papers.46/index.html)                                                 | Industry evaluation              | Early accuracy           | moderate                     |
| Elo "provides comparable performance to more complex models"; it is "very similar performance as the IRT approach, which is computationally much more demanding".                                                                                             | [Pelánek 2016](https://doi.org/10.1016/j.compedu.2016.03.017) ([preprint](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf))                                       | Review + simulation              | n/a                      | moderate                     |
| Duolingo's Birdbrain is "a flavor of logistic regression inspired by item response theory"; its update rule "turns out to be a generalization of the Elo rating system". V2 is a recurrent network that compresses a learner's history into 40 numbers.       | [Bicknell, Brust & Settles 2023](https://spectrum.ieee.org/duolingo); [Duolingo blog 2020](https://blog.duolingo.com/learning-how-to-help-you-learn-introducing-birdbrain/) | Practitioner (first-party)       | No effect sizes given    | weak-moderate                |
| LLMs vs specialized models: "KT models outperform LLMs with respect to accuracy and F1" and are "orders of magnitude" cheaper and faster. In contrast, NTKT (an LLM doing next-token prediction) claims better cold-start generalization.                     | [Bhattacharyya et al. 2026](https://arxiv.org/abs/2603.02830); [Norris et al. 2025](https://arxiv.org/abs/2511.02599)                                                       | Preprints                        | Qualitative in abstracts | contested                    |

Practical for one learner: models that update online with few parameters, such as Elo-style, per-skill moving averages and N-correct-in-a-row rules. The prerequisite is that card-level memory is already handled by FSRS. Models that need a population (BKT parameter fitting, DKT, SAKT, AKT) don't apply to one learner, apart from transferring pretrained priors.

### 4. Cards vs concepts: prerequisite graphs and credit propagation

- **ALEKS / knowledge space theory** ([Cosyn et al. 2021](https://doi.org/10.1016/j.jmp.2021.102512), [preprint](https://jmatayoshi.github.io/publications/JMP2021_KST_ALEKS_preprint.pdf); [ALEKS](https://www.aleks.com/about_aleks/knowledge_space_theory)):
  - "The outer fringe of a student's state may be thought of as the set of items the student is 'ready to learn.'"
  - Placement is capped at 30 questions (up to 29 adaptive), and usually reaches the cap.
  - Learning rule: "Most often an item requires a target score of 5… A correct answer increases the score by 1, but the second correct answer on a streak… by 2… An incorrect answer decreases the score by 1."
  - Retention by depth: the forgetting curve for items in inner layer 1 "flattens out at a correct rate of roughly 0.6", while layers 5 and deeper end "about 0.8". Matayoshi 2020 ([L@S](https://doi.org/10.1145/3386527.3405927)) studies learning related material as a form of retrieval practice.
  - Strength: moderate. Large production data, but the vendor wrote the paper and the data is observational.
- **Math Academy FIRe** ([Skycak 2023](https://www.justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/)):
  - Review credit flows down "encompassing" edges, weighted by the "fraction of each simpler topic" that the advanced topic practices.
  - Failures "flow forward to penalize" the advanced topics that contain the failed skill.
  - When learning speed is below 1: "discard all incoming implicit repetition credit and instead force explicit reviews."
  - "We (Math Academy) don't have any official academic studies out at the moment."
  - Strength: weak (practitioner, unevaluated).
- **Other ways to share evidence across items:**
  - HLR shares weights across lexeme tags.
  - DAS3H uses a skill-tagged item matrix with forgetting at the skill level.
  - KARL uses text embeddings to predict recall on cards with no history.
  - RWKV uses sibling cards and deck structure, which partly explains its advantage in the benchmark.

### 5. Mastery criteria

| Criterion                                              | Source                                                                                                                                    | Data                                                                  | Finding                                                                                                                                                                                                                                                                    | Strength                 |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| 3 correct, then 3 spaced relearning sessions           | [Rawson & Dunlosky 2011](https://doi.org/10.1037/a0023956)                                                                                | 3 experiments, 533 students, >100k responses; tested 1–4 months later | Initial criterion and relearning effects are "subadditive". "Relearning had pronounced effects on long-term retention with a relatively minimal cost". Prescription: "initial criterion of 3 correct recalls and then to relearn them 3 times at widely spaced intervals." | strong                   |
| Don't drop items after the first correct answer        | [Karpicke & Roediger 2008](https://doi.org/10.1126/science.1152408)                                                                       | Lab, vocabulary                                                       | "Repeated studying after learning had no effect on delayed recall, but repeated testing produced a large positive effect"                                                                                                                                                  | strong                   |
| A higher criterion strengthens several parts of memory | [Vaughn & Rawson 2011](https://doi.org/10.1177/0956797611417724)                                                                          | Lab, criterion levels 1–5                                             | Associative, target and cue memory all improve                                                                                                                                                                                                                             | moderate                 |
| 3 vs 5 correct in a row                                | [Kelly et al., EDM 2015](https://www.educationaldatamining.org/EDM2015/proceedings/poster630-631.pdf)                                     | ASSISTments data plus a small RCT (about 37 students)                 | 3 in a row: "80% … go on to answer the fourth and fifth correctly". Predicting transfer: "higher thresholds… more accurate".                                                                                                                                               | weak                     |
| Moving-average criterion                               | [Pelánek & Řihák 2017](https://doi.org/10.1145/3079628.3079667); [2018](https://doi.org/10.1080/13614568.2018.1476596)                    | Simulated and real data                                               | "choice of data sources… and setting of thresholds are more important" than the model; an exponential moving average is "suitable"                                                                                                                                         | moderate                 |
| Khan levels                                            | [Khan Academy help](https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work)           | Product doc                                                           | Proficient = 100% on an exercise. Mastered = "already at the Proficient and correctly answered… on a mixed-skill assessment". Missing a question demotes the skill one level.                                                                                              | weak-moderate (practice) |
| Anki "mature"                                          | [Anki stats](https://docs.ankiweb.net/stats.html)                                                                                         | Product doc                                                           | Interval ≥ 21 days. Only the first review each day counts toward true retention.                                                                                                                                                                                           | practice                 |
| Spacing ratio                                          | [Cepeda et al. 2008](https://doi.org/10.1111/j.1467-9280.2008.02209.x); [Cepeda et al. 2006](https://doi.org/10.1037/0033-2909.132.3.354) | More than 1,350 learners; meta-analysis of 839 assessments            | The best gap is "about 20 to 40% of a 1-week test delay to about 5 to 10% of a 1-year test delay"                                                                                                                                                                          | strong                   |

### 6. New material vs review load, and leeches

- **Workload rule of thumb.** "If you are consistently learning 20 new cards a day, you can expect your daily reviews to be roughly about 200 cards/day." The new-card limit "should typically be at least 10x smaller than your review limit." A review cap "can save you from a heart attack when returning… after taking a week off." ([deck options](https://docs.ankiweb.net/deck-options.html); [ftl](https://github.com/ankitects/anki/blob/main/ftl/core/deck-config.ftl)). Moderate (practice).
- **Backlog order.**
  - Anki recommends "Relative overdueness" / "Ascending retrievability" for a large backlog.
  - The FSRS author gave the same answer ([fsrs4anki #585](https://github.com/open-spaced-repetition/fsrs4anki/issues/585)).
  - Community simulations disagree: some favor descending retrievability or ascending difficulty ([Anki forum thread](https://forums.ankiweb.net/t/ordering-request-reverse-relative-overdueness/50051)). Contested.
- **Leeches.** Anki: "When this counter reaches 8, Anki tags the note as a leech and suspends the card." Remedies, in order: edit the card, delete it, or wait it out (interference) ([leeches](https://docs.ankiweb.net/leeches.html)). Bjornstad lists the causes as poor card design, interference, missing understanding and asking the wrong question ([controlaltbackspace](https://controlaltbackspace.org/leech/)). Weak-moderate.
- **Grading discipline.** "Hard should not be used when you forgot the answer; it is a passing grade". The manual says Again is used "about 5-20% of the time". Using only Again and Good is fine ([deck options](https://docs.ankiweb.net/deck-options.html); [studying](https://docs.ankiweb.net/studying.html); [FAQ](https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs)).

### 7. Items whose wording or content changes

- **Anki.** Editing a note keeps its review history. Browser "Reset" moves the card to new and "the existing review history is preserved." FSRS code then drops entries "prior to a `Reset`" when computing memory state and when training ([browsing](https://docs.ankiweb.net/browsing.html); [params.rs](https://github.com/ankitects/anki/blob/main/rslib/src/scheduler/fsrs/params.rs)). There is also "Ignore cards reviewed before" a date for optimization. Strong (as a description of practice).
- **Orbit.** `taskUpdateSpecEventReducer` returns `{ ...oldSnapshot, spec: event.spec }`. The schedule state survives edits ([source](https://github.com/andymatuschak/orbit/blob/master/packages/core/src/eventReducers/taskReducers.ts)).
- **RemNote.** The schedule is tied to the item's id, so edits keep history. I saw this only in a search snippet, not first-hand.
- **Research.** Testing transfers (d = 0.40, 95% CI [0.31, 0.50]), but transfer "is weakest to rearranged stimulus-response items." After publication-bias correction, the estimates often show "no positive transfer when none of the… moderators are present" ([Pan & Rickard 2018](https://doi.org/10.1037/bul0000151)). Moderate as a meta-analysis, but only indirectly relevant to card edits.
- **Gap.** No study measures how much of an FSRS memory state survives a rewording. Content-aware models (KARL, NTKT) suggest how history could carry over partially by content similarity. That is research-only.

## Disagreements and open questions

1. **Does the benchmark measure scheduling quality?** It measures prediction on logs that existing schedulers produced (the SBD paper's warning).
   - MOVING-AVG, a baseline with no memory model, beats FSRS-6 and plain FSRS-7 on log loss, though not on AUC.
   - RMSE(bins) can be gamed.
   - RWKV-Instant predicts best but cannot set intervals.
   - Better prediction does not automatically mean better learning outcomes. No randomized trial compares FSRS with SM-2 on learning.
2. **FSRS vs SuperMemo.** The only comparisons are run by the FSRS team on 16–19 users. SuperMemo publishes no benchmarks.
3. **Optimization thresholds.** py-fsrs uses 512, fsrs-rs uses 8 and 64, and Anki's docs say "any number" while UI strings say 400 or 1000+. No published per-user learning curve settles this.
4. **Backlog sort order.** The FSRS author and the Anki manual say ascending retrievability. Later community simulations disagree, and they also disagree on what to optimize for.
5. **Mastery thresholds.** BKT uses 0.95, ALEKS a score of 5, Kelly 3 vs 5 in a row, Rawson & Dunlosky 3 + 3 relearning, Khan a mixed-assessment ladder. They agree that repeated success matters. They disagree on the number.
6. **LLMs for knowledge tracing.** One preprint says specialized models beat LLMs. Another says LLMs win on cold start.
7. **Credit propagation (FIRe).** It is plausible and supported indirectly by ALEKS's retention-by-layer data. No controlled evaluation exists.
8. **Rewording.** There is no direct evidence. Practice splits into "keep history" (Anki, Orbit, RemNote) and "reset on substantive change" (user requests; Anki's manual Reset).

## Implications for a single-user card app

Each point is tied to the findings above. These are options, not a design.

1. **Scheduler.** Stay on FSRS-6 (py-fsrs) at desired retention 0.9 (§1, §2). There is no shippable neural or LLM scheduler. RWKV-style gains depend on a population and features from the whole collection (§1).
2. **Personal parameters.** Either wait for py-fsrs's 512 cross-day reviews, or fit earlier through fsrs-rs (64 or more items). In both cases, adopt the new parameters only if they beat the defaults on a later held-out time window. That mirrors Anki's in-sample log-loss gate, but stricter (§2). Expect a gain of a few hundredths of log loss at best. Refit monthly at most (§2).
3. **One parameter set.** Don't split parameters by topic. Per-deck FSRS-7 was worse than one global set (§1).
4. **Same-session retests.** Exclude them from the scoring and calibration of memory predictions, or treat them as learning steps. FSRS-6's same-day predictions are worse than a constant (§1). The earlier local benchmark found that excluding retests very slightly improved log loss (Δ −0.0051, CI [−0.0104, −0.0005]; one user, 235 reviews). Revisit when FSRS-7 ships in a tagged release (§1).
5. **Grades.** Map the LLM grade mainly to Again or Good, with a strict Again. Use Hard only for a correct but laboured answer (§6). Contested: collapsing Hard and Easy into Good after the fact worsened FSRS-6 for 74.5% of users (log loss +0.0048, AUC −0.018; 03 B6), though that is a post-hoc collapse, not users who chose two buttons.
6. **Calibration check.** Compare monthly true retention (first review per day, cards with interval ≥ 1 day) with the 0.9 target, as Anki's stats page does (§5, §6).
7. **"Got it right" at the concept level.** Derive it from linked card outcomes with a transparent rule, either an exponential moving average or N correct in a row. Don't use BKT, DKT or AKT (§3). A defensible "learned" rule: each linked card has passed about 3 spaced retrievals after the first learning session, or is past a stability threshold such as Anki's 21-day "mature". Demote on a lapse (§5).
8. **Credit propagation.** If a concept graph exists, give at most discounted implicit credit to prerequisites. Never let implicit credit replace an explicit review of a card that recently failed (Skycak's own rule, §4). Treat this as an experiment, because the evidence is weak.
9. **Daily load.** Cap new cards at about one tenth of the review cap. Let overdue cards wait, since FSRS uses actual elapsed time. If a backlog forms, ascending retrievability is the documented default, but it is contested (§6).
10. **Leeches.** Count lapses. At about 8 lapses (Anki's default), route the card to rewrite or split rather than more drilling. The LLM can propose the rewrite (§6).
11. **Edits.** Store a content version on each review. Keep FSRS state for cosmetic edits. Reset the card, starting history after the reset as Anki does, when the edit changes what is being asked or the expected answer (§7). Keeping versioned history leaves the decision reversible.

## References

All accessed 2026-10-17. "Metadata only" means I checked the title and venue but did not read the text.

**Benchmarks, code and official documentation**

- open-spaced-repetition, _srs-benchmark_ README (current) — https://github.com/open-spaced-repetition/srs-benchmark
- _srs-benchmark_ README at 2e1a76a (2025-05-29) — https://github.com/open-spaced-repetition/srs-benchmark/blob/2e1a76a5d66d5e245a68d0140b9c80a0965016e2/README.md
- _anki-revlogs-10k_ dataset — https://huggingface.co/datasets/open-spaced-repetition/anki-revlogs-10k (metadata only)
- FSRS algorithm wiki — https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm
- py-fsrs README and `optimizer.py` — https://github.com/open-spaced-repetition/py-fsrs ; PyPI — https://pypi.org/project/fsrs/
- fsrs-rs `training.rs` — https://github.com/open-spaced-repetition/fsrs-rs/blob/main/src/training.rs ; releases — https://github.com/open-spaced-repetition/fsrs-rs/releases ; issue #428 — https://github.com/open-spaced-repetition/fsrs-rs/issues/428 ; PR #455 — https://github.com/open-spaced-repetition/fsrs-rs/pull/455
- fsrs-rs-python — https://github.com/open-spaced-repetition/fsrs-rs-python
- Anki 26.09 release notes — https://github.com/ankitects/anki/releases/tag/26.09
- Anki `params.rs` — https://github.com/ankitects/anki/blob/main/rslib/src/scheduler/fsrs/params.rs ; `deck-config.ftl` — https://github.com/ankitects/anki/blob/main/ftl/core/deck-config.ftl
- Anki manual: deck options, leeches, stats, studying, browsing — https://docs.ankiweb.net/deck-options.html , https://docs.ankiweb.net/leeches.html , https://docs.ankiweb.net/stats.html , https://docs.ankiweb.net/studying.html , https://docs.ankiweb.net/browsing.html
- Anki FSRS FAQ — https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs ; "What spaced repetition algorithm" — https://docs.ankiweb.net/faqs/what-spaced-repetition-algorithm
- fsrs-vs-sm15 — https://github.com/open-spaced-repetition/fsrs-vs-sm15 ; fsrs-vs-sm17 — https://github.com/open-spaced-repetition/fsrs-vs-sm17
- Orbit `taskReducers.ts` — https://github.com/andymatuschak/orbit/blob/master/packages/core/src/eventReducers/taskReducers.ts
- fsrs4anki issue #585 — https://github.com/open-spaced-repetition/fsrs4anki/issues/585

**Practitioners and vendors**

- Expertium et al., Anki forum "How many reviews for accurate optimization?" — https://forums.ankiweb.net/t/how-many-reviews-for-accurate-optimization/53320
- Anki forum sort-order thread — https://forums.ankiweb.net/t/ordering-request-reverse-relative-overdueness/50051
- Woźniak, SM-2 description (1990) — https://super-memory.com/english/ol/sm2.htm ; SuperMemo method page — https://www.supermemo.com/en/supermemo-method
- Skycak, FIRe (2023) — https://www.justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/
- Bjornstad, "Dealing with leeches" — https://controlaltbackspace.org/leech/
- Bicknell, Brust & Settles, IEEE Spectrum (2023) — https://spectrum.ieee.org/duolingo ; Duolingo Birdbrain blog (2020) — https://blog.duolingo.com/learning-how-to-help-you-learn-introducing-birdbrain/
- ALEKS, Knowledge Space Theory — https://www.aleks.com/about_aleks/knowledge_space_theory
- Khan Academy, mastery levels — https://support.khanacademy.org/hc/en-us/articles/5548760867853--How-do-Khan-Academy-s-Mastery-levels-work

**Papers: memory models and schedulers**

- Woźniak, Gorzelańczyk & Murakowski (1995) — https://doi.org/10.55782/ane-1995-1090
- Ye, Su & Cao (2022), KDD — https://doi.org/10.1145/3534678.3539081 (metadata and repo) ; SSP-MMC repo — https://github.com/maimemo/SSP-MMC
- Su et al. (2023), TKDE — https://doi.org/10.1109/TKDE.2023.3251721 (metadata only)
- Settles & Meeder (2016), ACL — https://aclanthology.org/P16-1174/
- Lindsey, Shroyer, Pashler & Mozer (2014) — https://doi.org/10.1177/0956797613504302
- Pavlik & Anderson (2005) — https://doi.org/10.1207/s15516709cog0000_14 (metadata only)
- Tabibian et al. (2019), PNAS — https://doi.org/10.1073/pnas.1815156116
- Shu et al., KARL (2024) — https://arxiv.org/abs/2402.12291
- LECTOR (2025) — https://arxiv.org/abs/2508.03275
- Schill, SBD (2026) — https://arxiv.org/abs/2610.10548
- Choffin et al., DAS3H (2019) — https://arxiv.org/abs/1905.06873

**Papers: knowledge tracing**

- Corbett & Anderson (1995) — https://doi.org/10.1007/BF01099821 (metadata only)
- Pavlik, Cen & Koedinger (2009), PFA — https://doi.org/10.3233/978-1-60750-028-5-531
- Gervet, Koedinger, Schneider & Mitchell (2020) — https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451
- Khajah, Lindsey & Mozer (2016) — https://arxiv.org/abs/1604.02416
- Liu et al., pyKT (2022) — https://arxiv.org/abs/2206.11460
- Liu et al., simpleKT (2023) — https://arxiv.org/abs/2302.06881
- Ghosh, Heffernan & Lan, AKT (2020) — https://doi.org/10.1145/3394486.3403282
- Yamkovenko et al., EDM 2025 — https://educationaldatamining.org/EDM2025/proceedings/2025.EDM.industry-papers.46/index.html
- Bhattacharyya et al. (2026) — https://arxiv.org/abs/2603.02830
- Norris, Gal & Bulathwela, NTKT (2025) — https://arxiv.org/abs/2511.02599
- Pelánek (2016), Elo — https://doi.org/10.1016/j.compedu.2016.03.017

**Papers: knowledge spaces and mastery**

- Cosyn, Uzun, Doble & Matayoshi (2021) — https://doi.org/10.1016/j.jmp.2021.102512
- Matayoshi, Uzun & Cosyn (2020), L@S — https://doi.org/10.1145/3386527.3405927 (metadata only)
- Kelly, Wang, Thompson & Heffernan (2015) — https://www.educationaldatamining.org/EDM2015/proceedings/poster630-631.pdf
- Pelánek & Řihák (2017) — https://doi.org/10.1145/3079628.3079667 ; (2018) — https://doi.org/10.1080/13614568.2018.1476596

**Papers: learning science**

- Rawson & Dunlosky (2011) — https://doi.org/10.1037/a0023956
- Vaughn & Rawson (2011) — https://doi.org/10.1177/0956797611417724
- Karpicke & Roediger (2008) — https://doi.org/10.1126/science.1152408
- Cepeda et al. (2006) — https://doi.org/10.1037/0033-2909.132.3.354
- Cepeda et al. (2008) — https://doi.org/10.1111/j.1467-9280.2008.02209.x
- Pan & Rickard (2018) — https://doi.org/10.1037/bul0000151

## Verdict, with confidence per claim

| Claim                                                                                               | Severity | Confidence                                                           |
| --------------------------------------------------------------------------------------------------- | -------- | -------------------------------------------------------------------- |
| FSRS-6 is the right shipped scheduler for this app                                                  | high     | high                                                                 |
| Per-user fitting gives about a 6% average log-loss gain over defaults (measured on large histories) | medium   | medium. The gain for one user with a few hundred reviews is unknown. |
| py-fsrs needs 512 cross-day reviews to fit; fsrs-rs needs 64                                        | high     | high (read in source)                                                |
| FSRS-6 is poor at same-day predictions                                                              | medium   | medium-high                                                          |
| Use simple concept-level rules rather than population knowledge-tracing models                      | medium   | medium-high                                                          |
| "Learned" = repeated, spaced retrieval with demotion on failure                                     | high     | high for the principle, low for any exact threshold                  |
| FIRe-style credit propagation                                                                       | low      | low                                                                  |
| Edit handling (keep for cosmetic, reset for substantive)                                            | medium   | low-medium (practice only, no research)                              |
| Backlog sort order                                                                                  | low      | low (contested)                                                      |

## Earlier local notes: claims I found wrong or stale

1. `~/learn-deprecated/docs/research/scheduling-engine-research.md`
   - **"~20–30% fewer reviews" is unverified.** Anki's FAQ says only "fewer reviews than with Anki's default algorithm". I found no percentage in the fsrs4anki or awesome-fsrs READMEs either.
   - **Its FSRS-7 row is stale.** It says 35 parameters, log loss 0.3437, AUC 0.707. The current README says 34 trainable parameters, 0.3401, 0.7167.
   - **"RWKV-P" has been renamed** RWKV-Instant. Same numbers.
   - **"Order by retrievability" for backlog is contested** (see Disagreements, point 4).
2. `~/learn-deprecated/docs/research/fsrs-benchmark/README.md`
   - **The 512 threshold is correct for py-fsrs only.** I confirmed it in source.
   - **"Parameter tuning is structurally unavailable" overstates it.** fsrs-rs, Anki's engine, fits with 64 or more items, and Anki's docs say any number of reviews works. The constraint belongs to py-fsrs, not to FSRS.
3. `~/learn-deprecated/docs/research/knowledge-modeling-above-cards.md`
   - **ALEKS mastery is not "consecutive correct".** It is a score target of 5 with a streak bonus, 3 when fast-tracked, and 5 wrong in a row ends the attempt.
   - **Khan's "Mastered = survived delayed mixed retrieval" adds "delayed".** The help page says only "mixed-skill assessment" after reaching Proficient.
   - **"BKT/DKT inapplicable — there is no population" is overstated.** Elo- or BKT-style updates do run online for one learner. What can't be done is calibrating item parameters from one learner's data.
4. `~/wiki/research-learning-backlog-survey.md`: none of its claims were load-bearing here, so I did not check them.

## Gaps and uncertainties

- **Blocked sites.** supermemo.guru and help.supermemo.org returned Cloudflare or 403 errors. SM-18/19/20 internals and SuperMemo's leech guidance are therefore missing.
- **Paywalls (403).** The full texts of the ACM and IEEE FSRS papers (KDD 2022, TKDE 2023) and the full Pelánek & Řihák paper. I relied on abstracts and repos.
- **Images I could not read.** The srs-benchmark superiority tables (percentage of users for whom one model beats another) and Expertium's RMSE-vs-review-count plots.
- **Khan.** The Mastery Challenges article was not fetched.
- **Thin evidence I'm reporting from secondary sources:** the 0.95 BKT threshold, and RemNote's edit behavior (search snippet only).
- **No primary source found for:**
  - a per-user dose-response curve of fitting gain vs number of reviews;
  - any controlled test of credit propagation;
  - any study of rewording effects on SRS memory state;
  - a randomized trial of FSRS vs SM-2 on learning outcomes.
- **Not independent.** Every benchmark number for FSRS comes from the FSRS team's own benchmark.
