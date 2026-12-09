# Prequestions: asking a question before the card that teaches it

Research note, written 2026-10-18. The question: what does the evidence say about asking a learner a multiple-choice question about an idea before the explanation card that teaches it? It covers retention, how often to ask, what feedback to give, format, and boundary conditions.

This file extends 01 §6 and 02 §2, which already report the headline effect sizes (St. Hilaire 2024; King-Shepard 2025) and the early feedback-timing studies (Hays 2013; Grimaldi & Karpicke 2012; Kornell 2009; Richland 2009). This file does not repeat those. It adds:
- the first large field trial;
- moderator results from the full St. Hilaire dataset;
- studies that directly test feedback after a prequestion;
- dose, disengagement and format;
- boundary conditions;
- corrections to 01, 02 and the README.

**Evidence-strength key:** same as 02. **Strong:** several meta-analyses or large preregistered trials agree. **Moderate:** one meta-analysis, or several consistent experiments. **Weak:** few studies, correlational, or unreplicated. **Contested:** credible sources disagree.

**Population tags:**
- **lab-adult:** mostly undergraduates.
- **online-adult:** MTurk or Prolific, mean ages about 33–39.
- **class-college**, **class-K12**, **mixed**.

**Each summary item also carries:**
- **Impact:** how much the finding should affect the design (high, medium or low).
- **Confidence:** how sure I am that I represented the source correctly (high, medium or low).

**How the text was read:**
- I extracted these full texts from the PDFs myself and quote them verbatim:
  - Pan & Carpenter 2023 (PsyArXiv preprint).
  - ManyClasses 2 (Motz et al., PsyArXiv preprint).
  - Pan & Sana 2021 (PsyArXiv preprint).
  - St. Hilaire's 2022 dissertation. This is the source of the published meta-analysis, and it holds the moderator tables that the journal page doesn't show.
  - Rivers et al. 2026.
  - Pan et al. 2026.
- Two came from Europe PMC full text and are quoted verbatim: Sana et al. 2020 and Chua & Pan 2026.
- Abstracts came from OpenAlex, Europe PMC or Semantic Scholar.
- Items marked **(summarizer)** came through a page-rewriting fetch tool. Treat them as close excerpts, not exact text. These are the Springer pages for St. Hilaire 2024, King-Shepard 2025, Little & Bjork 2016, Sana & Carpenter 2023 and Ashman 2020.
- Items marked **(via review)** are as reported in Pan & Carpenter 2023. I did not see the original.

## Summary (verdict)

1. **Prequestions help the item that was asked. Outside the lab, the gain is much smaller than the meta-analyses suggest.**
   - Lab estimate: g = 0.54, or 0.45 after bias correction [St. Hilaire 2024].
   - In 30 real classes (n = 1,571), the delayed score was 73.7% vs 68.8%, an odds ratio of 1.28 [Motz 2025].
   - Motz's authors convert the lab g = 0.54 to an odds ratio of about 2.6 and call that "far-fetched in a real classroom context."
   - Plan for a small benefit.
   - **Strong** that an item-specific effect exists. **Moderate** on its real-world size. Impact: high. Confidence: high.

2. **Content that wasn't asked about gains almost nothing on average. The few exceptions are narrow.**
   - Pooled effect: g = 0.04 [St. Hilaire 2024] and g = .01 [King-Shepard 2025].
   - Five experiments found no effect on non-pretested information, including ones that varied how many questions were asked [James & Storm 2019].
   - **Exception 1: competitive wrong options.** Related facts gain when the multiple-choice wrong options are other facts from the same lesson. Related-item recall was 50% vs 37% after cued-recall pretests [Little & Bjork 2016].
   - **Exception 2: placement.** Content that comes before the answer to a prequestion gains a little (d = 0.19 to 0.52) [Sana & Carpenter 2023].
   - **Exception 3: video.** Video shows a small general effect (g = 0.17) where text shows none [St. Hilaire 2024].
   - **Strong** for "about zero on average". **Moderate** for the exceptions. Impact: high. Confidence: high.

3. **When the item also gets a later scored question and spaced review, as in this app, the extra value of a prequestion is unproven.**
   - In two college classes, a single prequestion followed by end-of-class retrieval did no better than the retrieval alone [Geller 2017; Carpenter 2018].
   - Head-to-head comparisons of questions before vs after reading disagree:
     - Posttesting won: d = 0.74 vs 0.35 at 1 week [Latimier 2019].
     - Pretesting won across five experiments, n = 1,573 [Pan & Sana 2021].
     - Pretest, posttest and copy-test-copy came out equal [Mera 2026].
   - **Weak to moderate.** The two classroom studies used only one question each. Impact: high. Confidence: high.

4. **Dose: no study finds that more prequestions dilute or improve the benefit per item. The benefit accrues only to the items asked. No study measures per-lesson limits or diminishing returns.**
   - Across studies using 1 to 41 prequestions, the number of prequestions did not predict the effect (slope −0.01, p = .464) [St. Hilaire dissertation, Table 6].
   - Putting prequestions before each segment vs all up front made no difference to the specific effect (g = 0.54 vs 0.60). Up-front placement gave a slightly larger general effect (0.11 vs −0.07) [St. Hilaire 2024].
   - The real cost is disengagement, covered in item 5.
   - **Moderate** (cross-study moderators, not manipulated). Impact: medium. Confidence: high.

5. **Prequestions can push learners to skip or quit, especially learners who can't answer them.**
   - After answering prequestions, 21.6% never started the video, against 16.5% without prequestions [Motz 2025].
   - In a MOOC, pretests "negatively affected persistence" (N = 399) [Janelli & Lipnevich 2021].
   - Learners also judge pretesting less effective than reading [Pan & Rivers 2023; Mera 2026; 02].
   - Exception: adults learning vocabulary with immediate feedback preferred guessing to reading [Chua & Pan 2026].
   - **Moderate.** Impact: high for a voluntary app. Confidence: high.

