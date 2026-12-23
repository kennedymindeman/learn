# Retrieval practice and question design in short lessons and later reviews

Research synthesis for a single-user spaced-repetition app with LLM-generated lessons. It establishes what the literature says; it does not design the app. Compiled 2026-10-17.

**Evidence-strength key**

- **strong:** multiple meta-analyses or preregistered RCTs agree.
- **moderate:** one meta-analysis, or several consistent experiments.
- **weak:** a few studies, correlational evidence, or unreplicated work.
- **contested:** credible sources disagree.

**Provenance key**

- Every source is a named-author peer-reviewed paper unless tagged otherwise: `[preprint]`, `[practitioner guide]`, `[secondary]`.
- Population tags: **lab-adult** (mostly undergraduates, lab materials), **class-K12**, **class-college**, **mixed**.

## Summary (most actionable first)

1. **Always show the correct answer after every question, and treat it as required after errors.** Corrective feedback strengthens the testing effect, by an amount that varies across meta-analyses: roughly double in Rowland (0.73 vs 0.39), 1.4× in Yang (0.537 vs 0.374), and no difference in Adesope (0.63 vs 0.60). Without it, low-success retrieval gives nothing (g = 0.03 at ≤50% success vs g = 0.73 with feedback). **Strong.**
2. **Count an item as learned only after a correct retrieval in a later session.** Viewing feedback or getting it right minutes after the info card does not count. Within a session, repeat misses until correct once; relearn to one correct in each of 3 or more spaced sessions. **Strong for retention of definitions and facts; moderate for exact numbers.**
3. **Do not test immediately after the info card and stop there.** Massed retrieval right after study "produces very little learning relative to spaced retrieval". Put other cards between teaching and testing, then rely on spaced reviews. **Strong.**
4. **Aim for high success in reviews (>75%), with recall-style prompts.** Effects are largest when initial retrieval succeeds more than 75% of the time. Fewer cues make retrieval more effortful and more effective, as long as it still succeeds. **Moderate to strong.**
5. **Add higher-order and application questions, not only verbatim fact recall.** Fact-only quizzes did not improve higher-order performance, and verbatim cloze-style practice transfers weakly. **Moderate.**
6. **For conceptual items, make feedback an explanation, not only the answer.** Explanation feedback equals answer-only feedback on repeated questions but beats it on new inference questions. Right/wrong-only feedback is near useless (g = 0.05). **Moderate.**
7. **Multiple choice is acceptable when it has 3 options, plausible competitive distractors, and feedback.** Without feedback it seeds false answers. LLM-written items carry roughly twice the item-writing flaws of human items (56% vs 27% in one 2026 study). **Moderate.**
8. **Pretest questions before an info card help mainly the item asked, and need the answer to be encountered afterwards.** Immediate is safest (Hays 2013; Grimaldi & Karpicke 2012, word pairs), but delayed feedback still helped in Mera 2025 (24-h delay, d = 0.82), and St. Hilaire's g = 0.54 comes from studies without feedback in the pretest phase. The learner will perceive them as less effective than reading. **Moderate.**
9. **Interleave question cards from confusable topics in reviews.** Blocking is acceptable, or better, for first exposure to dissimilar items and for word-type material. **Moderate; maths RCT confounded with spacing.**
10. **Use self-explanation or "why" prompts sparingly.** They help (g = .55) but cost 30–100% more time. Elaborative alternatives to retrieval sometimes match it; they do not reliably beat it. **Moderate.**

## Findings by subtopic

### 1. Testing effect: magnitude, moderators, boundary conditions

