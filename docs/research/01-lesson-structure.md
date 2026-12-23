# Lesson structure for card-based lessons: what research and practice say

Research note for learn issue 4, written 2026-10-17. The question: how should a lesson be built when it is a sequence of short cards, each holding one atomic piece of information, followed by question cards?

Each claim is tagged with:

- **Study type and population**, where known.
- **Provenance:** peer-reviewed, company-run, official docs, named practitioner, or secondary.
- **Evidence strength:** strong, moderate, weak, or contested.
- **Confidence that I represented the source correctly:** high, medium, or low.

Quotes come from the abstract or full text. Most abstracts came from OpenAlex or the publisher, and some passages were taken straight from the PDFs. Quotes marked (summarizer) came through a fetch tool that rewrites pages, so treat them as close excerpts rather than exact text.

## Summary (verdict)

1. **Retrieval with the answer shown afterwards is the best-supported part of the design (strong).** Always show the correct answer afterwards. Evidence: classroom quizzing g = 0.499 across 222 studies and 48,478 students, with corrective feedback among the moderators [Yang 2021]. Preferring recall over recognition is contested: Rowland 2014 found recall beats recognition, but Yang 2021 found no difference (recall g = 0.541 vs recognition 0.607 with feedback; 0.520 vs 0.518 without), and Adesope 2017 found multiple choice g = 0.70 vs short answer 0.48 [Rowland 2014; Yang 2021; Adesope 2017].
2. **Delay the first test of an idea (strong).** Don't put an idea's question card directly after its explanation card. Delaying the first retrieval improved retention at 2 days [Karpicke & Roediger 2007]. Spaced retrieval beats massed retrieval, g = 0.74 [Latimier 2021]. Test each idea once more at the end of the lesson, then hand it to spaced review [Rawson & Dunlosky 2022; Cepeda 2006].
3. **A question before the explanation helps, but only for the items asked (strong for those items).** Prequestions improve learning of the items asked by g = 0.54 to 0.66, and adults showed g = 0.62. They do nothing for content that was not asked about (g ≈ 0.01 to 0.04) [St. Hilaire 2024; King-Shepard 2025].
4. **Teach the pieces separately, then put them together (moderate).** For highly interconnected material, present the pieces one at a time, then add a card that combines them. Learners who saw everything at once twice "were unable to process it properly on either occasion" [Sweller et al. 2019, describing Pollock et al. 2002]. Introducing key terms and parts first helps (pre-training, median d = 0.46) [Mayer 2017; Mayer et al. 2002].
5. **Adapt to what the learner already knows (moderate to strong).** Heavy scaffolding helps novices (d = 0.505) and hurts experts (d = −0.428). The effect is asymmetric: giving novices help matters more than withholding it from experts. So skip or compress explanation cards only on evidence that the learner knows the idea [Tetzlaff 2025]. Segmenting also adds learning time [Rey 2019].
6. **Cut decoration and highlight the key element (moderate).** Signaling d = 0.38 [Alpizar 2020]. Seductive details hurt learning [Sundararajan & Adesope 2020].
7. **For procedures, start from a worked example and fade it (moderate).** Worked examples in maths g = 0.48. Correct examples beat incorrect ones. Adding self-explanation prompts to the examples had a negative effect in that meta-analysis [Barbieri 2023].
8. **No evidence fixes a card size, a number of cards per lesson, or a lesson length (weak).** Practice data point to small lessons: Math Academy uses 3–4 worked-example units per lesson with 2–5 questions each. Duolingo lessons take "a few minutes", and making them shorter hurt its engagement metric. The "10-minute attention span" is not supported by data [Bradbury 2016].
9. **Microlearning meta-analyses don't establish that "small units" work as a cause (weak).** The pooled studies are few or low quality and bundle small units with retrieval, feedback and spacing [De Gagne 2019; Senadheera 2024; Jainuri 2025].
10. **Products document lesson structure but rarely test it (weak for structure; moderate for some components).** Published outcome data cover whole bundles: Learn Your Way RCT N = 60; Kestin RCT N = 194; Khan quasi-experiment, projected 0.085 SD at 30 min/week. ChatGPT study mode, Claude learning mode, Copilot Study and Learn and Brilliant publish no outcome data. LLM-generated questions default to questions about the term [Matuschak note].

## Findings by subtopic (evidence)

### 1. Segmenting, cognitive load, and element interactivity

**Segmenting meta-analysis** (Rey, Beege, Nebel, Wirzberger, Schmitt & Schneider 2019)

- Type: meta-analysis, 56 investigations, 88 comparisons. Population not accessed; the multimedia literature is mostly students.
- Abstract (summarizer): "small to medium effects for retention and transfer performance."
- Segmentation also lowers cognitive load and increases learning time. The effects were "confirmed for a system-paced segmentation."
- Moderator: "learners with high prior knowledge benefitted more from segmenting instructional material" on retention.
- Numeric d values were not accessible (paywall).
- Strength: moderate. Confidence: high for direction, low for size.

**Mayer's design principles** (Mayer 2017)

- Type: review of principles, giving a median effect per principle from experimental comparisons. Provenance: peer-reviewed, but a single author summarizing.
- Abstract (verbatim): "segmenting (d = 0.70), pre‐training (d = 0.46) and modality (d = 0.72)"; "coherence (d = 0.70), signalling (d = 0.46)"; "Some principles have boundary conditions, such as being stronger for low‐ rather than high‐knowledge learners."
- Mayer 2024 restates the theory with 15 principles and three core ideas: "dual channels", "limited capacity", "active processing". The principle table did not render.
- Strength: moderate. The medians are larger than independent meta-analyses report (for example, segmenting "small to medium" in Rey 2019).

**Pre-training** (Mayer, Mathias & Wetzell 2002)

- Type: 3 experiments.
- Abstract (verbatim): pre-training "concerning each of the components in the system before receiving the narrated animation" improved transfer "in all 3 experiments" and retention "in Experiments 1 and 2."
- Strength: moderate. Confidence: high.

**Learner pacing** (Mayer & Chandler 2001)

- Type: 2 experiments.
- Learner-controlled pacing before a whole presentation improved transfer but not retention.
- Strength: weak to moderate.

**Element interactivity and isolated elements** (Sweller, van Merriënboer & Paas 2019, a review)