6. **Feedback after a wrong guess is contested when a passage follows. For one-fact cards, the evidence points to showing the answer right away.**
   - **Feedback hurt** in one study: final scores 0.58 with feedback vs 0.66 without, d = 0.64 for multiple choice [Sana 2020].
   - **Feedback helped** in another: d = 0.99 on tested items, with no loss of the pretesting benefit [Pan & Sana 2021, Exp 3].
   - The 2025 meta-analysis says feedback conditions did better [King-Shepard 2025].
   - With word pairs, the effect needs the answer immediately [Hays 2013; Grimaldi & Karpicke 2012; Vaughn & Rawson 2012].
   - With trivia questions, delay is fine [Kornell 2014].
   - The benefit vanishes when attention is diverted while the answer is shown, and survives distraction while guessing [Bartl 2025].
   - Inference: a card holding one fact is closer to the "answer shown right after" design than to the "search a passage" design.
   - **Contested.** Impact: high. Confidence: medium.

7. **A correct guess is not evidence of knowledge. Show the answer anyway.**
   - A lucky multiple-choice guess has a 1-in-k chance.
   - Feedback "doubled the retention of correct low-confidence responses" [Butler, Karpicke & Roediger 2008, in 02].
   - Once the answer is shown, whether the retrieval attempt succeeded "does not matter" [Kornell, Klein & Rawson 2015].
   - **Moderate.** Impact: medium. Confidence: high.

8. **The learner must commit to an answer. Format and the number of options matter little for the asked item.**
   - Committing to a guess gave g = 0.70; only reading the question gave g = 0.22 [St. Hilaire dissertation].
   - Multiple choice g = 0.57 (k = 37) vs short answer g = 0.59 (k = 55) [St. Hilaire dissertation]. Pan & Sana 2021 and Sana 2020 found no format difference either.
   - Answering in your head equalled typing [Rivers 2026].
   - No study varies the number of options on a prequestion.
   - **Strong** for format. **No evidence** on option count. Impact: medium. Confidence: high.

9. **Boundary conditions.**
   - **Factual vs conceptual.** Factual prequestions beat conceptual ones (g = 0.58 vs 0.28, p = .073) [St. Hilaire 2024]. Conceptual pretests "did not enhance conceptual learning", and conceptual errors were more likely to persist [Hausman & Rhodes 2018]. Moderate.
   - **Prior knowledge.** Learners who answered more prequestions correctly benefited more (a "rich-get-richer" effect) [Motz 2025]. A short context paragraph before the pretest increased the effect [Overoye 2021]. Moderate.
   - **Self-pacing.** Self-paced study phases showed smaller effects than fixed-pace ones: g = 0.44 vs 0.70 [St. Hilaire dissertation]. Moderate.
   - **Age.** No age difference in King-Shepard 2025. Older adults also benefit [Mera 2026]. Adults are fine.
   - **Programming.** No direct study. The nearest STEM classroom results are mixed (see §9).
   - Impact: medium to high. Confidence: medium.

## Findings by subtopic (evidence)

### 1. Size of the effect: lab versus authentic settings

**St. Hilaire, Chan & Ahn 2024** (PB&R; preregistered meta-analysis; mixed, mostly lab-adult; summarizer for the published page, verbatim for the dissertation)
- Published abstract: "a moderate specific effect (g = 0.54, k = 97)" and "a virtually nonexistent general effect (g = 0.04, k = 91)."
- Bias correction: PEESE-adjusted specific g = 0.45; PET-adjusted general g = 0.04.
- Studies with corrective feedback in the pre-study phase were excluded.
- The 2022 dissertation version (overall specific g = 0.58, k = 90) has these tables:
  - Table 4, categorical moderators:
    - Guess g = 0.70 (k = 65) vs read-only g = 0.22 (k = 27), p < .001.
    - Study phase experimenter-paced g = 0.70 (k = 46) vs self-paced g = 0.44 (k = 42), p = .037.
    - Prequestion format: multiple choice g = 0.57 (k = 37) vs short answer g = 0.59 (k = 55), p = .885.
    - Control task: extended study time g = 0.66 (k = 17) vs study-only g = 0.55 (k = 68).
  - Table 6, continuous moderators:
    - Number of prequestions: slope −0.01, p = .464.
    - Retention interval: −0.05, p = .217.
    - Prequestion performance: −0.48, p = .100.
- Exclusion of correct guesses: "unchanged whether researchers included (g = 0.60) or excluded correct prequestion guesses (g = 0.83)"; "only six studies have excluded correctly answered prequestions."
- Strength: **strong** for the specific effect. Moderators are cross-study and therefore weaker.

**King-Shepard, Walker, Nokes-Malach, Carpenter & Fraundorf 2025** (EPR; multilevel meta-analysis; paywalled, summarizer)
- Abstract: "prequestions facilitated the learning of information specific to the initial prequestions asked (g = .66)"; "no evidence of a general learning benefit … (g = .01)"; "conditions that provided feedback in addition to the prequestions led to better specific learning."
- Footnote 24: 6,704 experimental and 5,299 control participants.
- Footnote 32: children and teens did not differ from adults on repeated questions, F(1, 179) = 1.43, p = .23; pooled child and teen g = .51 (k = 46).
- Footnote 6: "17% of records included in the St. Hilaire et al. (2024) analysis did not pass inclusion criteria."
- Strength: **strong** for the specific effect. Feedback magnitude not accessible.

**Motz, Chinni, de Leeuw, Jankowski & Aggarwal 2025, "ManyClasses 2"** (J. Educ. Psych.; preregistered field experiment; 30 classes from grade 6 to senior college, n = 1,571; verbatim from preprint)
- Design:
  - Each class had two teacher-made videos of at most 5 minutes.
  - One video, chosen at random, was preceded by at least 4 ungraded multiple-choice prequestions, "with no feedback or answers shown."
  - The same items appeared on a later graded quiz, "mean delay … 11.7 days (SD = 9.7)."
- Learning:
  - "performance was higher on test items about the video that had prequestions (73.7%) than items about the video without prequestions (68.8%)."
  - "odds … were 1.28 times greater."
  - "In 25 out of 30 classes (83%)" the direction favored prequestions.
- Comparison with the lab: lab g = 0.54 is "equivalent to an odds ratio of 2.6 … which would be far-fetched in a real classroom context."
- Prequestion accuracy: the class average was 51.7%, ranging from 5% to 78.3%. In lab studies it is "approximately 25%."
- Strength: **strong** for a real but modest effect in authentic courses.

