# Response time and other behavioral signals: what they tell a learning app about memory and understanding

Scope: research and documented practice only. This is not an app design. Each claim carries:

- **Strength**: strong, moderate, weak, or contested.
- **Confidence**: high, medium, or low, meaning how sure I am of the reading.
- **Provenance**: peer-reviewed, official docs, benchmark, named practitioner, or anonymous.

Quotes are verbatim from the primary source unless marked _(paraphrase)_.

## Summary

1. **Record timing now, but don't schedule on it yet.** In the largest open benchmark, adding review duration to an LSTM recall model barely moved anything: log loss went from 0.3137 to 0.3140 and AUC from 0.7614 to 0.7622 across 10,000 users (B5). That comparison is not a clean ablation: the two runs were committed months apart, with model-code changes in between (B5). FSRS, Anki and SuperMemo all ignore it deliberately (B1–B3). _Strength: moderate for Anki-style self-graded data. Confidence: high._
2. **A graded rating carries more signal than duration.** Collapsing Hard and Easy into Good costs FSRS-6 0.0048 log loss and 0.018 AUC (B6). On AUC that is about 22 times the duration effect (0.0185 vs 0.00085); on log loss duration made the model worse, so no ratio exists. The comparison also spans two models (FSRS-6 for grades, LSTM for duration) and two evaluation settings (without vs with same-day reviews). Anki's and SM-2's grade definitions already fold in "took a long time" and "hesitation" (B1, B2). _Strength: strong. Confidence: high._
3. **Measure retrieval time, not total card time.** Systems that get value from response time time it from cue onset to first keypress or voice onset, cap it, and correct for reading time (A2, F1). Anki's duration runs until the grade button, so it mixes retrieval, reading the back, and deciding a grade (B1, F1). _Strength: moderate. Confidence: medium._
4. **"Too fast" is the most reliable signal.** Answers under about the 5th–10th percentile, or under 10% of the item's mean time, flag guessing and disengagement (D1–D3, C8). In a deployed system, the rest of the range carried little information (C8). _Strength: strong for multiple choice, moderate for typed answers. Confidence: high._
5. **The meaning of "slow" depends on the task.** On easy items and routine retrieval, slower correct answers mean weaker knowledge. On hard or reasoning items, slower answers are more often correct (C4–C6). Do not penalize slowness on "understanding" cards. _Strength: strong. Confidence: high._
6. **ACT-R-style systems that use response time beat simpler schedulers, but response time's own share is unmeasured.** ARTS beat fixed schedules at one week (d ≈ 0.56) (B7). SlimStampen beat Leitner by 8–10 points (B8). Neither study switches response time off while keeping everything else the same. _Strength: moderate. Confidence: medium._
7. **Learners' sense of fluency is a biased judge of their own memory.** Fast retrieval raises predicted recall even when it does not predict later recall (E3). Confidence tracks speed (E4). Overconfident self-scoring led to lower retention (E6). _Strength: strong. Confidence: high._
8. **Confidence matters most on errors.** High-confidence errors are corrected more often after feedback (hypercorrection, replicated in a classroom). But they return after a week, and in one study confidence's unique role was small once prior knowledge was measured (E7–E10). _Strength: strong for the effect, contested for the mechanism. Confidence: high._
9. **A live timer has no evidence of helping learning.** In one study, points sped up responses without changing accuracy. More time to retrieve raised initial recall. Evidence on anxiety points both ways (H1–H4). Keystroke timing can identify a person (G4). _Strength: weak to moderate. Confidence: medium._
10. **Phone timing error is negligible for recall latencies.** A web app in Safari 12 on one iPhone 6S (not a native app) added about 58 ms (SD ≈ 7 ms), tiny next to multi-second recall times. Absolute times shift between devices, so record the device (F4, F5). _Strength: moderate. Confidence: high._

## Findings by subtopic

### A. Memory research: latency as memory strength or retrieval fluency

**A1. In ACT-R theory, retrieval latency falls exponentially with memory activation. Deployed fact-learning systems invert that relation to infer memory strength.**