- Element interactivity "depends on a combination of both the nature of the information" and the learner's knowledge. The same material can be high-interactivity for a novice and low for an expert.
- On Pollock, Chandler & Sweller (2002): "Learners presented all of the information twice were unable to process it properly on either occasion." The isolated-elements group "could easily process them."
- The effect applies to very high element-interactivity material. Pollock's own abstract (via search snippet) says the method works "for certain groups of learners."
- On segmenting: it helped novices "but not for learners with higher levels of prior knowledge." This contradicts Rey 2019's moderator.
- Strength: moderate. Confidence: medium (summarizer quotes).

**Expertise reversal meta-analysis** (Tetzlaff, Simonsmeier, Peters & Brod 2025)

- Type: meta-analysis, 60 experiments, 176 effect sizes, N = 5,924, searched through November 2024.
- Abstract (verbatim): "Low prior knowledge learners learn better from high-assistance instruction (d = 0.505). High prior knowledge learners learn better from low-assistance instruction (d = −0.428)."
- "for younger students and some fields of study (i.e., humanities and language learning), the evidence for effectiveness is less clear."
- "providing novices with assistance has a stronger effect than withholding assistance from experts."
- Strength: strong for STEM and older learners. Confidence: high.

**Guidance for novices** (Kirschner, Sweller & Clark 2006)

- Abstract: "The advantage of guidance begins to recede only when learners have sufficiently high prior knowledge."
- Strength: moderate. This is a review, and its conclusions are contested by constructivist researchers.

**Working-memory capacity** (Cowan 2001)

- "A single, central capacity limit averaging about four chunks."
- This is about items held at the same time, not about cards per lesson.
- Strength: strong as cognitive science; indirect for lesson design.

### 2. Worked examples and fading

**Worked examples in maths** (Barbieri, Miller-Cotto, Clerjuste & Chawla 2023)

- Type: meta-analysis, 43 articles, 55 studies, 181 effect sizes, domain maths.
- Summarizer quotes: "medium with g = 0.48."
- Adding self-explanation prompts "yielding a negative effect."
- "Correct examples are particularly beneficial."
- Strength: moderate. Confidence: high.

**Fading** (Renkl & Atkinson 2003)

- Abstract (verbatim): worked examples are effective early, but "In later stages, however, solving problems is superior." They propose "a fading procedure in which problem-solving elements are successively integrated into example study."
- Strength: moderate. A small number of experiments, mostly with students.

**Self-explanation** (Bisra, Liu, Nesbit, Salimi & Winne 2018)

- Type: meta-analysis, 69 effect sizes.
- "random effects model was g = .55" (abstract, via search snippet).
- Strength: moderate. This conflicts with Barbieri's negative moderator; see Disagreements.

### 3. Signaling and coherence

**Signaling** (Alpizar, Adesope & Wong 2020)

- Type: meta-analysis, 29 studies, N = 2,726.
- "signaling is associated with increased learning outcomes (d = .38, p < .01)."
- Schneider et al. 2018 is reported in secondary sources (not verified) as retention g = 0.53 and transfer g = 0.33.
- Strength: moderate.

**Seductive details** (Sundararajan & Adesope 2020)

- Abstract: "including seductive details in learning material can hinder learning."
- The pooled size of about g = −0.33 comes from secondary summaries only.
- Strength: moderate. Confidence: medium.

### 4. Ordering: simple to complex, prerequisites, concreteness fading, advance organizers

**Concreteness fading** (Fyfe, McNeil, Son & Goldstone 2014, a review)

- Recommends "beginning with concrete materials and then explicitly and gradually fading to the more abstract." The benefits are framed as theoretical.
- Contested outside maths:
  - High-school physics, N = 70: fading and the reverse order were "equally effective" [Kokkonen 2021].
  - Physics, N = 187: an equivalence test with bounds ±0.5 d found no difference from simultaneous presentation [Lichtenberger 2024].
  - A conceptual analysis concludes it "may not be as generalizable as has been suggested" [Kokkonen & Schalk 2020].
- Strength: contested. Evidence is mostly from children and school maths.

**Advance organizers** (Luiten, Ames & Ackerson 1980)

- Type: meta-analysis of 135 studies, which found "a facilitative effect on both learning and retention."
- Magnitude not accessed. Dated; mostly school populations.
- Strength: weak to moderate.

**Small steps and review** (Rosenshine 2012; extracted from the PDF)

- "Only present small amounts of new material at any time, and then assist students as they practice this material."
- Effective teachers "began their lessons with a five- to eight-minute review."
- "the optimal success rate for fostering student achievement appears to be about 80 percent." This rests on process-product classroom observation, for example "82 percent" vs "73 percent" correct in 4th-grade maths.
- Strength: weak. Correlational, K-12 classrooms.

**The "85% rule"** (Wilson et al. 2019)

- Derived "for a broad class of learning algorithms in the context of binary classification tasks."
- This is a model result, not evidence about human lessons. Strength: weak for this use.

**Practitioner rules: understand before memorizing** (Wozniak 1999; named practitioner)

- "build an overall picture of the learned knowledge" before memorizing.
- "Do not start from memorizing loosely related facts!"
- Strength: practitioner only.

### 5. Atomicity

**Practitioner definitions**

- Wozniak's minimum information principle: material "must be formulated in as simple way as it is." Sets of more than five members are "nearly impossible to memorize" without mnemonics.
- Nielsen 2018: "Make most Anki questions and answers as atomic as possible." His evidence is one anecdote: splitting a compound Unix question turned one card he routinely failed into two he routinely got right.
- Matuschak's prompts essay: "focus on one detail at a time." He also says these properties "aren't laws of nature" and that "existing evidence stops well short of exact guidance."
- Strength: named practitioners, n = 1, untested.

**Closest research construct: the knowledge component** (Koedinger, Corbett & Perfetti 2012, KLI framework)

- **Learning rate per practice opportunity** (Koedinger, Carvalho, Liu & McLaughlin 2023; 1.3M observations, 27 datasets, elementary to college):
  - After up-front instruction, initial accuracy is "about 65%."
  - Learning adds "about 0.1 log odds or 2.5% in accuracy per opportunity", and this rate is "astonishingly similar" across students.
- My arithmetic, not the paper's: at 0.1 logit per opportunity, going from 65% to 80% takes about 8 practice opportunities. That implies one question card per idea per lesson is far below what mastery needs; the rest has to come from spaced review.
- Strength: strong for the regularity. My extrapolation is weak.