**Rowland 2014, Psychological Bulletin. Meta-analysis, mostly lab-adult.** [doi:10.1037/a0037559](https://doi.org/10.1037/a0037559)

- Scope: "One hundred and fifty-nine effect sizes drawing from data reported in 61 studies". Overall "g = 0.50, CI [0.42, 0.58]" versus restudy.
- Retrieval success × feedback, quoted: "initial test performance less than or equal to 50% did not produce a reliable testing effect (g = 0.03 ...), whereas reliable testing advantages were found following 51%–75% initial retrieval success (g = 0.29 ...) and greater than 75% initial retrieval success (g = 0.56 ...). Studies with feedback, regardless of retrieval success, yielded the numerically largest testing effects (g = 0.73, CI [0.61, 0.86])."
- Retention interval: at least 1 day, g = 0.69; under 1 day, g = 0.41.
- Publication bias: published g = 0.58 vs unpublished g = 0.25.
- Initial test type (Table 1): cued recall 0.61, free recall 0.29, recognition 0.29. Restricted to studies with feedback or >75% success: free recall 0.81, cued recall 0.72, recognition 0.36.
- Strength: **strong** for the direction; the size is inflated by publication bias.

**Adesope, Trevisan & Sundararajan 2017, Review of Educational Research. Meta-analysis, mixed.** [doi:10.3102/0034654316689306](https://doi.org/10.3102/0034654316689306); full text read from a [gwern.net copy](https://gwern.net/doc/psychology/spaced-repetition/2017-adesope.pdf).

- Scope: "118 articles yielding 272 independent effect sizes involving 15,427" participants. Fixed-effect g = 0.61; random-effects "g = 0.70".
- Against restudy, g = 0.51; against filler or no activity, g = 0.93. The authors call g = 0.51 "arguably the most accurate".
- Format: "multiple-choice and short-answer ... (g = 0.70 and g = 0.48, respectively)"; mixed format g = 0.80.
- Feedback: "do not differ significantly when feedback was given (g = 0.63; k = 119) or not (g = 0.60; k = 153)."
- Settings: classroom g = 0.67 (k = 30) vs lab g = 0.62 (k = 223). Secondary students g = 0.83, primary 0.64, postsecondary 0.60.
- Single practice test g = 0.70 vs two or more g = 0.51. This is a between-study comparison and likely confounded; see Disagreements.
- Strength: **strong** that testing beats restudy. Its moderator findings are **contested**.

**Yang, Luo, Vadillo, Yu & Shanks 2021, Psychological Bulletin. Meta-analysis, class-K12 and class-college.** [doi:10.1037/bul0000309](https://doi.org/10.1037/bul0000309)

- Scope: "48,478 students' data, extracted from 222 independent studies ... (g = 0.499)."
- Comparison condition: vs restudying g = 0.330; vs "other elaborative strategies (g = 0.095)".
- Feedback: "Offering corrective feedback following class quizzes (g = 0.537) significantly increases learning gains over not providing feedback (g = 0.374)."
- Recall vs recognition, with feedback: "no significant difference between Recognition (g = 0.607 ...) and Recall tests (g = 0.541 ...)".
- Format consistency: matched quiz and exam formats g = 0.531 vs mismatched g = 0.399.
- Untested knowledge: g = 0.321 vs 0.512 for tested knowledge.
- Knowledge type: facts 0.524, concepts 0.644, application 0.453.
- Timing: pre-class quizzes 0.186 vs post-class 0.536.
- Repetition: "positive relationship between the number of test repetitions and the classroom testing effect".
- Continuing education is unresolved: g = 0.314 [−0.081, 0.709], k = 6.
- Internal inconsistency: the summary table says format "does not significantly modulate" the effect, while the discussion says format "significantly modulated" it (matching 0.913 highest, free recall 0.238 lowest).
- Strength: **strong** for classroom quizzing with feedback.

**Other meta-analyses and reviews**

- **Schwieren, Barenberg & Dutke 2017.** Psychology classes, d = 0.56. [doi:10.1177/1475725717695149](https://doi.org/10.1177/1475725717695149)
- **Agarwal, Nunes & Blunt.** Classroom review: 50 experiments, n = 5,374; "57% revealed medium or large benefits"; "only 6% of experiments were conducted in non-WEIRD countries." `[preprint]` [doi:10.31234/osf.io/xe9kv](https://doi.org/10.31234/osf.io/xe9kv)
- **Moreira et al. 2019.** Classroom studies comparing retrieval with alternatives other than restudy were "less conclusive, and a subset of them found no advantage for tests." [doi:10.3389/feduc.2019.00005](https://doi.org/10.3389/feduc.2019.00005)

**Boundary: mathematics and complex material**

- **Murray, Horner & Göbel 2025, EPR. Meta-analysis on mathematics, mixed.** Testing vs restudy "g = 0.18. However, the 95% confidence interval crossed zero"; only 7 studies. [doi:10.1007/s10648-025-10035-1](https://doi.org/10.1007/s10648-025-10035-1). **Weak or absent** testing effect in mathematics.
- **Bego et al. 2024.** Spaced retrieval practice across 9 introductory STEM courses: "Significant positive effects ... in only two courses"; the pooled effect was not significant once calculus was excluded. The authors flag that students may not look at feedback. [doi:10.1186/s40594-024-00468-5](https://doi.org/10.1186/s40594-024-00468-5)
- **van Gog & Sweller 2015 vs Karpicke & Aue 2015: contested.**
  - van Gog & Sweller argue the effect "may even disappear when the complexity of learning material is very high". [doi:10.1007/s10648-015-9310-x](https://doi.org/10.1007/s10648-015-9310-x)
  - Karpicke & Aue reply that the null experiments "either involved retrieval of isolated words in individual sentences or required immediate, massed retrieval practice", and that worked-example data show "a small positive effect". [doi:10.1007/s10648-015-9309-3](https://doi.org/10.1007/s10648-015-9309-3)
- **Yeo & Fazio 2019.** For a novel math procedure: "on an immediate test, repeated studying was more optimal than repeated testing". At 1 week, testing was equal to studying with non-identical problems and better with identical problems. [doi:10.1037/edu0000268](https://doi.org/10.1037/edu0000268)

**Karpicke 2025, encyclopedia review chapter.** [PDF](https://learninglab.psych.purdue.edu/downloads/2025/2025_Karpicke_Retrieval_Based_Learning_Review.pdf), [doi:10.1016/B978-0-443-15754-7.00074-2](https://doi.org/10.1016/B978-0-443-15754-7.00074-2)

- "Retrieval tends to enhance learning the most when learners can successfully retrieve knowledge with relatively less retrieval support."
- "massed retrieval immediately after study produces very little learning relative to spaced retrieval".
- "retrieval practice effects become more robust as initial retrieval success increases, especially when initial retrieval is greater than 75%."

**Karpicke & Roediger 2008, Science.** Once an item was recalled, "Repeated studying after learning had no effect on delayed recall, but repeated testing produced a large positive effect"; predictions were "uncorrelated with actual performance." Lab-adult, vocabulary. [doi:10.1126/science.1152408](https://doi.org/10.1126/science.1152408)

### 2. Interpolated testing within a lesson, and pretesting

**Interpolated tests**

- **Szpunar, Khan & Schacter 2013, PNAS.** Tests between segments of an online lecture "reduce mind wandering", increase note-taking, improve learning and reduce final-test anxiety. Lab-adult, statistics video. [doi:10.1073/pnas.1221764110](https://doi.org/10.1073/pnas.1221764110)

**Forward testing effect (test-potentiated new learning)**

- **Chan, Meissner & Davis 2018.** Meta-analysis: "testing reliably potentiates the future learning of new materials". [doi:10.1037/bul0000166](https://doi.org/10.1037/bul0000166)
- **Boustani & Shanks 2022 reanalysis (contested).** [doi:10.1525/collabra.31996](https://doi.org/10.1525/collabra.31996)
  - Chan's pooled g = 0.44 fell to "g = 0.02, CI [−0.14, 0.18]" after 3PSM bias correction, and to "g = −0.02" with PET.
  - By design: "standard design yield weak evidence"; "pre-testing yield a small but reliable effect"; interleaved designs give "g = −0.56".
  - "The presence of a lag between the initial test and new learning completely eliminates the pre-testing effect."
  - Strength of the forward effect: **contested**.
- **Yang, Potts & Shanks 2018 review.** Interim tests can "borrow" encoding time from new material when tested and new content appear together. Separating them removes the cost. [doi:10.1038/s41539-018-0024-y](https://doi.org/10.1038/s41539-018-0024-y)

**Pretesting and prequestions**

- **Kornell, Hays & Bjork 2009.** "Unsuccessful retrieval attempts enhanced learning", using fictional trivia and weak associates, with the answer shown immediately after. [doi:10.1037/a0015729](https://doi.org/10.1037/a0015729)
- **Richland, Kornell & Kao 2009.** A pretesting effect for an essay passage, "even though only items that were not successfully retrieved on the pretest were analyzed." Lab-adult. [doi:10.1037/a0016496](https://doi.org/10.1037/a0016496)
- **Hays, Kornell & Bjork 2013.** "failed tests followed by immediate feedback produced greater retention ... Failed tests followed by delayed feedback ... did not". [doi:10.1037/a0028468](https://doi.org/10.1037/a0028468)
- **Grimaldi & Karpicke 2012.** Retrieval attempts helped "when the word pairs were semantically related, but not when the pairs were unrelated"; "attempting retrieval did not enhance encoding when a brief delay occurred". [doi:10.3758/s13421-011-0174-0](https://doi.org/10.3758/s13421-011-0174-0)
- **Huelser & Metcalfe 2012.** Error generation helps only for related pairs, and "people did not know that generating an error enhanced memory". [doi:10.3758/s13421-011-0167-z](https://doi.org/10.3758/s13421-011-0167-z)
- **St. Hilaire, Chan & Ahn 2024, PB&R. Preregistered meta-analysis.** "a moderate specific effect (g = 0.54, k = 97) but a virtually nonexistent general effect (g = 0.04, k = 91)." [doi:10.3758/s13423-023-02353-8](https://doi.org/10.3758/s13423-023-02353-8). **Strong** that the effect is item-specific.
- **Pan & Carpenter 2023, EPR review.** Pretesting "can benefit learning if there is an opportunity to study the correct answers afterwards"; the size "may vary due to differences in procedure". [doi:10.1007/s10648-023-09814-5](https://doi.org/10.1007/s10648-023-09814-5)
- **Carpenter, Rahman & Perkins 2018. Class-college RCT.** The prequestion benefit was "specific to the information that was asked about"; at 1 week, "prequestions add little, if any, enhancement" beyond end-of-class retrieval practice. [doi:10.1037/xap0000145](https://doi.org/10.1037/xap0000145)
- **Toftness et al. 2018.** "positive but limited benefits" with authentic lecture videos longer than 20 minutes. [doi:10.1016/j.jarmac.2018.06.003](https://doi.org/10.1016/j.jarmac.2018.06.003)
- **Kliegl & Bäuml 2024.** Pretests before each of four prose segments improved cumulative recall 24 hours later. [doi:10.1007/s00426-024-02042-8](https://doi.org/10.1007/s00426-024-02042-8)
- **Mera, Dianova & Marin-Garcia 2025, J. Cognition.** n = 64 and n = 25, weakly related Spanish word pairs. Pretest vs read: 60.86% vs 48.24%. Pretesting d = 1.24 with immediate feedback vs 0.82 with 24-hour-delayed feedback (CIs not significantly different). [doi:10.5334/joc.455](https://doi.org/10.5334/joc.455). Partly conflicts with Hays 2013; **weak** (small samples).
- **Pan & Rivers 2023.** "learners generally lack awareness of the memorial benefits of pretesting, are predisposed to believing that reading is more effective even after repeatedly experiencing both techniques, and need support". [doi:10.3758/s13421-022-01392-1](https://doi.org/10.3758/s13421-022-01392-1)
- **King-Shepard et al. 2025, EPR multilevel meta-analysis.** Specific g = .66; non-prequestioned g = .01; feedback improves specific learning. [doi:10.1007/s10648-025-10075-7](https://doi.org/10.1007/s10648-025-10075-7)

### 3. Question format: multiple choice vs short answer vs free recall vs cloze vs explanation

- **Kang, McDermott & Roediger 2007.**
  - Without feedback, multiple choice beat short answer; initial accuracy was 86% vs 54% (figure via Karpicke 2025).
  - "With feedback provided, having had an intervening SA test led to the best performance on the final test." [doi:10.1080/09541440601056620](https://doi.org/10.1080/09541440601056620)
- **McDermott, Agarwal, D'Antonio, Roediger & McDaniel 2014. Class-K12, grade 7 science and high school history.** "multiple-choice quizzing is as effective as short-answer quizzing"; formats "did not need to match". [doi:10.1037/xap0000004](https://doi.org/10.1037/xap0000004)
- **Smith & Karpicke 2014.** N = 372. "little or no advantages of answering short-answer or hybrid format questions over multiple-choice questions in three experiments"; there was an advantage only "when retrieval success was improved under initial short-answer conditions". Hybrid formats (recall, then multiple choice) added time with no consistent gain. [doi:10.1080/09658211.2013.831454](https://doi.org/10.1080/09658211.2013.831454)
- **Greving & Richter 2018. Class-college, N = 92, tests at 1, 12 and 23 weeks.** "A positive testing effect emerged for short-answer questions that targeted information that participants could retrieve"; "no testing effect for multiple-choice testing." [doi:10.3389/fpsyg.2018.02412](https://doi.org/10.3389/fpsyg.2018.02412)
- **Little, Bjork, Bjork & Angello 2012.** "properly constructed multiple-choice tests can indeed trigger productive retrieval processes"; they also improved recall of information about the incorrect alternatives. [doi:10.1177/0956797612443370](https://doi.org/10.1177/0956797612443370)
- **Little & Bjork 2015.** The benefit holds "when their answers had previously appeared as competitive incorrect alternatives ... but not when they had previously appeared as noncompetitive alternatives." [doi:10.3758/s13421-014-0452-8](https://doi.org/10.3758/s13421-014-0452-8)
- **Karpicke 2025 summary.** The short-answer vs multiple-choice evidence is "a decidedly murky picture ... feedback appears critical for observing benefits of initial short-answer formats."
- **Cloze / fill-in-the-blank.**
  - In classrooms, fill-in-the-blank g = 0.773 and matching g = 0.913 (Yang 2021).
  - Karpicke & Aue: the null results involved "retrieval of isolated words in individual sentences".
  - Higham 2022 (below): fill-in-the-blank practice transferred weakly.
  - No direct cloze-vs-question RCT found. **Weak to moderate.**
- **Explanation as the retrieval act.** Lachner et al. 2020: "explaining was more effective than written retrieval practice", and in-between explaining beat after-study explaining. Lab-college, n = 91 and 126. [doi:10.1037/edu0000396](https://doi.org/10.1037/edu0000396). **Weak to moderate.**
- **Time cost.**
  - Self-explanation: "self-paced administration usually yielded nontrivial increases (30–100%)" in time on task (Dunlosky et al. 2013, [doi:10.1177/1529100612453266](https://doi.org/10.1177/1529100612453266)).
  - Successive relearning of definitions (grade 8): "about 3 minutes to reach a criterion of one correct recall during the initial learning session ... By the third relearning session ... only about a minute" per concept (Dunlosky et al. guide, below).
  - Three-option multiple choice lets you administer more items per unit of time "without detrimental effects on psychometric quality" (Rodriguez 2005).
  - No study I found measured learning per minute across formats directly. **Gap.**

### 4. Feedback: type, timing, and whether it must be seen

**Necessity**

- **Pashler, Cepeda, Wixted & Rohrer 2005.** N = 258. "Supplying the correct answer after an incorrect response ... increased final retention by 494%. ... feedback after correct responses made little difference ... regardless of whether the subject was confident". [doi:10.1037/0278-7393.31.1.3](https://doi.org/10.1037/0278-7393.31.1.3)
- **Butler, Karpicke & Roediger 2008 (partial counterpoint).** "feedback also doubled the retention of correct low-confidence responses" in multiple choice. [doi:10.1037/0278-7393.34.4.918](https://doi.org/10.1037/0278-7393.34.4.918)
- **Butler & Roediger 2008.** "both immediate and delayed feedback increased the proportion of correct responses and reduced the proportion of intrusions" of multiple-choice lures. [doi:10.3758/MC.36.3.604](https://doi.org/10.3758/MC.36.3.604)
- Rowland 2014 and Yang 2021 above: feedback is a large moderator. Adesope 2017 found none: **contested**, majority favoring feedback.

**Type**

- **Van der Kleij, Feskens & Eggen 2015. Computer-based feedback meta-analysis, 40 studies.** "elaborated feedback (EF; e.g., providing an explanation) produced larger effect sizes (0.49) than feedback regarding the correctness of the answer (KR; 0.05) or providing the correct answer (KCR; 0.32). EF was particularly more effective ... for higher order learning outcomes." [doi:10.3102/0034654314564881](https://doi.org/10.3102/0034654314564881)
- **Butler, Godbole & Marsh 2013.** "correct answer feedback and explanation feedback led to equivalent performance on the repeated questions, but explanation feedback produced superior performance on the new inference questions." [doi:10.1037/a0031026](https://doi.org/10.1037/a0031026)
- **Wisniewski, Zierer & Hattie 2020.** 435 studies; d = 0.48; "substantially influenced by the information content conveyed." [doi:10.3389/fpsyg.2019.03087](https://doi.org/10.3389/fpsyg.2019.03087)
- **Butler, Karpicke & Roediger 2007.** Answer-until-correct feedback was "equivalent" to showing the answer. [doi:10.1037/1076-898X.13.4.273](https://doi.org/10.1037/1076-898X.13.4.273)
- **Shute 2008 (narrative guideline review).** Feedback should be "nonevaluative, supportive, timely, and specific." [doi:10.3102/0034654307313795](https://doi.org/10.3102/0034654307313795)

**Timing (contested)**

- **Kulik & Kulik 1988.** Meta-analysis of 53 studies: "Applied studies using actual classroom quizzes ... have usually found immediate feedback to be more effective than delayed. Experimental studies ... have usually produced the opposite result." [doi:10.2307/1170349](https://doi.org/10.2307/1170349)
- **Butler et al. 2007.** Delayed feedback was better, attributed to "the spaced presentation of information."
- **Metcalfe, Kornell & Finn 2009.** For college students, delayed equalled immediate "when the lag to test was controlled"; for grade-6 children, delayed was better either way. [doi:10.3758/MC.37.8.1077](https://doi.org/10.3758/MC.37.8.1077)
- **Mullet et al. 2014. Class-college engineering.** Feedback delayed 1 week gave better transfer on exams, even though students preferred immediate feedback. [doi:10.1016/j.jarmac.2014.05.001](https://doi.org/10.1016/j.jarmac.2014.05.001)
- **Van der Kleij 2015.** Effect sizes were "negatively affected by delayed feedback timing".
- Hays 2013: failed retrievals need immediate feedback.
- **Read:** the benefit of delay is mostly a spacing benefit. In an app that already spaces reviews, immediate feedback is the safe default.

### 5. Successive relearning

- **Rawson & Dunlosky 2011. Lab-college; 533 students; more than 100,000 hand-scored recalls.** "the effects of initial learning criterion were strong prior to relearning but then diminished as relearning increased. Relearning had pronounced effects on long-term retention with a relatively minimal cost ... practice recalling concepts to an initial criterion of 3 correct recalls and then to relearn them 3 times at widely spaced intervals." [doi:10.1037/a0023956](https://doi.org/10.1037/a0023956)
- **Vaughn, Dunlosky & Rawson 2016.** Session 1 criterion of 1 to 7 correct recalls, then relearning to 1 correct weekly: "benefits of learning to a higher initial criterion ... do not persist across relearning sessions ... using extra time to learn to a higher initial learning criterion is not efficient." [doi:10.3758/s13421-016-0606-y](https://doi.org/10.3758/s13421-016-0606-y)
- **Rawson, Vaughn, Walsh & Dunlosky 2018.** Relearning potency "ds = 1.52 to 4.19". [doi:10.1037/xap0000146](https://doi.org/10.1037/xap0000146)
- **Vaughn & Rawson 2011.** A higher criterion improves associative, target and cue memory. [doi:10.1177/0956797611417724](https://doi.org/10.1177/0956797611417724)
- **Rawson, Dunlosky & Sciartelli 2013. Class-college.** [doi:10.1007/s10648-013-9240-4](https://doi.org/10.1007/s10648-013-9240-4). Numbers come via the authors' guide (Dunlosky, Greve, Badali, Wissman & Rawson, [UNH PDF](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-successive-relearning-dunlosky-greve-badali-wissman-rawson.pdf)) `[practitioner guide by the original authors]`:
  - Exam questions required applying definitions. 24 days later, "over 60% of the concepts" were recalled under successive relearning vs "less than 20%" under self-study.
  - A self-regulated group with the same schedule benefited less.
  - On items per session, the guide says "relatively few (8 – 10)" for conceptual definitions.
  - It also says research "has not yet systematically explored 'how much is enough'".
- **Higham, Zengel, Bartlett & Hadwin 2022. Class-college, 264 enrolled, n = 175 in the retention analysis, exposure time matched.** [doi:10.1037/edu0000693](https://doi.org/10.1037/edu0000693); [author copy](https://eprints.soton.ac.uk/449677/1/Higham_et_al._in_press_JEdPsych.pdf)
  - Design: three sessions 2 days apart, fill-in-the-blank, correct items dropped, misses repeated up to 2 more times.
  - Repeated questions: d = 0.705 (.55 vs .41). Transfer questions: d = 0.148, p = .051. New items: d = 0.147.
  - Session-1 anxiety was higher with relearning (d = 0.744) and reversed by session 3.
  - Strength: **strong** for repeated items, **weak** for transfer.
- **Rawson & Dunlosky 2022 review.** Successive relearning is "practicing a task until it is performed correctly and then practicing it again until it is performed correctly during other spaced practice sessions". [doi:10.1177/09637214221100484](https://doi.org/10.1177/09637214221100484)
- **Latimier, Peyre & Ramus 2021. Meta-analysis.** Spaced vs massed retrieval g = 0.74. Expanding vs uniform schedules: "no significant difference ... (g = 0.034)". [doi:10.1007/s10648-020-09572-8](https://doi.org/10.1007/s10648-020-09572-8)
- **Self-scoring.** Dunlosky & Rawson 2012, [doi:10.1016/j.learninstruc.2011.08.003](https://doi.org/10.1016/j.learninstruc.2011.08.003), via Koriat's 2012 commentary ([doi:10.1016/j.learninstruc.2012.01.002](https://doi.org/10.1016/j.learninstruc.2012.01.002)) `[secondary, named researcher]`:
  - "miscalibration in the form of overconfidence may result in underachievement."
  - The fix was "the idea-unit procedure: Before self-scoring ... participants were shown their response along with the idea units contained in the correct answer". **Moderate.**

### 6. Desirable difficulties, generation, elaborative interrogation, self-explanation, hypercorrection

**Desirable difficulties and learner perception**

- **Kirk-Johnson, Galla & Fraundorf 2019.** "participants who perceived a strategy as more effortful rated it as less effective ... and, in turn, were less likely to choose it"; the effortful choice gave "better long-term retention". [doi:10.1016/j.cogpsych.2019.101237](https://doi.org/10.1016/j.cogpsych.2019.101237)
- **de Bruin et al. 2023, S2D2 framework.** Learners resist desirable difficulties because of high perceived effort and low perceived learning. [doi:10.1007/s10648-023-09766-w](https://doi.org/10.1007/s10648-023-09766-w)

**Generation effect**

- **Bertsch et al. 2007.** 86 studies: "The size of the generation effect ... was .40". [doi:10.3758/BF03193441](https://doi.org/10.3758/BF03193441)
- **McCurdy et al. 2020.** 310 experiments: "generation constraint significantly moderates the magnitude". [doi:10.3758/s13423-020-01762-3](https://doi.org/10.3758/s13423-020-01762-3)
- Strength: **moderate to strong**.

**Elaborative interrogation and self-explanation (Dunlosky et al. 2013)**

- Both rated "moderate utility". Elaborative interrogation benefits "may be limited for learners with low levels of domain knowledge" and are diluted when prompts are infrequent.
- Self-explanation effects span "memory, comprehension, and transfer".
- Practice testing and distributed practice were rated "high utility".
- **Bisra et al. 2018.** 69 effect sizes; self-explanation prompts "g = .55". [doi:10.1007/s10648-018-9434-x](https://doi.org/10.1007/s10648-018-9434-x). **Moderate** (time is often not equated).

**Retrieval vs elaboration (contested)**

- Karpicke & Blunt 2011: retrieval beat concept mapping, including on inference questions. [doi:10.1126/science.1199327](https://doi.org/10.1126/science.1199327)
- Yang 2021: testing vs other elaborative strategies, g = 0.095.
- Gonçalves, Muniz & Jaeger 2025: reported as g = 0.14 overall, about 0.50 with feedback, with elaboration winning without feedback. **Unverified** (search snippet only). [doi:10.1007/s10648-025-10076-6](https://doi.org/10.1007/s10648-025-10076-6)
- McDaniel 2023 review: elaboration "prior to, but not concurrent with, retrieval practice provides a boost". [doi:10.1007/s10648-023-09784-8](https://doi.org/10.1007/s10648-023-09784-8)

**Hypercorrection**

- **Butterfield & Metcalfe 2001.** "highly confident errors were the most likely to be corrected in a subsequent retest." [doi:10.1037/0278-7393.27.6.1491](https://doi.org/10.1037/0278-7393.27.6.1491)
- **Butler, Fazio & Marsh 2011.** "high-confidence errors were more likely than low-confidence errors to be reproduced on the delayed test" (1 week). [doi:10.3758/s13423-011-0173-y](https://doi.org/10.3758/s13423-011-0173-y)
- **Metcalfe 2017 review.** "errorful learning followed by corrective feedback is beneficial". [doi:10.1146/annurev-psych-010416-044022](https://doi.org/10.1146/annurev-psych-010416-044022)
- Strength: **moderate**. I found no 2022–2026 preregistered replication.

**Age**

- **Brod 2021.** All six generative strategies reviewed "have proven effective for university students"; evidence for younger learners is mixed. [doi:10.1007/s10648-020-09571-9](https://doi.org/10.1007/s10648-020-09571-9)

### 7. Transfer: which questions produce it

- **Pan & Rickard 2018. Meta-analysis: 192 effect sizes, N = 10,382.** [doi:10.1037/bul0000151](https://doi.org/10.1037/bul0000151)
  - Overall: "d = 0.40, 95% CI [0.31, 0.50]".
  - Transfer is "greatest across test formats, to application and inference questions ... weakest to rearranged stimulus-response items, to untested materials ... and to problems involving worked examples."
  - Moderators: "response congruency and elaborated retrieval practice, as well as initial test performance".
  - After bias correction, "often indicating no positive transfer when none of the aforementioned moderators are present." **Strong but conditional.**
- **Butler 2010.** Repeated testing beat restudy on "new inferential questions from different knowledge domains". [doi:10.1037/a0019902](https://doi.org/10.1037/a0019902)
- **Agarwal 2019. Lab and class-K12.** "higher order and mixed quizzes improved higher order test performance, but fact quizzes did not." [doi:10.1037/edu0000282](https://doi.org/10.1037/edu0000282)
- **Wooldridge, Bugg, McDaniel & Liu 2014.** Textbook biology: "no significant effect of testing for topically related items." [doi:10.1016/j.jarmac.2014.07.001](https://doi.org/10.1016/j.jarmac.2014.07.001)
- Butler, Godbole & Marsh 2013: explanation feedback drives inference transfer. Higham 2022: transfer d ≈ 0.15. Little 2012/2015: competitive multiple-choice alternatives transfer to related facts.

### 8. Multiple-choice item-writing flaws and distractors

- **Downing 2005. Medical school exams.** "Thirty-six to sixty-five percent of the items ... were flawed. Flawed items were 0-15 percentage points more difficult"; the pass-rate difference had a median of 3.5 points and ranged from −1 to 35. [doi:10.1007/s10459-004-4019-5](https://doi.org/10.1007/s10459-004-4019-5)
- **Tarrant & Ware 2008. Nursing exams.** 47.3% of items were flawed; "high-achieving students were more likely than borderline students to be penalised". [doi:10.1111/j.1365-2923.2007.02957.x](https://doi.org/10.1111/j.1365-2923.2007.02957.x)
- **Haladyna, Downing & Rodriguez 2002.** Item-writing guideline taxonomy (title only). [doi:10.1207/S15324818AME1503_5](https://doi.org/10.1207/S15324818AME1503_5)
- **Rodriguez 2005.** "Three Options Are Optimal". [doi:10.1111/j.1745-3992.2005.00006.x](https://doi.org/10.1111/j.1745-3992.2005.00006.x)
- **Gierl et al. 2017.** Distractor review. [doi:10.3102/0034654317726529](https://doi.org/10.3102/0034654317726529)
- **Butler 2018.** "create questions that are simple in format (e.g., avoid use of complex item types), challenge students but allow them to succeed often". [doi:10.1016/j.jarmac.2018.07.002](https://doi.org/10.1016/j.jarmac.2018.07.002)
- **Roediger & Marsh 2005.** "Prior reading of a greater number of multiple-choice lures decreased the positive testing effect and increased production of multiple-choice lures". [doi:10.1037/0278-7393.31.5.1155](https://doi.org/10.1037/0278-7393.31.5.1155). Feedback mitigates this (Butler & Roediger 2008).
- **Effect on learning, not just measurement:** I found no study isolating item-writing flaws' effect on learning. The measurement literature shows score distortion; the learning literature shows distractor competitiveness matters. **Gap.**
- **LLM-generated items.**
  - Feizi et al. 2025, Br J Ophthalmol: "Item-writing flaws were more frequent in ChatGPT-generated MCQs (56%) compared with human-authored MCQs (27%, p<0.001)"; distractor quality favored humans (p = 0.006); discrimination index 0.20 vs 0.28. [doi:10.1136/bjo-2025-327632](https://doi.org/10.1136/bjo-2025-327632)
  - An et al. 2025: about 60 students, 89% vs 73%; week-level comparison. `[preprint]`, **weak**. [arXiv:2507.05629](https://arxiv.org/abs/2507.05629)

### 9. Blocked vs interleaved practice

- **Brunmair & Richter 2019. Meta-analysis: 59 studies, 238 effect sizes.** [doi:10.1037/bul0000209](https://doi.org/10.1037/bul0000209)
  - Overall "g = 0.42"; paintings 0.67; mathematics 0.34; expository texts ambiguous.
  - "An advantage of blocking ... for studies based on words (g = −0.39)."
  - "stronger interleaving effects for learning material more similar between categories, ... less similar within categories, and ... more complex".
- **Firth, Rivers & Boyle 2021.** Memory g up to 0.65, transfer up to 0.66; "greatest use when differences between items are subtle"; the literature is "dominated by laboratory studies of university undergraduates". [doi:10.1002/rev3.3266](https://doi.org/10.1002/rev3.3266)
- **Rohrer, Dedrick, Hartwig & Cheung 2020. Preregistered cluster RCT: 54 classes, grade 7 math.** "61% versus 38%, d = 0.83". Caveat: the comparison is "mostly interleaved and mostly blocked", and interleaving also adds spacing. [doi:10.1037/edu0000367](https://doi.org/10.1037/edu0000367); [gwern copy](https://gwern.net/doc/psychology/spaced-repetition/2019-rohrer.pdf)
- **Sana & Yan 2022. Grades 9–12 science, N = 155.** Interleaved quizzes 63% vs blocked 54%, d = 0.35. [doi:10.1177/09567976211057507](https://doi.org/10.1177/09567976211057507)
- **Carvalho & Goldstone 2014.** "blocked presentation results in better generalization for categories with low within- and between-category similarity". [doi:10.3758/s13421-013-0371-0](https://doi.org/10.3758/s13421-013-0371-0)
- **Yan et al. 2017.** "miniblocks and blocked-to-interleaved schedules were as effective ... but not better than pure interleaving"; "pure interleaving was the least popular schedule". [doi:10.1037/xap0000139](https://doi.org/10.1037/xap0000139)

### 10. Success-rate heuristics

- **Rosenshine 2012, American Educator.** "the optimal success rate for fostering student achievement appears to be about 80 percent." [AFT PDF](https://www.aft.org/sites/default/files/periodicals/Rosenshine.pdf). This rests on correlational K-12 process-product studies: **weak**.
- **Wilson et al. 2019.** An optimal training accuracy of about 85% is derived for gradient-descent learners on binary classification; it is not a human-memory result. [doi:10.1038/s41467-019-12552-4](https://doi.org/10.1038/s41467-019-12552-4). **Weak as applied here.**
- Rowland's >75% band and Karpicke 2025 give the better-grounded anchor: **moderate**.

## Disagreements and open questions

1. **Multiple choice vs short answer.**
   - Adesope: multiple choice 0.70 > short answer 0.48.
   - Rowland: recall > recognition.
   - Yang: equal in classrooms.
   - Reconciling factors: feedback, initial success and distractor quality (Kang 2007; Smith & Karpicke 2014; Little 2012).
   - Unresolved: learning per minute.
2. **Does feedback moderate the testing effect?** Adesope says no; Rowland and Yang say yes. Most direct manipulations (Kang, Pashler, Butler & Roediger) favor feedback.
3. **Number of tests.** Adesope's "single test better" is a cross-study comparison. Yang (repetitions) and the successive-relearning work manipulate repetitions within a study and favor more.
4. **Forward testing effect.** Chan 2018 says it is robust; Boustani & Shanks 2022 find it null after bias correction for standard designs. No preregistered test found.
5. **Complexity and mathematics.** van Gog & Sweller vs Karpicke & Aue; Murray 2025 (g = 0.18, not significant); Bego 2024 (2 of 9 STEM courses).
6. **Feedback timing.** Lab studies favor delay, applied studies favor immediate (Kulik). Adults with lag controlled show no difference (Metcalfe 2009). Mullet 2014 favors a one-week delay for transfer. Mera 2025 and Hays 2013 conflict on delayed feedback after failed pretests.
7. **Retrieval vs elaboration.** Yang 0.095 and the unverified Gonçalves 2025 figure vs Karpicke & Blunt 2011. Lachner 2020 found explaining better than written retrieval.
8. **Interleaving in mathematics.** The RCT is strong (Rohrer) but confounded with spacing. A 2023 null preprint (Rowlandson & Simpson) was reported by a search summary; I did not verify it.
9. **How much relearning gives very long-term retention?** The authors say this is unstudied.
10. **Population gap.** Most evidence comes from undergraduates in the lab or K-12 and college classrooms. Self-directed adult learners are barely studied; Yang's continuing-education estimate is not significant (k = 6).

### Earlier unverified notes: corrections

- **`~/wiki/unlearning.md`** cites "Butterfield & Marsh, 10.3758/MC.36.3.604". Crossref lists the authors as Andrew C. Butler & Henry L. Roediger (2008). **Wrong attribution.**
- **`~/learn-deprecated/docs/research/education-research.md` and `probe-placement-ux.md`:**
  - "pretesting g ≈ .66" from the 2025 meta-analysis is **verified** (King-Shepard 2025: specific g = .66, non-prequestioned g = .01). The preregistered meta-analysis gives g = 0.54 specific and 0.04 general.
  - "corrective feedback is the active ingredient" is **partly right**. Pan & Carpenter 2023 require studying the answers afterwards; Kliegl & Bäuml 2024 found effects when later study supplied the answers.
- **`education-research.md`:** "benefit collapses when retrieval success is very low" (attributed to Karpicke 2025) holds **only without feedback** (Rowland: g = 0.03 at ≤50% success; g = 0.73 with feedback).
- **`education-research.md`:** "generation effect smaller than its reputation" is **unsupported**; the meta-analytic d is 0.40.
- **`education-research.md`:** the "forward testing effect" bonus is **contested** (Boustani & Shanks 2022).
- **`education-research.md`:** the Rosenshine 80% quote is **verified**, but the evidence behind it is weak.
- **`~/wiki/research-learning-backlog-survey.md`:** the "g = 0.50–0.61 vs restudy" range is **correct**, but the cited link is the Latimier meta-analysis, which is about spacing retrieval (g = 0.74), not testing vs restudy. **Misattributed link.** Its Murray 2025 numbers are **verified**.

## Implications for a single-user card-lesson app

Each item is tied to the evidence above; none is a design decision.

1. **Always reveal the reference answer after every question card, missed or not.**
   - Basis: Rowland (0.73 vs 0.03), Yang (0.537 vs 0.374), Pashler (494% after errors), Butler 2008 (low-confidence correct answers double), Butler & Roediger 2008 (multiple-choice lure intrusions).
   - Feedback after a confident correct answer adds little (Pashler), so a quick "next" there is cheap.
2. **"Learned" means a correct retrieval in a later session.**
   - Within a session: requeue misses until one correct answer (dropout).
   - Across sessions: relearn to one correct in each of 3 or more spaced sessions.
   - Don't spend extra same-session repetitions if relearning is scheduled (Vaughn 2016).
   - Basis: Rawson & Dunlosky 2011, Vaughn 2016, Higham 2022, Karpicke & Roediger 2008.
   - A viewed answer is not a retrieval.
3. **Don't place the question card immediately after its info card as the only test.**
   - Insert other cards first, ask again at lesson end, then rely on spaced review.
   - Basis: Karpicke 2025 ("massed retrieval immediately after study produces very little learning"), Latimier 2021 (spaced g = 0.74).
   - No preferred spacing shape: expanding ≈ uniform.
4. **Tune difficulty so review success sits above about 75%.**
   - Lower success is acceptable on first exposure when the answer follows; immediately is safest, though delayed feedback still helped in Mera 2025.
   - Basis: Rowland's success bands, Karpicke 2025. Rosenshine's 80% is weak support.
5. **Default to short-answer recall graded against idea units.**
   - LLM grading against the reference's idea units mirrors the procedure that fixed overconfident self-scoring (Dunlosky & Rawson 2012).
   - Use 3-option multiple choice with competitive, plausible distractors when recall is impractical (Little 2012/2015; Rodriguez 2005; Butler 2018).
   - Don't stack recall and then multiple choice on the same item (Smith & Karpicke: hybrid gave no consistent gain).
6. **Write some questions as application, inference or "which applies here" items, and vary the wording from the info card.**
   - Single-blank cloze and verbatim recall build mostly item-specific retention.
   - Basis: Agarwal 2019, Pan & Rickard 2018, Wooldridge 2014, Higham 2022 (transfer d ≈ 0.15), Karpicke & Aue (isolated-word retrieval).
   - Reverse-direction knowledge needs its own card (weakest transfer is to "rearranged stimulus-response").
7. **Use explanation feedback (why the answer is right) for concepts; the bare answer is enough for facts.**
   - Never use right/wrong only.
   - Basis: Butler, Godbole & Marsh 2013; Van der Kleij 2015 (0.49 / 0.32 / 0.05).
8. **Show feedback immediately in-app.**
   - Delayed-feedback benefits are mostly spacing, which the scheduler already supplies.
   - Failed pretest attempts are safest with the answer right away (Hays 2013), though delayed feedback still helped in Mera 2025.
   - Basis: Kulik 1988, Metcalfe 2009, Hays 2013, Grimaldi & Karpicke 2012.
9. **Pretest cards before an info card are optional, cheap and item-specific.**
   - Ask only about content the learner will encounter afterwards; the benefit is mainly to the item asked.
   - Immediate answers are safest (Hays 2013; Grimaldi & Karpicke 2012, word pairs), but delayed feedback still helped in Mera 2025 (24-h delay, d = 0.82), and St. Hilaire's g = 0.54 comes from studies without feedback in the pretest phase.
   - Expect no spillover to other content.
   - Expect the learner to rate them as unhelpful, so the app may need to show its own pretest-vs-read data.
   - Basis: St. Hilaire 2024 (0.54 / 0.04), Carpenter 2018, Pan & Rivers 2023, Yang 2021 (pre-class 0.186).
10. **Audit generated multiple-choice items for item-writing flaws before they reach the learner.**
    - Check for a longest-option cue, "all/none of the above", implausible distractors, and ambiguous keys.
    - Basis: Downing 2005, Feizi 2025 (56% vs 27% flawed).
    - Don't use an old misconception as a distractor unless feedback always follows (Roediger & Marsh 2005; Butler & Roediger 2008).
11. **High-confidence errors (if confidence is captured) correct easily but come back within a week.**
    - Schedule them soon rather than trusting the same-session correction.
    - Basis: Butterfield & Metcalfe 2001; Butler, Fazio & Marsh 2011.
12. **In reviews, mix question cards across related, confusable concepts.**
    - In a brand-new lesson on dissimilar items, blocked order is fine.
    - Expect blocking to feel better than it is.
    - Basis: Brunmair 2019, Sana & Yan 2022, Carvalho & Goldstone 2014, Yan 2017, Kirk-Johnson 2019.
13. **Reserve self-explanation or "why" prompts for conceptual lessons and budget the time.**
    - Explaining between short study chunks beat explaining at the end.
    - Basis: Bisra 2018 (g = .55), Dunlosky 2013 (30–100% more time), Lachner 2020.
14. **For procedural or mathematical skills, expect weaker testing effects.**
    - Worked examples and varied practice problems matter more there.
    - Basis: Murray 2025, Yeo & Fazio 2019, van Gog & Sweller 2015.

## References

**Testing effect: meta-analyses and reviews**

1. Rowland (2014). [doi:10.1037/a0037559](https://doi.org/10.1037/a0037559)
2. Adesope, Trevisan & Sundararajan (2017). [doi:10.3102/0034654316689306](https://doi.org/10.3102/0034654316689306)
3. Yang, Luo, Vadillo, Yu & Shanks (2021). [doi:10.1037/bul0000309](https://doi.org/10.1037/bul0000309)
4. Pan & Rickard (2018). [doi:10.1037/bul0000151](https://doi.org/10.1037/bul0000151)
5. Agarwal, Nunes & Blunt (preprint 2019). [doi:10.31234/osf.io/xe9kv](https://doi.org/10.31234/osf.io/xe9kv)
6. Moreira et al. (2019). [doi:10.3389/feduc.2019.00005](https://doi.org/10.3389/feduc.2019.00005)
7. Schwieren, Barenberg & Dutke (2017). [doi:10.1177/1475725717695149](https://doi.org/10.1177/1475725717695149)
8. Murray, Horner & Göbel (2025). [doi:10.1007/s10648-025-10035-1](https://doi.org/10.1007/s10648-025-10035-1)
9. Bego et al. (2024). [doi:10.1186/s40594-024-00468-5](https://doi.org/10.1186/s40594-024-00468-5)
10. Karpicke (2025). [PDF](https://learninglab.psych.purdue.edu/downloads/2025/2025_Karpicke_Retrieval_Based_Learning_Review.pdf)
11. van Gog & Sweller (2015). [doi:10.1007/s10648-015-9310-x](https://doi.org/10.1007/s10648-015-9310-x)
12. Karpicke & Aue (2015). [doi:10.1007/s10648-015-9309-3](https://doi.org/10.1007/s10648-015-9309-3)
13. Karpicke & Roediger (2008). [doi:10.1126/science.1152408](https://doi.org/10.1126/science.1152408)
14. Karpicke & Blunt (2011). [doi:10.1126/science.1199327](https://doi.org/10.1126/science.1199327)
15. Dunlosky et al. (2013). [doi:10.1177/1529100612453266](https://doi.org/10.1177/1529100612453266)
16. Greving & Richter (2018). [doi:10.3389/fpsyg.2018.02412](https://doi.org/10.3389/fpsyg.2018.02412)
17. Gonçalves, Muniz & Jaeger (2025). [doi:10.1007/s10648-025-10076-6](https://doi.org/10.1007/s10648-025-10076-6) (abstract not accessed)
18. McDaniel (2023). [doi:10.1007/s10648-023-09784-8](https://doi.org/10.1007/s10648-023-09784-8)
19. Latimier, Peyre & Ramus (2021). [doi:10.1007/s10648-020-09572-8](https://doi.org/10.1007/s10648-020-09572-8)

**Interpolated testing and pretesting**

20. Szpunar, Khan & Schacter (2013). [doi:10.1073/pnas.1221764110](https://doi.org/10.1073/pnas.1221764110)
21. Chan, Meissner & Davis (2018). [doi:10.1037/bul0000166](https://doi.org/10.1037/bul0000166)
22. Boustani & Shanks (2022). [doi:10.1525/collabra.31996](https://doi.org/10.1525/collabra.31996)
23. Yang, Potts & Shanks (2018). [doi:10.1038/s41539-018-0024-y](https://doi.org/10.1038/s41539-018-0024-y)
24. Richland, Kornell & Kao (2009). [doi:10.1037/a0016496](https://doi.org/10.1037/a0016496)
25. Kornell, Hays & Bjork (2009). [doi:10.1037/a0015729](https://doi.org/10.1037/a0015729)
26. Hays, Kornell & Bjork (2013). [doi:10.1037/a0028468](https://doi.org/10.1037/a0028468)
27. Grimaldi & Karpicke (2012). [doi:10.3758/s13421-011-0174-0](https://doi.org/10.3758/s13421-011-0174-0)
28. Huelser & Metcalfe (2012). [doi:10.3758/s13421-011-0167-z](https://doi.org/10.3758/s13421-011-0167-z)
29. St. Hilaire, Chan & Ahn (2024). [doi:10.3758/s13423-023-02353-8](https://doi.org/10.3758/s13423-023-02353-8)
30. Pan & Carpenter (2023). [doi:10.1007/s10648-023-09814-5](https://doi.org/10.1007/s10648-023-09814-5)
31. Carpenter, Rahman & Perkins (2018). [doi:10.1037/xap0000145](https://doi.org/10.1037/xap0000145)
32. Toftness et al. (2018). [doi:10.1016/j.jarmac.2018.06.003](https://doi.org/10.1016/j.jarmac.2018.06.003)
33. Kliegl & Bäuml (2024). [doi:10.1007/s00426-024-02042-8](https://doi.org/10.1007/s00426-024-02042-8)
34. Mera, Dianova & Marin-Garcia (2025). [doi:10.5334/joc.455](https://doi.org/10.5334/joc.455)
35. Pan & Rivers (2023). [doi:10.3758/s13421-022-01392-1](https://doi.org/10.3758/s13421-022-01392-1)
36. King-Shepard et al. (2025). [doi:10.1007/s10648-025-10075-7](https://doi.org/10.1007/s10648-025-10075-7)

**Question format**

37. Kang, McDermott & Roediger (2007). [doi:10.1080/09541440601056620](https://doi.org/10.1080/09541440601056620)
38. McDermott et al. (2014). [doi:10.1037/xap0000004](https://doi.org/10.1037/xap0000004)
39. Smith & Karpicke (2014). [doi:10.1080/09658211.2013.831454](https://doi.org/10.1080/09658211.2013.831454)
40. Little, Bjork, Bjork & Angello (2012). [doi:10.1177/0956797612443370](https://doi.org/10.1177/0956797612443370)
41. Little & Bjork (2015). [doi:10.3758/s13421-014-0452-8](https://doi.org/10.3758/s13421-014-0452-8)
42. Roediger & Marsh (2005). [doi:10.1037/0278-7393.31.5.1155](https://doi.org/10.1037/0278-7393.31.5.1155)
43. Butler & Roediger (2008). [doi:10.3758/MC.36.3.604](https://doi.org/10.3758/MC.36.3.604)
44. Butler (2018). [doi:10.1016/j.jarmac.2018.07.002](https://doi.org/10.1016/j.jarmac.2018.07.002)
45. Lachner et al. (2020). [doi:10.1037/edu0000396](https://doi.org/10.1037/edu0000396)

**Feedback**

46. Pashler et al. (2005). [doi:10.1037/0278-7393.31.1.3](https://doi.org/10.1037/0278-7393.31.1.3)
47. Butler, Karpicke & Roediger (2008). [doi:10.1037/0278-7393.34.4.918](https://doi.org/10.1037/0278-7393.34.4.918)
48. Butler, Karpicke & Roediger (2007). [doi:10.1037/1076-898X.13.4.273](https://doi.org/10.1037/1076-898X.13.4.273)
49. Metcalfe, Kornell & Finn (2009). [doi:10.3758/MC.37.8.1077](https://doi.org/10.3758/MC.37.8.1077)
50. Kulik & Kulik (1988). [doi:10.2307/1170349](https://doi.org/10.2307/1170349)
51. Mullet et al. (2014). [doi:10.1016/j.jarmac.2014.05.001](https://doi.org/10.1016/j.jarmac.2014.05.001)
52. Van der Kleij, Feskens & Eggen (2015). [doi:10.3102/0034654314564881](https://doi.org/10.3102/0034654314564881)
53. Wisniewski, Zierer & Hattie (2020). [doi:10.3389/fpsyg.2019.03087](https://doi.org/10.3389/fpsyg.2019.03087)
54. Butler, Godbole & Marsh (2013). [doi:10.1037/a0031026](https://doi.org/10.1037/a0031026)
55. Shute (2008). [doi:10.3102/0034654307313795](https://doi.org/10.3102/0034654307313795)

**Successive relearning and self-scoring**

56. Rawson & Dunlosky (2011). [doi:10.1037/a0023956](https://doi.org/10.1037/a0023956)
57. Vaughn, Dunlosky & Rawson (2016). [doi:10.3758/s13421-016-0606-y](https://doi.org/10.3758/s13421-016-0606-y)
58. Rawson, Vaughn, Walsh & Dunlosky (2018). [doi:10.1037/xap0000146](https://doi.org/10.1037/xap0000146)
59. Rawson, Dunlosky & Sciartelli (2013). [doi:10.1007/s10648-013-9240-4](https://doi.org/10.1007/s10648-013-9240-4)
60. Higham, Zengel, Bartlett & Hadwin (2022). [doi:10.1037/edu0000693](https://doi.org/10.1037/edu0000693)
61. Rawson & Dunlosky (2022). [doi:10.1177/09637214221100484](https://doi.org/10.1177/09637214221100484)
62. Dunlosky, Greve, Badali, Wissman & Rawson, successive relearning guide. [PDF](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-successive-relearning-dunlosky-greve-badali-wissman-rawson.pdf)
63. Vaughn & Rawson (2011). [doi:10.1177/0956797611417724](https://doi.org/10.1177/0956797611417724)
64. Dunlosky & Rawson (2012). [doi:10.1016/j.learninstruc.2011.08.003](https://doi.org/10.1016/j.learninstruc.2011.08.003), via Koriat (2012) [doi:10.1016/j.learninstruc.2012.01.002](https://doi.org/10.1016/j.learninstruc.2012.01.002)

**Desirable difficulties, generation, self-explanation, hypercorrection**

65. Kirk-Johnson, Galla & Fraundorf (2019). [doi:10.1016/j.cogpsych.2019.101237](https://doi.org/10.1016/j.cogpsych.2019.101237)
66. de Bruin et al. (2023). [doi:10.1007/s10648-023-09766-w](https://doi.org/10.1007/s10648-023-09766-w)
67. Bertsch et al. (2007). [doi:10.3758/BF03193441](https://doi.org/10.3758/BF03193441)
68. McCurdy et al. (2020). [doi:10.3758/s13423-020-01762-3](https://doi.org/10.3758/s13423-020-01762-3)
69. Bisra et al. (2018). [doi:10.1007/s10648-018-9434-x](https://doi.org/10.1007/s10648-018-9434-x)
70. Butterfield & Metcalfe (2001). [doi:10.1037/0278-7393.27.6.1491](https://doi.org/10.1037/0278-7393.27.6.1491)
71. Butler, Fazio & Marsh (2011). [doi:10.3758/s13423-011-0173-y](https://doi.org/10.3758/s13423-011-0173-y)
72. Metcalfe (2017). [doi:10.1146/annurev-psych-010416-044022](https://doi.org/10.1146/annurev-psych-010416-044022)
73. Brod (2021). [doi:10.1007/s10648-020-09571-9](https://doi.org/10.1007/s10648-020-09571-9)

**Transfer**

74. Butler (2010). [doi:10.1037/a0019902](https://doi.org/10.1037/a0019902)
75. Agarwal (2019). [doi:10.1037/edu0000282](https://doi.org/10.1037/edu0000282)
76. Wooldridge, Bugg, McDaniel & Liu (2014). [doi:10.1016/j.jarmac.2014.07.001](https://doi.org/10.1016/j.jarmac.2014.07.001)
77. Yeo & Fazio (2019). [doi:10.1037/edu0000268](https://doi.org/10.1037/edu0000268)

**Multiple-choice item writing and LLM-generated items**

78. Downing (2005). [doi:10.1007/s10459-004-4019-5](https://doi.org/10.1007/s10459-004-4019-5)
79. Tarrant & Ware (2008). [doi:10.1111/j.1365-2923.2007.02957.x](https://doi.org/10.1111/j.1365-2923.2007.02957.x)
80. Haladyna, Downing & Rodriguez (2002). [doi:10.1207/S15324818AME1503_5](https://doi.org/10.1207/S15324818AME1503_5)
81. Rodriguez (2005). [doi:10.1111/j.1745-3992.2005.00006.x](https://doi.org/10.1111/j.1745-3992.2005.00006.x)
82. Gierl et al. (2017). [doi:10.3102/0034654317726529](https://doi.org/10.3102/0034654317726529)
83. Feizi et al. (2025). [doi:10.1136/bjo-2025-327632](https://doi.org/10.1136/bjo-2025-327632)
84. An et al. (2025). [arXiv:2507.05629](https://arxiv.org/abs/2507.05629)

**Interleaving**

85. Brunmair & Richter (2019). [doi:10.1037/bul0000209](https://doi.org/10.1037/bul0000209)
86. Firth, Rivers & Boyle (2021). [doi:10.1002/rev3.3266](https://doi.org/10.1002/rev3.3266)
87. Rohrer, Dedrick, Hartwig & Cheung (2020). [doi:10.1037/edu0000367](https://doi.org/10.1037/edu0000367)
88. Sana & Yan (2022). [doi:10.1177/09567976211057507](https://doi.org/10.1177/09567976211057507)
89. Carvalho & Goldstone (2014). [doi:10.3758/s13421-013-0371-0](https://doi.org/10.3758/s13421-013-0371-0)
90. Yan et al. (2017). [doi:10.1037/xap0000139](https://doi.org/10.1037/xap0000139)

**Success-rate heuristics**

91. Rosenshine (2012). [AFT PDF](https://www.aft.org/sites/default/files/periodicals/Rosenshine.pdf)
92. Wilson et al. (2019). [doi:10.1038/s41467-019-12552-4](https://doi.org/10.1038/s41467-019-12552-4)

(92 entries. One of them, item 17, is cited without its content verified; item 80 is cited by title only. Excluding Koriat's commentary as a separate work, 89 distinct works are verified against an abstract or full text.)

## Gaps and uncertainties

- **Unverified sources.**
  - Gonçalves et al. 2025: content not accessed.
  - Dunlosky & Rawson 2012: cited only through Koriat's commentary.
  - Rawson et al. 2013 numbers: cited through the authors' own guide, not the paper.
  - A 2023 interleaving null preprint is mentioned only as an unverified search result.
- **Not found despite searching.**
  - Any 2022–2026 preregistered hypercorrection replication.
  - Any 2023–2026 meta-analysis on feedback timing, or on interleaving.
  - Any direct cloze-vs-question RCT.
  - Any study of learning per minute across question formats.
  - Any study of item-writing flaws' effect on learning, as opposed to on scores.
- **Population limits.** Almost no evidence comes from a self-directed adult learning alone with an app. Lab undergraduates and K-12 and college classrooms dominate (Firth 2021; Yang 2021, continuing education k = 6).
- **Effect sizes are inflated by publication bias in places:** Rowland (published 0.58 vs unpublished 0.25), Pan & Rickard (bias-corrected intercepts often null), and Boustani & Shanks on forward testing. Treat point estimates as upper bounds.
