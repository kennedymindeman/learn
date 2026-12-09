# What controlled evidence says about AI tutors and AI study tools (2023–2026)

Compiled 2026-10-17. Scope: what the research says, not app design. Evidence-strength labels: **strong** (preregistered or large RCT, or a replicated meta-analysis), **moderate** (single RCT, or one with design caveats), **weak** (small, lab-only, correlational, or not peer reviewed), **contested** (credible critique or conflicting replications). "COI" marks vendor-run or developer-run evaluations. Each finding carries **Confidence** (that the claim is true as stated) and **Relevance** (to a single-user LLM learning app). Quotes are verbatim from the primary abstract or PDF unless marked.

## Summary

1. **Answers during practice harm later unaided performance.** Guardrails remove the harm but rarely add learning. Unrestricted GPT-4 cut later exam scores by 17% in about 1,000 high-school students [R3]. A chat assistant cut quiz scores by 17% (d=0.74) in developers learning a new library [R30]. Copy-paste access reduced understanding [R14]. A hints-only tutor removed the harm, but its exam scores matched no-AI control, not better [R3, R7]. Confidence: high. Relevance: high.
2. **Make the learner attempt first, then explain.**
   - In a preregistered study (n=1,200), LLM explanations beat answer-only feedback, most of all when people tried the problem first [R13].
   - Problem-solving before instruction beats the reverse: g=0.36 across 53 studies [R55].
   - The developers who kept learning while using AI asked conceptual questions or read the generated code to understand it [R30].
   - "Lead-and-Reveal" was the best of seven code-engagement techniques: code is shown only after the learner states their reasoning [R32].
   - Confidence: medium-high. Relevance: high.
3. **Positive LLM-tutor trials share structure; open "access" does not help.**
   - The positive trials used curated solutions in the prompt, step-by-step scaffolding, and human orchestration [R1, R9, R4, R8, R5].
   - A course-integrated GPT-4o tutor in a 2,379-student university RCT lowered final grades by 0.37 SD [R10].
   - Offering GPT-4 in a 5,831-student coding MOOC cut exam participation by 4.3 points [R15].
   - Khanmigo's gains matched what quasi-experimental estimates predict for Khan Academy without AI; the design cannot isolate Khanmigo's own contribution [R6].
   - Confidence: medium. Relevance: high.
4. **Self-assessment and in-session success are bad signals.**
   - A guardrailed tutor raised practice grades by 127% while exam scores stayed about the same as control [R3, R44].
   - A "3-correct-in-a-row" mastery rule raised attainment by 28.7 points but not delayed recall [R7].
   - AI users overestimated their own scores by 4 points [R23].
   - Developers believed AI made them 20% faster while it made them 19% slower [R35].
   - Measure with unaided, delayed retrieval. Confidence: high. Relevance: high.
5. **Expect modest effects.** Well-built tutoring systems reach about 0.3–0.76 SD over conventional instruction [R38–R41, R46]. Human tutoring averages about 0.37 SD [R43]. Bloom's 2-sigma did not replicate, and about half of it was mastery testing and feedback [R42]. The headline ChatGPT meta-analysis (g=0.867) was retracted in April 2026 [R17, R18]. Confidence: high. Relevance: medium.
6. **Personalization with evidence:**
   - Adaptive review timing [R47–R49].
   - Right-level difficulty with mastery progression [R50–R52, R45].
   - Step-level feedback [R38].
   - Fading scaffolds as expertise grows [R54].
   - **Without support:** learning-styles matching [R53] and "personalized" chat with no structure [R10, R14].
   - Confidence: high on learning styles; medium on the rest. Relevance: high.
7. **Engagement, not tutor quality, is often the binding constraint.**
   - Students messaged Khanmigo in only 17% of exercise sessions where they had made an error [R6].
   - Only about 15% of students with access used the university tutor [R10].
   - Novelty interest in chatbot partners decays after the first task [R60].
   - Self-regulation nudges at scale raised early engagement but not completion [R58].
   - The evidence comes from students, not adult self-learners. Confidence: medium. Relevance: medium.
8. **Prior knowledge widens the gap.** High-prior-knowledge learners gained from LLM access while low-prior learners understood less [R14]. Stronger students gained more in Sierra Leone [R9] and Nigeria [R4]. Confidence: medium. Relevance: high (topics new to the user versus known ones).
9. **"Comprehension debt" has no controlled measurement.** The term comes from practitioners; the only research use is qualitative (20 interviews, 80 survey responses) [R36]. The closest measured result is the 17% quiz deficit in [R30]. Confidence: high that no measurement exists. Relevance: medium.
10. **Many positive results are vendor-run.** These include Google LearnLM (UK and Sierra Leone) [R8, R9, R16], GitHub Copilot [R34], Rising Academies' Rori [R11], and course designers evaluating their own tutor [R1]. OpenAI's study mode has no published controlled outcome I could access [R19]. Confidence: high. Relevance: medium.

## Findings by subtopic

### 1. Randomized and quasi-experimental studies of LLM tutors and study aids, 2023–2026