**Other classroom evidence**
- **Geller et al. 2017** (class-college, chemical engineering): "prequestions do not appear to enhance learning, nor to enhance the effects of retrieval practice."
- **Carpenter, Rahman & Perkins 2018** (class-college, via 02 and review): about 7% better at the end of class; at 1 week, "numerically, but not significantly, higher."
- **Soderstrom & Bjork 2023** (class-college, via review): multiple-choice pretests without feedback; students did "8–9% better" on final-exam questions about pretested content, including related but different questions.
- **Beckman 2008** (two aerospace sections, not randomized, via review): pretested section scored 9–12% higher.

### 2. Content that was not prequestioned

- **James & Storm 2019** (5 experiments, lab-adult): varied "the number of pretest questions, the relationship between pretested questions and nonpretested questions, whether participants expected nonpretested information to be tested, and the format." Result: "in none of the 5 experiments did we find any evidence of pretesting affecting participants' ability to remember the information that was not itself pretested."
- **Little & Bjork 2016** (lab-adult; summarizer). Four-option multiple choice "featured competitive lures," meaning wrong options that are facts from the passage.
  - Related non-pretested items, multiple choice vs cued recall:
    - Exp 1: 50% vs 37%.
    - Exp 2: 51% vs 41%.
    - Exp 3, no feedback, 5 minutes or 48 hours: 43% vs 37%.
  - No format difference on the pretested items themselves.
- **Sana & Carpenter 2023** (Exp 1 text n = 73; Exp 2 22-minute video n = 216; summarizer): "memory of non-pretested information is better if the non-pretested information is presented at the beginning." General benefit when pretested content came last: d = 0.52 (text), d = 0.19 (video). The authors call the guidance provisional (brief lessons, short delays, not preregistered).
- **St. Hilaire 2024 general-effect moderators** (summarizer):
  - Audiovisual g = 0.17 vs text −0.005.
  - Massed g = 0.11 vs interleaved −0.07.
  - Related retention questions 0.17 vs unrelated 0.01.
- **Carpenter & Toftness 2017** (video in 3 segments): "both specific and general benefits on video-based learning."

### 3. Prequestions on top of later retrieval practice

- **Pan & Carpenter 2023 review:** with "a single pre-instruction question" plus end-of-lecture retrieval, "Performance was not significantly better for the question that had been practiced twice … These results suggest that the effects of pre-instruction testing—at least in a low-dosage form … —do not augment, nor detract from, the effects of retrieval practice" [Geller 2017; Carpenter 2018].
- **Latimier et al. 2019** (online-adult; multiple choice with immediate feedback; 7 days): "post-testing (d = 0.74) and pre-testing effects (d = 0.35), with significantly better retention in the former." Post-testing "promoted knowledge transfer to previously untested questions, whereas pre-testing did not."
- **Pan & Sana 2021** (5 experiments, n = 1,573, online-adult and lab):
  - Pretesting "yielded higher overall scores" than posttesting "across test formats, in the presence or absence of feedback, at different retention intervals."
  - Advantage ds = 0.30 and 0.14 (via review).
- **Mera, Dianova & Marin-Garcia 2026** (Memory & Cognition): "the pretest, post-test, and copy-test-copy groups all improved memory compared to errorless copying, with no difference between the three."
- Strength: **contested** on before vs after. **Weak to moderate** that a prequestion adds value when later retrieval is already scheduled.

### 4. Dose, frequency, placement and time cost

- **Number per lesson.** The range across studies "from as few as one (Johnson, 2015) to as many as 41 prequestions (Salmon et al., 1977)"; "no relation between the number of prequestions and the magnitude of the specific or the general PE … ps > .463" [St. Hilaire dissertation]. James & Storm 2019 varied the number, with no effect on non-pretested items. No study manipulates dose within a lesson for the asked items, and none measures diminishing returns or fatigue across a session.
- **Massed vs interpolated.**
  - Specific effect is the same either way: g = 0.60 massed vs 0.54 interleaved [St. Hilaire].
  - Interpolated pretests before each of four prose segments improved cumulative recall at 24 hours [Kliegl & Bäuml 2024].
  - **Pan et al. 2026** (J. Educ. Psych.; 3 experiments, undergraduate and online-adult video lectures; interpolated prequestions vs learning-objective statements):
    - Prequestions "yielded higher rates of lecture-related on-task thoughts."
    - Test scores improved in Experiments 1 and 3 (specific ds = 1.10 and 0.89) "but not Experiment 2 (which … had prequestions which only targeted content toward the end of each video segment)."
- **Placement relative to the answer.**
  - Only two studies in the meta-analysis put any delay between pretest and study, so delay could not be analysed [St. Hilaire dissertation].
  - With trivia, "testing enhanced learning even when subsequent study was delayed" by up to 24 hours [Kornell 2014].
  - With related word pairs, delayed feedback works "if participants are reminded via reinstated contexts of the guessing stage at the time of feedback delivery" [Zawadzka et al. 2023].
- **Time cost.**
  - Typical pacing is about 24 seconds per prequestion (Richland 2009, cited in the dissertation).
  - The effect holds against controls given extra study time (g = 0.66, k = 17) [St. Hilaire dissertation].
  - Answering in your head instead of typing gave "no reliable difference" and "offers a time-efficient, scalable strategy" [Rivers et al. 2026].
- **Retention interval.**
  - Not a moderator across studies [St. Hilaire].
  - In one prose experiment the effect "increased and roughly doubled with increasing delay" up to 1 week [Kliegl, Bartl & Bäuml 2022].

### 5. Disengagement, frustration and learner beliefs

- **Motz 2025:**
  - "When students answered prequestions prior to the video, 21.6% of them did not initiate video playback, but when students watched the video without prequestions, only 16.5%." Videos watched: 64.5% vs 69.2%.
  - Students who didn't start the video got no benefit: 66.8% vs 64.8%.
  - The authors link it to low accuracy: "the overall tendency is for students to become increasingly disengaged when making inaccurate responses on the prequestions."
- **Janelli & Lipnevich 2021** (MOOC, N = 399; four arms: pretest without feedback, with correct/incorrect feedback, with elaborate feedback, control): "(1) among all students, pre-tests and feedback did not affect learning outcomes; (2) pre-tests negatively affected persistence; (3) among those who completed the course, pre-tests positively affected learning outcomes."
- **Beliefs** (Pan & Carpenter review): "81% of respondents also endorsed the importance of avoiding errors"; 78% rated reading as more effective (Yang 2017). Pan & Rivers 2023 and Mera 2026 found learners underestimate the effect. Seabrooke 2022: participants "incorrectly believed that making any errors would be detrimental."
- **Counterexample:** Chua & Pan 2026 (online-adult, Duolingo-style 4-option word–picture guessing, "Correct answer feedback was always provided"). Participants "reported preferring pretesting over reading," significantly so for word–image learning.
- **Curiosity:** generating a prediction "stimulated curiosity," and high curiosity predicted better memory for the answer [Brod & Breitwieser 2019].