**Gap**

- I found no controlled study comparing atomic and compound card granularity for adults.
- A local audit of this deck found bundled cards no worse than clean ones (20.3% vs 22.4% Again+Hard). Ambiguous cues were worse (40.3%). Source: ~/learn-deprecated/docs/research/card-atomicity-audit.md. One learner, so a weak signal.

### 6. Retrieval practice, prequestions, and the order of explanation and question cards

**Classroom quizzing** (Yang, Luo, Vadillo, Yu & Shanks 2021)

- Type: meta-analysis of 222 studies, N = 48,478.
- "testing (quizzing) raises student academic achievement to a medium extent (g = 0.499)." Moderators include "provision of corrective feedback" and "test format consistency."
- Strength: strong. Mostly school and college classrooms.

**Other retrieval-practice reviews**

- Rowland 2014: "initial recall tests yielding larger testing benefits than recognition tests." Contested (Yang 2021 found no difference; Adesope 2017 favored multiple choice).
- Adesope, Trevisan & Sundararajan 2017: practice tests beat "restudying and all other comparison conditions." Table 1: fixed-effect g = 0.61, random-effects g = 0.70, vs restudy g = 0.51 ("arguably the most accurate indicator").
- Agarwal, Nunes & Blunt 2021: 50 classroom experiments, 57% showing medium or large benefits.
- Dunlosky et al. 2013: practice testing and distributed practice rated "high utility."

**Maths exception** (Murray, Horner & Göbel 2025)

- Spacing g = 0.28 across 27 studies.
- Testing vs restudy g = 0.18 across 7 studies; "the 95% confidence interval crossed zero."
- Strength: moderate. Small k.

**Prequestions**

- St. Hilaire, Chan & Ahn 2024 (preregistered): specific effect "g = 0.54, k = 97"; general effect "g = 0.04, k = 91." Adults g = 0.62 vs grade-school children g = 0.22. Studies with feedback during the pre-study phase were excluded.
- King-Shepard, Walker, Nokes-Malach, Carpenter & Fraundorf 2025 (multilevel meta-analysis): specific g = .66, non-prequestioned g = .01, and "conditions that provided feedback in addition to the prequestions led to better specific learning."
- Pan & Carpenter 2023: prequestions help "if there is an opportunity to study the correct answers afterwards."
- Strength: strong for the specific effect. The general effect is about zero.

**Delaying the first test** (Karpicke & Roediger 2007)

- "Delaying the first test improved long-term retention, regardless of how the repeated tests were spaced."
- Vocabulary pairs, students. Strength: moderate.

**Interpolated tests and test-potentiated new learning**

- Szpunar, Khan & Schacter 2013: interpolated tests in online lectures reduce mind wandering, encourage note-taking, improve learning, and reduce anxiety. 2 experiments.
- Chan, Meissner & Davis 2018: testing "reliably potentiates the future learning of new materials" (g = 0.44).
- Reanalysis by Boustani & Shanks 2022: "standard design yield weak evidence," "pre-testing yield a small but reliable effect," "interleaving designs yield weak evidence of a negative effect."
- Strength: contested.

**Generative vs retrieval tasks after study** (Roelle, Endres, Abel & Obergassel 2023)

- "There is probably no one optimal sequence."
- The one direct study slightly favored retrieval first, "though the effect sizes were very small."
- Strength: weak.

**Successive relearning** (Rawson & Dunlosky 2022)

- Practice "until it is performed correctly and then practicing it again until it is performed correctly during other spaced practice sessions."
- Strength: moderate to strong. College students.

**Spacing** (Cepeda et al. 2006)

- 839 assessments: "the ISI producing maximal retention increased as retention interval increased."
- Strength: strong.

**Interleaving** (Brunmair & Richter 2019; preprint PDF)

- Overall "Hedges' g = 0.42"; maths g = 0.34.
- "expository texts and tastes were ambiguous."
- "An advantage of blocking compared to interleaving was found for studies based on words (g = -0.39)."
- Strength: strong for confusable categories.

**Feedback** (Wisniewski, Zierer & Hattie 2020)

- d = 0.48 across 435 studies; "the impact is substantially influenced by the information content conveyed."
- Strength: moderate, given high heterogeneity.

**Adult field RCT of question-first cards** (Kerfoot et al. 2007)

- Medical students received weekly emailed questions, each "followed by the answer, teaching point summary and explanations."
- End-of-year scores improved, with "Cohen's effect sizes of 1.01 and 0.73" for the subgroups furthest from their rotation. 71% completed the final test.
- Strength: moderate. Single site.

### 7. Lesson and session length, attention, fatigue

**The 10-minute attention span** (Bradbury 2016, review)

- "the available primary data do not support the concept of a 10- to 15-min attention limit."
- The largest source of variation is "between teachers and not from the teaching format itself."

**Mind wandering over time** (Risko, Anderson, Sarwal, Engelhardt & Kingstone 2012)

- "in a lecture mind wandering increases with time on task and memory for the lecture material decreases."
- 2 experiments with recorded lectures. Strength: moderate.

**Video length and engagement** (Guo, Kim & Rubin 2014; extracted from the PDF)

- 6.9M edX sessions: "median engagement time is at most 6 minutes, regardless of total video length."
- Problem attempts after videos fell from 56% for the shortest length bucket to 31% for the longest.
- This measures engagement, not learning. Strength: moderate for engagement.

**Segmented videos** (Seidel 2024)

- Segmented videos gave higher learning gains (N = 22). Weak.

**Duolingo's shorter-lessons test** (Salvador 2024, company blog)

- "We tried out making lessons shorter in the hopes that learners might be motivated to do more lessons."
- "ultimately the shorter sessions hurt TSLW." TSLW (Time Spent Learning Well) is Duolingo's internal engagement metric, not a learning outcome.
- Company-run. Weak.

**Practitioner guidance on session length**

- Math Academy (practitioner, no data): sessions of 30 min, 6 days a week, rather than 90 min twice. Under "20 minutes or so", context switching dominates.
- Nielsen: daily review of "about 15 to 20 minutes" (summarizer).

### 8. Microlearning evidence for adults

**Health professions scoping review** (De Gagne et al. 2019)

- 17 studies; all used "maximum time spent less than 15 min."
- None of the 17 studies defined microlearning. Only 5 of 17 measured behavior, and "A formal assessment of methodological quality was not performed."