- Wilschut et al. (2021) state the transform: "A = − ln(RT − t0) … t0 refers to a fixed time offset that reflects the time required for non-cognitive processes involved in producing a response, such as reading the question and preparing motor responses."
- Source: [Wilschut et al. 2021, Frontiers in AI](https://doi.org/10.3389/frai.2021.780131).
- Strength: strong as theory. Confidence: high. Provenance: peer-reviewed.

**A2. SlimStampen updates each item's forgetting rate from response time, not just from errors.** Sense, van der Velde & van Rijn (2021), [J. Learning Analytics 8(3)](https://doi.org/10.18608/jla.2021.6590) ([PDF](https://files.eric.ed.gov/fulltext/EJ1325387.pdf)), field study in two undergraduate cohorts:

- What is timed: "Response time, defined as the time between the onset of the cue and the first response."
- Reading time: expected response time includes "an estimated reading time of the prompt (based on the number of characters in the prompt)."
- Update rule: "A correct but slower-than-expected response signals that the memory trace has decayed further than assumed, meaning that the item's true rate of forgetting is higher than the current estimate."
- Outliers: "Since interruption or distraction can cause disproportionately large response times, observed response times are capped … limited to 1.5 times the estimated time it takes to read the prompt and retrieve an item with an activation at threshold value." Incorrect answers are coded as having this maximum time.

Results:

- The learner-level rate of forgetting correlated r = −0.47 with exam grade (22% of variance).
- At the item level, the best model kept "the log-transformed number of repetitions (b = 0.43 …) and the normalized rate of forgetting (b = −0.35 …)". Proportion correct during study was dropped. In other words, the parameter informed by response time carried exam-relevant information beyond practice accuracy.
- Median response time had a 100% inclusion rate in the cross-validated lasso, as did accuracy during study.
- Strength: moderate (observational, one course). Confidence: medium. Provenance: peer-reviewed.

**A3. These forgetting-rate estimates are stable within a person over time, but differ across materials.**

- "We demonstrate that they are stable over time but not across materials."
- Source: [Sense et al. 2016, Topics in Cognitive Science](https://doi.org/10.1111/tops.12183).
- Strength: moderate. Confidence: medium. Provenance: peer-reviewed.

**A4. Effortful successful retrieval benefits later memory more (the "retrieval effort hypothesis"). Retrieval difficulty was manipulated through spacing and criterion, not measured as latency.**

- Source: Pyc & Rawson (2009), [JML 60:437–447](https://doi.org/10.1016/j.jml.2009.01.004). Closed access; abstract not retrievable. Verified only via a secondary note ([Matuschak](https://notes.andymatuschak.org/z5zckzyAM1DwEQqt94qMpsd)): "as the difficulty of retrieval during practice increased, final test performance increased."
- Strength: moderate. Confidence: low (secondary only).

**A5. Boundary condition: making learners spend longer trying to retrieve does not add learning.** Vaughn, Hausman & Kornell (2017), [Memory 25:298](https://doi.org/10.1080/09658211.2016.1170152), experiments with trivia questions:

- "Retrieval enhanced learning, but the length of the retrieval attempt had no effect (i.e., final test performance was equivalent in the 5-, 10-, and 30-second conditions and worse in the 0-second condition). During the initial retrieval attempt, more time did increase recall."
- Strength: moderate. Confidence: high. Provenance: peer-reviewed.

**A6. Slow retrieval can mean weak memory now and a bigger gain later; FSRS already encodes the second half.**

- FSRS's stability update gives larger gains at lower recall probability: "the smaller the value of R, the larger the SInc value" ([Expertium, technical explanation of FSRS](https://expertium.github.io/Algorithm.html)). Provenance: named practitioner.
- My inference: a slow but successful retrieval signals both lower current strength and a larger gain from this review. A scheduler that already estimates recall probability at review time captures much of what latency would add. Labeled as inference. Confidence: medium.

**A7. Response time also enters scheduling as a cost, not only as a strength signal.**

- Pavlik & Anderson (2008), [J Exp Psych: Applied 14:101](https://doi.org/10.1037/1076-898X.14.2.101), schedule each item at "the spacing interval where long-term gain per unit of practice time is maximal." The optimized condition "showed significant benefits with large effect sizes for both improved recall and recall latency."
- Anki's FSRS likewise uses review time only for "Compute minimum recommended retention" (B1).
- Strength: moderate. Confidence: high.

### B. Spaced-repetition systems: use or ignore

**B1. Anki and FSRS ignore time for scheduling; Anki caps recorded time; the grade definitions mention time.**

- [Anki manual, deck options](https://docs.ankiweb.net/deck-options.html): "The time taken does not influence scheduling." The cap: "The default limit is 60 seconds." The on-screen timer option "does not impact the time that is recorded."
- [AnkiDroid DB schema](https://github.com/ankidroid/Anki-Android/wiki/Database-Structure), revlog `time`: "how many milliseconds your review took, up to 60000 (60s)".
- [FSRS FAQ](https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs): "No, FSRS only uses interval lengths and grades." "However, the amount of time you spend on reviews is used when calculating optimal retention."
- [Anki manual, studying](https://docs.ankiweb.net/studying.html), Hard: "Select this button when your answer is correct, but you had doubts about it or it took a long time to recall."
- Strength: strong. Confidence: high. Provenance: official docs.

**B2. SuperMemo ignores measured time; hesitation enters only through the self-grade.**

- [SuperMemo help (archive)](https://www-v1.supermemo.com/archives1990-2015/help/learn): "Do not look at the timer, the response time is ignored when measuring your performance."
- [SM-2 (1990)](https://www-v1.supermemo.com/archives1990-2015/english/ol/sm2): grade 4 "correct response after a hesitation"; grade 3 "correct response recalled with serious difficulty".
- Strength: strong. Confidence: high (the help page is probably for SuperMemo 15; that is an inference). Provenance: official docs.

**B3. Duolingo and MaiMemo models do not use response time.**

- HLR features are counts plus lexeme tags, "easily instrumented … without adding latency to the student's user experience" ([Settles & Meeder 2016, ACL](https://aclanthology.org/P16-1174/)). Here "latency" means system lag.
- The [IEEE Spectrum Birdbrain article](https://spectrum.ieee.org/duolingo) lists no timing input.
- The [MaiMemo SSP-MMC-Plus dataset](https://github.com/maimemo/SSP-MMC-Plus) columns have no response time.
- Strength: strong (documented absence). Confidence: high.

**B4. Duolingo's SLAM 2018 shared task did provide response time, and it was one of only two features with even marginally significant gains across teams.**

- Field: "time: the time (in seconds) it took the learner to submit a response for this exercise."
- Result: Response time +.028 AUC, marked as significant. "Only 'response time' and 'days in course' showed even marginally significant trends."
- Caveat: this is the time for the same exercise being predicted, so it is concurrent, not a predictor of future recall. The effects are univariate across teams, not an ablation.
- Source: [Settles et al. 2018, BEA](https://aclanthology.org/W18-0506/).
- Strength: weak for future recall. Confidence: high.

**B5. The open-spaced-repetition benchmark: duration barely helps (my analysis of published result files).**

- [srs-benchmark](https://github.com/open-spaced-repetition/srs-benchmark): 10k Anki users, ~727M reviews. The dataset includes `duration` in ms ([issue #129](https://github.com/open-spaced-repetition/srs-benchmark/issues/129)). README: "**AT** = **a**nswer **t**ime (duration of the review), in milliseconds"; `--duration`: "Add review duration feature (LSTM only)."
- How the LSTM uses it ([`models/lstm.py`](https://github.com/open-spaced-repetition/srs-benchmark/blob/main/models/lstm.py)): `torch.log(torch.clamp(x_features[..., 1:2], min=100, max=60000))`.

| LSTM, same-day reviews included, paired over 10,000 users | without duration | with duration | mean diff (99% CI)                    |
| --------------------------------------------------------- | ---------------- | ------------- | ------------------------------------- |
| Log loss (unweighted mean)                                | 0.3137           | 0.3140        | +0.00037 [+0.00024, +0.00051] (worse) |
| AUC (n = 9,959)                                           | 0.7614           | 0.7622        | +0.00085 [+0.00042, +0.00128]         |
| Users improved (log loss)                                 |                  |               | 5,063 / 10,000                        |

- Files compared: `result/LSTM-short-secs.jsonl` and `result/LSTM-short-secs-duration.jsonl`. The README's published LSTM row (0.3140 / 0.7622) matches the duration variant.
- Cross-check: GRU without duration scores 0.3141 / 0.7606, essentially tied with LSTM with duration.
- RWKV (log loss 0.2660, AUC 0.8450) does use duration, but alongside "number of new cards and reviews done today, sibling card information, deck and preset structure/hierarchy, day of the week/month/year". Duration's share of that gain is unknown.
- Caveat: this is not a clean ablation. The duration result file is byte-identical to a run added in srs-benchmark #263 (2025-09-17). The no-duration run was committed 2026-01-14 (98bc7e9), after Reptile training, LSTM weight-loading and pretrain-weight changes.
- Strength: moderate for Anki data. Confidence: high (my own arithmetic on published files). Provenance: benchmark.

**B6. In the same benchmark, the grade's resolution matters far more than duration.**

- FSRS-6 with "two_buttons" ("treat Hard and Easy as Good") → four grades (files `FSRS-6-binary-short` → `FSRS-6-short`):
  - Log loss 0.3509 → 0.3460 (−0.0048, 99% CI [−0.0051, −0.0045]).
  - AUC 0.6850 → 0.7034 (+0.018 [0.0175, 0.0194]).
  - 74.5% of users did better with four grades (7,447 of 9,999).
- Caveat: no benchmark run tests binary grades plus duration, which is the cleaner test of whether timing can replace graded self-assessment.
- Strength: strong. Confidence: high. Provenance: benchmark.

**B7. ARTS (Kellman lab; Insight Learning Technology) schedules on accuracy plus response time and beat fixed schedules.** Mettler, Massey & Kellman (2016), [JEP: General 145:897](https://doi.org/10.1037/xge0000170) ([PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC6028005/)):

- Design: 72 plus 48 undergraduates, geography multiple choice, one-week delay.
- "the ARTS algorithm does not model learning strength so much as attempt to read it directly through reaction time measures."
- "RTs for incorrect answers were not considered informative for spacing."
- Delayed test: "adaptive vs. fixed-expanding … Cohen's d = 0.56; adaptive vs. fixed-equal … Cohen's d = 0.57".
- There is no accuracy-only adaptive control, so response time's own contribution is not isolated. The 2011 paper found "substantially greater learning efficiency" than Atkinson's Markov model ([Mettler et al. 2011](https://kellmanlab.psych.ucla.edu/files/mettler_massey_kellman_2011.pdf)).
- Product page: "Reintroduce problem types answered incorrectly or slowly more quickly" ([Insight LT](https://insightlt.com/site/adaptive-learning.php)).
- Strength: moderate (mostly one lab). Confidence: medium.

**B8. SlimStampen/MemoryLab is deployed at scale.**

- RT-adaptive vs Leitner, speech input, n = 21: "10.1 percentage points higher … during the study session, and 8.3 percentage points higher during the test session" ([Wilschut et al. 2021](https://doi.org/10.3389/frai.2021.780131)). This confounds response time with adaptivity in general.
- Large-scale cold start: "about 100 million trials from almost 140 thousand learners". "Predictions based on the difficulty of the fact ('what') generally outperformed predictions based on the ability of the learner ('who')" ([van der Velde et al. 2024, UMUAI](https://doi.org/10.1007/s11257-024-09401-5)).
- Strength: moderate. Confidence: medium. Provenance: peer-reviewed, one lab.

**B9. Brainscape's confidence-based repetition uses a 1–5 rating and no timing.**

- "rate your confidence from 1 to 5"; the page gives no effect sizes ([Brainscape](https://www.brainscape.com/academy/confidence-based-repetition-definition/)).
- Strength: weak (vendor claim). Provenance: official product page.

**B10. Practitioner signal: some users' review times reflect behavior, not memory.**

- An anonymous Anki forum user: "Some times i actually researching in the middle of a card" and "theres simply no correlation, how well i knew a card and how long it took to answer" ([forum thread](https://forums.ankiweb.net/t/why-fsrs-doesnt-takes-into-account-the-amount-of-time-that-i-spend-reviewing-a-card-but-the-cmrr-does/62579)).
- Strength: weak (anecdote). Provenance: anonymous.

**B11. The reverse problem, predicting review time from recall probability, is benchmarked for workload simulation.**

- [anki-time-benchmark](https://github.com/open-spaced-repetition/anki-time-benchmark) excludes reviews with capped time and first reviews. Its results table is not yet filled in. Provenance: benchmark.

### C. Psychometrics and knowledge tracing with time

**C1. The hierarchical model (accuracy IRT plus a lognormal response-time model) is the standard approach.**

- "The lognormal model showed an excellent fit … whereas the normal model seemed unable to allow for a characteristic skewness" ([van der Linden 2006, JEBS](https://doi.org/10.3102/10769986031002181)).
- Framework papers: [van der Linden 2007, Psychometrika](https://doi.org/10.1007/s11336-006-1478-z); [2009, JEM](https://doi.org/10.1111/j.1745-3984.2009.00080.x).
- Strength: strong. Provenance: peer-reviewed.

**C2. Using response times as collateral information improves ability estimates.**

- "improves both the accuracy and the bias of IRT parameter estimates" ([van der Linden, Klein Entink & Fox 2010](https://doi.org/10.1177/0146621609349800)).
- PISA 2012, 10 math items, 31 countries: EAP reliability 0.73 (accuracy only) → 0.77 (hierarchical) → 0.80 (cross-loadings) ([Reis Costa et al. 2021](https://doi.org/10.3389/fpsyg.2021.579128)).
- [Bolsinova & Tijmstra 2018](https://doi.org/10.1111/bmsp.12104) extend this (abstract only).
- Gains matter most when there are few items. Strength: strong. Confidence: high.

**C3. Dissent: a licensure-exam dissertation found no gain from response times.** Seen only in a search snippet; not verified. Weak signal.

**C4. Whether slow means good or bad depends on item difficulty.**

- "For more difficult items responding slowly is associated with a higher probability of a correct response, whereas for the easier items responding slower is associated with a lower probability … slower responses were less informative for the ability" ([Bolsinova, De Boeck & Tijmstra 2017](https://doi.org/10.1007/s11336-016-9537-6)).
- Strength: strong. Confidence: high.

**C5. Time on task depends on the kind of task (n = 1,020 adults, PIAAC Germany).**

- "In problem solving … the time on task effect was positive and increased with task difficulty. In reading tasks … the time on task effect was negative" ([Goldhammer et al. 2014, J Educ Psych 106:608](https://doi.org/10.1037/a0034716)).
- Strength: strong. Confidence: high.

**C6. Fast and slow errors are different kinds of error.**

- "very significant differences between the types of errors in fast and slow responses" ([Coomans et al. 2016](https://doi.org/10.1371/journal.pone.0155149)).
- Review: "fast errors seem to be slips, slow errors seem based on complicated incorrect operations or slow guesses" ([De Boeck & Jeon 2019](https://doi.org/10.3389/fpsyg.2019.00102)).
- Strength: moderate. Confidence: medium.

**C7. In knowledge tracing, adding time gives small AUC gains, and lag (time between items) beats elapsed (time on the item).**

- SAINT+ on EdNet (about 780K students, TOEIC multiple choice): AUC 0.7816 → 0.7858 (+elapsed), 0.7898 (+lag), 0.7914 (+both). "When used alone, lag time increases performance more than elapsed time" ([Shin et al. 2021, LAK](https://doi.org/10.1145/3448139.3448188)).
- Leakage warning: "Because it is unknown how long a student will take to answer a question before the question is asked, we cannot realistically use this elapsed time feature for predicting correctness in answering a new question" ([Schmucker et al. 2022](https://arxiv.org/abs/2109.01753)). They found elapsed and lag time "informative".
- Strength: moderate. Confidence: high.

**C8. In practically used adaptive systems (Umíme, RoboMission), response time is noisy except for very fast answers.**

- "The information present in response times is noisy and quite limited, with the exception of (very) fast responses."
- The guessing threshold "is generally between the 5th and 10th percentile of response times."
- "we do not recommend the use of high response times for answer classification, unless supported by analysis for a particular application."
- For typed (constructed) answers, "slower response means worse future performance. This effect is, however, minimal."
- Source: [Pelánek & Effenberger 2020, UMUAI 30:867](https://doi.org/10.1007/s11257-020-09265-5). The earlier L@S paper found "wrong answers are more informative than response times" ([Pelánek 2018](https://doi.org/10.1145/3231644.3231675); abstract via search only).
- Strength: moderate (disconfirming; one research group, two systems). Confidence: high.

**C9. Response-time "propensity" relates to learning differently by skill (2026; 794 students; algebra tutors).**

- _(paraphrase)_ Slower propensity predicted more learning per step for higher-proficiency students, but weakly or negatively for lower-proficiency students. The links were strongest early in a session.
- Source: [Borchers et al. 2026, L@S, arXiv:2605.08943](https://arxiv.org/abs/2605.08943).
- Strength: moderate (preprint and conference paper). Confidence: medium.

### D. Rapid guessing and disengagement

**D1. Very short response times mean the learner opted out.**

- "very short response time—termed rapid guessing—has been shown to indicate disengaged test taking, regardless whether it occurs in high‐stakes or low‐stakes testing contexts." Also: "it makes little sense to include them in scoring." ([Wise 2017, EMIP](https://doi.org/10.1111/emip.12165)).
- Original measure: "unmotivated examinees will answer too quickly (i.e., before they have time to read and fully consider the item)" ([Wise & Kong 2005](https://doi.org/10.1207/s15324818ame1802_2)).
- Strength: strong. Provenance: peer-reviewed.

**D2. The standard threshold is the normative threshold, NT10.**

- _(paraphrase)_ The `nt` argument sets the percentage of the mean item response time used as the threshold; the default is 10, for NT10 ([aberrance R docs](https://search.r-project.org/CRAN/refmans/aberrance/html/detect_rg.html)).
- The original Wise & Ma (2012) paper was not accessed.
- Strength: moderate. Confidence: medium.

**D3. Response-time-based engagement models work, and acting on detection helped.**

- Engagement tracing: "reliability of 0.95, and its estimate of student engagement correlates at 0.25 with student gains on external tests" ([Beck 2005](https://ebooks.iospress.nl/publication/2297)).
- Real-time effort monitoring with proctor notification: "test-taking engagement tended to increase, test performance improved" ([Wise, Kuhfeld & Soland 2019](https://doi.org/10.1080/08957347.2019.1577248)).
- Gaming the system "correlates as strongly to post-test score as the student's prior domain knowledge" ([Baker et al. 2004, CHI](https://doi.org/10.1145/985692.985741)).
- Strength: moderate. Confidence: medium.

### E. Confidence and metacognitive judgments

**E1. Delayed judgments of learning are much better predictors than immediate ones.**

- Relative accuracy g = 0.93 (4,554 participants, 112 effect sizes); effect on memory g = 0.08 ([Rhodes & Tauber 2011, Psych Bull](https://doi.org/10.1037/a0021705)).
- Strength: strong. Confidence: high.

**E2. Asking for judgments of learning changes memory (reactivity).**

- "making JOLs improved memory performance (g = 0.22 …) … Related pairs … (g = 0.44), whereas unrelated pairs showed small negative reactivity (g = -0.09)", with "indications of publication bias" ([Ingendahl, Halamish & Undorf 2025, Psych Bull](https://doi.org/10.1037/bul0000487); 15,079 adults).
- Strength: strong. Confidence: high.

**E3. Retrieval fluency misleads judgments.**

- Answer latency quartiles were "2,795 ms, 3,918 ms, 5,452 ms, and 9,975 ms". Final recall rose with latency quartile while predictions "decrease with increasing response latency quartile."
- "retrieval fluency is a potent but not necessarily reliable source of information for metacognitive judgments."
- Source: [Benjamin, Bjork & Schwartz 1998, JEP:G](https://doi.org/10.1037/0096-3445.127.1.55).
- Boundary: the later test was free recall of the answers one had given (episodic), not recall of the same fact. Strength: strong. Confidence: high.

**E4. Confidence tracks speed.**

- "Confidence in an answer increases with the speed with which that answer is selected or retrieved … and response speed is generally diagnostic of the correctness of the answer" ([Koriat 2012, Psych Review](https://doi.org/10.1037/a0025648)).
- Strength: strong. Confidence: high.

**E5. Inference: confidence and response time are largely redundant for correct answers.** Both measure fluency (E4, B6). Graded ratings beat duration in the benchmark (B6). Confidence: medium.

**E6. Inaccurate self-scoring hurts retention.**

- "greater accuracy was associated with higher levels of retention" ([Dunlosky & Rawson 2012, Learning & Instruction](https://doi.org/10.1016/j.learninstruc.2011.08.003); quoted via [ERIC](https://eric.ed.gov/?id=EJ964388)).
- Strength: moderate. Confidence: medium.

**E7. Hypercorrection: confident errors are corrected more often.**

- "highly confident errors were the most likely to be corrected in a subsequent retest" ([Butterfield & Metcalfe 2001](https://doi.org/10.1037/0278-7393.27.6.1491)).
- Replicated in a classroom: "Results revealed a significant hypercorrection effect" ([Carpenter et al. 2018](https://doi.org/10.1080/09658211.2018.1477164)).
- Strength: strong. Confidence: high.

**E8. Boundary: confident errors come back later.**

- "high-confidence errors were more likely than low-confidence errors to be reproduced on the delayed test" ([Butler, Fazio & Marsh 2011](https://doi.org/10.3758/s13423-011-0173-y)).
- Strength: moderate. Confidence: high.

**E9. Mechanism is contested.**

- "prior knowledge likely plays a primary role in error correction, while confidence may play a small role or merely serve as a proxy" ([Sitzman et al. 2014](https://doi.org/10.3758/s13421-013-0344-3)).
- Partial knowledge: "when people said that they knew it all along, they were right" ([Metcalfe & Finn 2011](https://doi.org/10.1037/a0021962)).
- Strength: contested.

**E10. No preregistered replication or meta-analysis of hypercorrection turned up in my search.** Gap.

### F. Measurement issues

**F1. Retrieval time vs total time.**

- SlimStampen times cue onset to first response (A2).
- Typing and speaking differ: typing "reaction times … were systematically faster", yet "memory activation estimated from voice onset times were significantly better predictors of actual learning accuracy" ([Wilschut 2021](https://doi.org/10.3389/frai.2021.780131)).
- Inference: Anki's duration includes reading the answer side and choosing a grade (B1). Confidence: medium.

**F2. Multiple choice is not comparable to recall.**

- "the free-RT distributions for recognition had much lower mean and variance than those for cued recall" ([Nobel & Shiffrin 2001](https://doi.org/10.1037/0278-7393.27.2.384)).
- Multiple choice also allows guessing (C8).
- Strength: strong.

**F3. Normalizing for length and reading time.**

- Silent reading averages "238 words per minute (wpm) for non-fiction" ([Brysbaert 2019](https://doi.org/10.1016/j.jml.2019.104047)). That is about 4 words/s; my arithmetic gives roughly 20 characters/s for English prose.
- Options seen in practice:
  - SlimStampen estimates reading time from character count (A2).
  - Psychometrics gives each item a "time intensity" parameter (C1).
  - Pelánek uses each item's percentile against other users (C8).
- For a single user, the analogous baseline is the card's own history. That is my inference.

**F4. Device timing error.**

- iOS Safari mean RT overestimation 57.6 ms (SD 6.5); macOS Safari 132.9 ms. The iOS figure is a web app in Safari 12 on one iPhone 6S, not a native app.
- "If newer devices have lower RT overestimations, this could result in a spurious decrease in measured absolute RTs over time."
- Source: [Pronk et al. 2020](https://doi.org/10.3758/s13428-019-01321-2).
- Strength: moderate. Confidence: high.

**F5. Device type matters at scale.**

- n = 59,587: "users of mobile devices, particularly Android smartphones, showed significantly slower performance on tests of reaction time" ([Passell et al. 2021](https://doi.org/10.3758/s13428-021-01597-3)).

**F6. Outliers and transforms.**

- "robust measures are much less affected by outliers and cutoffs than measures based on moments" ([Ratcliff 1993](https://doi.org/10.1037/0033-2909.114.3.510)).
- Use a log or lognormal transform (C1).
- Caps seen in practice: Anki 60 s (B1), benchmark LSTM 0.1–60 s (B5), SAINT+ 300 s (C7), SlimStampen 1.5× expected (A2).

### G. Other behavioral signals

**G1. Answer changes mostly help.**

- "Most answer changes are from incorrect to correct, and people who change their answers usually improve their test scores" ([Kruger, Wirtz & Miller 2005](https://doi.org/10.1037/0022-3514.88.5.725)).
- Strength: strong for multiple-choice tests.

**G2. Hints and attempts add information.**

- Hint and attempt counts improved prediction when ensembled with knowledge tracing, on 200 ASSISTments students ([Wang & Heffernan 2011](https://web.cs.wpi.edu/~nth/pubs_and_grants/papers/2011/FLAIRS/Wang-24_ITS_draftv8.pdf)).
- Hint use defines Pelánek's lower-credit "correct after hint" class (C8).
- Strength: moderate.

**G3. The specific wrong answer is often more informative than timing** (C8). Strength: moderate.

**G4. Keystroke dynamics.**

- "students' keystroke latencies can be used as a metric for measuring course outcomes" ([Leinonen et al. 2016, SIGCSE](https://doi.org/10.1145/2839509.2844612)).
- Boredom and engagement detection from keystrokes: "11% to 38% above random guessing", n = 44 ([Bixler & D'Mello 2013](https://doi.org/10.1145/2449396.2449426)).
- Typing patterns are used for authentication ([Leinonen et al. 2016, ITiCSE](https://doi.org/10.1145/2899415.2899472)), so they are biometric.
- Strength: weak to moderate.

**G5. Hesitation via mouse or hand tracking is a lab method** ([Freeman, Dale & Farmer 2011](https://doi.org/10.3389/fpsyg.2011.00059)). Weak for phone-app use.

**G6. Prosody (spoken answers) "can be used to improve the adaptive model estimations"** ([Wilschut et al. 2022 abstract](https://mathpsych.org/presentation/858)). Weak (abstract only).

### H. Showing timing to the learner: motivation and privacy

**H1. Speed incentives change speed, not accuracy.**

- Points produced "no effect … on accuracy of responses, although the speed of responses increased" ([Attali & Arieli-Attali 2015](https://doi.org/10.1016/j.compedu.2014.12.012); abstract via a secondary listing).
- Strength: moderate.

**H2. Time pressure and math anxiety: the evidence is thin.**

- The authors' conclusion, as given in a search result I did not open: "currently there is not much evidence of clear associations" ([Caviola et al. 2017](https://doi.org/10.3389/fpsyg.2017.01488)).
- Strength: weak.

**H3. Visible timers: the direction is contested.**

- In children aged 7–9 (n = 44), a visible timer lowered anticipatory anxiety with "no significant difference in math performance" ([Hallez & Vallier 2025](https://doi.org/10.3390/ejihpe15120243)).
- Strength: weak.

**H4. Feedback on disengagement can raise engagement**, but the evidence is for proctor notification, not self-display (D3). Moderate.

**H5. Anki makes the on-screen timer optional and off by default.** That the default is off is my inference from the docs (B1).

## Disagreements and open questions (gaps)

1. **Why response time helps ACT-R fact-learning systems but not Anki-style models.** Five competing hypotheses, none ruled out:
   - (a) Measurement: first-keypress timing vs total time including grading (F1, B1).
   - (b) Redundancy: graded ratings already encode fluency (B6, E4).
   - (c) Timescale: within-session massed learning vs reviews days apart (A2 vs B5).
   - (d) Recall probability at review time already captures difficulty (A6).
   - (e) Lab and publication effects: two labs, no clean ablations (B7, B8).

   The decisive test is binary grades plus duration vs binary grades, or first-keypress latency on Anki-scale data. Neither exists in published results.

2. **Slow can mean weak or careful.** It depends on difficulty and skill (C4, C5, C9). Card-level labels of "recall" vs "reasoning" are not established.
3. **Hypercorrection's mechanism is open:** surprise and attention vs prior knowledge (E9).
4. **Whether displaying timers raises or lowers anxiety is unresolved** (H2, H3).
5. **Single-user power.** Population-level gains of about 0.001 AUC cannot be detected in one person's few thousand reviews. Personal patterns may differ; there is no evidence either way.
6. **RWKV's gains** include duration among many features. Duration's share is unknown (B5).

## Implications for a single-user card app

Each item is tied to the findings above. These are options, not a design.

- **Record now, even if unused.** Per-attempt monotonic timestamps:
  - Prompt first rendered; first input event (first keystroke, first tap, or voice onset); submit; answer revealed; grade recorded (A2, F1).
  - Derived values: retrieval latency (render → first input), composition time (first input → submit), total time.
  - App background and foreground events during the attempt, so interrupted attempts can be excluded (A2 cap rationale, B10).
  - Input mode (typed, spoken, multiple choice, self-rated), device model and OS (F2, F4, F5).
  - Prompt and answer character counts (F3).
  - Backspaces and edits, submit count, hint use, multiple-choice answer changes (G1, G2).
  - The specific wrong answer text (G3).
  - Grade (four-level) and any confidence rating (B6, E7).
- **Do not feed latency into FSRS scheduling by default** (B1, B5, B6). If tested later, compare on future reviews with a time-based split. Expect an effect at or below benchmark size (Disagreements 5).
- **Use timing where evidence is stronger:**
  - Flag rapid answers (under 10% of that card's typical time, or under about the 5th percentile for the input mode) as non-attempts, not successes (D1, D2, C8).
  - Exclude capped or interrupted attempts from timing statistics (A2, F6).
  - Use median time per review for workload planning (A7, B11).
- **Normalize within card**, using log time against that card's own history plus a reading-time term (C1, F3, F6). Never compare multiple-choice timing with recall timing (F2).
- **Don't treat slow as weak on reasoning or "understanding" cards** (C4, C5).
- **If confidence is collected,** ask after the answer and before feedback. For high-confidence errors, emphasize the correction and re-test soon (E7, E8). Expect small reactivity (E2).
- **No live timer;** aggregates at most (H1, A5). **Keep keystroke streams on own hardware;** don't send them to third-party APIs (G4).

## References

Benchmarks and official docs:

1. [srs-benchmark README and result files](https://github.com/open-spaced-repetition/srs-benchmark)
2. [srs-benchmark issue #129 (dataset fields)](https://github.com/open-spaced-repetition/srs-benchmark/issues/129)
3. [srs-benchmark lstm.py](https://github.com/open-spaced-repetition/srs-benchmark/blob/main/models/lstm.py)
4. [anki-time-benchmark](https://github.com/open-spaced-repetition/anki-time-benchmark)
5. [Anki manual: deck options](https://docs.ankiweb.net/deck-options.html)
6. [Anki manual: studying](https://docs.ankiweb.net/studying.html)
7. [FSRS FAQ](https://docs.ankiweb.net/faqs/frequently-asked-questions-about-fsrs)
8. [AnkiDroid DB structure](https://github.com/ankidroid/Anki-Android/wiki/Database-Structure)
9. [Anki forum thread on review time](https://forums.ankiweb.net/t/why-fsrs-doesnt-takes-into-account-the-amount-of-time-that-i-spend-reviewing-a-card-but-the-cmrr-does/62579)
10. [Expertium: Benchmark](https://expertium.github.io/Benchmark.html)
11. [Expertium: FSRS technical explanation](https://expertium.github.io/Algorithm.html)
12. [SuperMemo SM-2](https://www-v1.supermemo.com/archives1990-2015/english/ol/sm2)
13. [SuperMemo help: Learn](https://www-v1.supermemo.com/archives1990-2015/help/learn)
14. [Settles & Meeder 2016](https://aclanthology.org/P16-1174/)
15. [Settles et al. 2018 (SLAM)](https://aclanthology.org/W18-0506/)
16. [IEEE Spectrum: Duolingo Birdbrain](https://spectrum.ieee.org/duolingo)
17. [MaiMemo SSP-MMC-Plus](https://github.com/maimemo/SSP-MMC-Plus)
18. [Brainscape CBR](https://www.brainscape.com/academy/confidence-based-repetition-definition/)
19. [Insight LT (ARTS)](https://insightlt.com/site/adaptive-learning.php)
20. [aberrance detect_rg](https://search.r-project.org/CRAN/refmans/aberrance/html/detect_rg.html)

Adaptive scheduling with response time: 21. [Mettler et al. 2016](https://doi.org/10.1037/xge0000170) 22. [Mettler et al. 2011](https://kellmanlab.psych.ucla.edu/files/mettler_massey_kellman_2011.pdf) 23. [Sense et al. 2021](https://doi.org/10.18608/jla.2021.6590) 24. [Sense et al. 2016](https://doi.org/10.1111/tops.12183) 25. [Wilschut et al. 2021](https://doi.org/10.3389/frai.2021.780131) 26. [Wilschut et al. 2022](https://mathpsych.org/presentation/858) 27. [van der Velde et al. 2024](https://doi.org/10.1007/s11257-024-09401-5) 28. [Pavlik & Anderson 2008](https://doi.org/10.1037/1076-898X.14.2.101)

Memory research: 29. [Benjamin et al. 1998](https://doi.org/10.1037/0096-3445.127.1.55) 30. [Pyc & Rawson 2009](https://doi.org/10.1016/j.jml.2009.01.004) 31. [Matuschak note on Pyc & Rawson](https://notes.andymatuschak.org/z5zckzyAM1DwEQqt94qMpsd) 32. [Vaughn et al. 2017](https://doi.org/10.1080/09658211.2016.1170152) 33. [Koriat 2012](https://doi.org/10.1037/a0025648)

Psychometrics: 34. [van der Linden 2006](https://doi.org/10.3102/10769986031002181) 35. [van der Linden 2007](https://doi.org/10.1007/s11336-006-1478-z) 36. [van der Linden 2009](https://doi.org/10.1111/j.1745-3984.2009.00080.x) 37. [van der Linden et al. 2010](https://doi.org/10.1177/0146621609349800) 38. [Bolsinova & Tijmstra 2018](https://doi.org/10.1111/bmsp.12104) 39. [Bolsinova et al. 2017](https://doi.org/10.1007/s11336-016-9537-6) 40. [Reis Costa et al. 2021](https://doi.org/10.3389/fpsyg.2021.579128) 41. [De Boeck & Jeon 2019](https://doi.org/10.3389/fpsyg.2019.00102) 42. [Coomans et al. 2016](https://doi.org/10.1371/journal.pone.0155149) 43. [Goldhammer et al. 2014](https://doi.org/10.1037/a0034716)

Knowledge tracing and adaptive systems: 44. [Borchers et al. 2026](https://arxiv.org/abs/2605.08943) 45. [Shin et al. 2021 (SAINT+)](https://doi.org/10.1145/3448139.3448188) 46. [Schmucker et al. 2022](https://arxiv.org/abs/2109.01753) 47. [Pelánek & Effenberger 2020](https://doi.org/10.1007/s11257-020-09265-5) 48. [Pelánek 2018](https://doi.org/10.1145/3231644.3231675) 49. [Wang & Heffernan 2011](https://web.cs.wpi.edu/~nth/pubs_and_grants/papers/2011/FLAIRS/Wang-24_ITS_draftv8.pdf)

Rapid guessing and disengagement: 50. [Wise & Kong 2005](https://doi.org/10.1207/s15324818ame1802_2) 51. [Wise 2017](https://doi.org/10.1111/emip.12165) 52. [Wise et al. 2019](https://doi.org/10.1080/08957347.2019.1577248) 53. [Beck 2005](https://ebooks.iospress.nl/publication/2297) 54. [Baker et al. 2004](https://doi.org/10.1145/985692.985741)

Confidence and metacognition: 55. [Butterfield & Metcalfe 2001](https://doi.org/10.1037/0278-7393.27.6.1491) 56. [Butler et al. 2011](https://doi.org/10.3758/s13423-011-0173-y) 57. [Metcalfe & Finn 2011](https://doi.org/10.1037/a0021962) 58. [Sitzman et al. 2014](https://doi.org/10.3758/s13421-013-0344-3) 59. [Carpenter et al. 2018](https://doi.org/10.1080/09658211.2018.1477164) 60. [Rhodes & Tauber 2011](https://doi.org/10.1037/a0021705) 61. [Ingendahl et al. 2025](https://doi.org/10.1037/bul0000487) 62. [Dunlosky & Rawson 2012](https://doi.org/10.1016/j.learninstruc.2011.08.003)

Other behavioral signals: 63. [Kruger et al. 2005](https://doi.org/10.1037/0022-3514.88.5.725) 64. [Leinonen et al. 2016, SIGCSE](https://doi.org/10.1145/2839509.2844612) 65. [Leinonen et al. 2016, ITiCSE](https://doi.org/10.1145/2899415.2899472) 66. [Bixler & D'Mello 2013](https://doi.org/10.1145/2449396.2449426) 67. [Freeman et al. 2011](https://doi.org/10.3389/fpsyg.2011.00059)

Measurement: 68. [Pronk et al. 2020](https://doi.org/10.3758/s13428-019-01321-2) 69. [Passell et al. 2021](https://doi.org/10.3758/s13428-021-01597-3) 70. [Ratcliff 1993](https://doi.org/10.1037/0033-2909.114.3.510) 71. [Brysbaert 2019](https://doi.org/10.1016/j.jml.2019.104047) 72. [Nobel & Shiffrin 2001](https://doi.org/10.1037/0278-7393.27.2.384)

Showing timing to the learner: 73. [Attali & Arieli-Attali 2015](https://doi.org/10.1016/j.compedu.2014.12.012) 74. [Caviola et al. 2017](https://doi.org/10.3389/fpsyg.2017.01488) 75. [Hallez & Vallier 2025](https://doi.org/10.3390/ejihpe15120243)

The list runs to 75 entries because it counts repo sub-pages, both Mettler papers and the Pyc & Rawson secondary note separately. Grouped by work, that is 72 distinct sources.

## Sources not accessed, and earlier notes checked

**What I could not access or verify**

- Pyc & Rawson (2009) is closed. Its Crossref, Semantic Scholar and OpenAlex records have no abstract, so I used a secondary note.
- LPKT's ablation table: the KDD PDF returned HTML.
- Bolsinova & Tijmstra (2018): full text not read.
- supermemo.guru blocked me with a Cloudflare challenge.
- Full texts not read: Dunlosky & Rawson (2012), Attali & Arieli-Attali (2015), Wilschut et al. (AIED 2023), Wise & Ma (2012).
- The anki-time-benchmark results table is still blank in its README.
- I found nothing on Kroehne/Goldhammer rapid-guessing rates by administration mode.

**Earlier notes I checked**

- `~/learn-deprecated/docs/research/scheduling-engine-research.md` says "no established system does anything fancier" than LLM grades feeding FSRS. That is wrong for response time. ARTS (Insight Learning Technology, patented) and SlimStampen/MemoryLab both schedule on it. It does hold for FSRS, Anki and SuperMemo.
- The same note's rubric says "3 Good = recalled after hesitation". That wording is SM-2's grade 4. Anki defines Good as "took some mental effort". This is minor.
- `engagement/03-gamification-evidence.md` says points raised speed but not accuracy (Attali & Arieli-Attali 2015). I confirmed this against the abstract.
- `~/wiki/research-learning-backlog-survey.md` has nothing on this topic.