### 6. Feedback after a prequestion, before the teaching card

The literature uses two designs [Pan & Carpenter 2023, Figure 1]:
- **Search design:** prequestions, then a text, video or lecture in which the learner must find the answers.
- **Immediate-answer design:** "after each question, the correct answer is displayed … learning the correct answer is a matter of attending to the provided feedback and no searching is needed."

| Study | Material, population | Feedback condition | Result |
|---|---|---|---|
| Sana et al. 2020, Exp 3 | 5 neuroscience passages; N = 193 | Correct answer right after each pretest item vs none | Final test 0.58 with feedback vs 0.66 without; F(1, 189) = 13.60. Multiple choice d = 0.64, short answer d = 0.43. Authors: feedback "may have reduced the processing depth of and the time spent on passages." |
| Pan & Sana 2021, Exp 3 | One passage, 8 questions; n = 492 online-adult | Immediate correct answer vs none | Tested items "greater when practice tests included feedback," d = 0.99. "nor did we observe indications that feedback reduced the efficacy of pretesting." |
| Pan & Sana 2021, Exp 4 | Same; n = 236; 48 hours | Same | Short answer + feedback cut reading time, 4.6 vs 6.1 min (d = 0.62): feedback "reduces participants' need to search for answers." |
| Hausman & Rhodes 2018 | Conceptual pretests on texts | Correct answers (Exp 2); correct/incorrect (Exp 3) | Both helped repeated conceptual items, "although these benefits likely reflect memorization and not conceptual understanding." |
| King-Shepard 2025 | Meta-analysis | Feedback vs none | Feedback conditions gave "better specific learning." |
| Janelli & Lipnevich 2021 | MOOC | None / correct-incorrect / elaborate | No learning effect of feedback overall. |
| Hays 2013; Grimaldi & Karpicke 2012; Vaughn & Rawson 2012 | Word pairs | Immediate vs delayed | Only immediate gave a benefit (via review and 02). |
| Kornell 2014 | Trivia | Immediate vs delayed up to 24 h | Benefit at both; "no difference … between immediate versus delayed" (Exp 2, via review). |
| Mera et al. 2025 | Weakly related word pairs | Immediate vs 24/48 h | "Immediate feedback was more effective than delayed," and both beat reading. |
| Bartl, Kliegl & Bäuml 2025 | Word pairs; 6 s guess, then 6 s answer | Distraction during guess vs during answer | Effect "remained intact when distraction occurred during the first 6 s … but was eliminated when distraction occurred during the last 6 s." |
| Tanaka et al. 2019 | Word pairs | Typed vs other response; delayed feedback | "degraded performance when responses were typed and feedback was delayed." |

**Error persistence**
- "Conceptual pretest errors were significantly more likely to be repeated on the final test than factual pretest errors" [Hausman & Rhodes 2018].
- True/false pretests gave lower intrusion rates than posttests. Substantive feedback left the difference but "greatly reduced" overall intrusions [James & Storm 2025].
- Multiple-choice lures can be learned as facts unless feedback follows [Roediger & Marsh 2005; Butler & Roediger 2008, in 02].

**Remembering the question**
- The benefit appeared "only in cases where participants were able to recall the questions they had attempted" [St. Hilaire & Carpenter 2020, via review].

Strength: **contested** for search designs. **Moderate** that the answer must come soon and while the learner is attending.

### 7. When the guess is right

- No prequestion study analyses lucky correct guesses separately. Most exclude or ignore them, and excluding them did not change the effect [St. Hilaire dissertation].
- Most relevant general findings:
  - Pashler 2005: feedback after correct answers made "little difference" (in 02).
  - Butler, Karpicke & Roediger 2008: feedback "doubled the retention of correct low-confidence responses" in multiple choice (in 02).
  - Kornell, Klein & Rawson 2015: "retrieval attempts promote learning but retrieval success per se does not."
- Motz 2025: students with more correct prequestions benefited more (interaction 0.80 log-odds, 95% HDI 0.45 to 1.13). The authors note "if learners already know the correct answer before instruction, there will be no benefit."
- Strength: **moderate** (indirect).

### 8. Format and number of options

- **Format.**
  - Multiple choice equals short answer for the asked item [St. Hilaire dissertation: 0.57 vs 0.59, p = .885; Pan & Sana 2021: "the test format that was used during practice testing did not influence the results"; Sana 2020: format × feedback n.s.].
  - Retention-test format: short answer 0.67 vs multiple choice 0.47, p = .104 [St. Hilaire dissertation].
  - True/false pretests also produced benefits [James & Storm 2025].
- **Guess vs read-only:** 0.70 vs 0.22 [St. Hilaire dissertation].
- **Answering in your head** equalled typing: overt 0.55, covert 0.49, read statements 0.51; Bayes factor for the group difference 1.20, "anecdotal" [Rivers et al. 2026, Exp 2]. The statements condition also beat read-only items, so a learning-objective statement gets part of the benefit.
- **Learning-objective statements:**
  - Sana 2020, Exp 2: prequestions beat them (d = 0.84, as cited by Rivers 2026).
  - Rivers 2026: no difference.
  - Pan 2026: prequestions beat statements on on-task thinking, and on scores in 2 of 3 experiments.
- **Number of options.** No prequestion study varies it.
  - Studies use 4: Little & Bjork 2016; Chua & Pan 2026.
  - The relevant property is distractor competitiveness [Little & Bjork 2015, 2016].
  - The 3-option recommendation in 02 rests on measurement research (Rodriguez 2005), not on learning from prequestions.
  - In Sana & Carpenter 2023 the "I don't know" option appeared on the final test, not the pretest. No study tests a "don't know" option on prequestions.

### 9. Boundary conditions

- **Factual vs conceptual.**
  - Factual g = 0.58 vs conceptual 0.28, p = .073 [St. Hilaire 2024].
  - "Conceptual pretesting did not enhance conceptual learning" [Hausman & Rhodes 2018].
  - Answers that had to be inferred trended smaller: −0.20 log-odds, 95% HDI −0.46 to 0.07 [Motz 2025].
  - Pan & Carpenter conclude it is "useful … for material that is fairly concrete and straightforward."
