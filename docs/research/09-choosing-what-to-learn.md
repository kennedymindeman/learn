# 09 — Choosing what to learn from a person's own activity: what research and practice say

Research note for learn issue 4, written 2026-10-17. The question: how can software decide what one specific person should learn next, using signals from their own email, calendar, chat and coding-agent transcripts, notes and repositories? The focus is on things they need but don't yet know. This note establishes what the literature and documented practice say. It does not design the app.

Each claim is tagged with:
- **Study type and population**, where known.
- **Provenance:** peer-reviewed, preprint, official docs, named practitioner, or secondary.
- **Evidence strength:** strong (several meta-analyses or preregistered RCTs agree), moderate (one meta-analysis or several consistent experiments), weak (few or small studies, correlational, or unreplicated), or contested.
- **Confidence that I read the source correctly:** high, medium, or low.

Quotes are verbatim from the abstract or full text. The sources were publisher PDFs, arXiv, Europe PMC, ERIC or OpenAlex. Quotes marked (summarizer) came through a fetch tool that rewrites pages, so treat them as close excerpts rather than exact text.

## Summary

1. **Activity shows what he needs, not what he knows. Probe before teaching or skipping (moderate to strong).**
   - Interaction history predicts code knowledge only weakly. Recently and often touched code got 1.76 more correct answers out of 6 [28]. A model combining authorship and interaction explained 25% of self-rated knowledge [29]. GitHub activity classified library expertise at F ≤ 0.56 [31].
   - People often cannot answer questions about code they wrote and that passed its tests: 27% failed at least one simple question [33].
   - Exposure is not recall. 1 of 85 people could draw the Apple logo [26].
   - Self-ratings correlate only r = .29 with tested ability [25].
   - So a signal from his activity should create a *candidate*. A retrieval question decides whether he already knows it.
2. **Rank candidates by how likely they are to come up again, times how unlikely he is to know them (moderate; theory plus practice).**
   - How often, how recently and at what spacing something appears in a person's environment, email included, predicts whether it will be needed again [11].
   - A rational model of curiosity values knowledge as the sum over items of P(item recurs) × P(knows the right response) [51].
   - Practitioner rule: memorize it if it "seems worth 10 minutes of my time in the future" [10].
   - Skills that are not used decay. Half of the gains were gone in about 6.5 months for accuracy measures [2].
3. **Unresolved and repeated questions are the most direct gap signal on record (moderate).**
   - Clinicians raise 0.57 questions per patient and pursue only 51% of them [16].
   - Developers defer "why" and design questions when the person who knows is unavailable [17].
   - Up to 40% of web queries re-find something already seen [21].
   - Questions he asks a coding agent, and errors he searches for, are the nearest analogues. The most frequent developer searches are for unfamiliar terminology and error messages [20].
4. **In repositories full of AI-generated code, authorship is close to no evidence of understanding (moderate).**
   - Developers learning a library with AI help scored 17% lower on a quiz right after the task (d = 0.74). The biggest gap was on debugging [34].
   - In one small study, 83% of people who wrote an essay with an LLM could not quote a sentence from it [35]. It is a preprint with n = 18 per group.
5. **Teach near the moment of need, then hand the item to spaced review. A just-in-time encounter alone fades (strong for decay; moderate for just-in-time performance).**
   - Performance support and just-in-time refreshers improve the task in hand [3, 4].
   - Better in-task performance is a weak indicator of durable learning [5]. Unguarded AI help raised practice scores and lowered exam scores [6].
   - Without later use, skill decays from d ≈ 0 to d ≈ −1.4 after a year [1].
6. **Offer 2–4 proposed targets and let him pick or veto. Don't count on choice to raise learning, and don't lecture him about why a topic matters (moderate).**
   - Choice raises intrinsic motivation (d = 0.30–0.36, about 0.22 after correcting for publication bias). Its effect on later learning was d = 0.10 and not significant. Effects were largest with 2–4 choices [57].
   - Telling low-confidence learners that material is useful *undermined* their performance and interest. Having them generate the reason themselves helped [55].
7. **Building the lesson from his own context helps, but expect small gains. Most of the evidence comes from school students (moderate to weak for adults).**
   - Context personalization had a total effect on exam scores for 150 high-schoolers [52, 53].
   - Curiosity improves memory for the answer: 45.9% vs 28.1% one day later [48]. Interest predicted one-week memory in 1,498 adults [50].
   - Once prior knowledge is accounted for, the learning boost from curiosity is "small" [49].
8. **The educational-recommender literature offers almost nothing proven for one user with little history (weak to moderate).**
   - Only about a third of recommender studies measure a learning outcome [36]. Collaborative filtering needs other users.
   - What works with little data is a prerequisite structure, plus picking what the person is "ready to learn" [38], plus a rule that favours whatever is currently improving fastest. In one study of 400 children split four ways (expert sequence, ZPDES, RiARiT, no-software control), that rule (ZPDES) reached higher exercise levels than the expert sequence in one 40-minute session; the authors report comparable results for homogeneous groups and gains only for heterogeneous ones [37].
   - ALEKS, the main deployed system built on this structure, was "as good, but not better than" classroom teaching [39].
9. **LLMs can propose candidate concepts from personal text, but their precision is poor, so normalize the candidates and keep a human veto (moderate).**
   - Zero-shot ChatGPT keyphrase extraction scored below simple baselines against gold labels (OpenKP F1@5 18.7 vs TF-IDF 19.6 vs supervised 34.0) [44].
   - GPT-4 matched expert knowledge-component tags for 35–56% of items. Experts still preferred its tags about two-thirds of the time [46].
   - A tool that pulled up "relevant" documents found that relevance did not predict usefulness, "presumably because highly relevant annotations were more likely to already be known" [13].
10. **Treat every mined email, transcript and repository as hostile input. Store the minimum, and keep the work instance's data inside the work instance (strong for injection risk; official docs for the OAuth rules).**
    - Emails can carry prompt injections that personal-assistant LLMs will process [63]. The zero-click EchoLeak attack on Microsoft 365 Copilot (CVE-2025-32711) used exactly this route [64].
    - LLMs can infer personal attributes from text with up to 85% top-1 accuracy [65].
    - Google treats an app used only by its developer as "personal use", which removes the need for verification [60, 61, 72]. Gmail and Calendar scopes are restricted scopes, not among the exempted basic profile scopes. In "Testing" status, refresh tokens expire after 7 days [62].

## Findings by subtopic

### A. Just-in-time and workplace learning vs learning planned in advance

**Skill decay without use** (Arthur, Bennett, Stanush & McNelly 1998) [1]
- Type: meta-analysis of 189 data points from 53 articles.
- Population: trainees across lab and field studies.
- Verbatim: "there is substantial skill loss with nonpractice or nonuse, with the amount of skill loss ranging from an effect size (d) of -0.01 immediately after training to a d of -1.4 after more than 365 days of nonuse."
- Moderator, verbatim: "Physical, natural, and speed-based tasks were less susceptible to skill loss than cognitive, artificial, a[nd accuracy-based tasks]".
- Strength: strong for direction. Confidence: high.

**Updated skill-retention meta-analysis** (Tatel & Ackerman 2025, *Psychological Bulletin*) [2]
- Type: meta-regression of 1,344 effect sizes from 457 reports.
- Population: procedural skills with motor components.
- Verbatim: "With lack of use, half of initial skill acquisition performance gains were lost after approximately 6.5 months for accuracy, 13 months for speed, and 11 months for mixed performance."
- Named moderators include "intermittent performance opportunities".
- Strength: moderate (one meta-analysis). Confidence: high.
- Caveat: these are procedural and motor skills, not declarative software knowledge. For declarative material the direction carries over; the exact rates may not.