| Study | Design / population / n / duration | What the tool did | Result | Strength / COI |
|---|---|---|---|---|
| Kestin et al. 2025 [R1] | Crossover RCT. Harvard intro physics for life-science students. 194 eligible (N=142 AI, 174 in-class for post-tests). Two single lessons, about 1 hour each. | GPT-4 "PS2 Pal". System prompt for active learning, cognitive load and growth mindset. Walks students sequentially through each problem part. **Pre-written step-by-step solutions in the prompt.** | Median post-test 4.5 vs 3.5. Regression effect 0.63 SD (authors: "an underestimation due to ceiling effect"); quantile regression 0.73–1.3 SD. Median time 49 vs 60 min. Engagement 4.1 vs 3.6 out of 5. **Immediate post-test only.** | Moderate, **contested magnitude**. A re-analysis of the shared data gets a 16–30% higher post-test, not "over double". Only 63% of students did both conditions [R2]. Authors built the tool and taught the course. |
| Bastani et al. 2025, PNAS [R3] | Field RCT. Nearly 1,000 high-school math students in Turkey. Several practice sessions plus unassisted exams. | GPT Base (ChatGPT-like) vs GPT Tutor (teacher input; "designed to guide students with hints rather than directly giving answers" [R44]) vs no AI. | Practice: +48% (Base), +127% (Tutor). Exam: Base −17%; Tutor "about the same" as control [R44]. | **Strong** for the harm finding. Academic authors. |
| De Simone et al. 2025, World Bank [R4] | RCT by lottery. Edo State, Nigeria. 1,328 randomized (657/671); analytic sample 759 (422/337), with differential attrition handled by Lee bounds. 6 weeks after school, 2×/week. | Microsoft Copilot (GPT-4) with teacher-led sessions and starter prompts. | 0.31 SD on a composite (English plus AI knowledge plus digital skills). **0.23 SD on English**, the main outcome. About $48 per pupil. | Moderate. **The control got no program at all, so extra instruction time is confounded with the tool.** The composite partly measures exposure to AI itself. The implementer is also the evaluator. |
| Wang et al. 2024, Tutor CoPilot [R5] | Preregistered RCT. 900 human tutors, 1,800 K-12 students. | LLM suggests expert-like moves **to the human tutor**. | +4 pp topic mastery; +9 pp for students of lower-rated tutors. Tutors were "less likely to give away the answer". About $20 per tutor per year. | Strong. Academic (Stanford). The AI assists a human, not the learner directly. |
| Oreopoulos & Low 2026, NBER w35620 (Khanmigo) [R6] | Two-year cluster RCT. 18 Tennessee middle schools, remedial math. | Khanmigo (2023 version) set to coach, not answer. | 0.06–0.08 SD per year (about 0.14 SD for a full year of active use). "These gains resemble those from Khan Academy practice without AI assistance." The median student messaged on about a third of practice days, and in only 17% of exercise sessions with a mistake. "The binding constraint appears to be engagement." | Strong for the assignment effect; cannot isolate Khanmigo's own contribution (no Khan-without-AI arm). Academic. The product has changed since [R61]. |
| Oreopoulos, Liut, Sungu & Low 2026, NBER w35621 / EdWP 26-1552 [R7] | Individually randomized 2×2 (AI vs computer-assisted learning only; mastery vs not). More than 6,000 middle-schoolers. One session, delayed test 1 week later. | Guard-railed tutor beside the exercise, "designed to avoid giving direct answers". | AI students attempted fewer questions but were more accurate after mistakes. Mastery rule: +28.7 pp three-in-a-row, "did not by itself improve delayed learning". Mastery×AI: +4.2 pp per practiced delayed item, "only marginally statistically significant". | Strong design, small effect. Academic. |
| LearnLM Team & Eedi 2025 [R8] | Exploratory RCT. 165 UK secondary students in 5 schools. Students randomized to static hints (91) or tutoring (74); within tutoring, sessions randomized to human tutor or LearnLM drafting under human supervision. | Fine-tuned Gemini drafts messages; human tutors approved 76.4% with zero or minimal edits. | Remediation: 93.0% LearnLM vs 91.2% human vs 65.4% static hint. Transfer: 66.2% vs 60.7% vs 56.2%. LearnLM minus human +5.5 pp, 95% CI [−1.4, +12.4]; posterior 93.6%. | Weak to moderate. **COI: Google and Eedi authors.** Session-level randomization; short-term platform outcomes. |
| Google DeepMind / Fab AI 2026, Sierra Leone [R9] | Preregistered (AEARCTR-0016651) cluster RCT. 48 classrooms, 1,763 grade 7–8 students, 8 weeks. | Gemini Guided Learning in pairs; teacher-planned objectives and starter prompts; whole-class consolidation. | **ITT +0.258 SD (p=0.029).** Treatment-on-the-treated at 12 hours: +0.380 SD. Effect grew by +0.195 SD per baseline SD. | Moderate-strong. **COI: Google-funded and Google-authored**, with external field partners (EducAid, Laterite, Oxford MeasurEd). Preprint. |
| Liu et al. 2026, EdWP 26-1598 [R10] | RCT across course sections. 2,379 undergraduates, 30 instructors, one semester (fall 2025). | GPT-4o course tutor using retrieval over the course's own materials; instructor picks "direct instruction" or "tutoring" mode (most kept the default direct mode). | **Final grades −0.27 to −0.37 SD.** Learning-management-system participation −0.90 SD. First-generation students lost about twice as much. Only about 15% of treated students ever used it. 73.8% of requests sought information, explanations or solutions; 0.7% sought feedback on their own work. | Moderate, **contested mechanism**. Treated non-users also scored lower. The analysis plan was registered after data collection. |
| Henkel et al. 2024, Rori [R11] | School-randomized. About 1,000 students, grades 3–9, Ghana. 8 months, 2×30 min per week. | WhatsApp math tutor. | Effect size 0.37 on math growth. | Weak to moderate (11 schools). **COI: author from Rising Academies, Rori's developer.** First year only. |
| Pardos & Bhandari 2024 [R12] | 3-arm experiment. 274 Mechanical Turk adults, algebra and statistics, one session. | ChatGPT-generated hints vs human-authored hints vs none. | Gains 17% vs 11.62% vs 1.85%. ChatGPT vs human not separable (p=0.416). **ChatGPT hints "failed quality checks on 32% of problems"** before self-consistency filtering. | Weak to moderate (one session, crowd workers). |
| Kumar et al. 2023/24 [R13] | Preregistered experiment. About 1,200 adults, math. | Answer-only vs LLM explanation, crossed with attempting first or not. | "LLM-based explanations positively impacted learning relative to seeing only correct answers." The largest benefit came from attempting first. Explanations with errors still helped, but less. | Moderate. Microsoft Research authors. |
| Lehmann et al. 2024 [R14] | Two preregistered lab experiments (n=107, n=69) plus a field study (n=113). Novice Python learners. | Unrestricted ChatGPT. | "we find no effect of LLMs on overall learning outcomes." Copy-paste lowered understanding (−1.407, p=0.009, exploratory). High-prior learners gained; low-prior learners understood less. | Moderate. The heterogeneity results are exploratory. |
| Nie et al. 2024, Code in Place [R15] | RCT. 5,831 MOOC students from 146 countries. | GPT-4 chat prompted to withhold direct solutions. | ITT exam participation −4.3 pp [−6.9, −1.7]. The adopter effect on exam score (effect size 0.23–0.40) is not significant after multiple-testing correction. | Moderate. |
| LearnLM technical report 2024 [R16] | Expert preference ratings, **no learning outcomes**. | Pedagogy fine-tune of Gemini. | Experts preferred it by +31% over GPT-4o and +11% over Claude 3.5 Sonnet. | Weak as learning evidence. COI: Google. |
| Anthropic Education Report 2025 [R20] | Descriptive. 574,740 student conversations (Clio). | — | "nearly half (~47%) of student-AI conversations were Direct—that is, seeking answers or content with minimal engagement". Measures usage, not outcomes. | Weak as outcome evidence. COI: Anthropic. |
| OpenAI 2026 [R19] | Blog post (not accessible; search snippet only). | Study mode. | Reports "promising gains in student performance" with no sample, design or effect size I could find. | Unverified. COI: OpenAI. |