- **Learnability.** The benefit was larger where the material was easier to learn (0.74 log-odds): "the material should not be difficult to learn during subsequent instruction" [Motz 2025].
- **Prior knowledge.**
  - Rich-get-richer at the student level [Motz 2025].
  - "Participants who read a short paragraph contextualising the to-be-learned information exhibited a significantly larger pretesting effect," at 5 minutes and 1 week [Overoye, James & Storm 2021].
  - The opposite lab trend: lower prequestion accuracy, larger effect, β = −0.48, p = .100 [St. Hilaire]. Lab items are novel, so accuracy there reflects luck, not a mental model.
- **STEM and programming.**
  - No controlled prequestion study in programming was found.
  - STEM results:
    - Chemical engineering: null [Geller 2017].
    - Statistics video: "neither … an effect of matched-content pretesting on TUT rates [mind-wandering rates] or learning," n = 195 [Welhaf 2022].
    - Signal detection theory video: benefit [Pan 2020, via review; Sana & Carpenter 2023].
    - Laparoscopic procedure: "struggle first" was faster with fewer errors [Willis 2020, via review].
  - The closest procedural analogue is attempting a problem before instruction.
    - Overall g = 0.36 across 53 studies, but the trend favored instruction first "for younger age learners … and for the learning of domain-general skills" [Sinha & Kapur 2021].
    - For high element interactivity, "explicit instruction should precede problem-solving" (Year 5 students) [Ashman, Kalyuga & Sweller 2020].
- **Self-paced phone sessions.**
  - Self-paced study phases are smaller (0.44 vs 0.70) [St. Hilaire dissertation].
  - Distraction while the answer is on screen removes the effect [Bartl 2025].
  - Feedback can shorten reading [Pan & Sana 2021, Exp 4].
  - No study ran prequestions on a phone. Chua & Pan 2026 (online, self-paced, adults 21–45) is the closest: d = 0.18–0.40 on cued recall.
- **Adults and age.** Adults vs children: g = 0.62 vs 0.22 [St. Hilaire], but no difference in King-Shepard 2025. "robustness of pretesting in healthy aging" [Mera 2026, Exp 3]. No academic-level moderation [Motz 2025].
- **Lesson length.** Video length did not moderate the effect [Motz 2025]. Positive results range from 5-minute videos to 26–31-minute lectures [Pan 2020; St. Hilaire & Carpenter 2020, via review].

### 10. Mechanism: competing accounts and what each implies

| Account | Evidence for | Evidence against | Design implication |
|---|---|---|---|
| Attention or attentional window [Pan 2020; Pan 2026; Sana & Carpenter 2023] | More on-task thoughts; placement effects | Students watched less video after prequestions; reading time often drops [Motz 2025] | Put untested cards before the card that answers the prequestion |
| Mental-model activation [Motz 2025] | Correct responders gain more; no link to time watched | New, post hoc | Prequestions need some foothold; give context first [Overoye 2021] |
| Feedback-seeking [Sana 2020] | Feedback hurt with passages | Feedback helped in Pan & Sana 2021 | Withhold the verdict only where a passage must be searched |
| Memory for the question [St. Hilaire & Carpenter 2020] | Benefit only when questions recalled | Mostly long videos | Restate the question on the teaching card |
| Error correction / prediction error | Partly; hypercorrection | Small errors helped more than large ones [Seabrooke 2022] | Plausible distractors are better than silly ones |
| Curiosity | Prediction raises curiosity [Brod & Breitwieser 2019] | Factual > conceptual, the opposite of the curiosity prediction [St. Hilaire] | Weak basis for design |

None of these accounts can be ruled out. The one design choice that is consistent with all of them is to keep the answer close to the question, explicit, and linked back to it.

## Disagreements and open questions

1. **Does feedback on the prequestion help or hurt?** Sana 2020 says it hurts (d = 0.64 for multiple choice). Pan & Sana 2021 says it helps (d = 0.99) and King-Shepard 2025 also favors it. Both are online passage studies. The material differed: five neuroscience passages vs one Yellowstone passage. Unresolved.
2. **Pretest or posttest when time is fixed?** Latimier 2019 favors posttests; Pan & Sana 2021 favors pretests; Mera 2026 finds them equal.
3. **Lab vs field size.** Lab g = 0.54 (odds ratio about 2.6) vs field odds ratio 1.28. Field prequestion accuracy was 51.7%, against about 25% in the lab.
4. **Does prior knowledge help or hurt?** In the lab, the trend is that lower accuracy goes with a larger effect. In the field, higher accuracy goes with a larger effect [Motz]. My reading: lab items are novel.
5. **Do prequestions beat stating the objective?** Yes in Sana 2020 (d = 0.84); no difference in Rivers 2026; mixed in Pan 2026.
6. **Attention.** Pan 2026 finds more on-task thought. Motz and Welhaf find no attention gain, and Motz finds less viewing.
7. **Delayed answers.** Required for word pairs [Hays 2013]; not needed for trivia [Kornell 2014]; immediate better but delayed still works [Mera 2025].

## Corrections to the existing research files

- **01 Summary 3 and §6; 02 Summary 8 and §2.**
  - "They do nothing for content that was not asked about" holds on average.
  - Three exceptions: related facts used as competitive multiple-choice options [Little & Bjork 2016]; content placed before the answer [Sana & Carpenter 2023]; video, g = 0.17 [St. Hilaire].
- **01, "Adults showed g = 0.62".** Correct for St. Hilaire. King-Shepard 2025 found no age difference (children and teens g = .51, p = .23). Treat "adults benefit more" as contested.
- **01, Corrections: "Feedback makes the effect larger [King-Shepard 2025]."** Contested by Sana 2020 (feedback lowered scores, 0.58 vs 0.66). Pan & Sana 2021 supports King-Shepard. Both sides are online passage studies.
- **02 Summary 8 and Implication 8, "Immediate is safest (Hays 2013; Grimaldi & Karpicke 2012)."** Right for word pairs. For meaningful questions, Kornell 2014 found "no difference … between immediate versus delayed." The conclusion still holds for this app (§6), but for a different reason: a one-fact card behaves like the immediate-answer design.
- **README, "Boustani & Shanks report a lag eliminating the effect."**
  - That result is from the test-potentiated new-learning literature.
  - Within the prequestion literature, only two studies put a delay between the prequestion and study [St. Hilaire dissertation].
  - Trivia benefits survived a 24-hour delay [Kornell 2014].
  - The README's resolution (put the prequestion directly before its card) is still right. The stated reason is overstated.
