# 07 – Understanding and explaining code you did not write (including AI-written code)

Compiled 2026-10-17. Provenance tags: **[peer-reviewed]**, **[industrial study]** (data from a company, peer-reviewed), **[preprint]** (arXiv, not yet peer-reviewed), **[official documentation]**, **[named practitioner]**. Evidence strength: strong / moderate / weak / contested. "Full text" means I read the paper itself. "Abstract" means I checked only the official abstract. "Secondary" means I relied on another paper's description.

## Summary (most actionable first)

1. **Drill the questions reviewers actually ask.** In order of frequency: is there a better alternative? Have I understood this correctly? Why was it done (and why this way)? What is the surrounding code context? Is this part needed? Should this be split? Rationale is also the problem developers rank highest (66% in one Microsoft survey) and the most-asked hard question (179 respondents). [Pascarella 2018; Bacchelli & Bird 2013; LaToza & Myers 2010; MSR-TR-2005-140] Strong.
2. **Grade answers for purpose, not line-by-line narration.** Experts answer relationally; novices answer line by line. Automated explanation graders tend to be too lenient on line-by-line answers. [Lister 2006; Sheard et al. 2008; Smith & Zilles 2024] Moderate for the expert/novice difference, corroborated by Sheard et al. 2008 (n = 120); moderate for the grader risk.
3. **Make him answer before showing anything, and ask for a confidence rating.** Felt understanding outruns real understanding, and AI help makes this worse. [Rozenblit & Keil 2002; Prather 2024; Perry 2023; METR 2025; Lehtinen 2023] Strong (general illusion of explanatory depth); moderate (AI-specific).
4. **Include "what happens if…" tracing and debugging questions, not only "what does it do".** Debugging showed the biggest AI-related gap in the only randomized trial. Questions about what code can reach a given statement ("reachability") are among the most common and hardest real questions. [Shen & Tamkin 2026; LaToza & Myers 2010 reachability] Moderate.
5. **How he uses the AI matters more than whether he uses it.** Asking conceptual questions, or asking for code with an explanation and then checking understanding, kept learning intact. Full delegation did not. [Shen & Tamkin 2026; Prather 2024; Kazemitabaar 2023 as a counterpoint] Moderate.
6. **Turn misses into cards only for durable knowledge.** That means intent, rationale, alternatives rejected, invariants, cross-component effects and architecture. Leave out exact line details and API signatures, which developers look up. [Krüger & Hebig 2020; Al Safwan 2019; Sadowski 2015; LaToza 2006] Moderate. No direct test of spaced repetition for this kind of content exists.
7. **Explaining to another person works as practice.** Self-explanation prompts: g=0.55 overall, 0.76 in CS. Preparing to teach and then teaching: g=0.56. Interactive explanation beats one-way. So a follow-up dialogue beats a single question. [Bisra 2018; Kobayashi 2019; Bielaczyc 1995] Strong (general), moderate (code-specific).
8. **Expect to be questioned heavily, and treat that as normal.** At Google, authors in their first year get more than twice as many comments per change. Reviewers who don't own the files take longer and go deeper only when they understand. [Sadowski 2018; Bacchelli & Bird 2013; Bosu 2015] Strong.
9. **Keep retrieval success high (around 75% or more) and give the answer straight after each attempt.** Retrieval-practice effects get more robust as initial success rises, and spaced beats massed retrieval. [Karpicke 2025 review citing Rowland 2014; Latimier 2021] Strong in the lab. Mixed in real courses [Bego 2024].
10. **"Understanding" has no agreed definition or measure, even among researchers.** Any grade the app gives is a stand-in. Check it against real outcomes, such as reviewer questions he could not answer. [Wyrich 2023; Wyrich et al. 2023] Strong.

## Findings by subtopic (Evidence)

### A. How people come to understand unfamiliar code

**A1. Experts switch between top-down hypotheses and bottom-up reading as they go.** There is no single fixed strategy.
- von Mayrhauser & Vans 1995 (IEEE Computer, review plus their own field work) [peer-reviewed, full text]: "experiments show that programmers switch between all three comprehension models … Any of the three submodels may become active at any time." Example given: spotting a sorting beacon "leads to the hypothesis that the code sorts something, causing a jump to the top-down model." Strong as a description; the claim is theory-level.
- Brooks 1983 (theory paper; secondary): top-down hypotheses checked against "beacons". A review notes Brooks "did not carry out any formal empirical evaluation." Weak/theory.
- Soloway & Ehrlich 1984 (lab experiments; secondary): experts rely on programming "plans" and "rules of discourse". "Plan-like programs are much easier to comprehend than ones which are unplan-like" (secondary abstract). Moderate.
- Pennington 1987 (Cognitive Psychology; secondary via Burkhardt et al.): in procedural code, the control-flow "program model" forms first. Function and data flow (the "situation model") come later. A modification task pushes the reader toward the situation model. Moderate. Full text not accessed.