**Meta-analyses of ChatGPT studies are unreliable.**
- Wang & Fan (2025, 51 studies; g=0.867 for learning performance) [R17] was **retracted on 22 April 2026** over "discrepancies in the meta-analysis" [R18].
- Deng et al. (2025, Computers & Education) [R21] was audited by Weidlich, Gašević, Drachsler & Kirschner [R22]. They found "only a small minority of studies satisfied all three non‑negotiable considerations." They also concluded: "Observed gains cannot, at this time, be confidently attributed to ChatGPT, and meta‐analytics effect sizes may over‐ or understate its benefits."
- Confidence: high that these pooled effects should not be used. Relevance: medium.

### 2. Cognitive offloading, overreliance, illusion of competence, and guardrails

**Answer access substitutes for the attempt.**
- Bastani [R3]: "Without guardrails, students attempt to use GPT-4 as a 'crutch' during practice problem sessions, and subsequently perform worse on their own." Strong. Confidence: high.
- Shen & Tamkin 2026 [R30], a randomized experiment with n=52 crowd-recruited Python developers learning the Trio library in about an hour. AI group −4.15 points on a 27-point quiz (d=0.738, p=0.01), with no significant speedup. In their words, "AI use impairs conceptual understanding, code reading, and debugging abilities". Moderate (one short task, small n). **COI note:** Anthropic authors, reporting a result against commercial interest.
- Lehmann [R14]: copy-paste reduces understanding while increasing volume. Moderate.

**Lower effort and shallower processing.**
- Stadler, Bannert & Sailer 2024 [R25]: an RCT with 91 university students using ChatGPT vs Google. "students using LLMs experienced significantly lower cognitive load. However, … these students demonstrated lower-quality reasoning and argumentation". Moderate.
- Melumad & Yun 2025 [R26]: seven experiments with n=10,462. Learners from LLM summaries produced advice "that is sparser, less original, and ultimately less likely to be adopted". This held even when web links were added. Moderate-strong; I could not read the effect sizes.
- Fan et al. 2024/25 [R24]: an RCT with 117 students (ChatGPT vs human expert vs analytics tools vs none). "ChatGPT group outperformed in the essay score improvement", but "their knowledge gain and transfer were not significantly different". No difference in intrinsic motivation. Moderate.
- Darvishi et al. 2024 [R27]: an RCT with 1,625 students. "students tended to rely on rather than learn from AI assistance". Moderate.
- Kosmyna et al. 2025, "Your Brain on ChatGPT" [R28]: an EEG preprint with 54 participants (18 in session 4). The LLM group showed the weakest connectivity and "struggled to accurately quote their own work". Weak (preprint, small, EEG interpretation debated).
- Gerlich 2025 [R29]: a survey of 666 people. Frequent AI use correlates negatively with critical thinking, mediated by offloading. Weak (correlational).
- Lee et al. CHI 2025 [R31]: a survey of 319 knowledge workers. "higher confidence in GenAI is associated with less critical thinking, while higher self-confidence is associated with more critical thinking." Weak (self-report).

**Illusion of competence and miscalibration.** This is the most consistent signal in the set.
- Fernandes et al. 2025 [R23], n=246 plus replication n=452: "participants overestimated their task performance by four points", and "higher AI literacy correlated with lower metacognitive accuracy". Moderate-strong.
- Bastani coverage: AI users were "overly optimistic about their learning capabilities" [R44].
- Prather et al. 2024 [R33], 21 novice programmers: struggling students "finished with an illusion of competence". Weak (qualitative) but convergent.
- Pre-LLM baselines point the same way:
  - Searching the internet makes people "mistake access to information for their own personal understanding" (9 experiments) [R56].
  - Students in active classrooms "learned more … but their perception of learning … was lower" [R57].
  - People "often have a faulty mental model of how they learn" [R59].
- METR 2025 [R35]: 16 experienced open-source developers, 246 tasks. Developers forecast −24% time, then estimated −20% afterwards; actual was +19%. The 2026 follow-up is self-described as "an unreliable signal" [R35b]. Productivity, not learning, but a clean perception gap.

**What guardrails change.**
- **Hints-only, no answers:** this removes the harm but does not reliably add learning.
  - Bastani's GPT Tutor matched control on the exam [R3, R7].
  - Khanmigo's coach mode gave about the gains that quasi-experimental estimates predict for Khan Academy without AI; that is a benchmark, not a trial arm [R6].
  - Code in Place's no-solutions prompt still reduced exam participation [R15].
  - Students who wanted answers simply stopped using hint-only tutors [R6, R61].
  - Confidence: medium-high.
- **Attempt-first:** see Summary 2 and [R13, R55, R32]. Productive failure: "Hedge's g 0.36 [95% CI 0.20; 0.51]". That effect reverses for young children and for domain-general skills [R55]. Confidence: medium-high.
- **Structured walkthrough after a mistake:** the AI improved next-attempt correctness but made recovery slower [R7]. In Kestin, sequential step guidance needed hard-coding because "a prompt alone did not reliably keep parts in order" (paraphrase of [R1]). Confidence: medium.
- **Engaged use patterns preserve learning even with full AI access.** In [R30], the three "Conceptual Inquiry", "Hybrid Code-Explanation" and "Generation-Then-Comprehension" patterns scored ≥65% on the quiz; delegation patterns scored below 40%. Weak (n=2–7 per pattern, not randomized).
- **"Gaming the system" predates LLMs.** In the Cognitive Tutor, "students who frequently game the system score substantially lower on a post-test" [R37]. Help abuse was a known failure mode long before LLMs.

**Worked examples are not "giving answers".**
- Studying worked examples beats solving problems for novices, g=0.48 in math [R62].
- In that meta-analysis, adding self-explanation prompts had a *negative* moderating effect (search-summary reading [R62]).
- The harm in [R3] comes from replacing the learner's own attempt on a practice item, not from seeing solutions before practice. Confidence: medium; this reconciles two literatures and is my inference.