- **02, "Expect the learner to rate them as unhelpful."** Usually true [Pan & Rivers 2023; Mera 2026]. The exception is guessing with immediate feedback in a game-like format, which adults preferred [Chua & Pan 2026].
- **01 Implication 3, "opening with 1–3 prequestions."**
  - Massed vs interpolated does not matter for the asked item [St. Hilaire].
  - The number 1–3 has no source. Dose did not moderate the effect.
- **README, "problem-solving before instruction beats the reverse (g = 0.36)."** Sinha & Kapur 2021 also found instruction-first favored for domain-general skills and young learners. Ashman et al. 2020 favor instruction first for high element interactivity.

## Implications for this app (recommendations, each tied to its source)

Strong or moderate support:

1. **Use prequestions sparingly, on facts that are concrete, worth keeping, and answered by the very next card.**
   - Only asked items benefit [St. Hilaire 2024; King-Shepard 2025; James & Storm 2019].
   - Factual beats conceptual [St. Hilaire; Hausman & Rhodes 2018].
   - Expect a small gain (odds ratio about 1.3) [Motz 2025].
   - Don't prequestion "why" or design-tradeoff ideas; teach those first [Hausman & Rhodes 2018; Ashman 2020].
2. **Require a committed answer (a tap). Don't show the question as a read-only teaser.**
   - Guess g = 0.70 vs read-only 0.22 [St. Hilaire dissertation].
   - Multiple choice is as good as typing [St. Hilaire; Pan & Sana 2021]. That suits voice dictation on the phone.
3. **Make the wrong options competitive: other true facts from the same lesson, or the plausible confusion.**
   - This is the one route to a benefit for related, unasked facts [Little & Bjork 2016].
   - Small, plausible errors help more than large ones [Seabrooke 2022].
   - Keep the 3-option rule from 02 for consistency. No evidence favors 3 or 4 for prequestions.
4. **Put the answer on the very next card, explicitly, and restate the question there with the learner's pick.**
   - The benefit needs the question to be remembered [St. Hilaire & Carpenter 2020].
   - Delayed answers work when the guess is brought back to mind [Zawadzka 2023].
   - Attention while the answer is on screen is what matters [Bartl 2025].
   - A one-fact card is the immediate-answer design, where immediate is best [Mera 2025; Hays 2013].
5. **After a wrong guess, the teaching card should say in one line why the picked option is wrong.**
   - Conceptual errors persist [Hausman & Rhodes 2018].
   - Corrective feedback removes multiple-choice lure intrusions [Butler & Roediger 2008; James & Storm 2025].
   - Explanation feedback beats answer-only feedback [Van der Kleij 2015, in 02].
6. **After a right guess, confirm it briefly and still show the teaching card. Don't count it as knowing.**
   - Low-confidence correct answers gain from feedback [Butler et al. 2008].
   - Success vs failure doesn't matter once the answer is shown [Kornell, Klein & Rawson 2015].
   - Never schedule an item into FSRS from a prequestion, and never skip its explanation card on one correct guess [01 Implication 5; README multiple-choice rule].
7. **Don't score prequestions toward the streak or the learned view, and say once that guessing wrong is expected.**
   - Wrong prequestions drive disengagement [Motz 2025; Janelli & Lipnevich 2021].
   - Learners fear errors [Pan & Carpenter 2023].
   - Explaining errorful learning and showing the learner's own data corrects the belief [Yang 2017; Pan & Rivers 2023].
8. **Skip prequestions on topics where the learner has no foothold, or give a one-line context card first.**
   - Learners who can't answer get less benefit and disengage more [Motz 2025].
   - Context before a pretest enlarged the effect [Overoye 2021].
   - Software topics, where the learner is expert, are the better fit.

Weak or mixed support:

9. **Whether to show the verdict on the prequestion screen is unresolved; a reasonable default is to show it.** Showing the correct option and then the teaching card is defensible [Pan & Sana 2021; King-Shepard 2025]. Holding the verdict until the teaching card is the alternative if cards get longer [Sana 2020]. Either way, recommendation 4 applies.
10. **Don't expect prequestions to add much on items that already get an end-of-lesson question and spaced review.**
    - A single prequestion added nothing over retrieval [Geller 2017; Carpenter 2018].
    - This is the cheapest A/B test to run locally: README open question 1, measured on delayed recall.
11. **Put prequestions directly before their card, not batched at the start.** The asked-item benefit is the same either way [St. Hilaire]. Placing untested cards between a prequestion and its answer may help them a little [Sana & Carpenter 2023], but that also lengthens the gap.
12. **Treat a learning-objective line ("Next: what `git rebase --onto` takes") as a cheaper fallback when a prequestion would be unanswerable.** It gets part of the benefit [Rivers 2026; Klauer 1984 d = 0.40 via Rivers]. Sana 2020 found prequestions better (d = 0.84).
13. **Expect a smaller effect in self-paced phone sessions and when interrupted.** Self-paced g = 0.44 [St. Hilaire dissertation]; distraction during the answer removes the effect [Bartl 2025]. The app can log whether the teaching card got a normal dwell time (03 says timing mainly flags guesses).

## Gaps and uncertainties

- **Not found:**
  - Any study of prequestions in programming or software material.
  - Any phone-based prequestion study.
  - Any study varying the number of options on a prequestion.
  - Any study of an "I don't know" option on prequestions.
  - Any manipulated dose-response or per-session fatigue study.
  - Any study separating lucky correct guesses from known answers.
- **Not accessed:**
  - King-Shepard 2025 full text (paywalled). I have the abstract and footnotes only; feedback and format effect sizes unknown.
  - St. Hilaire 2024 published tables. I used the 2022 dissertation, whose numbers differ slightly (overall 0.58 vs 0.54). Moderator values marked "dissertation" may have shifted in the published version.
  - Original texts of Soderstrom & Bjork 2023, Pan et al. 2020, St. Hilaire & Carpenter 2020, Willis 2020, Beckman 2008, Toftness 2018 (all via review).
  - Janelli & Lipnevich 2021 numbers beyond the abstract.