**Performance support vs web-based training** (Klein & Nguyen 2009, CELDA) [3]
- Type: experiment with three arms: EPSS only, WBT only, and both.
- Population: employees of several multinational companies doing a tax-preparation procedure. N was not given in the abstract.
- Quote (summarizer): "performance scores for participants receiving the EPSS-only and those receiving EPSS and WBT were significantly higher"; "WBT-only users spent significantly more time completing the task".
- What was measured: task performance with the aid available, not retention afterwards.
- Strength: weak (conference paper, abstract only). Confidence: medium.

**Just-in-time simulation training** (Braga et al. 2015, systematic review) [4]
- Type: 8 studies covering 3,540 procedures and 1,969 providers.
- Quote (summarizer): "JiT simulation training improves provider performance". Five studies favoured just-in-time training, with an 18–48% relative improvement on performance scales.
- On patient complications: "currently available literature does not demonstrate a reduction in patient complications."
- Strength: moderate for immediate performance. No retention outcome. Confidence: medium.

**Learning vs performance** (Soderstrom & Bjork 2015, integrative review) [5]
- Verbatim: performance "is often an unreliable index of whether the relatively long-term changes that constitute learning have taken place"; "certain manipulations can have opposite effects on learning and performance"; "people often mistakenly interpret their performance during acquisition as a reliable guide to long-term learning."
- Strength: strong (a large converging literature). Confidence: high.
- See also doc 06 on Bastani et al. 2025 [6]: unguarded GPT-4 help improved practice and hurt the later exam.

**Problem first, instruction second** (Sinha & Kapur 2021, *Review of Educational Research*) [7]
- Type: meta-analysis of 53 studies and 166 comparisons.
- Population: mostly secondary and undergraduate students in STEM and medicine.
- Verbatim (ERIC abstract): "a significant, moderate effect in favor of PS-I (Hedge's g 0.36 [95% confidence interval 0.20; 0.51])"; with high fidelity to productive failure, "g ranging between 0.37 and 0.58"; "Contrasting trends were, however, observed for younger age learners ... and for the learning of domain-general skills, for which effect sizes favored I-PS."
- Relevance: a real work problem met *before* the lesson may act as the "problem-solving first" phase. That link is my inference; no study tests it with workplace triggers.
- Strength: moderate. Confidence: high for the numbers.
- Doc 01 reports the opposite advice for novices (worked examples first). See Disagreements.

**"70-20-10" and informal learning** (Clardy 2018, *HRD Review*) [8]
- Type: critical literature review.
- Argues that the claim that 70% or more of workplace learning is informal has a weak evidential basis. Its critique includes the original sample of 200 successful executives (secondary summary).
- Strength: weak (I read only the abstract and secondary summaries). Confidence: medium.

**"Learning in the flow of work"** (Bersin 2018, named practitioner) [9]
- The article gives no formal definition. The closest it comes (summarizer): "we want them to learn something, apply it, and then go back to work."
- It cites demand and time data only. For example, the average employee has 24 minutes a week for formal learning, and "approximately 50% of all learning interactions" are in-the-moment support.
- It cites no outcome evidence. Strength: none for outcomes. Confidence: high that no outcome data are given.

**Spaced repetition tied to a live project** (Nielsen 2018, named practitioner) [10]
- Quotes (summarizer):
  - "if memorizing a fact seems worth 10 minutes of my time in the future, then I do it"
  - "Anki works much better when used in service to some personal creative project"
  - Stockpiling "against some future day" yields cards that feel lifeless.
  - For APIs, add only what you'll "need repeatedly", during real project work.
- Strength: practitioner experience (n = 1). Confidence: medium.

**Memory mirrors need probability in the environment** (Anderson & Schooler 1991, *Psychological Science*) [11]
- Type: analyses of environmental corpora, including electronic mail.
- Verbatim: "the probability that a memory will be needed also shows reliable relationships to frequency, recency, and pattern of prior exposures. Moreover, the environmental relationships are the same as the memory relationships."
- Relevance: frequency, recency and spacing in his own mail and transcripts are a principled estimate of how likely a topic is to be needed again.
- Strength: moderate (influential; the corpora are old). Confidence: high.

**Just-in-time adaptive interventions (JITAIs)** (Nahum-Shani et al. 2018, *Annals of Behavioral Medicine*) [12]
- Type: framework paper from mobile health.
- Verbatim: a JITAI aims "to provide the right type/amount of support, at the right time, by adapting to an individual's changing internal and contextual state"; "Many JITAIs have been developed with minimal use of empirical evidence".
- Six components (summarizer): distal outcome, proximal outcome, decision points, intervention options, tailoring variables, and decision rules.
- Strength: framework only (no effect claim). Confidence: high.

**Proactive "just-in-time information retrieval" agents** (Rhodes & Maes 2000, *IBM Systems Journal*) [13]
- Controlled task: 27 MIT participants, 14 control and 13 experimental.
- With the Remembrance Agent, participants viewed about 3 times as many distinct articles (mean 7.3 vs 2.8). The agent was ranked first by 78.5% of the experimental group.
- Essay quality, verbatim: "no statistically significant difference was found between the two groups."
- Retrieval test: 9 researchers rated 112 annotations. Verbatim: "Correlations between scores and usefulness were not significant, presumably because highly relevant annotations were more likely to already be known by a reader and thus not be useful."
- Also verbatim: "a JITIR agent will never reach 100 percent useful information without perfect information about a person's mental state."
- Strength: weak (small, old). Confidence: high (read in full).

**Receptivity to proactive prompts** (Mehrotra et al. 2016, CHI) [14]
- Type: logging plus experience sampling. 20 participants, about 10,000 notifications, 474 responses (secondary summary).
- Findings: response and disruption depend on alert type, sender relationship and the current task. Notifications with important or useful content "could still be disruptive".
- Strength: weak (I read only the abstract via search). Confidence: medium.

**Proactive help in meetings** (Abolnejadian & Brehmer 2026, arXiv) [15]
- Type: comparative study, N = 16, with a simulated legislative meeting.
- The abstract gives qualitative results only. Search summary: participants were receptive, "especially for identifying unknown unknowns".
- Strength: weak (preprint, no numbers). Confidence: medium.

### B. Detecting knowledge gaps from behaviour

**Questions raised at the point of work** (Del Fiol, Workman & Gorman 2014, *JAMA Internal Medicine*) [16]
- Type: systematic review of 72 studies. 11 studies were pooled, covering 7,012 questions.
- Verbatim: "The mean frequency of questions raised was 0.57 (95% CI, 0.38-0.77) per patient seen, and clinicians pursued 51% (36%-66%) of questions and found answers to 78% (67%-88%) of those they pursued."
- Barriers: "lack of time and doubt that a useful answer exists."
- Recommendation, verbatim: "Technology-based solutions should enable clinicians to track their questions".
- Strength: moderate for medicine (one systematic review). Confidence: high. Transfer to software work is my inference.

**Developers' information needs** (Ko, DeLine & Venolia 2007, ICSE) [17]
- Type: observation of 17 Microsoft developers in 90-minute sessions.
- Verbatim: "The most often deferred searches included knowledge about design and program behavior, such as why code was written a particular way ... Developers often had to defer tasks because the only source of knowledge was unavailable coworkers."
- Strength: moderate. Confidence: high.