**Higher-education meta-analysis** (Senadheera et al. 2024; full PDF read)

- 5 studies pooled, 2 of them RCTs. Mean difference 12.6 points (95% CI 1.2–23.9), n = 344 vs 310.
- Weak.

**Higher-education meta-analysis** (Jainuri et al. 2025)

- 42 studies, N = 15,673, "standardized mean difference = 0,74"; I² = 71%.
- Its "retention" is an odds ratio and probably means course retention, not memory.
- Low-tier journal. Weak.

**Medical education** (2025 ResearchGate preprint, SMD 0.90, I² = 82%)

- Not verified.

**Verdict:** microlearning trials confound unit size with retrieval, feedback, spacing and mobile delivery. They don't isolate "small units."

### 9. The mnemonic medium (Quantum Country, Orbit)

**Matuschak & Nielsen 2019** (named practitioners; summarizer)

- The essay contains "112 questions." Six reviews of every card take about 95 minutes, against about 4 hours of reading.
- Demonstrated retention is about 54 days after 6 repetitions.
- "195 users had demonstrated one full month of retention on at least 80% of cards."
- An informal delayed-review test with 25 vs 16 users: accuracy fell from 91% to 87% with delayed review; normal review rose from 89% to 96%.
- The authors' caveat: "These are preliminary results, and need more investigation."

**Matuschak working notes**

- Retention data are "correlative."
- Samples are restricted to readers "who answered 80%+ of QCVC questions in the essay before their first review session."
- He raises survivorship and selection as open questions.

**Orbit** is described in its README as "first and foremost a research vehicle."

Strength: weak (correlational, self-selected). There is no peer-reviewed RCT that I could find.

### 10. Products: how lessons are structured and what evidence exists