- **Summarizer-only:** Little & Bjork 2016 percentages, Sana & Carpenter 2023 d values, Ashman 2020 direction (no effect sizes shown).
- **Populations:** mostly undergraduates and online adults with short delays. Motz 2025 is the only large preregistered field trial, and it used video, not cards.
- **Effect sizes:** cross-study moderators (format, dose, pacing, age) are correlational and confounded with design. The PEESE correction suggests the lab estimates run high.

## References

1. St. Hilaire, K. J., Chan, J. C. K., & Ahn, D. (2024). Guessing as a learning intervention: A meta-analytic review of the prequestion effect. *PB&R*, 31, 411–441. [doi:10.3758/s13423-023-02353-8](https://doi.org/10.3758/s13423-023-02353-8)
2. St. Hilaire, K. J. (2022). Guessing as a learning intervention (dissertation, Iowa State University). [PDF](https://dr.lib.iastate.edu/server/api/core/bitstreams/f5307c4f-8de3-4997-a6c7-30dfc3612446/content)
3. King-Shepard, Q., Walker, J., Nokes-Malach, T. J., Carpenter, S. K., & Fraundorf, S. H. (2025). The effect of prequestions on learning: A multilevel meta-analysis. *EPR*. [doi:10.1007/s10648-025-10075-7](https://doi.org/10.1007/s10648-025-10075-7)
4. Pan, S. C., & Carpenter, S. K. (2023). Prequestioning and pretesting effects. *EPR*. [doi:10.1007/s10648-023-09814-5](https://doi.org/10.1007/s10648-023-09814-5); [preprint](https://osf.io/9rqpm)
5. Motz, B. A., Chinni, A., de Leeuw, J. R., Jankowski, H. E., & Aggarwal, A. (2025). ManyClasses 2: The effects of prequestions on media interactions and learning. *J. Educ. Psych.* [doi:10.1037/edu0000978](https://doi.org/10.1037/edu0000978); [preprint](https://doi.org/10.31234/osf.io/3xbma)
6. Sana, F., Forrin, N. D., Sharma, M., Dubljevic, T., Ho, P., Jalil, E., & Kim, J. A. (2020). Optimizing the efficacy of learning objectives through pretests. *CBE—Life Sciences Education*. [doi:10.1187/cbe.19-11-0257](https://doi.org/10.1187/cbe.19-11-0257); [PMC8711814](https://pmc.ncbi.nlm.nih.gov/articles/PMC8711814/)
7. Pan, S. C., & Sana, F. (2021). Pretesting versus posttesting. *JEP: Applied*. [doi:10.1037/xap0000345](https://doi.org/10.1037/xap0000345); [preprint](https://doi.org/10.31234/osf.io/un87v)
8. Latimier, A., Riegert, A., Peyre, H., Ly, S. T., Casati, R., & Ramus, F. (2019). Does pre-testing promote better retention than post-testing? *npj Science of Learning*. [doi:10.1038/s41539-019-0053-1](https://doi.org/10.1038/s41539-019-0053-1)
9. Mera, Y., Dianova, N., & Marin-Garcia, E. (2026). Testing before learning: Exploring the robustness of the pretesting effect. *Memory & Cognition*. [doi:10.3758/s13421-025-01813-x](https://doi.org/10.3758/s13421-025-01813-x)
10. Mera, Y., Dianova, N., & Marin-Garcia, E. (2025). The pretesting effect: Exploring the impact of feedback and final test timing. *J. Cognition*. [doi:10.5334/joc.455](https://doi.org/10.5334/joc.455)
11. Janelli, M., & Lipnevich, A. A. (2021). Effects of pre-tests and feedback on performance outcomes and persistence in MOOCs. *Computers & Education*. [doi:10.1016/j.compedu.2020.104076](https://doi.org/10.1016/j.compedu.2020.104076)
12. Geller, J., Carpenter, S. K., Lamm, M. H., Rahman, S., Armstrong, P. I., & Coffman, C. R. (2017). Prequestions do not enhance the benefits of retrieval in a STEM classroom. *Cogn. Research*. [doi:10.1186/s41235-017-0078-z](https://doi.org/10.1186/s41235-017-0078-z)
13. Carpenter, S. K., Rahman, S., & Perkins, K. (2018). The effects of prequestions on classroom learning. *JEP: Applied*. [doi:10.1037/xap0000145](https://doi.org/10.1037/xap0000145)
14. Soderstrom, N. C., & Bjork, E. L. (2023). Pretesting enhances learning in the classroom. *EPR*. [doi:10.1007/s10648-023-09805-6](https://doi.org/10.1007/s10648-023-09805-6) (via review)
15. James, K. K., & Storm, B. C. (2019). Beyond the pretesting effect. *JEP: Applied*. [doi:10.1037/xap0000231](https://doi.org/10.1037/xap0000231)
16. James, K. K., & Storm, B. C. (2025). Sorry, am I intruding? *Behavioral Sciences*. [doi:10.3390/bs15081060](https://doi.org/10.3390/bs15081060)
17. Little, J. L., & Bjork, E. L. (2016). Multiple-choice pretesting potentiates learning of related information. *Memory & Cognition*. [doi:10.3758/s13421-016-0621-z](https://doi.org/10.3758/s13421-016-0621-z)
18. Sana, F., & Carpenter, S. K. (2023). Broader benefits of the pretesting effect: Placement matters. *PB&R*. [doi:10.3758/s13423-023-02274-6](https://doi.org/10.3758/s13423-023-02274-6)
19. Carpenter, S. K., & Toftness, A. R. (2017). The effect of prequestions on learning from video presentations. *JARMAC*. [doi:10.1016/j.jarmac.2016.07.014](https://doi.org/10.1016/j.jarmac.2016.07.014)
20. Pan, S. C., Tung, E., Chiang, L., Indrajaya, A., & Kaku, M. E. (2026). Interpolated prequestioning increases on-task thoughts… *J. Educ. Psych.* [doi:10.1037/edu0001055](https://doi.org/10.1037/edu0001055); [PDF](https://sc-pan.github.io/pdf/PTCIK_2026.pdf)
21. Rivers, M. L., Berdelis, A. J., Pan, S. C., & Tauber, S. K. (2026). Does covert prequestioning enhance learning? *Applied Cognitive Psychology*, 40, e70165. [doi:10.1002/acp.70165](https://doi.org/10.1002/acp.70165); [PDF](https://sc-pan.github.io/pdf/RBPT_2026.pdf)
22. Welhaf, M. S., Phillips, N. E., Smeekens, B. A., Miyake, A., & Kane, M. J. (2022). Interpolated testing and content pretesting… *Cogn. Research*. [doi:10.1186/s41235-022-00372-y](https://doi.org/10.1186/s41235-022-00372-y)
23. Pan, S. C., Schmitt, A. G., Bjork, E. L., & Sana, F. (2020). Pretesting reduces mind wandering and enhances learning during online lectures. *JARMAC*. [doi:10.1016/j.jarmac.2020.07.004](https://doi.org/10.1016/j.jarmac.2020.07.004) (via review)
24. Hausman, H. E., & Rhodes, M. G. (2018). When pretesting fails to enhance learning concepts from reading texts. *JEP: Applied*. [doi:10.1037/xap0000160](https://doi.org/10.1037/xap0000160)
25. Kornell, N. (2014). Attempting to answer a meaningful question enhances subsequent learning even when feedback is delayed. *JEP: LMC*, 40, 106–114. [doi:10.1037/a0033699](https://doi.org/10.1037/a0033699)
26. Kornell, N., Klein, P. J., & Rawson, K. A. (2015). Retrieval attempts enhance learning, but retrieval success (versus failure) does not matter. *JEP: LMC*. [doi:10.1037/a0037850](https://doi.org/10.1037/a0037850)
27. Vaughn, K. E., & Rawson, K. A. (2012). When is guessing incorrectly better than studying for enhancing memory? *PB&R*. [doi:10.3758/s13423-012-0276-0](https://doi.org/10.3758/s13423-012-0276-0)
28. Zawadzka, K., Zaborowska, O., Butowska, E., Piątkowski, K., & Hanczakowski, M. (2023). Guessing can benefit memory for related word pairs even when feedback is delayed. *Memory & Cognition*. [doi:10.3758/s13421-022-01385-0](https://doi.org/10.3758/s13421-022-01385-0)
29. Bartl, J., Kliegl, O., & Bäuml, K.-H. T. (2025). The pretesting effect under divided attention. *Psychological Research*. [doi:10.1007/s00426-025-02106-3](https://doi.org/10.1007/s00426-025-02106-3)
30. Kliegl, O., Bartl, J., & Bäuml, K.-H. T. (2022). The pretesting effect comes to full fruition after prolonged retention interval. *JARMAC*. [doi:10.1037/mac0000085](https://doi.org/10.1037/mac0000085)
31. Kliegl, O., & Bäuml, K.-H. T. (2024). Interpolated pretesting can boost memory of related and distinct prose materials. *Psychological Research*. [doi:10.1007/s00426-024-02042-8](https://doi.org/10.1007/s00426-024-02042-8)
32. Overoye, A. L., James, K. K., & Storm, B. C. (2021). A little can go a long way: Giving learners some context can enhance the benefits of pretesting. *Memory*. [doi:10.1080/09658211.2021.1974048](https://doi.org/10.1080/09658211.2021.1974048)
33. Chua, T. J. E., & Pan, S. C. (2026). Duolingo-inspired pretesting with words and pictures improves vocabulary learning. *Cogn. Research*. [doi:10.1186/s41235-026-00708-y](https://doi.org/10.1186/s41235-026-00708-y)
34. Seabrooke, T., Mitchell, C. J., Wills, A. J., Inkster, A. B., & Hollins, T. J. (2022). The benefits of impossible tests. *Memory & Cognition*. [doi:10.3758/s13421-021-01218-6](https://doi.org/10.3758/s13421-021-01218-6)
35. Tanaka, S., Miyatani, M., & Iwaki, N. (2019). Response format, not semantic activation, influences the failed retrieval effect. *Frontiers in Psychology*. [doi:10.3389/fpsyg.2019.00599](https://doi.org/10.3389/fpsyg.2019.00599)
36. Brod, G., & Breitwieser, J. (2019). Lighting the wick in the candle of learning: Generating a prediction stimulates curiosity. *npj Science of Learning*. [doi:10.1038/s41539-019-0056-y](https://doi.org/10.1038/s41539-019-0056-y)
37. Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure. *RER*. [doi:10.3102/00346543211019105](https://doi.org/10.3102/00346543211019105)
38. Ashman, G., Kalyuga, S., & Sweller, J. (2020). Problem-solving or explicit instruction: Which should go first when element interactivity is high? *EPR*. [doi:10.1007/s10648-019-09500-5](https://doi.org/10.1007/s10648-019-09500-5)
39. St. Hilaire, K. J., & Carpenter, S. K. (2020). Prequestions enhance learning, but only when they are remembered. *JEP: Applied* (via review; DOI not verified).
40. Cited from 02 without re-fetching:
    - Hays, Kornell & Bjork 2013. [doi:10.1037/a0028468](https://doi.org/10.1037/a0028468)
    - Grimaldi & Karpicke 2012. [doi:10.3758/s13421-011-0174-0](https://doi.org/10.3758/s13421-011-0174-0)
    - Butler, Karpicke & Roediger 2008. [doi:10.1037/0278-7393.34.4.918](https://doi.org/10.1037/0278-7393.34.4.918)
    - Pashler et al. 2005. [doi:10.1037/0278-7393.31.1.3](https://doi.org/10.1037/0278-7393.31.1.3)
    - Butler & Roediger 2008. [doi:10.3758/MC.36.3.604](https://doi.org/10.3758/MC.36.3.604)
    - Roediger & Marsh 2005. [doi:10.1037/0278-7393.31.5.1155](https://doi.org/10.1037/0278-7393.31.5.1155)
    - Little & Bjork 2015. [doi:10.3758/s13421-014-0452-8](https://doi.org/10.3758/s13421-014-0452-8)
    - Pan & Rivers 2023. [doi:10.3758/s13421-022-01392-1](https://doi.org/10.3758/s13421-022-01392-1)
    - Van der Kleij et al. 2015. [doi:10.3102/0034654314564881](https://doi.org/10.3102/0034654314564881)
    - Rodriguez 2005. [doi:10.1111/j.1745-3992.2005.00006.x](https://doi.org/10.1111/j.1745-3992.2005.00006.x)
    - Richland, Kornell & Kao 2009. [doi:10.1037/a0016496](https://doi.org/10.1037/a0016496)