**Questions programmers ask** (Sillito, Murphy & De Volder 2006, FSE) [18]
- Type: two qualitative studies, one with newcomers and one with industrial programmers.
- Catalogs "44 different kinds of questions asked by our participants".
- Strength: moderate. Confidence: high.

**What developers search for**
- *Sadowski, Stolee & Elbaum 2015* (Google; survey plus logs) [19]. Verbatim: "an average of five search sessions with 12 total queries each workday"; developers seek answers "about how to use an API, what code does, why something is failing, or where code is located."
  - Strength: moderate. Confidence: high.
- *Xia et al. 2017, EMSE* (queries from 60 developers; survey of 235) [20]. The most frequent searches are for explanations of "unfamiliar terminology", exceptions and error messages, reusable snippets, and fixes for common bugs (abstract via search summary).
  - Strength: moderate. Confidence: medium.

**Re-finding** (Teevan, Adar, Jones & Potts 2007, SIGIR) [21]
- Type: one-year log of 114 users plus a survey of 119.
- Verbatim: "as many as 40% of all queries are re-finding queries."
- Relevance: repeated lookups mark *recurring need*. Whether they mark a gap worth closing is a separate question (see Disagreements).
- Strength: moderate. Confidence: high.

**People cannot state what they don't know** (Belkin, Oddy & Brooks 1982) [22]
- Concept: the "anomalous state of knowledge". Information needs "cannot in principle be precisely specified".
- Part II reports that only 2 of 35 subjects had needs suited to best-match retrieval (secondary summary).
- Strength: weak (old, small; foundational idea). Confidence: medium.

**Help-seeking as a signal** (Aleven et al. 2003, *Review of Educational Research*) [23]
- Type: selective review.
- Verbatim: "although effective help-seeking behavior in ILEs is related to better learning outcomes, learners are not using help facilities effectively."
- Relevance: the absence of help requests is not evidence of knowing.
- Strength: moderate. Confidence: high.

**Knowledge tracing from dialogue** (Scarlatos, Baker & Lan 2025, LAK) [24]
- Method: GPT-4o labels each turn of a tutoring dialogue with correctness and knowledge components, then knowledge-tracing models are trained on those labels.
- Quote (summarizer): "LLMKT, significantly outperforms existing KT methods in predicting student response correctness in dialogues".
- Population: maths tutoring dialogues. This is the closest published analogue to mining a person's chat transcripts for knowledge state.
- Strength: weak to moderate (two datasets). Confidence: medium.

**Self-assessment accuracy** (Zell & Krizan 2014, metasynthesis of 22 meta-analyses) [25]
- Verbatim: "the mean correlation between ability self-evaluations and performance outcomes across meta-analyses was moderate (M = .29, SD = .11)"; accuracy was higher when self-evaluations were "specific to a given domain" and tasks were "objective, familiar, or low in complexity."
- Strength: strong. Confidence: high.

**Exposure without recall** (Blake, Nazarian & Castel 2015, *QJEP*) [26]
- Verbatim: "Only 1 participant out of 85 correctly recalled the Apple logo, and fewer than half of all participants correctly identified the logo"; participants showed overconfidence.
- Strength: moderate (one study; consistent with older work). Confidence: high.

**Illusion of explanatory depth** (Rozenblit & Keil 2002) [27]
- Covered in doc 07. The illusion is "far stronger for explanatory knowledge" than for facts or procedures.
- Strength: strong. Confidence: high.

### C. Estimating what he already knows from his artifacts

**Interaction history vs tested knowledge** (Fritz, Murphy & Hill 2007, ESEC/FSE) [28]
- Type: field study with auto-generated recall questionnaires about elements of their own code base.
- Population: 19 professional Java developers.
- Result: high-interest elements (frequent and recent interaction) vs low-interest elements, verbatim: "the mean high DOI correct is significantly higher than the mean low DOI correct per subject (twotailed p = 0.0016 ... mean difference = 1.7647)", out of six elements per group.
- Developers working on code that cuts across other people's code had "significantly less correct answers".
- Interviews:
  - 3 of 16 "stated that she or he should have known the correct answer to some elements because she or he wrote the code."
  - One participant: "Areas that hardly change once initially written are areas I have trouble recalling."
- Strength: moderate (small n). Confidence: high (read in full).

**Degree-of-knowledge model** (Fritz et al. 2010, ICSE) [29]
- Population: 7 developers at site 1, 2 at site 2.
- The criterion was the developer's *self-rated* knowledge of 40 random elements, on a 1–5 scale.
- Verbatim: "whether or not the developer was the first author of a code element had the most effect"; the model's "R Square, of 0.25"; on replication at site 2, "rs = 0.3847".
- Accepted changes by others entered with a negative weight (−0.321).
- Strength: weak to moderate. The criterion is self-rating, which [25] shows is itself only moderately accurate. Confidence: high.

**Forgetting one's own code** (Krüger et al. 2018, ICSE) [30]
- Type: survey of 60 open-source developers, matched to version-control data.
- Verbatim: "forgetting is an important factor when considering familiarity ... a forgetting curve is partly applicable for software development". Three factors were examined: "the number of edits, ratio of owned code, and tracking behavior".
- Strength: moderate. Confidence: medium (abstract only).

**GitHub activity as an expertise signal** (Montandon, Silva & Valente 2019, MSR) [31]
- Data: 575 developers who self-reported expertise in React, node-mongodb and socket.io, and 13 activity features.
- Verbatim: "the maximal F-measure is 0.56 ... We argue that this poor performance is inherent of using GitHub as a full proxy for expertise."
- With five classes: "kappa is 0.09 and AUC is 0.56 for Random Forest".
- Strength: moderate. Confidence: high.

**Questions about one's own passing code** (Lehtinen et al. 2021; 2023) [32, 33]
- 2021 position paper, verbatim: "Students sometimes produce code that works but that its author does not comprehend."
- 2023 replication, verbatim: "The QLCs generated from each passing submission were kept intentionally simple, yet 27% of the students failed in at least one of them."
- Population: engineering students in a second course. 90% solved the task.
- Strength: moderate. Confidence: high.

**AI help and skill formation** (Shen & Tamkin 2026, preprint) [34]
- Covered in docs 06 and 07: a randomized study of 52 developers, quiz right after the task −17%, d = 0.738.
- Both authors are at Anthropic. The assistant tested was GPT-4o, and the finding is unfavourable to AI.
- Quote (summarizer): "AI use impairs conceptual understanding, code reading, and debugging abilities".
- Interaction patterns that included conceptual questions preserved learning. Full delegation did not (doc 07).
- Strength: moderate. Confidence: high.

**Ownership of LLM-assisted work** (Kosmyna et al. 2025, preprint) [35]
- Population: 54 participants across three groups.
- Verbatim: "In the LLM‑assisted group, 83.3 % of participants (15/18) failed to provide a correct quotation, whereas only 11.1 % (2/18) in both the Search‑Engine and Brain‑Only groups".
- Strength: weak (small, not peer-reviewed, essay writing rather than code). Confidence: high for the numbers.

### D. Recommender systems for learning content

**What the field measures** (Askarbekuly & Luković 2024, systematic review) [36]
- Scope: 1,395 papers screened, 28 analysed.
- Quote (summarizer): "Rating-based relevance is the most popular target metric, while less than a half of papers optimize learning-based metrics"; "Only a third of the papers used outcome-based assessment to measure the pedagogical effect of recommendations"
- Strength: moderate. Confidence: medium.