| Product                                                              | Lesson structure (source)                                                                                                                                                                                                                                                                                                                                                                           | Evidence behind structure                                                                                                                                                                                                                                                                                                   |
| -------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Math Academy                                                         | A "knowledge point" (KP) is "a worked example, followed by 2-5 practice questions"; a lesson has 3–4 KPs ordered "most basic idea" first. Question count adapts; the lesson halts after too many errors. Failing a lesson twice at the same KP triggers "remedial reviews on the key prerequisites." Reviews are interleaved. 1 XP ≈ 1 focused minute [Skycak, _Math Academy Way_; mathacademy.com] | Cites CLT and worked-example research. No published RCT of the product found. Practitioner.                                                                                                                                                                                                                                 |
| Brilliant                                                            | "asks a question before presenting a procedure"; each section "begins with the simplest useful case"; "guided discovery is not the same as leaving someone to guess" [brilliant.org]                                                                                                                                                                                                                | Cites general studies (Freeman 2014 and others). No product study.                                                                                                                                                                                                                                                          |
| Duolingo                                                             | Lessons are "bite-sized" and "take just a few minutes"; mainly implicit pattern-noticing, simple to complex. Birdbrain predicts correctness so the session generator can pick exercises at "the edge of their abilities" [Duolingo blog; IEEE Spectrum]                                                                                                                                             | Birdbrain A/B tests raised engagement and learning, with no numbers published. HLR (half-life regression, Duolingo's spaced-repetition model) improved daily engagement by 12% [Settles & Meeder 2016]. Reading/listening outcomes come from a single group of n = 225 with no control group [Jiang 2021]. All company-run. |
| Khan Academy                                                         | Mastery levels: Familiar (70–99%), Proficient (100%), Mastered (via mixed assessment) [help centre, via secondary]                                                                                                                                                                                                                                                                                  | Quasi-experimental study of ~200K students: 0.031 SD at 11 min/week, a projected "≈0.085 SD at the recommended 30 min per week" [Eames et al. 2026]. Khan's blog states 0.09–0.18 SD for the same paper, which does not match the abstract.                                                                                 |
| ChatGPT study mode (Jul 2025)                                        | Built from "custom system instructions"; "Socratic questioning, hints, and self-reflection prompts"; "easy-to-follow sections"; "Quizzes and open-ended questions" [Campus Technology quoting OpenAI]                                                                                                                                                                                               | None published.                                                                                                                                                                                                                                                                                                             |
| Claude learning mode (Apr 2025 education launch; Aug 2025 all users) | Guides reasoning with questions instead of giving answers. Claude Code's Learning output style leaves `TODO(human)` code for the learner [Anthropic; Claude Code docs]                                                                                                                                                                                                                              | None published.                                                                                                                                                                                                                                                                                                             |
| Microsoft 365 Copilot Study and Learn (preview Nov 2025)             | "flashcards, matching, fill-in-the-blank, or quizzes"; "grounded in learning science" [Microsoft Education blog]                                                                                                                                                                                                                                                                                    | None published. I found no GitHub Copilot learning feature documentation.                                                                                                                                                                                                                                                   |
| Google LearnLM                                                       | "pedagogical instruction following"; expert raters preferred it by +31% over GPT-4o, +11% over Claude 3.5 Sonnet and +13% over Gemini 1.5 Pro [LearnLM 2024–25]                                                                                                                                                                                                                                     | Expert preference ratings, not learning outcomes. The authors call role-play experts "imperfect proxies."                                                                                                                                                                                                                   |
| Google Learn Your Way                                                | Rewritten text with section quizzes of "5-10 multiple-choice questions," embedded questions, mind maps and narrated slides [arXiv 2509.13348]                                                                                                                                                                                                                                                       | RCT, N = 60, ages 15–18: immediate p = .03, 3-day p = .03; "11 percentage points higher" on recall [Google blog]. Google-run; tests a bundle of features.                                                                                                                                                                   |
| AI tutor, Harvard physics                                            | Tutor set up to "guide students sequentially through each part of each problem in the lesson"; pre-written step-by-step solutions; self-paced [Kestin 2025]                                                                                                                                                                                                                                         | Crossover RCT, N = 194: effect 0.63 SD from regression, 0.73–1.3 SD from quantile regression. One course; first exposure to the material.                                                                                                                                                                                   |
| Unguarded vs guarded GPT-4                                           | Two tutors, "GPT Base" and "GPT Tutor" [Bastani 2025]                                                                                                                                                                                                                                                                                                                                               | Field experiment, about 1,000 high-school students. Once access was removed, "GPT Base" users scored 17% lower than students who never had access; the guarded "GPT Tutor" largely avoided this.                                                                                                                            |

**LLM-generated questions** (Matuschak working note; practitioner, brief experiments)

- LLM-written prompts "reinforce the surface—what is said, rather than what it means or why it matters."
- With a textbook definition as input, the model produced term-to-definition and definition-to-term questions ("The LLM will generate questions about the _term_").

## Disagreements and open questions

1. **Does segmenting help novices or experts more?** Rey 2019 found high-prior-knowledge learners "benefitted more" on retention. Sweller 2019 and Mayer 2017 say segmenting is stronger for low-knowledge learners. Unresolved.
2. **Self-explanation prompts.** In maths worked examples they had a negative effect [Barbieri 2023]. In general they show g = .55 [Bisra 2018]. Sweller 2019 says they help only if total load stays within capacity.
3. **Quizzing as a boost for the next new material.** Chan 2018 reports g = 0.44. After bias correction this is weak evidence, except in pretesting designs [Boustani & Shanks 2022].
4. **Testing in maths.** g = 0.18, and the confidence interval crosses zero [Murray 2025]. Compare g ≈ 0.5 in general classrooms [Yang 2021].
5. **Concreteness fading.** Supported in early maths [Fyfe 2014]; null results and an equivalence result in physics [Kokkonen 2021; Lichtenberger 2024].
6. **Mayer's medians vs independent meta-analyses.** Mayer reports segmenting d = 0.70; Rey 2019 reports "small to medium."
7. **Target success rate.** Rosenshine's ~80% is correlational K-12 evidence. Wilson's 85% comes from binary-classifier models. Koedinger finds ~65% initial accuracy after instruction is normal. No study tests a target success rate for adult card lessons.
8. **Lesson length.** Guo found shorter videos are more engaging. Duolingo found shorter lessons hurt its engagement metric. No study measures learning against lesson length for card lessons.
9. **Order of practice after study.** Whether generative or retrieval tasks should come first is undecided [Roelle 2023]. Rosenshine and Math Academy put practice right after each example. Karpicke & Roediger favor delaying the first test. These fit together if the immediate question is a quick check for understanding and the counted retrieval comes later.
10. **Mnemonic medium.** Whether its review sessions cause the retention seen is untested; the data are correlational and self-selected.

**Competing explanations for why atomic-card lessons feel effective.** I considered four:

- (a) The testing effect: well supported.
- (b) Lower cognitive load from segmenting: supported, but the size depends on prior knowledge.
- (c) Inflated success from questions asked right after the answer was shown: plausible. Karpicke & Roediger show immediate tests flatter short-term performance.
- (d) Motivation from tracking right and wrong answers: untested here. Yang 2021 lists motivation as one mechanism.

None of these can be excluded. They predict different results only on a delayed test.

**Corrections to earlier unverified notes**

- `~/learn-deprecated/docs/research/education-research.md` §1:
  - The ~80% figure is real, but Rosenshine says it "appears to be about 80 percent," based on correlational K-12 data.
  - The note's claim that above 80% "nothing is being learned" is not in the source.
- Same file, §2: "feedback is the active ingredient" in pretesting is overstated.
  - The preregistered meta-analysis excluded feedback conditions and still found g = 0.54 [St. Hilaire 2024].
  - Feedback makes the effect larger [King-Shepard 2025]. The requirement is that the answer is encountered later, by study or by feedback.
  - The g ≈ .66 figure is confirmed.
- Same file, §3: "10-card cap … independently supported (working-memory limits; interleaving)" is not supported.
  - Cowan's limit is about items held at the same time, not cards per session.
  - Interleaving loses to blocking for words (g = −0.39) [Brunmair & Richter 2019].
- Same file: "Karpicke 2025: benefit collapses when retrieval success very low." I did not verify this.
- `~/wiki/research-learning-backlog-survey.md` §7:
  - "retrieval practice meta-analyses … g = 0.50–0.61" fits Yang 2021 (g = 0.499). It is cited to an lscp.net PDF that is a spacing meta-analysis, so the citation does not match the claim.
  - Its maths figures (spacing 0.28, testing 0.18) are confirmed [Murray 2025].
- `~/wiki/unlearning.md`: not relevant to this topic; not checked.

## Implications for a single-user card-lesson app

Each item below is tied to findings above. They describe what the evidence supports, not a design.

1. **Every question card is a recall question with the reference answer shown afterwards.** Retrieval with feedback is the strongest effect found [Yang 2021; Rowland 2014; Wisniewski 2020]. Recall over recognition is contested (Yang 2021 found no difference), so recall is the default for core ideas, not a rule.
2. **Don't put an idea's only question directly after its explanation card.**
   - A same-screen comprehension check is fine.
   - The scored retrieval should come after other cards, for example a question block at the end of the lesson [Karpicke & Roediger 2007; Rosenshine 2012].
   - Immediate correct answers overstate learning, so don't treat them as mastery.
3. **Consider opening with 1–3 prequestions on the ideas that matter most, then make sure the explanation answers them.**
   - Only the asked items benefit, so the prequestions must match the core targets [St. Hilaire 2024; King-Shepard 2025].
   - Adults showed larger effects (g = 0.62).
4. **Order cards so that terms and component parts come first and a synthesis card comes last.**
   - Pre-training [Mayer 2002; Mayer 2017].
   - Isolated-then-interacting elements [Sweller 2019].
   - The synthesis card is where the relationships between the pieces get taught and tested. Without it, atomic cards leave the high-interactivity part untaught.
5. **Use the right/wrong log to adapt, and bias toward giving help.**
   - Compress or skip explanation cards only after correct answers on that idea. Withholding help from experts gains less than giving help to novices costs [Tetzlaff 2025].
   - The owner is an expert in software and a novice elsewhere, so how much to scaffold should depend on the topic.
6. **Treat failures as signals about the card or the prerequisites, not just the learner.**
   - Math Academy adds questions after errors, halts after too many, and remediates prerequisites after two failures at the same step [Skycak].
   - Locally, ambiguous cues were the failing card shape (40% Again+Hard) [local audit].
7. **For procedural or code content, use worked examples.**
   - Give a correct example first, then faded steps, then independent problems [Barbieri 2023; Renkl & Atkinson 2003].
   - Don't automatically add self-explanation prompts to every example [Barbieri 2023].
8. **Keep cards coherent.**
   - No "fun fact" or decorative cards [Sundararajan & Adesope 2020].
   - Highlight the one key term per card [Alpizar 2020].
9. **Lesson length is a judgement call; no study gives a number.**
   - A defensible start is something finishable in one sitting: Math Academy's 3–4 example-plus-practice units per lesson, with 2–5 questions each [Skycak].
   - Don't shrink lessons in the belief that attention collapses at 10 minutes [Bradbury 2016]. Duolingo's shorter-lesson test hurt its engagement metric.
   - Interspersed questions are the documented counter to mind wandering over time [Szpunar 2013; Risko 2012].
10. **The lesson is only the first exposure; mastery comes from spaced relearning.**
    - About 2.5% accuracy gain per opportunity means several more retrievals are needed [Koedinger 2023; Rawson & Dunlosky 2022; Kerfoot 2007].
11. **Interleave ideas across lessons only where they are confusable.** Interleaving helps for confusable categories, not words or vocabulary-like content [Brunmair & Richter 2019].
12. **Constrain the LLM generator explicitly.**
    - Ask for angles beyond definitions: example, application, contrast, purpose [Matuschak note].
    - Generate from a reference solution and deliver one part at a time [Kestin 2025].
    - Don't let the in-lesson tutor hand over answers [Bastani 2025].
13. **Measure success on delayed reviews (FSRS outcomes), not in-lesson accuracy.** The local review log is the only evidence about this learner. Every product's published evidence covers bundles of features, not the card structure.

## Gaps and uncertainties

- **Numbers I could not reach:**
  - Rey 2019 segmenting effect sizes (paywalled).
  - Sundararajan & Adesope 2020 pooled g (secondary only).
  - Schneider 2018 signaling numbers (secondary).
  - Luiten 1980 magnitude.
  - Pollock 2002's original abstract (I used Sweller 2019's account and a search snippet).