**A2. What fMRI and eye tracking add (2014–2021).**
- Siegmund et al. 2014, ICSE (fMRI, n=17) [abstract]: comprehension activated "five brain regions, which are related to working memory, attention, and language processing." Moderate (small n, short snippets).
- Siegmund et al. 2017, FSE (fMRI, n=11) [full text]: comprehension using familiar semantic cues showed "significantly lower" activation than bottom-up comprehension. **Caution:** the abstract says this is "confirming that beacons ease comprehension". But the paper's own RQ3 result is: "We could not find any influence of beacons and layout on program comprehension." A 2018 summary of the work says the same: "failed to find a significant effect from beacons" (GI 2018). **Contested.** Prior familiarity seems to matter; specific beacon cues did not show a measurable effect.
- Peitek et al. 2021, ICSE (fMRI, n=19, 41+ complexity metrics) [abstract]: metrics explain cognition only "to a limited degree". "Textual size drives programmers' attention, and vocabulary size burdens programmers' working memory." Moderate.
- Busjahn et al. 2015, ICPC (eye tracking, 14 novices, 6 professionals) [full text]: novices' eye movements were 80% linear on prose and 70% linear on code. Experts were "only 60% linear" on code and skipped lines more. Moderate (small n).
- Peitek, Siegmund & Apel 2020, ICPC (replication, 12 novice and 19 intermediate programmers) [abstract]: experience matters, but "the linearity of source code has an even stronger effect on reading order than experience." Moderate. Reading order depends on how the code is structured as well as on the reader.
- Hofmeister et al. 2017, SANER (within-subjects, 72 professional C# developers) [abstract]: full-word identifiers gave "19% faster comprehension" than letters or abbreviations when finding defects. Moderate–strong.
- Uwano et al. 2006 (eye tracking, 5 reviewers, 30 reviews) and Sharif et al. 2012 (replication, larger sample) [abstracts]: reviewers who skip an initial scan of the whole code take longer to find defects. "scanning significantly correlates with defect detection time." Moderate.

**A3. What developers actually ask about unfamiliar code.**
- Xia et al. 2018, TSE (field study, 78 professionals, 3,148 working hours) [abstract]: "on average developers spend ~58 percent of their time on program comprehension activities." Strong.
- Ko et al. 2006, TSE (lab, unfamiliar program, 70-minute tasks) [abstract]: developers searched using "limited and misrepresentative cues". They spent "35 percent of their time" on the mechanics of navigating. Moderate.
- Sillito, Murphy & De Volder 2006, FSE (9 newcomers plus 16 industrial developers) [full text]: "44 different kinds of questions" in four groups: finding a starting point, building outward from it, understanding a subgraph of related code, and reasoning across several subgraphs. Example question: "What will be (or has been) the direct impact of this change?" Strong as a taxonomy.
- LaToza & Myers 2010, PLATEAU (survey, 179 respondents, 371 questions) [abstract]: "The most frequently reported categories dealt with intent and rationale -- what does this code do, what is it intended to do, and why was it done this way?" Strong.
- LaToza & Myers 2010, ICSE "reachability questions" (3 studies; n=13 lab, 460 survey, 17 field) [abstract]: these questions come up "more than 9 times a day". 82% rated at least one "at least somewhat hard". "9 of the 10 longest activities were associated with reachability questions." Strong.
- LaToza, Venolia & DeLine, MSR-TR-2005-140 (2 surveys and 11 interviews at Microsoft) [official abstract]: the top problem was "understanding the rationale behind a piece of code (66%)". Developers "go to great lengths to create and maintain rich mental models of code and don't rely on external representations," which "greatly slow the rate at which a newcomer to a team can become productive." Strong (survey). Note: the 66% comes from the technical report. I could not confirm it appears in the ICSE 2006 paper.
- Wyrich 2023 (arXiv conceptual paper) and Wyrich et al. 2023, ACM Computing Surveys 56(4) (mapping of 95 experiments, 1979–2019) [abstracts]: the field has "not managed to define source code comprehension as a concept"; "code comprehension is what the experimental tasks measure." Strong (meta-level).

### B. Computing education: what builds understanding that transfers

**B1. Reading, tracing and explaining are linked to writing.**
- Lister et al. 2004, ITiCSE working group (multinational, 7 countries) [abstract]: "Many students were weak at these tasks [predicting output; picking the right completion]," which suggests "a fragile grasp of skills that are a prerequisite for problem-solving." Strong.
- Lopez et al. 2008, ICER (exam analysis, path model) [abstract]: tracing and "explain in plain English" scores correlated with code writing. Explaining, Parsons puzzles and tracing loops sit between knowing constructs and writing code.
- Venables, Tan & Lister 2009, ICER (replication) [abstract]: Lopez's two question types "accounted for 46% of the variance" in writing. The replication was "broadly consistent", but the explain–write link was "particularly sensitive to the specific questions asked." Moderate. The correlation is real, but its size depends on the exam.
- Murphy, McCauley & Fitzgerald 2012, SIGCSE (replication) [abstract]: similar statistics; "fragile knowledge" shows up later in the term than instructors expect. Moderate.
- Xie et al. 2019, Computer Science Education (mixed methods) [abstract]: teaching four skills in sequence (tracing, then syntax, then reading templates, then writing with templates) improved completion and error rates and "understanding of the post-test". Moderate (exploratory).

**B2. Purpose-level ("relational") explanations mark expertise.**
- Lister et al. 2006, ITiCSE (think-aloud, educators vs students) [abstract]: "educators tended to manifest a SOLO relational response … students tended to manifest a multistructural response". In plain terms, experts state what the code is for, while students list what each line does. Moderate, corroborated by Sheard et al. 2008 (n = 120).
- Sheard, Carbone, Lister, Simon, Thompson & Whalley 2008, ITiCSE, "Going SOLO to assess novice programmers" (120 students) [abstract]: even with clearer instructions, "many students still provide multistructural responses." SOLO level on reading tasks "correlate[s] positively with performance on writing tasks." Moderate.

**B3. Self-explanation, worked examples, Parsons problems.**
- Bielaczyc, Pirolli & Brown 1995, Cognition and Instruction (24 novices learning LISP, trained vs untrained) [abstract]: training in self-explanation strategies produced "significantly greater performance gains." This is causal evidence in a programming setting. Moderate (small n).
- Bisra et al. 2018, Educational Psychology Review (meta-analysis) [full text]: 69 effect sizes, 5,917 participants, overall g=.55 (95% CI .45–.65). Computer science: g=.761 (k=9, N=818). Studying worked examples: g=.362. Caveat from the paper: in some studies the self-explanation group "spent almost twice as much time". Strong overall; moderate for CS because k is small.
- Vieira, Magana et al. 2017, TOCE (2 case studies) [abstract]: writing in-code comments as self-explanation of worked examples "increased students' awareness of the worked-examples." Weak (no control group).
- Morrison, Margulieux & Guzdial 2015, ICER [abstract]: subgoal-label gains "did not replicate as expected" in CS. Results were mixed. Margulieux, Morrison & Decker 2020, IJ STEM Ed (265 students, one semester) [abstract]: subgoals improved quizzes but not exams, and fewer students dropped or failed. Contested/moderate.
- Ericson, Margulieux & Rick 2017, Koli Calling [abstract]: Parsons problems "took significantly less time than fixing code with errors or than writing the equivalent code," with "no statistically significant difference in the learning performance, or in student retention of the knowledge one week later." Moderate. The 2023 ITiCSE working group summary repeats "equivalent learning gains".

**B4. Passing code is not proof of understanding.**
- Lehtinen, Seppälä & Korhonen 2023, ITiCSE (automatically generated questions about learners' own code) [abstract]: 90% solved the task. "The QLCs generated from each passing submission were kept intentionally simple, yet 27% of the students failed in at least one of them." Those students had lower course scores. Moderate–strong; it replicates an earlier CS1 study.
- Lehtinen et al. 2024, ICSE-SEET [abstract]: when GPT-3.5 and GPT-4 answered such questions about code they had written themselves, they "easily succumb to similar errors that have previously been recorded for novice programmers." Moderate. An AI's explanation of its own code can be wrong.

**B5. Grading explanations automatically.**
- Fowler et al. 2021, SIGCSE (deployed autograder for explain-in-plain-English answers) [abstract]: "accuracy of 87-89%, which is similar in performance to course teaching assistants." Moderate.
- Smith & Zilles 2024, ITiCSE ("code-generation-based grading": generate code from the student's explanation, then run tests) [abstract]: "moderate agreement with human graders with the primary area of disagreement being its leniency with respect to low-level and line-by-line descriptions." Moderate. This is directly relevant to how the drill is graded.
- Denny et al. 2024, ITiCSE [abstract]: proposes the same loop as a combined exercise in explaining code and writing prompts. Weak on outcomes (mainly perceptions).
- Leinonen et al. 2023, ITiCSE (about 1,000 CS1 students rating explanations) [full text]: LLM-written explanations were judged easier to understand in about 60% of pairs and more accurate in about 56%. Moderate. LLM explanations are good material to study, but they are a different thing from the learner producing an explanation.

### C. What code reviewers ask and care about

- Bacchelli & Bird 2013, ICSE (Microsoft; 17 developers observed and interviewed, 570 comments card-sorted, survey of 165 managers and 873 programmers) [industrial study, full text]:
  - Comments: "code improvements" 165 (29%); "defect" 78 (14%), mostly "uncomplicated logical errors"; understanding was the second most common category ("clarification questions … to grasp the rationale").
  - Quotes: "the most difficult thing when doing a code review is understanding the reason of the change"; "the biggest information need in code review: what instigated the change."
  - 91% said unfamiliar files take longer. 82% said reviewers who own the files give different, "deeper" feedback.
  - Reviewers go to talk in person "from 20% to 40% of the times."
  - Strong.
- Sadowski et al. 2018, ICSE-SEIP (Google; interviews, 44 survey responses, logs) [industrial study, full text]:
  - Expectations: "education, maintaining norms, gatekeeping, and accident prevention."
  - Median change is 24 lines. Fewer than 25% of changes have more than one reviewer. Median review latency is "under 4 hours".
  - "Developers at Google who have started within the past year typically have more than twice as many comments per change."
  - Strong.
- Pascarella et al. 2018, CSCW (900 review threads from Android, OpenStack and Qt; 4 interviews plus a focus group) [full text]:
  - Seven needs: Suitability of an alternative solution; Correct understanding; Rationale; Code context; Necessity; Specialized expertise; Splittable.
  - Frequency: N1 has "a way larger number of occurrences," then N2, then N3. Interviewees ranked importance N1 > N2 > N3 > N4.
  - Example prompts: "Can you explain why you replaced [that] with [this]?"; "In what situations would [this condition] be false?"; "Is this needed?"; "Should it be in a separate commit?"
  - Needs were answered within a median of 7 hours.
  - Strong.
- Beller et al. 2014, MSR (more than 1,400 changes from 2 open-source projects) [full text]: changes triggered by review run at "the similar 75:25 ratio of maintainability-related to functional problems." This matches Mäntylä & Lassenius 2009 (TSE; secondary for its numbers). Strong.
- Bosu, Greiler & Bird 2015, MSR (Microsoft, 1.5M comments) [abstract]: the share of useful comments a reviewer makes "increases dramatically in the first year" and then plateaus. More files in a change means a lower share of useful comments. Strong.
- Ebert et al. 2019, SANER (open-source survey, about 47 respondents; extended in EMSE 2021) [full text]: the three most frequent causes of reviewer confusion are "missing rationale" (66), "discussion of the solution: non-functional" (49), and "lack of familiarity with existing code" (47). One impact: reviewers "blindly approve the code change, regardless its correctness." Moderate.
- Al Safwan & Servant 2019, FSE (20 interviews and 24 surveys) [full text]: developers break commit rationale into 15 components: goal, need, benefits, constraints, alternatives, selected alternative, dependencies, committer, time, location, modifications, explanation of modifications, validation, maturity stage, side effects. Developers "most struggled to find side effects and alternatives". They seek rationale "multiple times a week or more often," spending "more than 20 minutes" on it in hard cases. Moderate.
- Gonçalves et al. 2023, CSCW (27 competencies, 105 reviewers) [abstract]: reviewers feel confident technically but "less confident in how to communicate clearly and give constructive feedback." Moderate.
- Google engineering practices (official documentation) ([looking-for](https://google.github.io/eng-practices/review/reviewer/looking-for.html), [standard](https://google.github.io/eng-practices/review/reviewer/standard.html)):
  - "The most important thing to cover in a review is the overall design."
  - Functionality: "Does this CL do what the developer intended?"
  - Complexity: "Is the CL more complex than it should be?" Includes not "implementing things they might need in the future".
  - Tests, naming, and comments that "explain why instead of what".
  - Approve "once it is in a state where it definitely improves the overall code health."

### D. Onboarding to an unfamiliar codebase

- Sim & Holt 1998, ICSE (4 new hires) [abstract]: 7 naturalization patterns. Weak (n=4).
- Begel & Simon 2008, ICER (2 months shadowing new graduates at Microsoft) [abstract]: their difficulties are best explained "through the lens of newcomer socialization." Moderate.
- Dagenais et al. 2010, ICSE (grounded theory, 18 newcomers in 18 projects) [abstract]: three factors drive integration: "early experimentation, internalizing structures and cultures, and progress validation." Moderate.
- Ju et al. 2021, ICSE (Microsoft; 32 developer and 15 manager interviews; surveys of 189 developers and 37 managers) [full text]: onboarding outcomes are learning, confidence and social connection. Three manager strategies: Simple-Complex (most common: tasks get harder over time), Priority-First, Exploration-Based. Mentors are "critical for learning, building up confidence". Strong for description; no controlled intervention.
- Nam et al. 2024, ICSE (in-IDE LLM explainer vs web search, n=32) [full text]: "statistically significant gains in task completion rate". The benefit appeared "only in the Pros group model" (professionals completed 0.57 more sub-tasks); students saw no significant gain. Moderate. This measures task completion, not retained understanding.
- Vella & Blincoe 2026 (longitudinal survey of professionals, 95 completed both waves six months apart) [preprint, full text]: a "creation-to-verification shift". AI used to "accelerate understanding across unfamiliar languages, frameworks, or legacy codebases". Reviewer quote: "If I know that a dev is using AI heavily I trust them much less to know what exactly their code is doing when reviewing their code." Moderate (self-report).

### E. AI-written code: understanding, ownership, accountability (2022–2026)

- **Shen & Tamkin 2026** (randomized, pre-registered, n=52 crowdworker developers learning the Trio async library; authors are at Anthropic) [preprint, full text]:
  - Quiz "reduction … by 17% or two grade points (Cohen's d = 0.738, p = 0.010)". Task time difference not significant (p=0.391).
  - "The largest score gap occurs in the debugging questions and the smallest score gap in the code reading questions."
  - Patterns (exploratory, n=2–7 each): Conceptual Inquiry, Hybrid Code-Explanation and Generation-Then-Comprehension scored 65–86%; AI Delegation, Progressive AI Reliance and Iterative AI Debugging scored 24–39%. "Generation-Then-Comprehension … looks nearly the same as the AI delegation group, but additionally uses AI to check their own understanding."
  - Moderate.
- **Prather et al. 2024, ICER** (21 novice lab sessions with eye tracking) [full text]: students who struggled "thought they performed better than they did, and finished with an illusion of competence." Students who accelerated used AI "to create code they already intended to make". Moderate.
- **Kazemitabaar et al. 2023, CHI** (69 novices aged 10–17, controlled) [full text]: Codex gave "1.15x increased completion rate and 1.8x higher scores" with no drop on manual modification tasks. Retention one week later was slightly better but not significant. Moderate. **This counters Summary item 3 ("AI help makes this worse") and the Shen & Tamkin result**, though the population and setup differ.
- Perry et al. 2023, CCS (n=47) [full text]: AI users "wrote significantly less secure code" and "were more likely to believe they wrote secure code." Moderate–strong.
- Vaithilingam et al. 2022, CHI EA (within-subjects, n=24) [abstract]: "difficulties in understanding, editing, and debugging code snippets generated by Copilot." Moderate.
- Barke et al. 2023, OOPSLA (grounded theory, n=20) [full text]: use is "bimodal": acceleration when the programmer knows what to do next, exploration when unsure. Moderate.
- Liang, Yang & Myers 2024, ICSE (survey, n=410) [full text]: only 5.6% frequently have trouble understanding generated code. 76% rated not understanding as "not important" as a reason to avoid the tools. Moderate. **This conflicts with the measured evidence above.** Self-reports and measured comprehension disagree.
- Mozannar et al. 2024, CHI (21 programmers labeling their own sessions) [full text]: "Verifying Suggestions" took 22.4% of session time. Copilot-specific states took 51.5%. Moderate.
- Tang et al. 2024, VL/HCC (n=28, randomized provenance awareness, eye tracking) [abstract]: developers "often fail to identify the LLM origin of the code". Knowing the provenance "led to improved performance, increased search efforts … and higher cognitive workload." Moderate.
- Lee et al. 2025, CHI (319 knowledge workers, 936 examples) [abstract]: "higher confidence in GenAI is associated with less critical thinking, while higher self-confidence is associated with more critical thinking." Moderate (survey; not developers specifically).
- Becker et al. (METR) 2025 (randomized, 16 experienced open-source developers, 246 tasks in their own repositories) [preprint, full text]: developers forecast AI would cut task time by 24% and afterwards estimated it had cut it by 20%; in fact "allowing AI actually increases completion time by 19%." Moderate.
- Alami, Jensen & Ernst 2025 (16 interviews, focus groups) [preprint, full text]: four intrinsic drivers of accountability: "personal standards, professional integrity, pride in code quality, and maintaining one's reputation". LLM review "disrupts this accountability process … one cannot be accountable to an LLM." Moderate (qualitative).
- Duma et al. 2026, EASE (33,596 agent-authored PRs) [preprint, full text]: 61.38% got no recorded review. 84.0% got either no review or review only by agents. Moderate (open source; mining).
- Watanabe et al. 2025 (567 Claude Code PRs across 157 projects) [accepted at ACM TOSEM, full text]: 83.8% merged, against 91.0% for human PRs. 54.9% of merged agent PRs were merged without changes. Moderate (open source; does not show what a workplace reviewer expects).

### F. Spaced practice and what is worth memorizing in software engineering

- **No study tests spaced-repetition drills for knowledge about a codebase, design rationale or architecture.** (Searched OpenAlex, arXiv and the web; also the earlier `code-practice-srs` notes.)
- YeckehZaare et al. 2022, SIGCSE (quasi-experiment, 684 CS1 students) [abstract]: in-class retrieval-based teaching led students to "space their studying over an average of 3.78 more days". Grades rose "2.36 percentage points". "Spacing was the main factor" (mediation analysis). Moderate.
- Bego et al. 2024, IJ STEM Ed (9 introductory STEM courses, 910 students) [abstract]: significant spacing effects "in only two courses"; the overall effect held only when calculus was included. Contested in real course settings.
- Latimier, Peyre & Ramus 2021, Ed Psych Review (meta-analysis, 29 studies) [abstract via search]: spaced retrieval beats massed retrieval with g=0.74. A secondary summary says expanding intervals were no better than uniform ones. Strong (lab).
- Karpicke 2025 (review) [full text]: "retrieval practice effects become more robust as initial retrieval success increases, especially when initial retrieval is greater than 75%" (citing Rowland 2014). Feedback "is clearly beneficial when the aim is to improve learning in educational settings." Strong.
- Rowland 2014, Psych Bulletin [abstract]: "initial recall tests yielding larger testing benefits than recognition tests." The overall g≈0.50 comes from secondary sources. Strong.
- Bertsch et al. 2007, Memory & Cognition (86 studies, 445 effect sizes) [abstract via PubMed excerpt]: generating information beats reading it, effect size .40. Strong.
- Rozenblit & Keil 2002, Cognitive Science (12 studies) [abstract]: the illusion of explanatory depth "is far stronger for explanatory knowledge than … facts, procedures or narratives," and strongest "where the environment supports real-time explanations with visible mechanisms." Code is exactly such an environment. Strong.
- Kobayashi 2019, Japanese Psychological Research (meta-analysis, 28 studies) [abstract]: preparing to teach g=0.35; teaching after preparing g=0.56; "larger when students expected and engaged in an interactive teaching activity." Moderate–strong.
- **What developers keep in their heads versus look up:**
  - Krüger & Hebig 2020, ICSME (17 experienced developers) [abstract]: developers "consider architecture and abstract code knowledge (e.g., its intent) as most important to remember." Moderate.
  - Krüger et al. 2018, ICSE (60 open-source developers) [abstract]: "a forgetting curve is partly applicable." Familiarity depends on "the number of edits, ratio of owned code, and tracking behavior." Moderate.
  - Fritz et al. 2010, ICSE [abstract]: knowledge of code depends on "both authorship and interaction." Moderate.
  - Sadowski, Stolee & Elbaum 2015, FSE (Google; survey and logs) [abstract]: "five search sessions with 12 total queries each workday", mostly about "how to use an API, what code does, why something is failing, or where code is located." Strong. Lookup is the norm for API and location facts.
- Practitioner advice:
  - Nielsen 2018 [named practitioner]: about "8 seconds to review a card", "4 to 7 minutes" per card over 20 years. "If memorizing a fact seems worth 10 minutes of my time in the future, then I do it." Make questions atomic. "Unmindfully Ankifying everything in sight is a bad habit." Anki works "in service to some personal creative project."
  - Hermans 2021, *The Programmer's Brain* [named practitioner; table of contents only]: flashcards and spaced repetition for syntax.

## Disagreements and open questions (Gaps)

1. **Does AI help harm understanding?** One randomized trial on adults learning a new library says yes (Shen & Tamkin, d=0.74). One controlled study of 10–17-year-olds says no harm and slightly better retention, not significant (Kazemitabaar 2023). An LLM explainer helped professionals finish tasks (Nam 2024) but did not measure retained understanding. The working reconciliation is that interaction pattern matters more than whether AI is used. That rests on exploratory clusters of 2–7 people each. **Open.**
2. **Self-report vs. measurement.** Developers say they rarely fail to understand AI code (Liang 2024: 5.6%). Measured studies show overconfidence (Perry), an illusion of competence (Prather) and misjudged speed (METR). Trust the measurements.
3. **Beacons.** Brooks's theory holds that beacons guide top-down comprehension. The 2017 fMRI paper's abstract says it confirms this, but its own beacon manipulation was null ("We could not find any influence of beacons"). Treat beacon claims as contested.
4. **How strongly explaining predicts writing.** Lopez 2008 found a strong link. Venables 2009 found it sensitive to the specific questions asked. Sheard et al. 2008 found a positive correlation.
5. **Subgoal labels and worked examples in CS.** Mixed (Morrison 2015). Positive on quizzes but not exams (Margulieux 2020).
6. **Spacing outside the lab.** Lab meta-analysis: strong (g=0.74). Real STEM courses: significant in 2 of 9 (Bego 2024). CS1: quasi-experimental gain (YeckehZaare 2022).
7. **Reading order.** Busjahn 2015 says experience drives less linear reading. Peitek 2020 says the code's own linearity matters more.
8. **Is review mainly for defects?** It is the top motivation, but only 14% of comments concern defects, and about 75% of review-triggered changes improve maintainability (Bacchelli & Bird; Beller).
9. **Do workplace reviewers review AI code?** Open-source mining shows most agent PRs get no human review (Duma 2026). That says little about a workplace with mandatory review. No workplace study found.
10. **Unstudied (the gaps that matter most to this app):**
    - No study of an "answer a reviewer's questions about a diff from memory" drill.
    - No study of spaced repetition for codebase or design-rationale knowledge.
    - No study measuring whether drilling improves real review outcomes.
    - Nearly all the education evidence comes from novices, not professionals new to a codebase.
11. **Validity of an LLM grader for explanations.** Agreement with humans is moderate, and graders lean lenient on line-by-line answers (Smith & Zilles 2024). Code-generation grading checks behaviour, not rationale.

**Earlier notes checked (from `~/learn-deprecated/docs/research/`)**
- `education-research.md` line 30 says the retrieval benefit "collapses when retrieval success is very low (near-zero success ≈ no benefit)". **Overstated** against the passage of Karpicke 2025 I read. That passage says effects "become more robust as initial retrieval success increases, especially when initial retrieval is greater than 75%" and that feedback helps. I found no "collapse" wording. The direction is right; the wording is too strong.
- `code-practice-srs/README.md`: no claims overlapping this topic. Its Execute Program and motor-learning claims are out of scope and I did not re-verify them.
- A citation warning, not from the earlier notes: the common "66% say understanding rationale is a serious problem" figure belongs to MSR-TR-2005-140. I could not confirm it in LaToza et al. ICSE 2006.

## Implications for the app and its explain-a-diff drill

Each point is tied to the findings above. These are inferences, not tested designs.

1. **Question generator.** Seed the question types from Pascarella's seven needs, weighted by how often they occur (alternatives > correct understanding > rationale > context > necessity > expertise > split). Add:
   - Al Safwan's rationale components, especially side effects, alternatives and constraints.
   - Sillito's "what is the impact of this change".
   - LaToza's reachability questions ("what paths reach this line / who calls this").
   - Google's checklist: design, complexity, tests, and comments that say "why".
   (Sections C, A3)
2. **Always include at least one trace or "what happens if X" question and one debugging question.** Debugging is where AI use hurt most, and passing code hides fragile understanding. (Shen & Tamkin; Lehtinen 2023; LaToza reachability)
3. **Rubric: reward purpose-level answers and score line-by-line narration down explicitly.** Experts answer relationally, and LLM graders are too lenient on narration. Include a "why this and not the alternative" criterion. (Lister 2006; Sheard et al. 2008; Smith & Zilles 2024; Pascarella N1)
4. **Free recall before any reveal; multiple choice only as a fallback.** Recall beats recognition, and generating beats reading. (Rowland 2014; Bertsch 2007)
5. **Ask for a 1–4 confidence rating before grading, and track confidence minus score.** The illusion of explanatory depth is strongest for mechanisms you can see, such as code, and AI use inflates felt competence. A widening gap is a signal to drill more. (Rozenblit & Keil; Prather; Perry; METR; Lee 2025)
6. **Make it a dialogue, not a single question.** Reviewers follow up (20–40% of the time in person), and interactive teaching beats one-way explaining. (Bacchelli & Bird; Kobayashi 2019)
7. **Shape the study step before the drill to match the high-scoring AI patterns.** Generate, then ask for explanations, then self-test. Or ask only conceptual questions. **Do not treat the AI's explanation as the answer key without checking.** LLMs make novice-like errors explaining their own code. (Shen & Tamkin; Lehtinen 2024; Leinonen 2023)
8. **What becomes a card after a miss:**
   - Keep: intent, rationale, the alternative rejected and why, invariants, side effects, cross-module effects, architecture.
   - Do not card: exact line contents, API signatures, file locations. These are looked up, around 12 queries a day.
   - Apply Nielsen's 10-minute rule.
   (Krüger & Hebig 2020; Al Safwan 2019; Sadowski 2015; Nielsen 2018)
9. **Cards about a diff go stale.** Code keeps changing and memory of code fades. Tie each card to a commit SHA, and verify or retire it when the underlying code changes. (Krüger 2018; general reasoning, no direct study)
10. **Scheduling.** Aim for at least 75% recall on the first review. Show the correct answer right after each attempt. Space reviews; don't mass them. Uniform intervals are fine. (Karpicke 2025; Latimier 2021)
11. **Capture rationale while it is fresh.** Right after he ships an AI-built change, prompt him to write down the goal, the alternatives and the side effects. These are the parts hardest to recover later and the ones reviewers ask about most. (Al Safwan; Ebert 2019; Bacchelli & Bird)
12. **Measure against reality.** Log reviewer questions he could not answer, and compare them with the drill's grades over time. Understanding has no agreed measure, and spaced practice for this kind of content is unproven. (Wyrich 2023; Section F)
13. **Set expectations.** In the first year, expect about twice as many review comments per change (Sadowski 2018). Reviewers trust heavy AI users less to understand their own code (Vella & Blincoe 2026). The drill aims to close that trust gap.

## References

Program comprehension
- [R1] Brooks 1983, IJMMS. https://doi.org/10.1016/S0020-7373(83)80031-5 (secondary)
- [R2] Soloway & Ehrlich 1984, TSE. https://doi.org/10.1109/TSE.1984.5010283 (secondary)
- [R3] Pennington 1987, Cognitive Psychology. https://doi.org/10.1016/0010-0285(87)90007-7 (secondary via Burkhardt, Détienne & Wiedenbeck, https://arxiv.org/abs/cs/0612018)
- [R4] von Mayrhauser & Vans 1995, IEEE Computer. https://doi.org/10.1109/2.402076
- [R5] Siegmund et al. 2014, ICSE. https://doi.org/10.1145/2568225.2568252
- [R6] Siegmund et al. 2017, ESEC/FSE. https://doi.org/10.1145/3106237.3106268
- [R7] Siegmund/Peitek et al. 2018, GI SE summary. https://dl.gi.de/items/b1a838c6-9e5c-47e2-9502-41953667eab9
- [R8] Peitek et al. 2021, ICSE. https://doi.org/10.1109/ICSE43902.2021.00056
- [R9] Busjahn et al. 2015, ICPC. https://doi.org/10.1109/ICPC.2015.36
- [R10] Peitek, Siegmund & Apel 2020, ICPC. https://doi.org/10.1145/3387904.3389279
- [R11] Hofmeister, Siegmund & Holt 2017, SANER. https://doi.org/10.1109/SANER.2017.7884623
- [R12] Uwano et al. 2006, ETRA. https://doi.org/10.1145/1117309.1117357
- [R13] Sharif, Falcone & Maletic 2012, ETRA. https://doi.org/10.1145/2168556.2168642
- [R14] Xia et al. 2018, TSE. https://doi.org/10.1109/TSE.2017.2734091
- [R15] Ko et al. 2006, TSE. https://doi.org/10.1109/TSE.2006.116
- [R16] Sillito, Murphy & De Volder 2006, FSE. https://doi.org/10.1145/1181775.1181779
- [R17] LaToza & Myers 2010, "Hard-to-answer questions about code," PLATEAU. https://doi.org/10.1145/1937117.1937125
- [R18] LaToza & Myers 2010, "Developers ask reachability questions," ICSE. https://doi.org/10.1145/1806799.1806829
- [R19] LaToza, Venolia & DeLine, MSR-TR-2005-140. https://www.microsoft.com/en-us/research/publication/software-development-at-microsoft-observed/
- [R20] Wyrich et al. 2023, ACM Computing Surveys 56(4), mapping study. https://doi.org/10.1145/3626522
- [R21] Wyrich 2023, comprehension definition. https://arxiv.org/abs/2310.11301

Codebase knowledge and memory
- [R22] Krüger et al. 2018, ICSE. https://doi.org/10.1145/3180155.3180215
- [R23] Krüger & Hebig 2020, ICSME. https://doi.org/10.1109/ICSME46990.2020.00015
- [R24] Fritz et al. 2010, ICSE. https://doi.org/10.1145/1806799.1806856
- [R25] Sadowski, Stolee & Elbaum 2015, FSE. https://doi.org/10.1145/2786805.2786855

Computing education
- [R26] Lister et al. 2004, ITiCSE WG. https://doi.org/10.1145/1041624.1041673
- [R27] Lister et al. 2006, ITiCSE. https://doi.org/10.1145/1140124.1140157
- [R28] Sheard, Carbone, Lister, Simon, Thompson & Whalley 2008, "Going SOLO to assess novice programmers", ITiCSE. https://doi.org/10.1145/1384271.1384328
- [R29] Lopez et al. 2008, ICER. https://doi.org/10.1145/1404520.1404531
- [R30] Venables, Tan & Lister 2009, ICER. https://doi.org/10.1145/1584322.1584336
- [R31] Murphy, McCauley & Fitzgerald 2012, SIGCSE. https://doi.org/10.1145/2157136.2157249
- [R32] Xie et al. 2019, CSE. https://doi.org/10.1080/08993408.2019.1565235
- [R33] Ericson, Margulieux & Rick 2017, Koli. https://doi.org/10.1145/3141880.3141895
- [R34] Ericson et al. 2023, ITiCSE WG. https://doi.org/10.1145/3587103.3594211
- [R35] Bielaczyc, Pirolli & Brown 1995. https://doi.org/10.1207/s1532690xci1302_3
- [R36] Bisra et al. 2018, Ed Psych Review. https://doi.org/10.1007/s10648-018-9434-x
- [R37] Vieira et al. 2017, TOCE. https://doi.org/10.1145/3058751
- [R38] Morrison, Margulieux & Guzdial 2015, ICER. https://doi.org/10.1145/2787622.2787733
- [R39] Margulieux, Morrison & Decker 2020, IJ STEM Ed. https://doi.org/10.1186/s40594-020-00222-7
- [R40] Fowler et al. 2021, SIGCSE. https://doi.org/10.1145/3408877.3432539
- [R41] Smith & Zilles 2024, ITiCSE. https://doi.org/10.1145/3649217.3653582
- [R42] Denny et al. 2024, ITiCSE. https://doi.org/10.1145/3649217.3653587
- [R43] Leinonen et al. 2023, ITiCSE. https://arxiv.org/abs/2304.03938
- [R44] Lehtinen, Seppälä & Korhonen 2023, ITiCSE. https://doi.org/10.1145/3587102.3588787
- [R45] Lehtinen et al. 2024, ICSE-SEET. https://doi.org/10.1145/3639474.3640058

Learning science
- [R46] Rozenblit & Keil 2002. https://doi.org/10.1016/S0364-0213(02)00078-2
- [R47] Bertsch et al. 2007. https://doi.org/10.3758/BF03193441
- [R48] Rowland 2014. https://doi.org/10.1037/a0037559
- [R49] Karpicke 2025 review. https://learninglab.psych.purdue.edu/downloads/2025/2025_Karpicke_Retrieval_Based_Learning_Review.pdf
- [R50] Latimier, Peyre & Ramus 2021. https://doi.org/10.1007/s10648-020-09572-8
- [R51] Kobayashi 2019. https://doi.org/10.1111/jpr.12221
- [R52] YeckehZaare et al. 2022, SIGCSE. https://doi.org/10.1145/3478431.3499408
- [R53] Bego et al. 2024, IJ STEM Ed. https://doi.org/10.1186/s40594-024-00468-5

Code review
- [R54] Bacchelli & Bird 2013, ICSE. https://doi.org/10.1109/ICSE.2013.6606617
- [R55] Sadowski et al. 2018, ICSE-SEIP. https://doi.org/10.1145/3183519.3183525
- [R56] Pascarella et al. 2018, CSCW. https://doi.org/10.1145/3274404
- [R57] Beller et al. 2014, MSR. https://doi.org/10.1145/2597073.2597082
- [R58] Mäntylä & Lassenius 2009, TSE. https://doi.org/10.1109/TSE.2008.71 (secondary)
- [R59] Bosu, Greiler & Bird 2015, MSR. https://doi.org/10.1109/MSR.2015.21
- [R60] Ebert et al. 2019, SANER. https://aserebre.win.tue.nl/SANER2019Felipe.pdf; extended in EMSE 2021, https://doi.org/10.1007/s10664-020-09909-5
- [R61] Gonçalves et al. 2023, CSCW. https://doi.org/10.1145/3579471
- [R62] Al Safwan & Servant 2019, FSE. https://doi.org/10.1145/3338906.3338979
- [R63] Google Engineering Practices. https://google.github.io/eng-practices/review/reviewer/looking-for.html

Onboarding
- [R64] Sim & Holt 1998, ICSE. https://dl.acm.org/doi/10.5555/302163.302199
- [R65] Begel & Simon 2008, ICER. https://doi.org/10.1145/1404520.1404522
- [R66] Dagenais et al. 2010, ICSE. https://doi.org/10.1145/1806799.1806842
- [R67] Ju et al. 2021, ICSE. https://arxiv.org/abs/2103.05055
- [R68] Nam et al. 2024, ICSE. https://arxiv.org/abs/2307.08177

AI-written code
- [R69] Shen & Tamkin 2026. https://arxiv.org/abs/2601.20245 (pre-registration: https://osf.io/w49e7)
- [R70] Prather et al. 2024, ICER. https://arxiv.org/abs/2405.17739
- [R71] Kazemitabaar et al. 2023, CHI. https://doi.org/10.1145/3544548.3580919
- [R72] Perry et al. 2023, CCS. https://doi.org/10.1145/3576915.3623157
- [R73] Vaithilingam, Zhang & Glassman 2022, CHI EA. https://doi.org/10.1145/3491101.3519665
- [R74] Barke, James & Polikarpova 2023, OOPSLA. https://arxiv.org/abs/2206.15000
- [R75] Liang, Yang & Myers 2024, ICSE. https://arxiv.org/abs/2303.17125
- [R76] Mozannar et al. 2024, CHI. https://arxiv.org/abs/2210.14306
- [R77] Tang et al. 2024, VL/HCC. https://doi.org/10.1109/VL/HCC60511.2024.00015
- [R78] Lee et al. 2025, CHI. https://doi.org/10.1145/3706598.3713778
- [R79] Becker et al. (METR) 2025. https://arxiv.org/abs/2507.09089
- [R80] Alami, Jensen & Ernst 2025. https://arxiv.org/abs/2502.15963
- [R81] Vella & Blincoe 2026. https://arxiv.org/abs/2605.23135
- [R82] Duma et al. 2026, EASE. https://arxiv.org/abs/2605.02273
- [R83] Watanabe et al. 2025. https://arxiv.org/abs/2509.14745

Practitioner
- [R84] Nielsen 2018, "Augmenting Long-term Memory." http://augmentingcognition.com/ltm.html
- [R85] Hermans 2021, *The Programmer's Brain* (Manning). https://www.manning.com/books/the-programmers-brain


## Sources not accessed

- Full texts of Brooks 1983, Soloway & Ehrlich 1984, Pennington 1987 and Letovsky 1987. They are paywalled, so I relied on secondary descriptions.
- Mäntylä & Lassenius 2009 full text. Its 75:25 split is confirmed only through Beller 2014.
- Tao et al. 2012 PDF (HTTP 403). It is not used.
- LaToza et al. ICSE 2006 PDF (connection refused). I used the companion Microsoft technical report instead.
- "10 Things Software Developers Should Learn about Learning" (CACM, HTTP 403). It is not used.
- Full texts of Rowland 2014 and Latimier 2021 (Springer/APA). I took their effect sizes from search excerpts and secondary summaries, which is marked where used.
- Ebert et al. EMSE 2021. I used their SANER 2019 version instead.

