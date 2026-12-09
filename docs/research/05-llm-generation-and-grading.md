# LLM-generated cards and questions, and LLM grading of free-text answers: what the evidence says

Research for a single-user spaced-repetition app whose lessons and cards are written by Claude and whose free-recall answers may be graded by an LLM. Checked 2026-10-17. Each claim is checked against its primary source: the full text where I could get it, otherwise the abstract. Labels used throughout:

- **Strength:** strong (several independent controlled studies agree), moderate (one solid study or several weaker ones), weak (a single small study, practitioner report, or abstract only), contested (credible sources disagree).
- **Provenance:** peer-reviewed, preprint, benchmark, official documentation, or named practitioner.
- **[inference]:** my reasoning, not something a source states.

## Summary

1. **Make Again vs pass the main grading decision, and treat Hard/Good/Easy as a lower-confidence second step.** LLM graders do well on fully right and fully wrong answers and get much worse on partly correct ones ([Gurin Schleifer et al. 2026](https://arxiv.org/abs/2605.07647); [Grévisse 2024](https://doi.org/10.1186/s12909-024-06026-5)). Agreement rises when grading is collapsed to two levels ([Capdehourat et al. 2025](https://arxiv.org/abs/2503.18072); [Kortemeyer 2024](https://arxiv.org/abs/2309.09338)). For FSRS, Hard is a pass ([Anki manual](https://docs.ankiweb.net/deck-options.html)). Strength: moderate.
2. **Split each reference answer into required idea units and grade against them.** This is the best-evidenced fix for overconfident grading of recall in humans ([Lipko et al. 2009](https://doi.org/10.1037/a0017599); [Dunlosky et al. 2011](https://doi.org/10.1080/17470218.2010.502239)). Rubrics plus reasoning also improved LLM scoring accuracy ([Lee et al. 2024](https://arxiv.org/abs/2312.03748)). Applying the human result to LLMs is [inference].
3. **Expect a third to a half of generated cards to need rework, mostly because of how they are built.** Use review outcomes, not an LLM judge, to find bad cards ([Kirkby & Matuschak, Memory Machines](https://memory-machines.com/report)). Strength: moderate (one large practitioner benchmark, consistent with smaller reports).
4. **Use deterministic checks for format-level flaws, and don't make one LLM judge the quality gate.** Rules beat GPT-4 at flaw detection ([Moore et al. 2023](https://arxiv.org/abs/2307.08161)). LLM judges of item quality agree weakly with experts and with each other ([Chen et al. 2026, CLAIM](https://arxiv.org/abs/2609.26087); [Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf)). Strength: moderate.
5. **Guard the grader against leniency on vague answers and against rewarding length.** Judges miss most under-specified answers ([Thakur et al. 2025](https://arxiv.org/abs/2406.12624)). Automated evaluators accept long answers that contain hallucinated content ([Kamalloo et al. 2023](https://aclanthology.org/2023.acl-long.307)). GPT-4 grades correlate more with answer length than human grades do ([Grévisse 2024](https://doi.org/10.1186/s12909-024-06026-5)). Strength: moderate.
6. **Put a few of your own labeled examples in the grader prompt, especially partly correct ones.** Few-shot helps short-answer scoring, and the mid-range gap narrows as task-specific examples increase ([Gurin Schleifer et al. 2026](https://arxiv.org/abs/2605.07647); [Lee et al. 2024](https://arxiv.org/abs/2312.03748); [Lai et al. 2025](https://arxiv.org/abs/2505.07247)). Labeled examples from the same passage also improved LLM judgments of card quality ([Memory Machines](https://memory-machines.com/report)). Strength: moderate.
7. **Ground every card in a quoted source span, and check support separately. Expect checkers to be about 75% accurate, not perfect.** ([Tang et al. 2024, MiniCheck](https://arxiv.org/abs/2404.10774); [Anthropic, Reduce hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations)). Strength: moderate.
8. **For worked or computational explanations, sample several times and keep only answers that agree.** Self-consistency cut failed ChatGPT math help from 32% to about 0% (algebra) and 13% (statistics) ([Pardos & Bhandari 2024](https://doi.org/10.1371/journal.pone.0304013)). Strength: moderate.
9. **Prefer a different model family for grading than for generating, or at least watch for it.** LLM judges favor their own and LLM-like text ([Panickssery et al. 2024](https://arxiv.org/abs/2404.13076); [Wataoka et al. 2024](https://arxiv.org/abs/2410.21819); [Laurito et al. 2025](https://doi.org/10.1073/pnas.2415697122)). No study tests this in reference-based short-answer grading, so it is weak and indirect for this app.
10. **Fully generated decks give up the learning benefit of writing your own cards (d = 0.45)** ([Pan et al. 2022/2023](https://doi.org/10.1037/mac0000083)). Whether editing an LLM draft gets that benefit back is untested.

## Findings by subtopic

### A. How good are LLM-generated cards, questions, and explanations compared with expert-written ones?

| # | Claim | Source and provenance | Data | Metric / effect | Strength |
|---|---|---|---|---|---|
| A1 | Current frontier models still write unusable SR prompts 36% to 52% of the time; older or smaller models up to 74%. Construction, not targeting, is the main failure. | [Kirkby & Matuschak, Memory Machines (2026)](https://memory-machines.com/report). Named-practitioner benchmark. | About 1,500 highlight-anchored prompts from 93 sources, labeled in 4 tiers by the authors and a small community. | Unusable (tier T0+T1): GPT-5.2 36%, Opus 4.5 50%, Sonnet 4.5 52%, GPT-4o 71%, Claude 3 Haiku 74%, trivia-prompt control 75%. Off-target (T0) is "most around 10%, with a few reaching higher". T1 "needs refactor" is 26% to 60%. | Moderate. Large and recent, but not peer reviewed; no human-human agreement reported. |
| A2 | GPT-4 MCQs were close to human ones on most criteria but had more multiple-correct-answer and giveaway-distractor flaws. | [Doughty et al., ACE 2024](https://arxiv.org/abs/2312.03173). Peer-reviewed. | 651 GPT-4 vs 449 human MCQs, 246 learning objectives, 6 Python courses. | 81.7% of generated MCQs passed all criteria. Multiple correct answers 4.9% vs 1.1% human. Giveaway distractors 4.0% vs 0.9% (p = 0.002). | Moderate |
| A3 | GPT-4o MCQs were easier and tested lower-order skills. Expert reviewers found more problems than in human items. | [Law et al., BMC Med Educ 2025](https://doi.org/10.1186/s12909-025-06796-6). Peer-reviewed prospective cohort. | 2 x 100 MCQs, 24 candidates for an emergency-medicine licensing exam. | Difficulty index 0.78 vs 0.69 (p < 0.01). Discrimination similar (0.22 vs 0.26). Factual inaccuracy 6% vs 4%. Inappropriate difficulty 14% vs 1%. Lower-order skew χ² = 14.27, p = 0.003. 24.5 vs 96 person-hours. | Moderate (small N) |
| A4 | Every study in a systematic review contained faulty LLM-generated questions. | [Artsi et al., BMC Med Educ 2024](https://doi.org/10.1186/s12909-024-05239-y). Peer-reviewed systematic review. | 8 studies (mostly GPT-3.5), to Nov 2023. | "All studies presented faulty questions that were deemed inappropriate for medical exams." | Moderate (older models) |
| A5 | Critique-and-revise generated items matched expert-written standardized items on IRT measures in real classes. | [Isley et al. 2025](https://arxiv.org/abs/2508.08314). Preprint field study. | 91 classes, about 1,700 students, IRT. | AI items easier (about 60% vs 39% correct; δβ = −0.79, 95% CrI [−0.94, −0.65]). Discrimination 1.3 vs 1.2 (Pr(δα > 0) ≈ 0.85). No ablation of the refinement loop. | Moderate for "comparable psychometrics"; none for "refinement caused it". |
| A6 | Students who got LLM-generated retrieval practice scored higher. | [An et al. 2025](https://arxiv.org/abs/2507.05629). Preprint, non-randomized week-vs-week comparison. | About 60 students, 2 data-science courses. | 89% vs 73% accuracy. | Weak (confounded design) |
| A7 | ChatGPT-written math hints gave learning gains similar to human tutor hints, but many failed quality checks before mitigation. | [Pardos & Bhandari, PLOS ONE 2024](https://doi.org/10.1371/journal.pone.0304013). Peer-reviewed RCT. | N = 274, 3 x 4 design. | No significant difference in gains vs human tutor hints. "ChatGPT-generated help failed quality checks on 32% of problems", which fell to about 0% (algebra) and 13% (statistics) with self-consistency. | Moderate |
| A8 | LLM code explanations were rated easier to understand and more accurate than student explanations. | [Leinonen et al., ITiCSE 2023](https://arxiv.org/abs/2304.03938). Peer-reviewed. | Course of about 1,000 students, student ratings. | "significantly easier to understand and more accurate summaries" | Weak to moderate (student raters, GPT-3 era, compared with students, not experts) |
| A9 | Learners who make their own flashcards learn more than learners given premade ones. | [Pan, Zung, Imundo, Zhang & Qiu, JARMAC](https://doi.org/10.1037/mac0000083). Peer-reviewed; Crossref lists vol. 12(4), Dec 2023, Semantic Scholar lists 2022. | 6 experiments, 48-hour delayed test. | Memory d = 0.45, 95% CI [0.25, 0.66]. Application d = 0.29 [0.12, 0.45]. | Moderate to strong (6 experiments; abstract only read) |
| A10 | What learners say helps is not the same as what helps them learn. | [Balepur et al. 2024, SMART](https://arxiv.org/abs/2406.15352). Preprint. | 2,684 preferences from 45 students in a flashcard app. | "expressed and observed preferences disagree" | Weak to moderate |
| A11 | GPT-4 writes usable declarative prompts "usually on the first try" only when it is given chosen targets, principles, angle hints and context. It fails on conceptual material. | Matuschak notes: [declarative with guidance](https://notes.andymatuschak.org/zJRDpsHzhrx87XxabV5jqXg), [conceptual failure](https://notes.andymatuschak.org/zGkLPdiEs7Qohkesq7TNiBe). Named practitioner. | Informal personal experiments. | Generated prompts "reinforce information, not understanding"; "a simple hint doesn't suffice." | Weak (anecdotal), consistent with A1 and A3 |
| A12 | GPT-4 gave the best flashcards among the 2023 models tested, but the author still treats them as starting points for editing. | [Gossmann 2024](https://www.alexejgossmann.com/LLMs-for-spaced-repetition/). Practitioner blog. | About 100 cards, one blinded rater. | Qualitative. Embedding similarity failed to separate good from bad cards (0.9925 similarity despite a meaning change). | Weak |

**Evaluation methods in use:**
- Item-writing-flaw checklists, usually the 19-criterion IWF rubric ([Moore et al. 2024, SAQUET](https://arxiv.org/abs/2405.20529)).
- Expert ratings and pairwise expert preference ([Yao et al. 2024](https://arxiv.org/abs/2410.13191)).
- Psychometrics: difficulty, discrimination, IRT (A3, A5).
- Learner outcomes (A6, A7, A9).
- Multi-dimension rubrics such as QGEval's 7 dimensions: fluency, clarity, conciseness, relevance, consistency, answerability, answer consistency ([Fu et al. 2024](https://arxiv.org/abs/2406.05707)). QGEval found that "existing metrics fail to align well with human judgments", and that most QG models do poorly on answerability and answer consistency.
- Overlap metrics such as BLEU and ROUGE, which do not track human judgments of question quality ([SAQUET](https://arxiv.org/abs/2405.20529)).
- For SR cards specifically, the only sizeable rubric is Memory Machines' tiers, with failure categories "lacks context", "narrow", "shallow", "solicits multiple responses" and "wordy".

### B. Known failure modes, and mitigations with measured effects

**Failure modes, each with evidence:**
- **Factual errors:** 6% of GPT-4o MCQs vs 4% of human ones (A3). 32% of ChatGPT math help failed quality checks (A7).
- **Multiple correct answers or ambiguity:** 4.9% vs 1.1% (A2). "Solicits multiple responses" was a Memory Machines category. Free-fill items: in CLAIM, fill-in-the-blank generation plateaued at 82.8% to 96.7% depending on model. Errors shifted "between answer-key over-inclusion and omission as rules accumulate" ([Chen et al. 2026](https://arxiv.org/abs/2609.26087)). Free-recall SR cards are open-answer items, so the open-set difficulty probably applies [inference].
- **Answer leakage and cueing:** giveaway distractors 4.0% vs 0.9% (A2). LLMs beat a majority baseline using the answer choices alone in 11 of 12 cases, with gains up to 0.33 ([Balepur et al. 2024](https://arxiv.org/abs/2402.12483)). That is evidence that option sets leak information.
- **Trivial or lower-order questions:** A3. Memory Machines' "shallow" category ("Asks for a textbook list; the passage's main insight is about diminishing marginal returns"). Matuschak's term-definition failure (A11).
- **Non-atomic cards:** the "solicits multiple responses" and "wordy" categories. Gossmann's "What are some disadvantages of Kappa?" example. No study measures an atomicity rate for LLM cards directly.
- **Distractors:** LLMs "can generate some mathematically valid distractors, [but] are less adept at anticipating common errors or misconceptions among real students" ([Feng et al. 2024](https://arxiv.org/abs/2404.02124)).

**Mitigations with measured effects:**

| Mitigation | Evidence | Effect | Strength |
|---|---|---|---|
| Self-consistency (sample several, keep only agreeing outputs) | [Pardos & Bhandari 2024](https://doi.org/10.1371/journal.pone.0304013) | Failed help 32% → about 0% (algebra), 13% (statistics) | Moderate |
| Iterative self-critique and correction (MCQ) | [Yao et al. 2024, MCQG-SRefine](https://arxiv.org/abs/2410.13191) | Human expert preference 72.5% win, 10% tie, 17.5% loss vs GPT-4 alone. Bundled with expert prompt engineering, so the critique effect is not isolated. 30% of best outputs came from round 1. | Weak to moderate |
| Iterative critique and revision at scale | [Isley et al. 2025](https://arxiv.org/abs/2508.08314) | Items psychometrically comparable to experts' (A5). No single-pass control. | Weak for the loop itself |
| Generate-then-attack, few-shot from accepted and rejected items, mined rules | [Chen et al. 2026, CLAIM](https://arxiv.org/abs/2609.26087) | 97.8% pass under the deployed evaluator, but cross-vendor judges agree with it at kappa about 0.13. MCQ format compliance saturates at ≥98% under "a dozen static rules". | Moderate for format; weak for quality |
| Rule checks plus chained revision | Firoozi et al. 2025, as summarized in [Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf) | 20 items: 17 flawless, but only 14 kept the intended content ("a fluent repair may change what the question tests") | Weak |
| Revision judged by outside raters | Iembo et al. 2026, via [Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf) | External raters found "no significant aggregate change"; calibrated author raters favored the revisions | Weak; shows evaluator dependence |
| Retrieval grounding for SR content | [Kaczmarek et al. 2025](https://arxiv.org/abs/2503.01859) | Annotators rated relevance, credibility and coherence better with the improved RAG pipeline (medical, Polish) | Weak to moderate |
| Giving principles to the generator | [Matuschak note](https://notes.andymatuschak.org/zPXE9jtKyU7AQRBmAUQrbWQ) | "they sometimes seem to matter a lot and sometimes not" | Weak (informal) |
| Human review | All of A2 to A4 conclude it is still required. Law et al.: "Human review remains essential." | Not quantified as an intervention | Moderate (consensus) |

The review summarizing this area says: "Revision evidence is mixed, and the associations reported in prior work do not establish the effects of repair" ([Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf)).

### C. How well do LLM judges detect flaws in generated items?

| # | Finding | Source | Metric | Strength |
|---|---|---|---|---|
| C1 | Rule-based checks beat GPT-4 at finding item-writing flaws. | [Moore et al., EC-TEL 2023](https://arxiv.org/abs/2307.08161). 200 student-written MCQs, 4 domains, 19 IWFs. | Rules found 91% of human-flagged flaws, GPT-4 79%. Domain micro-F1 .30–.70 vs .25–.36 (figures as summarized by Moore & Diana 2026). | Moderate |
| C2 | High headline accuracy can hide weak flaw detection. | [SAQUET](https://arxiv.org/abs/2405.20529); critique in [Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf) | SAQUET "accuracy rate of over 94%" (94.13% over 5,149 item-criterion decisions), but exact match is only 38%. Always predicting "no flaw" would score 1 − 356/5149 = 93.09%. | Strong (arithmetic from published counts) |
| C3 | LLM judges miss most flaws in some settings. | Wu et al. 2026; Gérard et al. 2026 (both via [Moore & Diana 2026](https://aclanthology.org/2026.aimecon-wip.58.pdf)) | GPT-4 found 12 of 44 expert flaws (27.3%), including 1 of 23 off-topic flaws. A two-model disagreement-with-key signal had 35.3% sensitivity and 92.9% specificity. | Moderate (secondary summary of primaries) |
| C4 | LLM judges of SR card quality are near coin-flip on "would you keep this card". They do best on criteria visible at writing time. | [Memory Machines](https://memory-machines.com/report) | Binary keep accuracy 52% to 67% (Opus 4.5 64% zero-shot, 67% few-shot). F1: "lacks context" 0.79–0.87 (excluding GPT-OSS 120B at 0.61; the report's own summary is "0.85-0.87 across frontier models"), "solicits multiple responses" 0.32–0.50, "wordy" 0.07–0.37. Opus 4.5 picked the least-preferred prompt 32.6% of the time. | Moderate |
| C5 | Showing the judge labeled examples from the same passage helps a lot. | [Memory Machines](https://memory-machines.com/report) | Sonnet 4.5: precision 56% → 78%, false positives 52% → 17%, kappa with humans 0.61 ± 0.03. "Opus 4.5 performed worse under the same protocol." | Moderate (one study; model-dependent) |
| C6 | Critique criteria used directly as a judge rubric agreed poorly with an expert. | [Yao et al. 2024](https://arxiv.org/abs/2410.13191) | Kappa 0.226, rising to 0.539 after selecting the criteria that correlated with the expert | Weak to moderate |
| C7 | LLM judges of item quality disagree with each other. | [Chen et al. 2026](https://arxiv.org/abs/2609.26087) | Accept/reject kappa about 0.13 at production prevalence; "the judges agree with each other no better" | Moderate |

Memory Machines on why judges miss: "They are weakest at judging the aspects of construction that only emerge through repeated use: clarity and answer stability."

### D. LLM short-answer grading: agreement, consistency, and prompt and rubric design

| # | Finding | Source | Data | Metric | Strength |
|---|---|---|---|---|---|
| D1 | Off-the-shelf GPT-4 roughly matched hand-engineered graders on SciEntsBank and Beetle and trailed specially trained models. Giving the reference answer hurt on Beetle. | [Kortemeyer, Discover AI 2024](https://arxiv.org/abs/2309.09338). Peer-reviewed. | SciEntsBank (about 10k answers), Beetle (about 3k) | SciEntsBank F1: 2-way 0.744, no reference 0.731, 3-way w-F1 0.729. Beetle: no reference 0.651, 2-way 0.611, 3-way 0.516. "for Beetle, providing a reference answer lowered its performance". Author notes possible training-data contamination. | Moderate |
| D2 | Zero- and few-shot LLMs did poorly on ASAP-SAS and well on simple items. Supervised BERT was better. | [Chamieh, Zesch & Giebermann, BEA 2024](https://aclanthology.org/2024.bea-1.25) | ASAP-SAS, Powergrading, MindReading | QWK on ASAP: GPT-4 0-shot .26, 3-shot .30; supervised BERT .74. Powergrading: GPT-4 0-shot .86 vs BERT .94. "a performance level that is not feasible for practical purposes" | Moderate |
| D3 | On a 7-dataset benchmark, GPT-4o had the lowest error but still more than double human error. | [Meyer, Breuer & Fürst, ASAG2024](https://arxiv.org/abs/2409.18596). Benchmark. | 7 datasets, about 19k triplets including Beetle and SciEntsBank | Mean wRMSE: GPT-4o 0.27, GPT-3.5 0.30, cosine-embedding baseline 0.34, mean predictor 0.40, human about 0.1 | Moderate |
| D4 | GPT-4 near human agreement on simple formative items. | [Henkel et al. 2023](https://arxiv.org/abs/2310.18373); [Henkel et al. 2024](https://arxiv.org/abs/2405.02985) | 1,068 Ghanaian reading answers; K-12 science and history quizzes | QWK 0.92 / F1 0.89; kappa 0.70 vs human 0.75 | Moderate |
| D5 | GPT-4 gave lower grades than teachers, with few false passes but many false fails. Short answer keys made grades lower and less stable. | [Grévisse, BMC Med Educ 2024](https://doi.org/10.1186/s12909-024-06026-5) | 2,288 answers, 12 courses, 3 languages | Mean grade 0.65 vs human 0.68. "few false positives... but... a high number of false negatives". Grade vs answer length r: GPT-4 0.218, human 0.046. Key length vs grade difference r = −0.11. | Moderate |
| D6 | All AI graders fail on partly correct answers. More task-specific examples reduce the gap. | [Gurin Schleifer et al. 2026](https://arxiv.org/abs/2605.07647). Preprint. | 2 biology items, 152 test responses each, GPT-5.2, GPT-4o, Claude Opus 4.5 (10-shot) | "excellent... on the extremes"; "substantial degradation... in the middle range". No GPT-5.2 advantage over GPT-4o. "Claude's performance oscillates dramatically" across the two items. | Weak to moderate |
| D7 | Collapsing to binary improves accuracy. Results depend on prompt wording. | [Capdehourat et al. 2025](https://arxiv.org/abs/2503.18072) | Spanish open-ended items | More than 95% on 3 levels and more than 98% on binary. "notably sensitive to prompt styles" | Weak to moderate |
| D8 | Rubric plus item stem plus chain of thought helps; chain of thought alone does not. | [Lee et al., C&E:AI 2024](https://arxiv.org/abs/2312.03748) | 6 science tasks, 1,650 responses | Few-shot .67 vs zero-shot .60. CoT alone no change. CoT with stem and rubric +13.44% (zero-shot), +3.7% (few-shot). | Moderate |
| D9 | Few-shot helps. Removing scoring guidelines hurts. Science items are hardest. | [Lai et al. 2025, SAS-Bench](https://arxiv.org/abs/2505.07247). Benchmark. | 1,030 questions, 4,109 expert-annotated responses (Gaokao) | Qualitative from the abstract and figures | Weak to moderate |
| D10 | Traditional or fine-tuned models still beat prompted GPT-4 on some datasets. | [Ferreira Mello et al., LAK 2025](https://doi.org/10.1145/3706468.3706481) | Multilingual ASAG | "traditional machine learning models outperform LLMs" | Moderate (abstract only) |
| D11 | High correlation can coexist with low exact agreement. | [Byun et al. 2025](https://arxiv.org/abs/2511.10819) | About 50 students, 5 quizzes, GPT-4o | r up to 0.98, but exact agreement only 55% | Weak |
| D12 | Repeated runs are highly consistent when averaged. | [Tseng et al. 2025, CodEv](https://arxiv.org/abs/2501.10421) | Code grading, 20 repeats | ICC(2,k) > 0.97. ICC(2,k) measures the reliability of the average of k runs, so it overstates single-run stability [inference]. | Weak |
| D13 | Anthropic's guidance on LLM grading. | [Anthropic, Develop tests](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests). Official documentation. | n/a | "Have detailed, clear rubrics". "Empirical or specific: ...output only 'correct' or 'incorrect'". "Encourage reasoning" (thinking on). A code comment says it is "Generally best practice to use a different model to evaluate than the model used to generate the evaluated output." | Official guidance, not measured |

**Datasets to know:**
- SciEntsBank and Beetle (SemEval-2013): 2-way, 3-way and 5-way labels.
- ASAP-SAS (Kaggle), Powergrading, Mohler, SAF, CU-NLP, DigiKlausur, Stita (all combined in [ASAG2024 on Hugging Face](https://huggingface.co/datasets/Meyerger/ASAG2024)).
- [SAS-Bench](https://huggingface.co/datasets/aleversn/SAS-Bench).
- ROARs ([Henkel et al. 2023](https://arxiv.org/abs/2310.18373)).
- For answer equivalence, closer to flashcard recall: NQ-Open human re-judgments ([Kamalloo et al. 2023](https://aclanthology.org/2023.acl-long.307)), TriviaQA judge study ([Thakur et al. 2025](https://arxiv.org/abs/2406.12624)), PEDANTS rubrics and data ([Li et al. 2024](https://arxiv.org/abs/2402.11161)).

### E. Judge biases: leniency, verbosity, self-preference, position, injection

| # | Bias | Source | Metric | Strength |
|---|---|---|---|---|
| E1 | **Leniency when unsure; misses under-specified answers.** | [Thakur et al., GEM 2025](https://arxiv.org/abs/2406.12624). TriviaQA, 13 judges, 9 exam-takers. | Human-human Scott's π 96.2. Best judges about 0.87–0.88. When uncertain, judges call answers correct with P+: GPT-4 0.69, Llama-3-70B 0.90, Llama-2-70B 0.99. GPT-4 Turbo recalls 98.3% of "incorrect entity" errors but only 33.9% of "under-specified" ones. "judge models struggle with under-specified answers and exhibit leniency, reducing evaluation consistency." High percent agreement can hide score gaps of more than 10 points. | Moderate for short-answer correctness |
| E2 | **Long answers with hallucinated extras get accepted.** | [Kamalloo et al., ACL 2023](https://aclanthology.org/2023.acl-long.307) | "Automated evaluation models often deem the hallucinated responses correct". InstructGPT-eval wrongly accepted 30 answers (about 10% of 301 questions). LLM eval cut lexical-match false negatives by 70%. Kendall τ with humans 0.75. | Moderate |
| E3 | **Verbosity bias.** | [Saito et al. 2023](https://arxiv.org/abs/2310.10076); [Zheng et al., NeurIPS 2023](https://arxiv.org/abs/2306.05685); [Dubois et al. 2024](https://arxiv.org/abs/2404.04475) | "GPT-4 prefers longer answers more than humans". Under the "repetitive list" attack, GPT-4 failed 8.7% of 23 answers vs 91.3% for Claude-v1 and GPT-3.5. Length control raised AlpacaEval's Spearman correlation with Chatbot Arena from 0.94 to 0.98. In grading: D5's length correlation. | Strong for pairwise preference; moderate for grading |
| E4 | **Self-preference and familiarity.** | [Panickssery et al., NeurIPS 2024](https://arxiv.org/abs/2404.13076); [Wataoka et al. 2024](https://arxiv.org/abs/2410.21819); [Laurito et al., PNAS 2025](https://doi.org/10.1073/pnas.2415697122) | Self-recognition correlates linearly with self-preference. LLMs "assign significantly higher evaluations to outputs with lower perplexity than human evaluators". LLMs consistently prefer LLM-written descriptions. Zheng et al. explicitly "cannot determine whether the models exhibit a self-enhancement bias". | Moderate in general; untested for reference-based grading |
| E5 | **Position bias** (pairwise only). | [Zheng et al. 2023](https://arxiv.org/abs/2306.05685) | GPT-4 gave consistent verdicts after swapping answer order only 65% of the time | Strong; low relevance to single-answer grading |
| E6 | **Many more bias types exist.** | [Ye et al., ICLR 2025, CALM](https://arxiv.org/abs/2410.02736) | 12 bias types; "significant biases persist in certain specific tasks" | Moderate (abstract-level read) |
| E7 | **Prompt injection.** | [Li et al. 2026](https://arxiv.org/abs/2606.03090) | Rubric-based LLM graders "remain highly vulnerable" | Moderate; low relevance for a single honest user |
| E8 | **Reference-guided judging helps on reasoning.** | [Zheng et al. 2023](https://arxiv.org/abs/2306.05685) | Math judging failure rate fell from 70% to 15% (10 questions) | Weak (tiny N) |

### F. Can an LLM fairly grade free recall against a reference for SR? (synthesis)

No study I found tests LLM grading of flashcard free recall and its downstream effect on scheduling or retention. The arXiv searches "flashcard(s)/spaced repetition AND LLM/language model" returned system papers, not grading evaluations: [Memdora](https://arxiv.org/abs/2607.25096), [SmartFlash](https://arxiv.org/abs/2602.14431), [Kaczmarek et al.](https://arxiv.org/abs/2503.01859). The evidence that does exist comes from three adjacent areas.

1. **Clear cases are easy; partial cases are hard.** Short factual answers that are clearly right or wrong are graded at near-human levels (D4, E1 best judges, D6 extremes). Errors concentrate in partial, vague or under-specified answers (D6, E1 33.9%, D5 partial credit given to answers humans marked fully right or fully wrong). In FSRS terms, those are the Again-vs-Hard and Hard-vs-Good boundaries. The [Anki manual](https://docs.ankiweb.net/deck-options.html) says "Hard should not be used when you forgot the answer; it is a passing grade, not a failing grade" and "If you press 'Hard' when you have failed to recall the information, all intervals will be unreasonably high."
2. **Fewer grade levels give better agreement.** 2-way beats 3-way (D1: Beetle 0.611 vs 0.516). Binary beats 3-level (D7). Distinguishing Good from Easy depends on retrieval effort, which the grader cannot see in the text; the answer's text carries little of that signal [inference].
3. **Leniency vs strictness is contested and depends on how the task is framed.** It is lenient for "correct or not when unsure" judgments (E1, E2). It was strict, with many false negatives, for partial-credit grading against short keys (D5). Hypotheses I considered:
   - (a) Model differences: rejected as the full explanation, because GPT-4 appears on both sides.
   - (b) Key quality: supported by D5's short-key effect.
   - (c) Framing as binary acceptance vs points deduction: plausible, not directly tested.
   - (d) Domain: possible, not tested.
4. **Humans grading their own recall are worse.** With no standard, middle schoolers gave credit to 73% of their commission errors; with the full definition, 44%. Idea-unit standards reduced overconfidence further ([Lipko et al. 2009](https://doi.org/10.1037/a0017599)). College students were "overconfident even when they graded other students' responses", and idea units reduced it ([Dunlosky et al. 2011](https://doi.org/10.1080/17470218.2010.502239)). So the baseline an LLM grader replaces (self-rating after seeing the answer) is itself biased toward leniency. That makes an LLM grader plausibly no worse at the pass/fail boundary [inference].
5. **Verbosity and self-preference.** A learner's answer in their own words differs from a Claude-written reference. The familiarity effect (E4, Wataoka) predicts a small penalty for unfamiliar phrasing and a small reward for LLM-like phrasing [inference; not measured in reference-based grading]. The length correlation (D5) and acceptance of padded answers (E2) predict that longer answers get more credit.

Verdict: an LLM can fairly make the pass/fail call on short free-recall answers that are clearly right or wrong. It is unreliable on partial answers and on the finer 4-level grade. Confidence: medium.

### G. Grounding generated content in a source and measuring faithfulness

| # | Finding | Source | Metric | Strength |
|---|---|---|---|---|
| G1 | Sentence-level grounding checks are about 75% balanced accuracy, even for frontier models; small trained checkers match them. | [Tang, Laban & Durrett, EMNLP 2024, MiniCheck](https://arxiv.org/abs/2404.10774). Benchmark: LLM-AggreFact, 10 datasets. | BAcc: GPT-4 75.3, Claude-3 Opus 74.1, MiniCheck-FT5 (770M) 74.7, "400x lower cost" | Strong (benchmark) |
| G2 | Breaking text into atomic facts and checking each against a source is a standard factuality method. | [Min et al., EMNLP 2023, FActScore](https://arxiv.org/abs/2305.14251) | ChatGPT 58% of atomic facts supported (biographies). Automated estimator error under 2%. | Strong |
| G3 | Summaries still add unsupported content at measurable rates. | [Vectara hallucination leaderboard](https://github.com/vectara/hallucination-leaderboard), updated 2026-10-16. Benchmark scored by one judge model (HHEM-2.3). | Claude models 9.8%–12.2% (e.g. opus-4-5 10.9%); best 1.8%, worst 24.2% | Moderate (judge-relative) |
| G4 | Grounding benchmarks need several judges because single judges are biased. | [Jacovi et al. 2025, FACTS Grounding](https://arxiv.org/abs/2501.03200) | Methodology: score aggregated over "multiple judge models to mitigate evaluation bias" | Moderate |
| G5 | Models use information in the middle of long contexts poorly. | [Liu et al., TACL 2024, Lost in the Middle](https://arxiv.org/abs/2307.03172) | Performance "significantly degrades" for mid-context evidence | Strong (2023-era models; newer models may differ) |
| G6 | Vendor mitigation guidance. | [Anthropic, Reduce hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations) | Allow "I don't know". For documents over 20k tokens, "extract word-for-word quotes first". "Verify with citations... If it can't find a quote, it must retract the claim." Best-of-N comparison. "they don't eliminate them entirely." | Official guidance, not measured |
| G7 | Reference-free RAG metrics exist (faithfulness, relevance). | [Es et al. 2023, Ragas](https://arxiv.org/abs/2309.15217) | Framework, no human-agreement headline | Weak as evidence |
| G8 | Code-diff grounding: LLM commit messages are rated well by humans, but these studies report no faithfulness or hallucination rate. | [Xue et al. 2024](https://arxiv.org/abs/2404.14824) | Manual "Accuracy"/"Integrity" metrics; no hallucination rate | Weak; a gap |

### H. The prompt-writing canon, and how well LLMs follow it

- **Wozniak, [20 rules](https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge) (1999).** Key rules: 4, minimum information ("make it as simple as possible"); 9, avoid sets; 10, avoid enumerations; 11, combat interference ("even the simplest items can be completely intractable if they are similar to other items"); 16, context cues simplify wording; 18, provide sources. Named practitioner, decades of SuperMemo experience, no controlled trials.
- **Matuschak, [How to write good prompts](https://andymatuschak.org/prompts/) (2020).** Five properties: focused, precise ("Vague questions will elicit vague answers"), consistent, tractable ("prompts which you can almost always answer correctly"), effortful. No mention of LLMs.
- **Nielsen, [Augmenting Long-term Memory](http://augmentingcognition.com/ltm.html) (2018).** Make "most Anki questions and answers as atomic as possible". "making Anki cards is an act of understanding in itself". Shared decks are fine for elementary material.
- **Gwern, [Spaced repetition](https://gwern.net/spaced-repetition).** On the parts I could read: premade decks are "more feasible for medicine due to fairly standardized curriculums". Nothing on LLM generation.
- **How well LLMs follow these rules:**
  - The Memory Machines failure categories line up with rule violations. "Lacks context" is rules 11 and 16; "solicits multiple responses" is rules 9 and 10; "wordy" is rule 4.
  - LLMs violate them in 26% to 60% of output (A1), and LLM judges detect the vaguer ones poorly (C4: "wordy" F1 0.07–0.37).
  - Matuschak reports the term-definition default (A11), and Law et al. measured the lower-order skew (A3).
  - In CLAIM, adding rules to the prompt hit diminishing returns: errors moved rather than disappeared (B).
  - Strength: moderate.

### I. Earlier notes (~/learn-deprecated/docs/research/): verified and flagged

- **Flagged wrong.** `question-model-benchmark-2026-09-12/sources.md` says "Model judges have documented position, verbosity, and self-preference biases" and cites only Zheng et al. 2023. Position and verbosity check out. Self-preference does not: Zheng writes, "Due to limited data and small differences, our study cannot determine whether the models exhibit a self-enhancement bias." Cite [Panickssery et al. 2024](https://arxiv.org/abs/2404.13076) and [Wataoka et al. 2024](https://arxiv.org/abs/2410.21819) for that claim.
- **Verified.** `prompt-writing-principles.md` describes Matuschak's notes accurately. The source wording is "sometimes seem to matter a lot and sometimes not"; the note's paraphrase is fair.
- **Not re-verified (local data).** `card-atomicity-audit.md` (127 cards, one reader, 59% atomic, the ambiguous-cue group at 21% Again) and `fable-grader-eval-2026-09-07.md` (12 synthetic cases) rest on the private deck and synthetic fixtures. I did not re-query the database. Their qualitative patterns fit the literature:
  - Ambiguous and interfering cues fail most. This matches Wozniak rule 11 and Memory Machines' "lacks context".
  - The grader demanded the reference's exact phrasing. This matches the short-key effects (D5) and familiarity bias (E4) [inference].
  - The same answer was graded differently on different reviews. This matches the run-to-run variation noted in D12 and D7.
  - These are consistency observations, not independent evidence.

## Verdict (confidence per claim)

| Claim | Confidence |
|---|---|
| LLM-written SR cards need substantial rework (about 1/3 to 1/2 unusable even for frontier models) | Medium |
| LLM-generated MCQs reach near-expert psychometrics but contain more factual, ambiguity and giveaway flaws, and skew to lower-order skills | High |
| A single LLM judge is not a reliable quality gate for items; deterministic rules beat it on format flaws | Medium-high |
| LLM graders are reliable on clear right/wrong short answers and unreliable on partly correct ones | High |
| Binary pass/fail grading agrees with humans better than multi-level grading | Medium |
| LLM judges are lenient on under-specified answers and reward length or padding | Medium |
| Self-preference meaningfully distorts reference-based grading of a learner's own words | Low (indirect) |
| Rubric and idea-unit decomposition plus few-shot examples improve grading | Medium |
| Self-consistency reduces errors in generated explanations | Medium |
| Critique-and-revise loops improve generated items | Low-medium (gains are confounded; no clean ablations) |
| Grounding checkers catch most but not all unsupported claims (about 75% BAcc) | High |
| Fully generated decks forgo a real generation benefit | Medium-high |

## Disagreements and open questions

- **Lenient or strict?** Thakur et al. and Kamalloo et al. find leniency. Grévisse found GPT-4 stricter than teachers, with many false negatives. Rodrigues et al. 2025 reportedly find GPT-4 more lenient, but I could not read that paper. The likely explanation is task framing and key quality (section F). Contested.
- **Does giving the reference answer help?** It hurt on Beetle (D1). Reference-guided judging helped on math (E8). Short keys hurt (D5). Probably the reference's quality and scope matter more than whether one is present [inference].
- **Prompted LLM or fine-tuned model?** ASAG2024 puts GPT-4o first. Chamieh et al., Ferreira Mello et al. and Gurin Schleifer et al. put fine-tuned or traditional models first. The datasets and metrics differ. A single-user app cannot fine-tune on a few hundred reviews, so this is mostly moot for it.
- **Do newer models fix grading?** Gurin Schleifer et al. found no GPT-5.2 advantage over GPT-4o, and Claude Opus 4.5 swung from best to worst between two items. Memory Machines found Opus 4.5 worse than Sonnet 4.5 under grounded judging. The evidence does not show steady gains from newer models.
- **Does critique-and-revise help?** It was positive in MCQG-SRefine, untested in Isley et al., and mixed in the review. CLAIM shows rule accumulation shifting errors around.
- **Do LLM-generated questions improve learning, not just psychometrics?** The only learning-outcome studies are A6 (confounded) and A7 (hints, not cards). Pan et al. show premade cards are worse than self-made ones.
- **Gap: no study links LLM grading errors to FSRS scheduling or retention outcomes.** No study measures self-preference in reference-based short-answer grading. No study gives faithfulness rates for content generated from code diffs.

## Implications for a single-user card-lesson app

1. **Two-stage grading.** First decide "recalled vs not" (Again vs pass) under a strict rubric. Then pick Hard/Good/Easy as a separate, lower-stakes step. Reasons: D6, D7, D1, and the Anki manual on Hard. Log both decisions so false fails and false passes can be measured separately.
2. **Store required idea units with each card**, for example a `required` list taken from the reference, and have the grader mark each one present or absent before rating. Reasons: Lipko 2009 and Dunlosky 2011 (idea units cut overconfidence in human recall grading), D8 (rubric plus reasoning), D9 (guidelines matter), D5 (short or under-specified keys cause erratic grades). Applying this to LLMs is [inference].
3. **Write explicit anti-leniency rules with worked examples.** Vague, generic or adjacent-concept answers fail unless the card's note allows them. Extra correct content earns nothing, and extra wrong content counts against. Reasons: E1 (33.9% recall on under-specified answers), E2, E3, D5 length correlation.
4. **Build a small private calibration set from your own reviews:** 30 to 60 cases, heavy on partial and disputed answers, with labels fixed before running models. Use some as few-shot examples and hold the rest out for regression. Report false-pass and false-fail rates, not just agreement. Reasons: D6 (mid-range gap narrows with examples), C5 (same-passage examples raised judge precision 56% → 78%), D11 (correlation hides disagreement), E1 (percent agreement misleads).
5. **Use a different model family for grading than for generating, where practical, and audit for phrasing bias.** Check whether answers that paraphrase the reference's wording get higher grades than equally correct answers in your own words. Reasons: E4, and Anthropic's eval guidance (D13). Evidence for this specific setting is weak.
6. **Treat review outcomes as the main card-quality signal.** Look at repeated Again, Hard on answers that were correct, disputes, and two cards being answered with each other's references. Don't rely on a generation-time LLM judge. Reasons: C4 (judges can't predict answer stability), A1, and the local audit's interference pattern (local, unverified).
7. **Add deterministic pre-checks before a card enters the deck:** "and"/list or enumeration answers, reference or token overlap between prompt and answer (leakage), reference length limits, duplicate or near-duplicate cues across cards (interference). Reasons: C1 (rules beat GPT-4), CLAIM (static rules saturate format compliance), B (cueing, multiple answers), Wozniak rules 9–11. Use an LLM judge only for the categories it detects well ("lacks context": F1 0.79–0.87, excluding GPT-OSS 120B at 0.61) and route the rest to review-outcome monitoring.
8. **Ask the generator for specific angles on conceptual material** (purpose, application, contrast, example), not definitions. Expect a pull back toward term-definition cards. Reasons: A11, A3, Memory Machines' "shallow" category.
9. **Ground each card in quoted source spans.** Store the span with the card. Pass only the relevant chunk, not the whole document. Run a separate support check; the best checkers reach about 75% balanced accuracy, so expect a meaningful share of errors in both directions. Reasons: G1, G5, G6.
10. **For explanations with computation or code behavior, generate several times and accept only matching results.** Otherwise flag the explanation. Reason: A7 (32% → about 0%/13% with self-consistency).
11. **Keep a light step where the owner writes or edits.** Approving, editing or adding an example may recover part of the generation benefit. Reason: A9 (d = 0.45 for self-made cards). Whether editing counts as generating is untested [inference].
12. **Low priority:** delimit learner answers in the grader prompt so text in an answer can't act as an instruction (E7). A single honest user has no reason to attack the grader, but accidental instruction-like text is possible.

## References

1. Kirkby, O. & Matuschak, A. (2026). Evaluating LLM-generated flashcards (Memory Machines report). https://memory-machines.com/report
2. Matuschak, A. (2020). How to write good prompts. https://andymatuschak.org/prompts/
3. Matuschak, A. In prompt generation, LLMs lack prompt-writing patterns for complex conceptual material. https://notes.andymatuschak.org/zGkLPdiEs7Qohkesq7TNiBe
4. Matuschak, A. GPT-4 can often generate usable spaced repetition prompts for declarative knowledge... https://notes.andymatuschak.org/zJRDpsHzhrx87XxabV5jqXg
5. Matuschak, A. In prompt generation, LLMs may perform better when given prompt-writing principles. https://notes.andymatuschak.org/zPXE9jtKyU7AQRBmAUQrbWQ
6. Wozniak, P. (1999). Effective learning: Twenty rules of formulating knowledge. https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge
7. Nielsen, M. (2018). Augmenting Long-term Memory. http://augmentingcognition.com/ltm.html
8. Gwern. Spaced repetition for efficient learning. https://gwern.net/spaced-repetition
9. Gossmann, A. (2024). Comparing GPT-4, 3.5, and local LLMs at generating flashcards. https://www.alexejgossmann.com/LLMs-for-spaced-repetition/
10. Pan, S. C., Zung, I., Imundo, M., Zhang, X., & Qiu, Y. User-generated digital flashcards yield better learning than premade flashcards. JARMAC 12(4). https://doi.org/10.1037/mac0000083
11. Balepur, N. et al. (2024). A SMART Mnemonic Sounds like "Glue Tonic". https://arxiv.org/abs/2406.15352
12. Moore, S., Nguyen, H. A., Chen, T., & Stamper, J. (2023). Assessing the quality of MCQs using GPT-4 and rule-based methods. EC-TEL. https://arxiv.org/abs/2307.08161
13. Moore, S., Costello, E., Nguyen, H. A., & Stamper, J. (2024). An Automatic Question Usability Evaluation Toolkit (SAQUET). https://arxiv.org/abs/2405.20529
14. Moore, S. & Diana, N. (2026). AI-Enabled Quality Assurance for Multiple-Choice Assessment Items. AIME-Con WIP. https://aclanthology.org/2026.aimecon-wip.58.pdf
15. Doughty, J. et al. (2024). A Comparative Study of AI-Generated (GPT-4) and Human-crafted MCQs in Programming Education. ACE. https://arxiv.org/abs/2312.03173
16. Law, A. K. et al. (2025). AI versus human-generated MCQs for medical education. BMC Med Educ. https://doi.org/10.1186/s12909-025-06796-6
17. Artsi, Y. et al. (2024). Large language models for generating medical examinations: systematic review. BMC Med Educ. https://doi.org/10.1186/s12909-024-05239-y
18. Isley, C. et al. (2025). Assessing the Quality of AI-Generated Exams: A Large-Scale Field Study. https://arxiv.org/abs/2508.08314
19. An, Y. et al. (2025). Enhancing Student Learning with LLM-Generated Retrieval Practice Questions. https://arxiv.org/abs/2507.05629
20. Yao, Z. et al. (2024). MCQG-SRefine. https://arxiv.org/abs/2410.13191
21. Chen, W. et al. (2026). The Architect, the Adversary, and the Judge (CLAIM). https://arxiv.org/abs/2609.26087
22. Feng, W. et al. (2024). Exploring Automated Distractor Generation for Math MCQs via LLMs. https://arxiv.org/abs/2404.02124
23. Balepur, N., Ravichander, A., & Rudinger, R. (2024). Artifacts or Abduction. https://arxiv.org/abs/2402.12483
24. Fu, W. et al. (2024). QGEval. https://arxiv.org/abs/2406.05707
25. Pardos, Z. A. & Bhandari, S. (2024). ChatGPT-generated help produces learning gains equivalent to human tutor-authored help. PLOS ONE. https://doi.org/10.1371/journal.pone.0304013
26. Leinonen, J. et al. (2023). Comparing Code Explanations Created by Students and LLMs. https://arxiv.org/abs/2304.03938
27. Bastani, H. et al. (2025). Generative AI without guardrails can harm learning. PNAS. https://doi.org/10.1073/pnas.2422633122
28. Kortemeyer, G. (2024). Performance of GPT-4 on Automated Short Answer Grading. Discover AI 4:47. https://arxiv.org/abs/2309.09338
29. Chamieh, I., Zesch, T., & Giebermann, K. (2024). LLMs in Short Answer Scoring. BEA. https://aclanthology.org/2024.bea-1.25
30. Meyer, G., Breuer, P., & Fürst, J. (2024). ASAG2024. https://arxiv.org/abs/2409.18596
31. Lai, P. et al. (2025). SAS-Bench. https://arxiv.org/abs/2505.07247
32. Henkel, O. et al. (2023). Can LLMs Grade Short-Answer Reading Comprehension Questions. https://arxiv.org/abs/2310.18373
33. Henkel, O. et al. (2024). Can Large Language Models Make the Grade? https://arxiv.org/abs/2405.02985
34. Grévisse, C. (2024). LLM-based automatic short answer grading in undergraduate medical education. BMC Med Educ. https://doi.org/10.1186/s12909-024-06026-5
35. Gurin Schleifer, A. V. et al. (2026). Quality-Conditioned Agreement in Automated Short Answer Scoring. https://arxiv.org/abs/2605.07647
36. Lee, G.-G. et al. (2024). Applying LLMs and Chain-of-Thought for Automatic Scoring. C&E:AI. https://arxiv.org/abs/2312.03748
37. Capdehourat, G. et al. (2025). LLMs for automatic grading of open-ended questions in Spanish. https://arxiv.org/abs/2503.18072
38. Ferreira Mello, R. et al. (2025). ASAG in the LLM Era. LAK. https://doi.org/10.1145/3706468.3706481
39. Byun, G., Rajwal, S., & Choi, J. D. (2025). LLM-as-a-Grader. https://arxiv.org/abs/2511.10819
40. Tseng, E.-Q. et al. (2025). CodEv. https://arxiv.org/abs/2501.10421
41. Zheng, L. et al. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS. https://arxiv.org/abs/2306.05685
42. Thakur, A. S. et al. (2025). Judging the Judges. GEM. https://arxiv.org/abs/2406.12624
43. Kamalloo, E. et al. (2023). Evaluating Open-Domain QA in the Era of LLMs. ACL. https://aclanthology.org/2023.acl-long.307
44. Li, Z. et al. (2024). PEDANTS. Findings of EMNLP. https://arxiv.org/abs/2402.11161
45. Saito, K. et al. (2023). Verbosity Bias in Preference Labeling by LLMs. https://arxiv.org/abs/2310.10076
46. Dubois, Y. et al. (2024). Length-Controlled AlpacaEval. https://arxiv.org/abs/2404.04475
47. Panickssery, A., Bowman, S. R., & Feng, S. (2024). LLM Evaluators Recognize and Favor Their Own Generations. NeurIPS. https://arxiv.org/abs/2404.13076
48. Wataoka, K., Takahashi, T., & Ri, R. (2024). Self-Preference Bias in LLM-as-a-Judge. https://arxiv.org/abs/2410.21819
49. Laurito, W. et al. (2025). AI–AI bias. PNAS. https://doi.org/10.1073/pnas.2415697122
50. Ye, J. et al. (2025). Justice or Prejudice? (CALM). ICLR. https://arxiv.org/abs/2410.02736
51. Li, H. et al. (2026). Prompt Injection Attacks on LLM-Based Automatic Grading Systems. https://arxiv.org/abs/2606.03090
52. Lipko, A. R. et al. (2009). Using standards to improve middle school students' accuracy at evaluating the quality of their recall. J Exp Psych: Applied. https://doi.org/10.1037/a0017599
53. Dunlosky, J. et al. (2011). Improving college students' evaluation of text learning using idea-unit standards. QJEP. https://doi.org/10.1080/17470218.2010.502239
54. Anki Manual, Deck Options: FSRS. https://docs.ankiweb.net/deck-options.html
55. Anthropic. Define success criteria and build evaluations. https://platform.claude.com/docs/en/test-and-evaluate/develop-tests
56. Anthropic. Reduce hallucinations. https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations
57. Tang, L., Laban, P., & Durrett, G. (2024). MiniCheck. EMNLP. https://arxiv.org/abs/2404.10774
58. Min, S. et al. (2023). FActScore. EMNLP. https://arxiv.org/abs/2305.14251
59. Jacovi, A. et al. (2025). FACTS Grounding Leaderboard. https://arxiv.org/abs/2501.03200
60. Es, S. et al. (2023). Ragas. https://arxiv.org/abs/2309.15217
61. Liu, N. F. et al. (2023). Lost in the Middle. https://arxiv.org/abs/2307.03172
62. Vectara. Hallucination leaderboard (updated 2026-10-16). https://github.com/vectara/hallucination-leaderboard
63. Kaczmarek, J. I. et al. (2025). Optimizing RAG of Medical Content for Spaced Repetition Learning. https://arxiv.org/abs/2503.01859
64. Xue, P. et al. (2024). Automated Commit Message Generation with LLMs: An Empirical Study and Beyond. https://arxiv.org/abs/2404.14824

Located but not read: Rodrigues, L. A. L. et al. (2025). Is GPT-4 fair? An empirical analysis in automatic short answer grading. C&E:AI. https://doi.org/10.1016/j.caeai.2025.100428 (HTTP 403; abstract unavailable).


## Further gaps

- Several of the review rows I cite were read through Moore & Diana's 2026 summary table, not the original papers: Wu 2026, Gérard 2026, Iembo 2026, Firoozi 2025, and Moore 2023's micro-F1.
- Memory Machines is not peer reviewed and reports no human-human agreement.
- The model names in the local notes (Opus 4.8, Fable 5.1, GPT-6 Astra) don't appear in any external literature, so no published result applies to them directly.