### 3. Older baselines: intelligent tutoring systems and human tutoring

- **VanLehn 2011** [R38]: "the effect size of human tutoring was much lower: d = 0.79. Moreover, the effect size of intelligent tutoring systems was 0.76, so they are nearly as effective as human tutoring." The abstract states the prior belief of answer-based 0.3, ITS 1.0, human 2.0, and that "This review did not confirm these beliefs." Strong.
- **Kulik & Fletcher 2016** [R39]: 50 evaluations, median +0.66 SD. Results depended on "whether improvement was measured on locally developed or standardized tests". Studies with flawed implementations showed small effects. Strong, with a measurement caveat.
- **Ma et al. 2014** [R40]: 107 effect sizes, 14,321 participants. g=.42 vs teacher-led, .57 vs other computer instruction, .35 vs textbooks, −.11 (not significant) vs individual human tutoring. Strong.
- **Steenbergen-Hu & Cooper 2014** [R41]: college students, g=.32–.37. "effectiveness in earlier studies appeared to be significantly greater than that in more recent studies." Strong.
- **2025 US K-12 ITS meta-analysis** [R46]: 18 studies, 77 effect sizes, g=0.271. Effects lower in rural schools. Moderate (preprint).
- **Human tutoring.** Nickow, Oreopoulos & Quan 2020: pooled 0.37 SD across 96 studies [R43]. Von Hippel [R42] on Bloom:
  - Bloom's two dissertations were three-week studies on narrow end-of-unit tests.
  - Mastery learning alone gave about 1.1 SD, leaving about 0.9 SD for tutoring.
  - Cohen, Kulik & Kulik 1982: 0.84 on narrow tests vs 0.27 on broad ones.
  - "About one-third of a standard deviation seems to be the typical effect".
  - Strong.
- **Mastery learning** [R45]: 108 evaluations, positive, "stronger on the weaker students", but "self-paced mastery programs often reduce the completion rates". Strong (older).
- **Implication for LLM results:** effects measured on researcher-made, immediate tests run high, as with Kestin and Eedi. Effects on standardized or delayed tests run lower: Khanmigo 0.06–0.08 SD per year, Sierra Leone 0.26 SD.

### 4. Learning with AI-generated code

| Study | Population / n | Finding | Strength |
|---|---|---|---|
| Shen & Tamkin 2026 [R30] | 52 working Python developers, new library | −17% quiz (d=0.74), biggest drop in debugging; no significant speedup | Moderate |
| Lehmann et al. 2024 [R14] | University novices | No overall effect; copy-paste lowers understanding; gap widens by prior knowledge | Moderate |
| Kazemitabaar et al. CHI 2023 [R31b] | 69 novices aged 10–17, Codex | 1.15× completion and 1.8× scores while using it; one-week retention "slightly better" but not significant | Moderate |
| Kazemitabaar et al. 2024/25 [R32] | N=82 between-subjects + N=42 within-subjects | Lead-and-Reveal best; improved alignment of perceived and actual ability | Moderate (I read the abstract only) |
| Prather et al. ICER 2024 [R33] | 21 novices, eye-tracking | Metacognitive difficulties compounded; "illusion of competence" | Weak (qualitative) |
| Xue et al. ICSE-SEET 2024 [R63] | 48 CS1 students | No significant learning effect; heavy reliance on ChatGPT (secondary reading of results) | Weak |
| Jošt et al. 2024 [R34b] | 32 undergraduates, 10 weeks | LLM use for code generation and debugging negatively correlated with grades; explanation-seeking less so | Weak (correlational) |
| Nie et al. 2024 [R15] | 5,831 MOOC students | See section 1 | Moderate |
| Peng et al. 2023 [R34] | Developers, HTTP-server task | 55.8% faster with Copilot. Productivity, not learning. COI: GitHub/Microsoft | Moderate |
| METR 2025/26 [R35, R35b] | 16 experienced open-source developers | 19% slower; believed faster | Moderate; follow-up unreliable |

- **Comprehension debt.** The only research use I found is a qualitative study: "Comprehension debt accumulates as agent-generated code enters the system faster than developers can understand and review it" (20 interviews, 80 survey responses) [R36].
- No study measures it as a quantity over time. Shen & Tamkin's quiz deficit is the nearest controlled proxy.
- Confidence: high that it is unmeasured.

### 5. Personalization and adaptivity: evidence vs marketing

**Has evidence**
- **Adaptive review scheduling.**
  - Lindsey et al. 2014 [R47]: "personalized review yielded a 16.5% boost in course retention over … massed study and a 10.0% improvement over a one-size-fits-all strategy for spaced study". Semester-long, middle school. Moderate (one semester-long classroom study).
  - Settles & Meeder 2016 [R48]: half-life regression cut recall-prediction error "by 45%+" and "improve[d] Duolingo daily student engagement by 12%". COI: Duolingo.
  - Tabibian et al. 2019 [R49]: a natural experiment on Duolingo data. Moderate.
- **Teaching at the right level and mastery progression.**
  - Muralidharan et al. 2019 [R50], India, lottery: +0.37σ in math in 4.5 months; "much greater relative gains for academically-weaker students". Strong.
  - Banerjee et al. 2007 [R51]: computer-assisted learning +0.47 SD, "faded to about 0.10" a year later. Strong (and a warning about fade).
  - Pane et al. 2014 [R52]: Cognitive Tutor Algebra at scale; no effect in year 1, about +8 percentile points in year 2. Strong.
  - ASSISTments [R64]: a 2,850-student RCT with a significant gain. Strong.
- **Step-level feedback** [R38]. Feedback overall, d=0.48, "substantially influenced by the information content conveyed" [R65]. Strong.
- **Fading scaffolds with expertise** (expertise reversal) [R54]. Strong theory and lab base.
- **Interest-based context personalization.** Walkington 2013 [R66]: 145 ninth-graders, one unit; faster and more accurate, with transfer for struggling students. Moderate (small, one unit).

**Mostly marketing or unsupported**
- Learning-styles "meshing" [R53]. Strong negative.
- "Personalized AI tutor" as unstructured chat access: null to negative [R10, R14, R15].
- Claims that a short-run mastery threshold equals learning: "Reaching a short-run streak during practice is not the same as retaining the material one week later." [R7]
- Two-sigma claims [R42].
- Pedagogy fine-tunes evaluated only by expert preference [R16].