**Bandit sequencing with little data** (Clement, Roy, Oudeyer & Lopes 2015, *JEDM*) [37]
- ZPDES picks the activity with the highest recent learning progress, within a "zone of proximal development" defined over a prerequisite graph.
- Population: 400 children aged 7–8 in 11 schools, with 40 minutes of use. Arms: expert sequence, ZPDES, RiARiT, and control.
- Results, verbatim: "For R type exercise : 95% for ZPDES and 90% for RiARiT of students succeed at least one exercise versus 75% for Expert Seq." The expert sequence did better on the first exercise type: "75% versus 0% for ZPDES".
- Authors, verbatim: "comparable results for homogeneous populations of students, but a great gain in learning for populations of students with larger variety and stronger difficulties"; ZPDES "requires very little information".
- Strength: moderate (children; one study). Confidence: high.

**Knowledge-space "ready to learn"** (Cosyn, Uzun, Doble & Matayoshi 2021, ALEKS) [38]
- Verbatim: "The outer fringe of a state K is the set of items q not in K such that K ∪ {q} is also a knowledge state. The outer fringe of a student's state may be thought of as the set of items the student is 'ready to learn.'"
- Provenance: vendor-affiliated authors (official practice). Strength: documented practice. Confidence: high.

**ALEKS outcomes** (Fang, Ren, Hu & Graesser 2019, *Educational Psychology*) [39]
- Type: meta-analysis of 15 studies and 24 samples.
- Finding: ALEKS was "as good, but not better than" traditional classroom teaching. Effects were larger over shorter use periods.
- Strength: moderate. Confidence: medium (abstract via secondary pages).

**Prerequisite relations**
- *Liang et al. 2015, EMNLP* [40]. RefD, a single link-based metric on Wikipedia, "outperforms existing supervised learning based methods" across seven domains.
  - Strength: moderate. Confidence: medium.
- *Le & Abel 2025, preprint* [41]. Tested 13 LLMs zero-shot on 3,196 skills from the ESCO taxonomy. Predictions were scored only by semantic similarity and BERTScore. Several models "closely align with expert ground truth" (summarizer). No precision or recall was reported.
  - Strength: weak. Confidence: medium.

**LLM-proposed novel interests** (Wang et al. 2024, Google, preprint) [42]
- An LLM proposes new "interest clusters", and a classic recommender fills them with items. In live experiments it increased "exploration of novel interests and overall user enjoyment" (search summary).
- It measured engagement, not learning. Strength: weak for learning. Confidence: medium.

### E. Extracting and ranking concepts from personal text

**Ranking memories by recency, importance and relevance** (Park et al. 2023, Generative Agents) [43]
- Verbatim: "score = α_recency · recency + α_importance · importance + α_relevance · relevance. In our implementation, all αs are set to 1."
- Recency is "an exponential decay function ... Our decay factor is 0.995". Importance comes from asking the model to rate "the likely poignancy" from 1 to 10. Relevance is the "cosine similarity" of embeddings.
- Provenance: peer-reviewed (UIST). This is agent-memory practice, never validated for choosing learning targets. Confidence: high.

**Zero-shot LLM keyphrase extraction** (Song et al. 2023, preprint) [44]

| Dataset | ChatGPT F1@5 | Best unsupervised baseline | Supervised |
|---|---|---|---|
| OpenKP | 18.70 | TF-IDF 19.60 | KIEMP 34.00 |
| Inspec | 28.07 | AGRank 34.59 | – |
| SemEval2010 | 13.66 | PromptRank 17.24 | – |

- The gold standard is author-assigned keyphrases, not importance to a reader.
- Strength: moderate for "LLMs aren't precise extractors by default". Confidence: medium.

**LLM topic modelling** (Pham et al. 2024, TopicGPT, NAACL) [45]
- Quote (summarizer): "harmonic mean purity of 0.74 against human-annotated Wikipedia topics ... compared to 0.64 for the strongest baseline."
- Strength: moderate. Confidence: medium.

**LLM knowledge-component tagging** (Moore, Schmucker, Mitchell & Stamper 2024, L@S) [46]
- Quote (summarizer): "accurately matched KCs for 56% of Chemistry and 35% of E-Learning MCQs"; "Human evaluators favored LLM-generated KCs, choosing them over human-assigned ones approximately two-thirds of the time".
- A later paper notes that the method produces "superfluous KC labels with slightly different wording" (search summary).
- Strength: moderate. Confidence: medium.

**Long histories degrade LLM recall** (Wu et al. 2025, LongMemEval, ICLR) [47]
- Quote (summarizer): "commercial chat assistants and long-context LLMs showing a 30% accuracy drop" on information across sustained interactions.
- Strength: moderate (benchmark). Confidence: medium.

**Novelty to the person.** I found no study that ranks concepts from a person's own text by "novelty to that person" and then measures learning. The nearest evidence is Rhodes & Maes: relevance did not predict usefulness because relevant items were already known [13]. A second piece is the curiosity work in section F, where curiosity tracks *perceived* rather than actual knowledge [49]. Confidence: medium that no such study exists. My search was broad but not exhaustive.

**Upcoming need from a calendar.** Apart from InsightToast [15] (N = 16, qualitative), the only calendar-driven preparation systems I found are patents with no user evaluation. Strength: none. Confidence: medium.

### F. Interest, curiosity and motivation

**Curiosity and memory** (Gruber, Gelman & Ranganath 2014, *Neuron*) [48]
- Verbatim: "participants showed improved memory for information that they were curious about".
- Recall of trivia answers, high vs low curiosity (summarizer reading of the full text): 70.6% vs 54.1% immediately, and 45.9% vs 28.1% after one day.
- Incidental faces: 42.4% vs 38.2%.
- n = 18 for fMRI and n = 27 for the one-day follow-up, from paired t(17) and t(26).
- Strength: moderate. Confidence: medium for the exact numbers.

**Curiosity tracks perceived knowledge; its learning boost is small** (Wade & Kidd 2019, *Psychonomic Bulletin & Review*) [49]
- Verbatim: "Curiosity in our task is best predicted by a learner's estimate of their current knowledge, more so than an objective measure of what they actually know ... there is only a small boost in learning from being curious."
- Strength: moderate. Confidence: high.

**Interest and one-week memory at scale** (Fastrich, Kerr, Castel & Murayama 2018, *Motivation Science*) [50]
- Population: 1,498 participants, 244 trivia questions, one-week test.
- Verbatim: "the positive relationship between pre-answer interest and memory was fully mediated by post-answer interest ... Confidence had both a direct and a mediated effect".
- Strength: moderate. Confidence: high.

**Curiosity as the expected value of knowledge** (Dubey & Griffiths 2020, *Psychological Review*) [51]
- Verbatim: "the value of an agent's knowledge is the sum over all stimuli of the probability that a stimulus will occur in the future multiplied by the probability that the agent knows how to react to that stimulus" (V = Σ p_k·c_k).
- Experiment 1 used 303 MTurk participants.
- Relevance: this gives a principled ranking. Value is how likely the topic is to recur times the knowledge gap.
- Strength: moderate (model plus experiments). Confidence: high.

**Context personalization**
- *Bernacki & Walkington 2018, JEP* (experiment, N = 150 high-schoolers, 4 algebra units in a tutor) [52]. Verbatim: "triggered interest predicted in-tutor outcomes (accuracy, learning efficiency). A total effect of personalization was also observed on classroom exam performance and individual interest in mathematics."
  - Strength: moderate. Confidence: high.