- **Pages blocked (403):** OpenAI's study mode page (secondary used), the OpenAI and Khan help centers, ScienceDirect pages.
- **Nothing found:**
  - GitHub Copilot learning or study feature documentation.
  - Any peer-reviewed RCT of Math Academy, Brilliant or the mnemonic medium.
  - Any controlled study of card granularity, cards per lesson, or lesson length on learning for adult self-study.
- **Verification limits:**
  - Quotes marked (summarizer) passed through a fetch tool that rewrites pages.
  - Verbatim text comes from OpenAlex abstracts and from PDFs I extracted myself: Rosenshine, Math Academy Way, Guo, Boustani & Shanks, Brunmair & Richter, Senadheera.
- **Populations:** most of the cognitive-load and multimedia evidence is from students in short lab sessions with immediate tests. Adult self-study evidence is thin: Kerfoot (medical students), Koedinger (some college), St. Hilaire's adult subgroup.

## References

1. Rey, G. D., Beege, M., Nebel, S., Wirzberger, M., Schmitt, T. H., & Schneider, S. (2019). A meta-analysis of the segmenting effect. _Educational Psychology Review_, 31, 389–419. https://doi.org/10.1007/s10648-018-9456-4
2. Mayer, R. E. (2017). Using multimedia for e-learning. _Journal of Computer Assisted Learning_, 33. https://doi.org/10.1111/jcal.12197
3. Mayer, R. E. (2024). The past, present, and future of the cognitive theory of multimedia learning. _Educational Psychology Review_. https://doi.org/10.1007/s10648-023-09842-1
4. Mayer, R. E., Mathias, A., & Wetzell, K. (2002). Fostering understanding of multimedia messages through pre-training. _JEP: Applied_, 8(3), 147. https://doi.org/10.1037/1076-898X.8.3.147
5. Mayer, R. E., & Chandler, P. (2001). When learning is just a click away. _Journal of Educational Psychology_, 93(2), 390. https://doi.org/10.1037/0022-0663.93.2.390
6. Sweller, J., van Merriënboer, J. J. G., & Paas, F. (2019). Cognitive architecture and instructional design: 20 years later. _Educational Psychology Review_, 31, 261–292. https://doi.org/10.1007/s10648-019-09465-5
7. Pollock, E., Chandler, P., & Sweller, J. (2002). Assimilating complex information. _Learning and Instruction_, 12(1), 61–86. https://doi.org/10.1016/S0959-4752(01)00016-0
8. Kalyuga, S., Ayres, P., Chandler, P., & Sweller, J. (2003). The expertise reversal effect. _Educational Psychologist_, 38(1). https://doi.org/10.1207/S15326985EP3801_4
9. Tetzlaff, L., Simonsmeier, B., Peters, T., & Brod, G. (2025). A cornerstone of adaptivity: A meta-analysis of the expertise reversal effect. _Learning and Instruction_, 98, 102142. https://doi.org/10.1016/j.learninstruc.2025.102142
10. Kirschner, P. A., Sweller, J., & Clark, R. E. (2006). Why minimal guidance during instruction does not work. _Educational Psychologist_, 41(2). https://doi.org/10.1207/s15326985ep4102_1
11. Cowan, N. (2001). The magical number 4 in short-term memory. _Behavioral and Brain Sciences_, 24. https://doi.org/10.1017/S0140525X01003922
12. Barbieri, C. A., Miller-Cotto, D., Clerjuste, S. N., & Chawla, K. (2023). A meta-analysis of the worked examples effect on mathematics performance. _Educational Psychology Review_. https://doi.org/10.1007/s10648-023-09745-1
13. Renkl, A., & Atkinson, R. K. (2003). Structuring the transition from example study to problem solving. _Educational Psychologist_, 38(1). https://doi.org/10.1207/S15326985EP3801_3
14. Bisra, K., Liu, Q., Nesbit, J. C., Salimi, F., & Winne, P. H. (2018). Inducing self-explanation: A meta-analysis. _Educational Psychology Review_, 30, 703–725. https://doi.org/10.1007/s10648-018-9434-x
15. Alpizar, D., Adesope, O. O., & Wong, R. M. (2020). A meta-analysis of signaling principle in multimedia learning environments. _ETR&D_. https://doi.org/10.1007/s11423-020-09748-7
16. Schneider, S., Beege, M., Nebel, S., & Rey, G. D. (2018). A meta-analysis of how signaling affects learning with media. _Educational Research Review_, 23, 1–24. https://doi.org/10.1016/j.edurev.2017.11.001
17. Sundararajan, N., & Adesope, O. (2020). Keep it coherent: A meta-analysis of the seductive details effect. _Educational Psychology Review_, 32, 707–734. https://doi.org/10.1007/s10648-020-09522-4
18. Fyfe, E. R., McNeil, N. M., Son, J. Y., & Goldstone, R. L. (2014). Concreteness fading in mathematics and science instruction. _Educational Psychology Review_. https://doi.org/10.1007/s10648-014-9249-3
19. Kokkonen, T., Lichtenberger, A., & Schalk, L. (2021). Concreteness fading in learning secondary school physics concepts. _Learning and Instruction_. https://doi.org/10.1016/j.learninstruc.2021.101524
20. Lichtenberger, A., Kokkonen, T., & Schalk, L. (2024). Learning with multiple external representations in physics: Concreteness fading versus simultaneous presentation. _JRST_. https://doi.org/10.1002/tea.21947
21. Kokkonen, T., & Schalk, L. (2020). One instructional sequence fits all? _Educational Psychology Review_. https://doi.org/10.1007/s10648-020-09581-7
22. Luiten, J., Ames, W., & Ackerson, G. (1980). A meta-analysis of the effects of advance organizers on learning and retention. _AERJ_, 17(2). https://doi.org/10.3102/00028312017002211
23. Rosenshine, B. (2012). Principles of instruction. _American Educator_. https://www.aft.org/sites/default/files/Rosenshine.pdf
24. Wilson, R. C., Shenhav, A., Straccia, M., & Cohen, J. D. (2019). The eighty five percent rule for optimal learning. _Nature Communications_. https://doi.org/10.1038/s41467-019-12552-4
25. Koedinger, K. R., Corbett, A. T., & Perfetti, C. (2012). The Knowledge-Learning-Instruction framework. _Cognitive Science_. https://doi.org/10.1111/j.1551-6709.2012.01245.x
26. Koedinger, K. R., Carvalho, P. F., Liu, R., & McLaughlin, E. A. (2023). An astonishing regularity in student learning rate. _PNAS_. https://doi.org/10.1073/pnas.2221311120
27. Yang, C., Luo, L., Vadillo, M. A., Yu, R., & Shanks, D. R. (2021). Testing (quizzing) boosts classroom learning. _Psychological Bulletin_. https://doi.org/10.1037/bul0000309
28. Rowland, C. A. (2014). The effect of testing versus restudy on retention. _Psychological Bulletin_. https://doi.org/10.1037/a0037559
29. Adesope, O. O., Trevisan, D. A., & Sundararajan, N. (2017). Rethinking the use of tests. _Review of Educational Research_, 87(3). https://doi.org/10.3102/0034654316689306
30. Agarwal, P. K., Nunes, L. D., & Blunt, J. R. (2021). Retrieval practice consistently benefits student learning. _Educational Psychology Review_. https://doi.org/10.1007/s10648-021-09595-9
31. Dunlosky, J., et al. (2013). Improving students' learning with effective learning techniques. _Psychological Science in the Public Interest_. https://doi.org/10.1177/1529100612453266
32. Murray, E., Horner, A. J., & Göbel, S. M. (2025). A meta-analytic review of the effectiveness of spacing and retrieval practice for mathematics learning. _Educational Psychology Review_, 37, 75. https://doi.org/10.1007/s10648-025-10035-1
33. Pan, S. C., & Carpenter, S. K. (2023). Prequestioning and pretesting effects. _Educational Psychology Review_. https://doi.org/10.1007/s10648-023-09814-5
34. St. Hilaire, K. J., Chan, J. C. K., & Ahn, D. (2024). Guessing as a learning intervention: A meta-analytic review of the prequestion effect. _Psychonomic Bulletin & Review_, 31, 411–441. https://doi.org/10.3758/s13423-023-02353-8
35. King-Shepard, Q., Walker, J., Nokes-Malach, T. J., Carpenter, S. K., & Fraundorf, S. H. (2025). The effect of prequestions on learning: A multilevel meta-analysis. _Educational Psychology Review_. https://doi.org/10.1007/s10648-025-10075-7
36. Karpicke, J. D., & Roediger, H. L. (2007). Expanding retrieval practice promotes short-term retention, but equally spaced retrieval enhances long-term retention. _JEP: LMC_, 33(4), 704. https://doi.org/10.1037/0278-7393.33.4.704
37. Szpunar, K. K., Khan, N. Y., & Schacter, D. L. (2013). Interpolated memory tests reduce mind wandering and improve learning of online lectures. _PNAS_. https://doi.org/10.1073/pnas.1221764110
38. Chan, J. C. K., Meissner, C. A., & Davis, S. D. (2018). Retrieval potentiates new learning. _Psychological Bulletin_. https://doi.org/10.1037/bul0000166
39. Boustani, S., & Shanks, D. R. (2022). Heterogeneity and publication bias in research on test-potentiated new learning. _Collabra: Psychology_, 8(1). https://doi.org/10.1525/collabra.31996
40. Yang, C., Potts, R., & Shanks, D. R. (2018). Enhancing learning and retrieval of new information: A review of the forward testing effect. _npj Science of Learning_. https://doi.org/10.1038/s41539-018-0024-y
41. Roelle, J., Endres, T., Abel, R., & Obergassel, N. (2023). Happy together? Retrieval practice and generative learning. _Educational Psychology Review_. https://doi.org/10.1007/s10648-023-09810-9
42. Rawson, K. A., & Dunlosky, J. (2022). Successive relearning. _Current Directions in Psychological Science_. https://doi.org/10.1177/09637214221100484
43. Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. (2006). Distributed practice in verbal recall tasks. _Psychological Bulletin_. https://doi.org/10.1037/0033-2909.132.3.354
44. Brunmair, M., & Richter, T. (2019). Similarity matters: A meta-analysis of interleaved learning and its moderators. _Psychological Bulletin_. https://doi.org/10.1037/bul0000209 (preprint: https://www.psychologie.uni-wuerzburg.de/fileadmin/06020400/2019/Brunmair_Richter_in_press__2019_META-ANALYSIS_OF_INTERLEAVED_LEARNING.pdf)
45. Wisniewski, B., Zierer, K., & Hattie, J. (2020). The power of feedback revisited. _Frontiers in Psychology_. https://doi.org/10.3389/fpsyg.2019.03087
46. Kerfoot, B. P., et al. (2007). Spaced education improves the retention of clinical knowledge by medical students: A randomised controlled trial. _Medical Education_. https://doi.org/10.1111/j.1365-2929.2006.02644.x
47. Bradbury, N. A. (2016). Attention span during lectures: 8 seconds, 10 minutes, or more? _Advances in Physiology Education_. https://doi.org/10.1152/advan.00109.2016
48. Risko, E. F., Anderson, N., Sarwal, A., Engelhardt, M., & Kingstone, A. (2012). Everyday attention: Variation in mind wandering and memory in a lecture. _Applied Cognitive Psychology_. https://doi.org/10.1002/acp.1814
49. Guo, P. J., Kim, J., & Rubin, R. (2014). How video production affects student engagement. _L@S '14_. https://doi.org/10.1145/2556325.2566239 (PDF: https://www.cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-video-production-and-engagement_LAS-2014.pdf)
50. Seidel, N. (2024). Short, long, and segmented learning videos. _Technology, Knowledge and Learning_. https://doi.org/10.1007/s10758-024-09745-2
51. De Gagne, J. C., et al. (2019). Microlearning in health professions education: Scoping review. _JMIR Medical Education_. https://pmc.ncbi.nlm.nih.gov/articles/PMC6683654/
52. Senadheera, V. V., et al. (2024). Impact of microlearning on academic performance of students in higher education: A systematic review and meta-analysis. _JMTR_, 9(1). https://doi.org/10.4038/jmtr.v9i1.2
53. Jainuri, M., Kamid, K., Syaiful, S., & Huda, N. (2025). Microlearning effectiveness in higher education: A systematic review and meta-analysis. _MATHEMA_, 7(2). https://publikasi.teknokrat.ac.id/index.php/jurnalmathema/article/view/517
54. Matuschak, A., & Nielsen, M. (2019). How can we develop transformative tools for thought? https://numinous.productions/ttft/
55. Matuschak, A. (2020). How to write good prompts. https://andymatuschak.org/prompts/
56. Matuschak, A. Working note: Quantum Country readers reliably develop detailed retention for embedded questions. https://notes.andymatuschak.org/z3kzMVAPanLdwuE4MQYt2ZW3p67Ce57ZVXjwZ
57. Matuschak, A. Working note: What is the causal impact of the mnemonic medium's review sessions on reader retention? https://notes.andymatuschak.org/zuCfBJSkm5BnqC1qw1bLH2
58. Matuschak, A. Working note: In prompt generation, LLMs lack prompt-writing patterns for complex conceptual material. https://notes.andymatuschak.org/zGkLPdiEs7Qohkesq7TNiBe
59. Orbit repository. https://github.com/andymatuschak/orbit
60. Nielsen, M. (2018). Augmenting long-term memory. http://augmentingcognition.com/ltm.html
61. Wozniak, P. (1999). Effective learning: Twenty rules of formulating knowledge. https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge
62. Skycak, J. _The Math Academy Way_ (working draft, updated 2026-08-13). https://www.justinmath.com/files/the-math-academy-way.pdf
63. Math Academy. How our AI works. https://www.mathacademy.com/how-our-ai-works
64. Brilliant. How Brilliant teaches math. https://brilliant.org/resources/choosing-brilliant/how-brilliant-teaches-math/
65. Duolingo. The Duolingo Method. https://blog.duolingo.com/duolingo-teaching-method
66. Duolingo. Learning how to help you learn: Introducing Birdbrain. https://blog.duolingo.com/learning-how-to-help-you-learn-introducing-birdbrain/ ; IEEE Spectrum, How Duolingo's AI learns what you need to learn. https://spectrum.ieee.org/duolingo
67. Salvador, R. (2024). Behind the metric: Time Spent Learning Well. Duolingo blog. https://blog.duolingo.com/time-spent-learning-well/
68. Settles, B., & Meeder, B. (2016). A trainable spaced repetition model for language learning. _ACL_. https://doi.org/10.18653/v1/P16-1174
69. Jiang, X., Rollinson, J., Plonsky, L., Gustafson, E., & Pająk, B. (2021). Evaluating the reading and listening outcomes of beginning-level Duolingo courses. _Foreign Language Annals_. https://doi.org/10.1111/flan.12600
70. Eames, T., Brunskill, E., Yamkovenko, B., Weatherholtz, K., & Oreopoulos, P. (2026). Computer-assisted learning in the real world: How Khan Academy influences student math learning. _PNAS_. https://doi.org/10.1073/pnas.2507708123 ; Khan Academy blog: https://blog.khanacademy.org/multiple-studies-show-khan-academy-drives-learning-gains-evidence-for-our-platforms-effectiveness
71. OpenAI study mode, as reported by Campus Technology (2025-07-30). https://campustechnology.com/articles/2025/07/30/new-chatgpt-study-mode-guides-students-through-questions.aspx (primary, blocked: https://openai.com/index/chatgpt-study-mode/)
72. Anthropic. Introducing Claude for Education. https://www.anthropic.com/news/introducing-claude-for-education ; Claude Code output styles: https://code.claude.com/docs/en/output-styles
73. Microsoft Education blog (2025-10-15). Designing Microsoft 365 Copilot to empower educators, students, and staff. https://www.microsoft.com/en-us/education/blog/?p=9636
74. LearnLM Team, Google (2024–2025). LearnLM: Improving Gemini for learning. https://arxiv.org/abs/2412.16429
75. LearnLM Team, Google (2025). Towards an AI-augmented textbook (Learn Your Way). https://arxiv.org/abs/2509.13348 ; Google blog, 2025-09-16: https://blog.google/outreach-initiatives/education/learn-your-way/
76. Kestin, G., Miller, K., Klales, A., Milbourne, T., & Ponti, G. (2025). AI tutoring outperforms in-class active learning. _Scientific Reports_. https://doi.org/10.1038/s41598-025-97652-6 (PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC12179260/)
77. Bastani, H., et al. (2025). Generative AI without guardrails can harm learning. _PNAS_. https://doi.org/10.1073/pnas.2422633122
78. Latimier, A., Peyre, H., & Ramus, F. (2021). A meta-analytic review of the benefit of spacing out retrieval practice episodes on retention. _Educational Psychology Review_, 33. https://doi.org/10.1007/s10648-020-09572-8