### 6. Motivation and engagement

The evidence comes almost entirely from students, not adult self-learners. Label it a weak signal for this use case.

- **Voluntary help-seeking is rare, even when the tutor is good.**
  - Khanmigo: "96 percent of students tried Khanmigo at least once", but most rarely used it [R6]. "Seeking help with one's own confusion remained a choice, and most students declined it most of the time" (author quote via [R61]).
  - Liu: about 15% uptake [R10].
  - Holt: about 4.7% used Khan Academy as recommended [R67].
- **Hint-only tutors lose answer-seekers** [R6, R61].
- **AI can displace other engagement.** LMS participation −0.90 SD [R10]; exam participation −4.3 pp [R15].
- **Single-session enthusiasm does not show durability.** Kestin found higher engagement (4.1 vs 3.6) in one lesson [R1]. Chatbot-partner interest dropped after the first task, a novelty effect, and did not predict course interest [R60] (pre-LLM; search-summary reading).
- **Effort feels like poor learning.** Students take "the increased cognitive effort associated with active learning … to signify poorer learning" [R57]. Guardrails that add effort may feel worse while working better.
- **Nudges at scale fade.** Across 250,000 students in 247 courses, "Self-regulation interventions raised student engagement in the first few weeks but not final completion rates" [R58].
- **Structured use drives uptake.** Teacher-scheduled lessons got high uptake in Sierra Leone (about 0.017 SD per hour of use) [R9]. Learner choice alone did not [R6, R10].
- No intrinsic-motivation difference between ChatGPT and other supports [R24].

## Disagreements and open questions

1. **Why did Kestin find large gains while Bastani's guardrailed tutor found none on the exam?** Competing explanations:
   - (a) Kestin baked expert-written solutions into the prompt and forced sequential steps.
   - (b) Kestin used an immediate post-test on one lesson (ceiling and novelty); Bastani used a later exam.
   - (c) College physics volunteers vs Turkish high-schoolers.
   - (d) The magnitude of [R1] is inflated by baseline handling [R2].
   
   None is ruled out. The NUMI trial [R7] partly supports (a) and (b): its structured tutor helped only a little on a delayed test. Confidence that the true Kestin effect is below "double": medium-high.
2. **Why was the university tutor harmful [R10]?** Candidates:
   - Tool use displaced study activities.
   - Signalling a permissive AI climate drove use of other tools. Treated non-users also scored lower, and 41% vs 11% reported instructor encouragement.
   - Survey selection.
   - Chance with 30 instructors.
   
   The authors cannot separate these. A causal reading of "tutor use harms" is not established; "deploying access harmed grades" is.
3. **LLM vs search vs answer-only.** LLMs look worse than search for depth [R25, R26] but better than answer-only feedback [R13]. The comparison condition decides the sign. Weidlich et al.'s media-vs-method critique [R22] applies to most studies here.
4. **Productive failure vs worked examples.** Both have meta-analytic support [R55, R62]. Which applies depends on prior knowledge and the type of skill [R54, R55]. No LLM-specific test settles this for adult experts.
5. **Vendor results vs independent results.** The largest positive effects come from vendor or developer evaluations [R8, R9, R11], while the most negative come from independent academics [R10, R3]. Sierra Leone is preregistered with external partners, which partly answers this.
6. **Population gap.** No RCT tests an LLM study tool for an experienced professional learning on their own over weeks with delayed tests. Shen & Tamkin [R30] is one hour long. METR [R35] measures productivity. Everything else covers K-12, undergraduates or crowd workers.
7. **Retention horizon.** Only [R7] (1 week), [R6] (two years, standardized tests) and [R31b] (1 week) measured anything delayed. Most LLM results are immediate.
8. **LLM error rates as a learning risk.** 32% of ChatGPT hints failed checks [R12], yet flawed explanations still helped in [R13]. The net cost of errors for a learner who cannot detect them is unknown.

### Earlier notes in `~/learn-deprecated/docs/research/` checked against sources

- `education-research.md` §5 says "recent RCTs of well-designed AI tutors … have shown large gains over active-learning lectures". **Partly wrong.**
  - The control in [R1] was in-class active learning, not lectures.
  - It was a single-lesson immediate post-test.
  - The "over double" magnitude is disputed by a re-analysis [R2].
  - Later RCTs are mixed to negative [R3, R6, R10].
- `contextual-re-explanation.md`: "Software that responded to each step came close to human tutors" is **confirmed** in substance (0.76 vs 0.79 [R38]). "Software that responded only to final answers did worse" is **unverified.** The abstract gives only the prior *belief* of 0.3 for answer-based systems. I could not access the full text with the measured answer-based figure.
- `contextual-re-explanation.md` cites Khanmigo's beside-the-exercise design. That is accurate as a product description, but in a two-year RCT the 2023 version's **gains matched what quasi-experimental estimates predict for Khan Academy without AI; the design cannot isolate Khanmigo's own contribution** [R6].
- `education-research.md` on Bloom's 2-sigma ("magnitude hasn't replicated") is **confirmed** [R42, R43].

## Implications for a single-user AI learning app

Each implication is tied to findings. I did not test any of these in an app.

1. **Require a recorded attempt before showing a generated explanation or answer.** Support: [R3, R13, R55, R32, R30]. On review cards this is already a pretest; extend it to lesson exercises and code questions.
2. **Grade and schedule on unaided, delayed recall.** Do not count in-session success, streaks, or "I get it" ratings as mastery. Support: [R3, R7, R23, R57].
3. **Add calibration checks.** Ask for a confidence prediction before the reveal and show the user predicted vs actual over time. Support: [R23, R32, R33]. Weak to moderate evidence that it helps, but strong evidence that the miscalibration exists.
4. **Ground generated lessons and answers in verified material.** Kestin pre-wrote solutions [R1]; ChatGPT hints failed checks on 32% of problems [R12]; sampling multiple answers and keeping the majority cut errors to 0–13% [R12].
5. **For code topics, use comprehension-forcing formats.** Examples: predict-the-output or trace, "explain this generated code before running it", and reveal code after the user states the approach. Support: [R30 patterns, R32]. Avoid copy-paste paths into practice answers [R14].
6. **Adapt scaffolding to prior knowledge.** Use worked examples first for brand-new topics [R62, R54]. Use problem-first or Socratic prompts where the user has a base [R55]. LLM help widens gaps for low-prior learners [R14].
7. **Spend personalization effort on the scheduler and difficulty targeting.** These have measured gains [R47–R52]. Use the user's own projects as problem contexts (modest support [R66]). Skip learning-style or persona personalization [R53].
8. **Do not rely on optional help-seeking.** Put the tutor at the moment of error, not behind a button. Help on error improved next attempts [R7]; optional help went unused [R6, R10]. Keep a fixed session cadence, since structure drove uptake in [R9] and nudges faded in [R58].
9. **Expect novelty decay and effort discomfort.** Track weekly use and delayed-recall accuracy rather than satisfaction [R57, R60].
10. **Set expectations at about 0.2–0.4 SD-equivalent improvement at best** [R39–R43, R9]. Verify with your own A/B comparisons on delayed recall (for example, attempt-first vs explanation-first on matched cards). Published results may not transfer to one experienced adult.