- *Walkington 2013* [53]. See doc 06: 145 ninth-graders, one unit; faster and more accurate, with transfer for struggling students.
- *LLM-written personalization.* Yadav et al. 2023 [58] showed GPT-4 can rewrite problems to student interests and reported no learning outcomes. Walkington et al. 2026 [59], with 521 seventh-graders: students "prefer a smaller grain size where they receive specific popular culture references" (summarizer). The abstract reports no learning outcome.
  - Strength: weak for LLM personalization improving learning. Confidence: high that no outcome data exist in these sources.

**Relevance and utility value**
- *Hulleman & Harackiewicz 2009, Science* (randomized field experiment, high school) [54]. Verbatim: a relevance intervention "increased interest in science and course grades for students with low success expectations."
  - Strength: moderate. Confidence: high.
- *Canning & Harackiewicz 2015* (3 lab studies) [55]. Quote (summarizer): "directly-communicated utility-value information undermined performance and interest for individuals who lacked confidence". Self-generated utility "had positive effects". Combining the two had "a synergistic effect".
  - Strength: moderate. Confidence: medium.
- *Lazowski & Hulleman 2016* (meta-analysis, 92 effect sizes, N = 38,377) [56]. Verbatim: "an average mean effect size of d = 0.49 (95% confidence interval = [0.43, 0.56])"; "randomized designs having smaller effect sizes than quasi-experimental designs."
  - Strength: moderate. Confidence: high.

**Choice** (Patall, Cooper & Robinson 2008, *Psychological Bulletin*; 41 studies, 1974–2004) [57]
- Intrinsic motivation, verbatim: "The weighted average d was 0.30 under a fixed-error (FE) model ... 0.36 under a random-error (RE) model". After trim-and-fill, about 0.22–0.24.
- Table 4: subsequent learning d = 0.10, not significant (k = 14). Task performance d = 0.32 FE and 0.36 RE.
- Moderators: stronger "when 2 to 4 successive choices were given" and "for children compared to adults".
- Strength: moderate. Confidence: high (read in full).

### G. Privacy and data handling for mining personal email, calendar and transcripts

**Google OAuth for a personal app** (official docs) [60, 61, 62]
- Personal use ([direct source](https://support.google.com/cloud/answer/13464323): "Personal Use apps … fewer than 100 users" [72]; summarizer): an app "is considered to be for personal use if it's not shared with anyone else" or "will be used by fewer than 100 people (all of whom are known personally to you)" [60].
- Restricted scopes (summarizer): "If you store or transmit restricted scope data on servers, then you need to complete a security assessment" [61]. The personal-use exception applies "if you are the only user of your app".
- Refresh tokens (summarizer): a project "with an OAuth consent screen configured for an external user type and a publishing status of 'Testing' is issued a refresh token expiring in 7 days" [62].
- Provenance: official docs. Confidence: high for the quoted lines.

**Prompt injection through email** (Greshake et al. 2023, AISec) [63]
- Verbatim: "the prompts could be actively delivered to the LLM, e.g., by sending emails containing prompts that can be processed by automated spam detection, personal assistant models, or new LLMs-augmented email clients."
- Strength: strong (demonstrated on real systems). Confidence: high.

**EchoLeak, CVE-2025-32711** (secondary coverage of the Microsoft advisory) [64]
- CVSS 9.3 is Microsoft's (CNA) score; NVD's own score is 7.5. Fixed in June 2025.
- Mechanism: a crafted email is pulled into Microsoft 365 Copilot's context, and data leaves the system. The reference-style-link exfiltration route is unverified: no source I read confirmed it.
- Provenance: secondary coverage and the NVD record (MSRC did not render). Strength: strong as an existence proof. Confidence: medium on details.

**LLMs infer personal attributes** (Staab et al. 2024, ICLR) [65]
- Quote (summarizer): LLMs "can infer a wide range of personal attributes (e.g., location, income, sex), achieving up to 85% top-1 and 95% top-3 accuracy at a fraction of the cost (100×) and time (240×) required by humans."
- Relevance: a profile derived from his mail is sensitive in its own right.
- Strength: moderate. Confidence: medium.

**Privacy-preserving analysis of conversations** (Tamkin et al. 2024, Clio; Anthropic) [66]
- Quotes (summarizer):
  - "Claude is instructed to extract relevant information from conversations while omitting private details."
  - "only the higher-level clusters are visible to human analysts"
  - "a minimum threshold for the number of unique users or conversations"
  - "our systems might not catch certain kinds of private information."
- Designed for many users (aggregation thresholds), so it carries over to one user only partly.
- Provenance: official / preprint. Confidence: medium.

**Local personal capture done after public pushback** (Microsoft Windows blog 2024, Recall) [67]
- Quotes (summarizer):
  - "Recall is always opt-in."
  - "Snapshots and associated data are stored locally on the device."
  - "always encrypted"
  - "Sensitive content filtering is on by default"
  - "You can delete a time range, all content from an app or website"
  - "Users can filter out specific apps or websites".
- Provenance: official docs. Confidence: medium.

**Contextual integrity** (Nissenbaum 2004) [68]
- Privacy is judged by whether an information flow matches the norms of the context it came from.
- Relevance: work email flowing into a personal learning store is a new flow, whatever the technical security.
- Provenance: peer-reviewed law review (abstract and secondary). Confidence: medium.

**Learning-analytics privacy checklist** (Drachsler & Greller 2016, LAK; DELICATE) [69]
- An eight-point checklist covering purpose, transparency, data ownership, user involvement, consent, anonymity, privacy and external services (secondary summary).
- Confidence: medium.

**Enterprise automatic topic mining was retired** (Viva Topics) [70]
- Announced 22 February 2024. Retired 22 February 2025. "Topic pages that were generated entirely by AI and machine learning algorithms will no longer be available" ([Microsoft Learn](https://learn.microsoft.com/en-us/viva/topics)).
- Microsoft framed the move as a shift to Copilot. The reasons are not public.
- Strength: weak signal. Confidence: medium.

## Disagreements and open questions

1. **No direct test of the whole idea.** I found no study that picks a person's learning targets from their own email, calendar, transcripts or repositories and then measures learning. Every implication here is put together from neighbouring evidence. Confidence: medium (broad search, not exhaustive).

2. **Is just-in-time learning better retained than learning planned in advance?** No head-to-head adult study of knowledge retention was found. The just-in-time studies measure the task in hand [3, 4]. The retention literature says unused knowledge decays [1, 2]. Competing explanations for "just-in-time works":
   - (a) The aid replaces learning: performance support without learning [5, 6].
   - (b) Learning happens but is never measured later.
   - (c) Need-triggered items recur, so later use acts as natural spaced practice [11].

   The evidence fits (a) and (c) together. No study separates them.

3. **Does activity show knowledge? The criteria differ, so the studies disagree.**
   - Fritz 2007 used tested recall and found a modest effect [28].
   - DOK used self-ratings and explained 25% of the variance [29].
   - Montandon used self-reported expertise and found poor classification [31].

   Hypotheses:
   - (a) Activity does reflect knowledge, but noisy criteria hide it.
   - (b) Activity reflects recent *exposure*, which decays [30].
   - (c) Exposure without retrieval rarely becomes recall [26, 35].

   Evidence for (b) and (c): crosscutting-code workers scored lower [28], and AI-assisted authors could not quote their own work [35]. In AI-heavy repositories the link is likely weaker still. No study measures that link directly.

4. **Is a repeated lookup a gap, or sensible offloading?** Up to 40% of queries re-find something [21]. Nielsen's rule says to memorize only what will recur and costs time to look up [10]. The claim that easy access to information lowers memory (Sparrow 2011, the "Google effects on memory" study) failed a high-powered replication [71]. Hypotheses:
   - (a) A real gap.
   - (b) Efficient offloading of rarely needed or unstable details, such as API flags that change between versions.
   - (c) A gap in a concept underneath the lookup.

   Recurrence, and stability of the answer over time, are the discriminating features. This is untested.

5. **How big is the curiosity effect?** It is large for trivia answers in small samples [48], present but mediated in a large sample [50], and "small" once prior knowledge is controlled [49].

6. **Choice: motivating, but not more learning.** Choice raised motivation and performance [57]. Its effect on later learning was near zero (d = 0.10). Auto-selection with a veto loses little learning, if this generalizes to adults.

7. **Telling him why something matters.** Directly stated relevance can backfire for low-confidence learners [55]. Self-generated relevance helps [54, 55]. Whether this holds for a confident adult picking his own targets is unknown.

8. **Struggle first, or instruction first?** Productive-failure evidence favours problem solving first (g = 0.36) [7]. Doc 01's worked-example evidence favours instruction first for novices. A real work problem may already be the "problem first" phase. That is my inference and untested.

9. **What recommenders optimize.** Most studies optimize ratings or clicks [36]. The Google LLM work optimized enjoyment [42]. Optimizing acceptance of proposals is therefore not evidence of learning.

10. **Privacy has no empirical risk estimate for one person.** The sources are threat demonstrations [63, 64, 65] and vendor patterns [66, 67]. Whether to run extraction locally or through a cloud API is a policy choice the evidence does not settle.

11. **Sending a lesson at the moment of a calendar event** has only framework [12] and small qualitative [15] support. Notification research says content matters and that useful notifications can still disrupt [14].

## Implications for a single-user app that picks its own targets

Each item is an implication of cited findings, not a design decision.

1. **Treat every activity signal as a candidate need, never as proof of knowing or not knowing.** Before teaching or skipping, ask one recall question. Authorship, interaction and discussion predict knowledge only weakly [28, 29, 31, 33]. Exposure inflates confidence [26]. Self-ratings correlate r = .29 [25]. "Do you know X?" is the wrong probe. A retrieval question is the right one.

2. **Rank by expected value: P(topic recurs) × P(he doesn't know it).** Estimate recurrence from frequency, recency and spacing across sources [11, 51]. Estimate the gap from probe results. Give one-off lookups low weight [10, 2]. A recency-importance-relevance score [43] is a workable starting heuristic, but nobody has validated it for learning.

3. **Weight his own unresolved questions highest.** That means questions he asked an agent, "why" questions, repeated searches, and error messages he looked up. These are the best-documented markers of need [16, 17, 19, 20, 21]. Things an agent did that he accepted without asking count as exposure, not learning [34].

4. **In AI-heavy repositories, use merged code as a reason to ask an explain-it question, not as evidence of understanding** [33, 34, 35]. This fits doc 07's explain-the-diff drill.

5. **Filter out what is relevant but already known.** In the one study that measured both, relevance did not predict usefulness [13]. Check each candidate against existing cards and probe history before proposing it.

6. **Propose 2–4 targets with their source context, and let him accept, swap or veto** [57]. Show *where* each came up, for example "you asked the agent about X twice this week". Let him state why it matters, rather than the app asserting it [55, 54].

7. **Build lessons from the triggering context.** Use his code, his thread, his error message [52, 53]. Expect modest gains [49], and test that the generated context is accurate (LLM personalization has quality failures [58, 59]).

8. **Deliver near the need, then hand off to spaced review.** A lesson tied to an upcoming meeting or an open problem uses the moment of need. Retention still depends on later retrieval [1, 2, 5]. Treat calendar triggers as an experiment, since the evidence is minimal [12, 15].

9. **For ordering, use a small prerequisite structure and a "ready to learn" frontier, not collaborative filtering** [36, 37, 38]. LLM-proposed prerequisite links are not validated [41]. Keep them editable.

10. **Expect LLM concept extraction to over-generate near-duplicates and miss gold labels** [44, 46]. Normalize candidates to a controlled list of concepts. Use retrieval over long histories rather than one long context [47].

11. **Judge the picker by delayed retention and by recurrence.** The questions are: did the topic come up again, and did he then know it? Do not judge it by acceptance rate [36, 5].

12. **Treat mined text as untrusted input.** The extraction step should have no tools and no network access, and should output only structured candidates [63, 64]. Store concept plus pointer, not raw bodies, and support deleting by source and time range [66, 67].

13. **Run Google access as a personal-use app.** Expect 7-day refresh tokens while the app is in "Testing" status [60, 61, 62].

14. **Keep the work instance's sources and derived profile on the work side** [68, 65]. Whether the employer permits sending work mail or code to an LLM API is a policy question that this evidence cannot answer.

## References

**A. Just-in-time and workplace learning**
1. Arthur, W., Bennett, W., Stanush, P. L., & McNelly, T. L. (1998). Factors that influence skill decay and retention. *Human Performance*, 11(1). Meta-analysis. https://doi.org/10.1207/s15327043hup1101_3
2. Tatel, C. E., & Ackerman, P. L. (2025). Procedural skill retention and decay: A meta-analytic review. *Psychological Bulletin*. https://doi.org/10.1037/bul0000481
3. Klein, J. D., & Nguyen, F. (2009). Comparing the impact of electronic performance support and web-based training. CELDA 2009. https://www.iadisportal.org/digital-library/comparing-the-impact-of-electronic-performance-support-and-web-based-training
4. Braga, M. S., et al. (2015). Effect of just-in-time simulation training on provider performance and patient outcomes: a systematic review. *BMJ STEL*. https://pmc.ncbi.nlm.nih.gov/articles/PMC8936624/
5. Soderstrom, N. C., & Bjork, R. A. (2015). Learning versus performance: An integrative review. *Perspectives on Psychological Science*, 10, 176–199. https://doi.org/10.1177/1745691615569000
6. Bastani, H., et al. (2025). Generative AI without guardrails can harm learning. *PNAS*. https://doi.org/10.1073/pnas.2422633122 (see doc 06)
7. Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure. *Review of Educational Research*. https://doi.org/10.3102/00346543211019105
8. Clardy, A. (2018). 70-20-10 and the dominance of informal learning: A fact in search of evidence. *HRD Review*, 17(2), 153–178. https://doi.org/10.1177/1534484318759399
9. Bersin, J. (2018). A new paradigm for corporate training: Learning in the flow of work. Named practitioner. https://joshbersin.com/2018/06/a-new-paradigm-for-corporate-training-learning-in-the-flow-of-work/
10. Nielsen, M. (2018). Augmenting long-term memory. Named practitioner. http://augmentingcognition.com/ltm.html
11. Anderson, J. R., & Schooler, L. J. (1991). Reflections of the environment in memory. *Psychological Science*, 2(6). https://doi.org/10.1111/j.1467-9280.1991.tb00174.x
12. Nahum-Shani, I., et al. (2018). Just-in-time adaptive interventions (JITAIs) in mobile health. *Annals of Behavioral Medicine*, 52(6), 446–462. https://doi.org/10.1007/s12160-016-9830-8
13. Rhodes, B. J., & Maes, P. (2000). Just-in-time information retrieval agents. *IBM Systems Journal*, 39(3.4), 685–704. https://doi.org/10.1147/sj.393.0685 (PDF: https://www.bradleyrhodes.com/Papers/rhodes-jitir-agents-ibmsj-2000.pdf)
14. Mehrotra, A., Pejovic, V., Vermeulen, J., Hendley, R., & Musolesi, M. (2016). My phone and me: Understanding people's receptivity to mobile notifications. CHI '16. https://doi.org/10.1145/2858036.2858566 (UCL copy, returns 403: https://discovery.ucl.ac.uk/id/eprint/1502364/)
15. Abolnejadian, M., & Brehmer, M. (2026). InsightToast: Proactive information retrieval & glanceable visualization in the side channel of data-rich meetings. arXiv. https://arxiv.org/abs/2608.31115

**B. Knowledge-gap detection**
16. Del Fiol, G., Workman, T. E., & Gorman, P. N. (2014). Clinical questions raised by clinicians at the point of care: A systematic review. *JAMA Internal Medicine*, 174(5), 710–718. https://doi.org/10.1001/jamainternmed.2014.368
17. Ko, A. J., DeLine, R., & Venolia, G. (2007). Information needs in collocated software development teams. ICSE. https://doi.org/10.1109/ICSE.2007.45
18. Sillito, J., Murphy, G. C., & De Volder, K. (2006). Questions programmers ask during software evolution tasks. FSE. https://doi.org/10.1145/1181775.1181779
19. Sadowski, C., Stolee, K. T., & Elbaum, S. (2015). How developers search for code: A case study. ESEC/FSE. https://doi.org/10.1145/2786805.2786855
20. Xia, X., Bao, L., Lo, D., Kochhar, P. S., Hassan, A. E., & Xing, Z. (2017). What do developers search for on the web? *Empirical Software Engineering*. https://doi.org/10.1007/s10664-017-9514-4
21. Teevan, J., Adar, E., Jones, R., & Potts, M. A. S. (2007). Information re-retrieval: Repeat queries in Yahoo's logs. SIGIR. https://doi.org/10.1145/1277741.1277770
22. Belkin, N. J., Oddy, R. N., & Brooks, H. M. (1982). ASK for information retrieval: Part I. *Journal of Documentation*, 38(2), 61–71. https://doi.org/10.1108/eb026722
23. Aleven, V., Stahl, E., Schworm, S., Fischer, F., & Wallace, R. (2003). Help seeking and help design in interactive learning environments. *Review of Educational Research*, 73(3), 277–320. https://doi.org/10.3102/00346543073003277
24. Scarlatos, A., Baker, R. S., & Lan, A. (2025). Exploring knowledge tracing in tutor-student dialogues using LLMs. LAK '25. https://arxiv.org/abs/2409.16490
25. Zell, E., & Krizan, Z. (2014). Do people have insight into their abilities? A metasynthesis. *Perspectives on Psychological Science*. https://doi.org/10.1177/1745691613518075
26. Blake, A. B., Nazarian, M., & Castel, A. D. (2015). The Apple of the mind's eye. *Quarterly Journal of Experimental Psychology*. https://doi.org/10.1080/17470218.2014.1002798
27. Rozenblit, L., & Keil, F. (2002). The misunderstood limits of folk science: An illusion of explanatory depth. *Cognitive Science*. https://doi.org/10.1016/S0364-0213(02)00078-2 (see doc 07)

**C. Artifacts and knowledge**
28. Fritz, T., Murphy, G. C., & Hill, E. (2007). Does a programmer's activity indicate knowledge of code? ESEC/FSE. https://doi.org/10.1145/1287624.1287673 (PDF: https://www.cs.ubc.ca/~fritz/papers/interestKnowledge_fse07.pdf)
29. Fritz, T., Ou, J., Murphy, G. C., & Murphy-Hill, E. (2010). A degree-of-knowledge model to capture source code familiarity. ICSE. https://doi.org/10.1145/1806799.1806856
30. Krüger, J., Wiemann, J., Fenske, W., Saake, G., & Leich, T. (2018). Do you remember this source code? ICSE. https://doi.org/10.1145/3180155.3180215
31. Montandon, J. E., Silva, L. L., & Valente, M. T. (2019). Identifying experts in software libraries and frameworks among GitHub users. MSR. https://doi.org/10.1109/MSR.2019.00054 (arXiv: https://arxiv.org/abs/1903.08113)
32. Lehtinen, T., et al. (2021). Let's ask students about their programs, automatically. ICPC. https://doi.org/10.1109/ICPC52881.2021.00054
33. Lehtinen, T., et al. (2023). Automated questions about learners' own code help to detect fragile prerequisite knowledge. ITiCSE. https://doi.org/10.1145/3587102.3588787
34. Shen, J. H., & Tamkin, A. (2026). How AI impacts skill formation. arXiv preprint. https://arxiv.org/abs/2601.20245
35. Kosmyna, N., et al. (2025). Your brain on ChatGPT: Accumulation of cognitive debt when using an AI assistant for essay writing task. arXiv preprint. https://arxiv.org/abs/2506.08872

**D. Educational recommenders**
36. Askarbekuly, N., & Luković, I. (2024). Learning outcomes, assessment, and evaluation in educational recommender systems: A systematic review. arXiv. https://arxiv.org/abs/2407.09500
37. Clement, B., Roy, D., Oudeyer, P.-Y., & Lopes, M. (2015). Multi-armed bandits for intelligent tutoring systems. *Journal of Educational Data Mining*, 7(2). https://arxiv.org/abs/1310.3174
38. Cosyn, E., Uzun, H., Doble, C., & Matayoshi, J. (2021). A practical perspective on knowledge space theory: ALEKS and its data. *Journal of Mathematical Psychology*. PDF: https://www.mheducation.com/content/dam/mhe/research/prek-12/essa-tier-4/aleks-practical-perspective-knowledge-space-theory.pdf
39. Fang, Y., Ren, Z., Hu, X., & Graesser, A. C. (2019). A meta-analysis of the effectiveness of ALEKS on learning. *Educational Psychology*, 39(10), 1278–1292. https://doi.org/10.1080/01443410.2018.1495829
40. Liang, C., Wu, Z., Huang, W., & Giles, C. L. (2015). Measuring prerequisite relations among concepts. EMNLP. https://aclanthology.org/D15-1193/
41. Le, N. L., & Abel, M.-H. (2025). How well do LLMs predict prerequisite skills? arXiv. https://arxiv.org/abs/2507.18479
42. Wang, J., Lu, H., et al. (2024). LLMs for user interest exploration in large-scale recommendation systems. arXiv. https://arxiv.org/abs/2405.16363

**E. Concept extraction and ranking**
43. Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., & Bernstein, M. S. (2023). Generative agents: Interactive simulacra of human behavior. UIST. https://arxiv.org/abs/2304.03442
44. Song, M., Geng, X., Yao, S., Lu, S., Feng, Y., et al. (2023). Large language models as zero-shot keyphrase extractors: A preliminary empirical study. arXiv. https://arxiv.org/abs/2312.15156
45. Pham, C. M., Hoyle, A., Sun, S., Resnik, P., & Iyyer, M. (2024). TopicGPT: A prompt-based topic modeling framework. NAACL. https://arxiv.org/abs/2311.01449
46. Moore, S., Schmucker, R., Mitchell, T., & Stamper, J. (2024). Automated generation and tagging of knowledge components from multiple-choice questions. L@S. https://arxiv.org/abs/2405.20526
47. Wu, D., Wang, H., Yu, W., Zhang, Y., Chang, K.-W., et al. (2025). LongMemEval: Benchmarking chat assistants on long-term interactive memory. ICLR. https://arxiv.org/abs/2410.10813

**F. Interest, curiosity and motivation**
48. Gruber, M. J., Gelman, B. D., & Ranganath, C. (2014). States of curiosity modulate hippocampus-dependent learning via the dopaminergic circuit. *Neuron*, 84(2), 486–496. https://doi.org/10.1016/j.neuron.2014.08.060
49. Wade, S., & Kidd, C. (2019). The role of prior knowledge and curiosity in learning. *Psychonomic Bulletin & Review*. https://doi.org/10.3758/s13423-019-01598-6
50. Fastrich, G. M., Kerr, T., Castel, A. D., & Murayama, K. (2018). The role of interest in memory for trivia questions. *Motivation Science*, 4(3), 227–250. https://doi.org/10.1037/mot0000087
51. Dubey, R., & Griffiths, T. L. (2020). Reconciling novelty and complexity through a rational analysis of curiosity. *Psychological Review*, 127(3), 455–476. Manuscript (source of the V = Σ p·c formula and the 303 MTurk participants): https://cocosci.dreamhosters.com/papers/curiosity.pdf; short CogSci version: https://arxiv.org/abs/1705.04351
52. Bernacki, M. L., & Walkington, C. (2018). The role of situational interest in personalized learning. *Journal of Educational Psychology*, 110(6), 864–881. https://doi.org/10.1037/edu0000250
53. Walkington, C. (2013). Using adaptive learning technologies to personalize instruction to student interests. *Journal of Educational Psychology*. https://doi.org/10.1037/a0031882 (see doc 06)
54. Hulleman, C. S., & Harackiewicz, J. M. (2009). Promoting interest and performance in high school science classes. *Science*. https://doi.org/10.1126/science.1177067
55. Canning, E. A., & Harackiewicz, J. M. (2015). Teach it, don't preach it. *Motivation Science*, 1(1), 47–71. https://doi.org/10.1037/mot0000015 (PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC4610746/)
56. Lazowski, R. A., & Hulleman, C. S. (2016). Motivation interventions in education: A meta-analytic review. *Review of Educational Research*. https://doi.org/10.3102/0034654315617832
57. Patall, E. A., Cooper, H., & Robinson, J. C. (2008). The effects of choice on intrinsic motivation and related outcomes. *Psychological Bulletin*, 134(2), 270–300. https://doi.org/10.1037/0033-2909.134.2.270
58. Yadav, G., Tseng, Y.-J., & Ni, X. (2023). Contextualizing problems to student interests at scale in intelligent tutoring system using large language models. arXiv. https://arxiv.org/abs/2306.00190
59. Walkington, C., Feng, M., Pruitt-Britton, I., Beauchamp, T., & Lan, A. (2026). Should there be a teacher in-the-loop? A study of generative AI personalized tasks, middle school. arXiv. https://arxiv.org/abs/2602.15876

**G. Privacy and data handling**
60. Google. OAuth 2.0 policies (personal use). Official docs. https://developers.google.com/identity/protocols/oauth2/policies
61. Google. Restricted scope verification. Official docs. https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification
62. Google. Using OAuth 2.0 to access Google APIs (refresh token expiration). Official docs. https://developers.google.com/identity/protocols/oauth2
63. Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). Not what you've signed up for: Compromising real-world LLM-integrated applications with indirect prompt injection. AISec. https://arxiv.org/abs/2302.12173
64. CVE-2025-32711 ("EchoLeak"), Microsoft 365 Copilot. Secondary coverage: https://socprime.com/blog/cve-2025-32711-zero-click-ai-vulnerability/ ; advisory (not rendered): https://msrc.microsoft.com/update-guide/vulnerability/CVE-2025-32711 ; NVD record: https://nvd.nist.gov/vuln/detail/CVE-2025-32711
65. Staab, R., Vero, M., Balunović, M., & Vechev, M. (2024). Beyond memorization: Violating privacy via inference with large language models. ICLR. https://arxiv.org/abs/2310.07298
66. Tamkin, A., et al. (2024). Clio: Privacy-preserving insights into real-world AI use. arXiv. https://arxiv.org/abs/2412.13678 ; overview: https://www.anthropic.com/research/clio
67. Microsoft (2024). Update on Recall security and privacy architecture. Official blog. https://blogs.windows.com/windowsexperience/2024/09/27/update-on-recall-security-and-privacy-architecture/
68. Nissenbaum, H. (2004). Privacy as contextual integrity. *Washington Law Review*, 79, 119. https://digitalcommons.law.uw.edu/wlr/vol79/iss1/10
69. Drachsler, H., & Greller, W. (2016). Privacy and analytics: It's a DELICATE issue. LAK '16. https://doi.org/10.1145/2883851.2883893
70. Viva Topics retirement (MC718486). Official: https://learn.microsoft.com/en-us/viva/topics ; secondary: https://office365itpros.com/2024/02/23/viva-topics-retirement/
71. Camerer, C. F., et al. (2018). Evaluating the replicability of social science experiments in Nature and Science between 2010 and 2015. *Nature Human Behaviour*. https://doi.org/10.1038/s41562-018-0399-z (Sparrow et al. 2011 entry: https://forrt.org/flora-replication-atlas/doi/10.1126/science.1207745/)
72. Google Cloud Help. Personal use apps (OAuth app verification). Official docs. https://support.google.com/cloud/answer/13464323

## Sources not accessed

- **Blume, Ford, Baldwin & Huang (2010), transfer-of-training meta-analysis.** SAGE returned 403. I could not verify its correlation for "opportunity to perform", so it is not cited.
- **Sinha & Kapur (2021), full text.** SAGE returned 403. Numbers come from the ERIC abstract.
- **Fang et al. (2019) (ALEKS)** and **Clardy (2018).** Abstracts only, via secondary pages.
- **Xia et al. (2017), Krüger et al. (2018), Teevan et al. (2007), Mehrotra et al. (2016).** Abstract only. No per-item numbers.
- **Hulleman & Harackiewicz (2009), full text.** The N of 262 comes from a secondary summary, so it is not used as a claim.
- **Gruber et al. (2014) sample size.** Not stated in the main text; n = 18 and n = 27 are inferred from paired t(17) and t(26). The supplement, which states it, was not read.
- **Erdt, Fernández & Rensing (2015)** and **Deschênes (2020)**, educational-recommender evaluation surveys. Not retrieved (Springer authentication redirect).
- **Shokouhi & Guo (2015)**, proactive card ranking for Cortana. The abstract was not retrieved.
- **Hao et al. (2024)**, the DevGPT study of developer–ChatGPT conversations. The fetched arXiv ID turned out to be a different paper, so it is not cited.
- **Vakkari (2016)** (search as learning), **Gadiraju et al. (2018)**, and **Zhang, Ackerman & Adamic (2007)** (expertise networks). Not read.
- **Belkin et al. (1982) Part II.** The "2 of 35" figure is from a secondary description.
- **Microsoft MSRC page for CVE-2025-32711.** It did not render. The NVD record does load; other EchoLeak details come from secondary security coverage.
- **OpenAI Memory FAQ.** Returned 403.
- **GDPR Article 5 (data minimisation).** Not fetched, so not cited.
- **Nissenbaum (2004) and Drachsler & Greller (2016), full texts.** Not read. The framework descriptions are from abstracts and secondary pages.
- **OpenAlex.** Its API hit its rate limit partway through. Later abstracts came from Europe PMC, ERIC, Crossref, arXiv and publisher PDFs.