## References

- [R1] Kestin, Miller, Klales, Milbourne, Ponti (2025). AI tutoring outperforms in-class active learning. *Scientific Reports*. Crossover RCT. [PMC12179260](https://pmc.ncbi.nlm.nih.gov/articles/PMC12179260/) · [doi:10.1038/s41598-025-97652-6](https://doi.org/10.1038/s41598-025-97652-6)
- [R2] Ford, C. (2026). AI tutoring outperforms in-class active learning: a re-analysis. Blog, not peer reviewed. [clayford.net](https://www.clayford.net/posts/ai_tutoring_nature/)
- [R3] Bastani, Bastani, Sungu, Ge, Kabakcı, Mariman (2025). Generative AI without guardrails can harm learning. *PNAS* 122(26). Field RCT. [doi:10.1073/pnas.2422633122](https://doi.org/10.1073/pnas.2422633122) · [RePEc abstract](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html)
- [R4] De Simone et al. (2025). From Chalkboards to Chatbots. World Bank Policy Research WP 11125. RCT. [doi:10.1596/1813-9450-11125](https://doi.org/10.1596/1813-9450-11125) · [PDF](https://documents.worldbank.org/curated/en/099548105192529324/pdf/IDU-c09f40d8-9ff8-42dc-b315-591157499be7.pdf)
- [R5] Wang, Ribeiro, Robinson, Loeb, Demszky (2024). Tutor CoPilot. Preregistered RCT. [arXiv:2410.03017](https://arxiv.org/abs/2410.03017)
- [R6] Oreopoulos & Low (2026). One Click Away: AI Tutoring with Khanmigo in a Two-Year School Experiment. NBER w35620. Cluster RCT. [nber.org/papers/w35620](https://www.nber.org/papers/w35620)
- [R7] Oreopoulos, Liut, Sungu, Low (2026). Making AI Tutoring Productive. NBER w35621 / EdWorkingPaper 26-1552. RCT. [nber.org/papers/w35621](https://www.nber.org/papers/w35621) · [doi:10.26300/01qv-6c22](https://doi.org/10.26300/01qv-6c22)
- [R8] LearnLM Team, Google & Eedi (2025). AI tutoring can safely and effectively support students: an exploratory RCT in UK classrooms. [arXiv:2512.23633](https://arxiv.org/abs/2512.23633)
- [R9] Google DeepMind / Fab AI (2026). Teaching with Gemini: Guided Learning in Sierra Leone. Preregistered cluster RCT (AEARCTR-0016651). [Technical report PDF](https://storage.googleapis.com/deepmind-media/LearnLM/learnLM_sierraleone_may26.pdf) · [blog](https://deepmind.google/blog/measuring-the-impact-of-learning-with-ai-in-sierra-leone-and-beyond/)
- [R10] Liu, Sweet, Chen et al. (2026). The Effects of Course-Integrated AI Tutoring on Student Performance and Engagement: A Randomized University Trial. EdWorkingPaper 26-1598. [edworkingpapers.com/ai26-1598](https://edworkingpapers.com/ai26-1598)
- [R11] Henkel, Horne-Robinson, Kozhakhmetova, Lee (2024). Effective and Scalable Math Support: Rori in Ghana. [arXiv:2402.09809](https://arxiv.org/abs/2402.09809)
- [R12] Pardos & Bhandari (2024). ChatGPT-generated help produces learning gains equivalent to human tutor-authored help. *PLOS ONE*. [doi:10.1371/journal.pone.0304013](https://doi.org/10.1371/journal.pone.0304013)
- [R13] Kumar, Rothschild, Goldstein, Hofman (2023/2024). Math Education with Large Language Models: Peril or Promise? [SSRN 4641653](https://papers.ssrn.com/abstract=4641653)
- [R14] Lehmann, Cornelius, Sting (2024). AI Meets the Classroom: When Do LLMs Harm Learning? [arXiv:2409.09047](https://arxiv.org/abs/2409.09047)
- [R15] Nie et al. (2024). The GPT Surprise: offering LLM chat in a massive coding class reduced engagement but increased adopters' exam performance. [arXiv:2407.09975](https://arxiv.org/abs/2407.09975)
- [R16] LearnLM Team (2024). LearnLM: Improving Gemini for Learning. [arXiv:2412.16429](https://arxiv.org/abs/2412.16429)
- [R17] Wang & Fan (2025, **RETRACTED**). The effect of ChatGPT on students' learning performance… *Humanities and Social Sciences Communications*. [doi:10.1057/s41599-025-04787-y](https://doi.org/10.1057/s41599-025-04787-y)
- [R18] Retraction notice, *Humanities and Social Sciences Communications* (published 22 April 2026). [nature.com/articles/s41599-026-07310-z](https://www.nature.com/articles/s41599-026-07310-z) · Retraction coverage (2026). [Plagiarism Today](https://www.plagiarismtoday.com/2026/07/15/study-claiming-ai-helps-students-learn-retracted/) · [GovTech](https://www.govtech.com/education/nature-retracts-oft-cited-paper-on-positive-impact-of-chatgpt)
- [R19] OpenAI (2026). Understanding AI and learning outcomes. Not accessible (403). [openai.com](https://openai.com/index/understanding-ai-and-learning-outcomes/)
- [R20] Anthropic (2025). Anthropic Education Report: How university students use Claude. [anthropic.com](https://www.anthropic.com/news/anthropic-education-report-how-university-students-use-claude)
- [R21] Deng, Jiang, Yu, Lu, Liu (2025). Does ChatGPT enhance student learning? A systematic review and meta-analysis. *Computers & Education* 227. [doi:10.1016/j.compedu.2024.105224](https://doi.org/10.1016/j.compedu.2024.105224)
- [R22] Weidlich, Gašević, Drachsler, Kirschner (2025). ChatGPT in Education: An Effect in Search of a Cause. *J Computer Assisted Learning*. [doi:10.1111/jcal.70105](https://doi.org/10.1111/jcal.70105)
- [R23] Fernandes et al. (2025). AI makes you smarter but none the wiser. *Computers in Human Behavior* 175. [doi:10.1016/j.chb.2025.108779](https://doi.org/10.1016/j.chb.2025.108779) · [arXiv:2409.16708](https://arxiv.org/abs/2409.16708)
- [R24] Fan et al. (2024/25). Beware of metacognitive laziness. *BJET* 56(2). [doi:10.1111/bjet.13544](https://doi.org/10.1111/bjet.13544) · [arXiv:2412.09315](https://arxiv.org/abs/2412.09315)
- [R25] Stadler, Bannert, Sailer (2024). Cognitive ease at a cost. *Computers in Human Behavior* 160. [doi:10.1016/j.chb.2024.108386](https://doi.org/10.1016/j.chb.2024.108386)
- [R26] Melumad & Yun (2025). Experimental evidence of the effects of LLMs versus web search on depth of learning. *PNAS Nexus*. [doi:10.1093/pnasnexus/pgaf316](https://doi.org/10.1093/pnasnexus/pgaf316)
- [R27] Darvishi et al. (2024). Impact of AI assistance on student agency. *Computers & Education*. [doi:10.1016/j.compedu.2023.104967](https://doi.org/10.1016/j.compedu.2023.104967)
- [R28] Kosmyna et al. (2025). Your Brain on ChatGPT. Preprint. [arXiv:2506.08872](https://arxiv.org/abs/2506.08872)
- [R29] Gerlich (2025). AI Tools in Society: Impacts on Cognitive Offloading and the Future of Critical Thinking. *Societies*. [doi:10.3390/soc15010006](https://doi.org/10.3390/soc15010006)
- [R30] Shen & Tamkin (2026). How AI Impacts Skill Formation. [arXiv:2601.20245](https://arxiv.org/abs/2601.20245)
- [R31] Lee et al. (2025). The Impact of Generative AI on Critical Thinking. CHI '25. [doi:10.1145/3706598.3713778](https://doi.org/10.1145/3706598.3713778)
- [R31b] Kazemitabaar et al. (2023). Studying the effect of AI code generators on supporting novice learners. CHI '23. [arXiv:2302.07427](https://arxiv.org/abs/2302.07427)
- [R32] Kazemitabaar et al. (2024/25). Exploring the Design Space of Cognitive Engagement Techniques with AI-Generated Code. [arXiv:2410.08922](https://arxiv.org/abs/2410.08922)
- [R33] Prather et al. (2024). The Widening Gap. ICER '24. [arXiv:2405.17739](https://arxiv.org/abs/2405.17739)
- [R34] Peng, Kalliamvakou, Cihon, Demirer (2023). The Impact of AI on Developer Productivity: Evidence from GitHub Copilot. [arXiv:2302.06590](https://arxiv.org/abs/2302.06590)
- [R34b] Jošt et al. (2024). The Impact of LLMs on Programming Education and Student Learning Outcomes. *Applied Sciences*. [doi:10.3390/app14104115](https://doi.org/10.3390/app14104115)
- [R35] Becker et al., METR (2025). Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer Productivity. [arXiv:2507.09089](https://arxiv.org/abs/2507.09089)
- [R35b] METR (2026). We are Changing our Developer Productivity Experiment Design. [evals.alignment.org](https://evals.alignment.org/blog/2026-02-24-uplift-update/)
- [R36] How Do Practitioners Build SE Agents? (2026). Qualitative. [arXiv:2607.10856](https://arxiv.org/abs/2607.10856)
- [R37] Baker, Corbett, Koedinger, Wagner (2004). Off-task behavior in the cognitive tutor classroom. CHI. [doi:10.1145/985692.985741](https://doi.org/10.1145/985692.985741)
- [R38] VanLehn (2011). The Relative Effectiveness of Human Tutoring, ITS, and Other Tutoring Systems. *Educational Psychologist*. [doi:10.1080/00461520.2011.611369](https://doi.org/10.1080/00461520.2011.611369)
- [R39] Kulik & Fletcher (2016). Effectiveness of Intelligent Tutoring Systems. *Review of Educational Research*. [doi:10.3102/0034654315581420](https://doi.org/10.3102/0034654315581420)
- [R40] Ma, Adesope, Nesbit, Liu (2014). ITS and learning outcomes: a meta-analysis. *J Ed Psych*. [doi:10.1037/a0037123](https://doi.org/10.1037/a0037123)
- [R41] Steenbergen-Hu & Cooper (2014). Meta-analysis of ITS for college students. *J Ed Psych*. [doi:10.1037/a0034752](https://doi.org/10.1037/a0034752)
- [R42] von Hippel (2024). Two-Sigma Tutoring: Separating Science Fiction from Science Fact. *Education Next*. [educationnext.org](https://www.educationnext.org/two-sigma-tutoring-separating-science-fiction-from-science/)
- [R43] Nickow, Oreopoulos, Quan (2020). The Impressive Effects of Tutoring on PreK-12 Learning. NBER w27476. [nber.org/papers/w27476](https://www.nber.org/papers/w27476)
- [R44] Wharton Knowledge (2024). Without guardrails, generative AI can harm education. Secondary, for [R3]. [knowledge.wharton.upenn.edu](https://knowledge.wharton.upenn.edu/article/without-guardrails-generative-ai-can-harm-education/)
- [R45] Kulik, Kulik, Bangert-Drowns (1990). Effectiveness of Mastery Learning Programs. *RER*. [doi:10.3102/00346543060002265](https://doi.org/10.3102/00346543060002265)
- [R46] Do ITS benefit K-12 students? A meta-analysis… (2025). [arXiv:2511.04997](https://arxiv.org/abs/2511.04997)
- [R47] Lindsey, Shroyer, Pashler, Mozer (2014). Improving Students' Long-Term Knowledge Retention Through Personalized Review. *Psych Science*. [doi:10.1177/0956797613504302](https://doi.org/10.1177/0956797613504302)
- [R48] Settles & Meeder (2016). A Trainable Spaced Repetition Model for Language Learning. ACL. [aclanthology.org/P16-1174](https://aclanthology.org/P16-1174/)
- [R49] Tabibian et al. (2019). Enhancing human learning via spaced repetition optimization. *PNAS*. [doi:10.1073/pnas.1815156116](https://doi.org/10.1073/pnas.1815156116)
- [R50] Muralidharan, Singh, Ganimian (2019). Disrupting Education? *AER*. [doi:10.1257/aer.20171112](https://doi.org/10.1257/aer.20171112)
- [R51] Banerjee, Cole, Duflo, Linden (2007). Remedying Education. *QJE*. [doi:10.1162/qjec.122.3.1235](https://doi.org/10.1162/qjec.122.3.1235)
- [R52] Pane, Griffin, McCaffrey, Karam (2014). Effectiveness of Cognitive Tutor Algebra I at Scale. *EEPA*. [doi:10.3102/0162373713507480](https://doi.org/10.3102/0162373713507480)
- [R53] Pashler, McDaniel, Rohrer, Bjork (2008). Learning Styles: Concepts and Evidence. *PSPI*. [doi:10.1111/j.1539-6053.2009.01038.x](https://doi.org/10.1111/j.1539-6053.2009.01038.x)
- [R54] Kalyuga, Ayres, Chandler, Sweller (2003). The Expertise Reversal Effect. *Educational Psychologist*. [doi:10.1207/S15326985EP3801_4](https://doi.org/10.1207/S15326985EP3801_4)
- [R55] Sinha & Kapur (2021). When Problem Solving Followed by Instruction Works: Evidence for Productive Failure. *RER*. [doi:10.3102/00346543211019105](https://doi.org/10.3102/00346543211019105)
- [R56] Fisher, Goddu, Keil (2015). Searching for explanations: How the Internet inflates estimates of internal knowledge. *JEP: General*. [doi:10.1037/xge0000070](https://doi.org/10.1037/xge0000070)
- [R57] Deslauriers et al. (2019). Measuring actual learning versus feeling of learning. *PNAS*. [doi:10.1073/pnas.1821936116](https://doi.org/10.1073/pnas.1821936116)
- [R58] Kizilcec et al. (2020). Scaling up behavioral science interventions in online education. *PNAS*. [doi:10.1073/pnas.1921417117](https://doi.org/10.1073/pnas.1921417117)
- [R59] Bjork, Dunlosky, Kornell (2013). Self-Regulated Learning: Beliefs, Techniques, and Illusions. *Annual Review of Psychology*. [doi:10.1146/annurev-psych-113011-143823](https://doi.org/10.1146/annurev-psych-113011-143823)
- [R60] Fryer, Ainley, Thompson, Gibson, Sherlock (2017). Stimulating and sustaining interest in a language course: Chatbot vs Human task partners. *Computers in Human Behavior* 75. [doi:10.1016/j.chb.2017.05.045](https://doi.org/10.1016/j.chb.2017.05.045)
- [R61] FutureEd (2026). Students tried Khanmigo's AI tutor. Most didn't want its help. Secondary, for [R6]. [future-ed.org](https://www.future-ed.org/students-tried-khanmigos-ai-tutor-most-didnt-want-its-help/)
- [R62] Barbieri, Miller-Cotto, Clerjuste, Chawla (2023). A Meta-analysis of the Worked Examples Effect on Mathematics Performance. *Ed Psych Review*. [doi:10.1007/s10648-023-09745-1](https://doi.org/10.1007/s10648-023-09745-1)
- [R63] Xue, Chen, Bai, Tairas, Huang (2024). Does ChatGPT Help With Introductory Programming? ICSE-SEET. [doi:10.1145/3639474.3640076](https://doi.org/10.1145/3639474.3640076)
- [R64] Roschelle, Feng, Murphy, Mason (2016). Online Mathematics Homework Increases Student Achievement. *AERA Open*. [doi:10.1177/2332858416673968](https://doi.org/10.1177/2332858416673968)
- [R65] Wisniewski, Zierer, Hattie (2020). The Power of Feedback Revisited. *Frontiers in Psychology*. [doi:10.3389/fpsyg.2019.03087](https://doi.org/10.3389/fpsyg.2019.03087)
- [R66] Walkington (2013). Using adaptive learning technologies to personalize instruction to student interests. *J Ed Psych*. [doi:10.1037/a0031882](https://doi.org/10.1037/a0031882)
- [R67] Holt (2024). The 5 Percent Problem. *Education Next*. [educationnext.org](https://www.educationnext.org/5-percent-problem-online-mathematics-programs-may-benefit-most-kids-who-need-it-least/)
- Background, title-checked only: Risko & Gilbert (2016), Cognitive Offloading, *Trends in Cognitive Sciences*, [doi:10.1016/j.tics.2016.07.002](https://doi.org/10.1016/j.tics.2016.07.002). Escueta et al. (2020), Upgrading Education with Technology, *JEL*, [doi:10.1257/jel.20191507](https://doi.org/10.1257/jel.20191507).

## Gaps and verification limits

**Sources I could not access:**
- Full texts of Bastani (PNAS returned 403), VanLehn 2011, and Kulik & Fletcher 2016. I used their verbatim abstracts plus second sources.
- OpenAI's "Understanding AI and learning outcomes" post. It returned 403 or required JavaScript, so its study-mode claim rests on a search snippet only.
- SSRN pages (403).
- Effect sizes from Deng et al. 2025 and Melumad & Yun 2025, and numbers from the Fryer 2017, Barbieri 2023 and Nickow 2020 abstracts. These came from search summaries.
- The full results of Xue et al. 2024.
- The primary text of Reich & Ruipérez-Valiente 2019.
- No usable delayed-retention RCT of LLM tutoring in adult self-learners exists that I could find.



**Verification limits:**
- For PMC, arXiv HTML and blog pages, quotes went through a fetch summarizer.
- I cross-checked the load-bearing numbers against a second source or the PDF text:
  - Bastani: against the Wharton article and the NUMI paper's description.
  - Kestin: against the re-analysis blog.
  - Sierra Leone, Liu and NUMI: against PDF text extracted with pdftotext.
  - Nigeria: against the OpenAlex abstract and the World Bank PDF.
  - Anthropic: against a curl grep of the page.
- OpenAlex abstracts are verbatim.
- Earlier-note flags are in the "Earlier notes … checked against sources" subsection. The main one: `education-research.md` overstates the Kestin result.
