# 08 — Product landscape: card, question and spaced-repetition learning tools

*Compiled 2026-10-17. Each claim links its source. Provenance tags: **[official]** company docs, blog or filing; **[source]** code or repo; **[paper]** peer-reviewed or preprint; **[practitioner]** named builder's own notes; **[benchmark]**; **[press]** third-party news; **[snippet]** search-result text only, page not read. **[inference]** marks my own reading. Confidence is H/M/L.*

## Summary (most actionable first)

1. **Use FSRS through `py-fsrs` on the backend. Treat the 4-point grade as essentially pass/fail.** Anki builds against the `fsrs` crate 6.6.2 ([Cargo.toml](https://github.com/ankitects/anki/blob/main/Cargo.toml)). Mochi records only "Remembered" or "Forgot" even under FSRS ([Mochi FSRS](https://mochi.cards/docs/reviewing/fsrs/)). Anki's manual says Again + Good alone is fine ([Anki studying](https://docs.ankiweb.net/studying.html)). FSRS Helper ships a tool to "correct historical misuse of the Hard button" ([FSRS Helper](https://github.com/open-spaced-repetition/fsrs4anki-helper)). (H)
2. **Expect no personal tuning until about 512 cross-day reviews.** With fewer, `py-fsrs` `compute_optimal_parameters` returns the default parameters. Separately, `compute_optimal_retention` raises an error below 512 `ReviewLog` objects of any kind, not just cross-day reviews ([optimizer.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/optimizer.py)). (H)
3. **Don't let a correct multiple-choice answer count the same as a correct recall answer.** Quizlet's published recall model discounts guessing by 1/(number of options) and fits a per-format difficulty factor relative to recall ([Mooney et al. 2018](https://arxiv.org/abs/1803.00111)). (H)
4. **Keep a human gate on LLM-made cards, and let the learner choose what to learn.** Duolingo designers pick and edit from batches of 10, and experts have the final say ([Duolingo 2023](https://blog.duolingo.com/large-language-model-duolingo-lessons)). Quizlet presents AI cards as editable drafts ([Smart Assist](https://help.quizlet.com/hc/en-us/articles/39606772122509)). Matuschak finds LLMs bad at choosing targets and weak on conceptual material ([note](https://notes.andymatuschak.org/zPZqDQquq8TAxRVqCQTkxkq), [note](https://notes.andymatuschak.org/zmrbnm683nVZi9ut63vsr8BwYKEtATA6e4B3)). (H)
5. **Show the explanation when the learner gets it wrong; don't wait for them to ask.** Opt-in tutor chat goes unused: students messaged Khanmigo in "only 17 percent of the exercise sessions in which they made a mistake" ([NBER w35620](https://www.nber.org/papers/w35620)). Khan responded by making Khanmigo "part of practice" ([Khan blog](https://blog.khanacademy.org/?p=22104)). (H)
6. **Publish one simple mastery rule.** Math Academy: two practice problems correct in a row per knowledge point ([How it works](https://mathacademy.com/how-it-works)). Khan: under 70% / 70–99% / 100%, then a mixed-skill test for Mastered ([Khan help](https://support.khanacademy.org/hc/en-us/articles/5548760867853)). (H)
7. **Lesson shape is where strong products disagree.** Brilliant pretests before teaching ([about](https://brilliant.org/about/)). Math Academy goes worked example, then practice ([How it works](https://mathacademy.com/how-it-works)). Quantum Country puts prompts inside explanatory prose ([TTFT](https://numinous.productions/ttft/)). None publishes a head-to-head test of these orders. (M)
8. **Keep response time, the hints used, and the question format in the review log.** Anki records milliseconds per review ([Anki stats](https://docs.ankiweb.net/stats.html)). `py-fsrs` has `review_duration` and needs it for optimal-retention fitting ([review_log.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/review_log.py)). No product documents a separate learner-confidence rating. (M)
9. **Penalties for mistakes are being replaced by gentler pacing and forgiveness.** Duolingo Energy replaced Hearts for free users, and the company reports it lifted DAU, time spent and conversion ([Q2 2025 letter](https://www.sec.gov/Archives/edgar/data/1562088/000156208825000165/q2fy25duolingo6-30x25share.htm)). Microsoft Learning Agent pauses a streak after one missed week rather than resetting it ([streaks](https://support.microsoft.com/en-US/viva/learning/learning-agent-streaks)). (M; the Duolingo figures are self-reported)
10. **Published learning-outcome evidence is thin.** RCTs exist only for Khanmigo, Learn Your Way (n=60) and Anthropic's coding study. The rest is efficacy data run by the company itself (Duolingo), descriptive data (Quantum Country), or none (Brilliant, Math Academy, RemNote, Mochi, NotebookLM). (H)

---

## Products and tools (Evidence)

### Anki (+ FSRS, add-ons)
- **Session:** The question is shown, then "click the Show Answer button", then "compare the answer you thought of with the answer that is shown and select" Again, Hard, Good or Easy. Good "should be the most commonly used button". Again is used "about 5-20% of the time". "you can also use only Again and Good buttons" ([Studying](https://docs.ankiweb.net/studying.html)) [official] (H)
- **Content:** Written by the user. Typing the answer shows a diff, but "it's still up to you to decide how well you remembered" ([Fields](https://docs.ankiweb.net/templates/fields.html)) [official] (H)
- **Tracked per review:** "The amount of time (in milliseconds) you spent on the question and answer sides", plus the button pressed. Maximum answer seconds defaults to 60 ([Stats](https://docs.ankiweb.net/stats.html), [Deck options](https://docs.ankiweb.net/deck-options.html)) [official] (H)
- **Scheduling:**
  - FSRS is "an alternative to Anki's legacy SuperMemo 2 (SM-2) algorithm". Desired retention defaults to 90%. FSRS learning steps should stay under a day. The optimizer warns below "a few hundred" reviews ([Deck options](https://docs.ankiweb.net/deck-options.html)) [official] (H)
  - Release history: 23.10 integrated FSRS and built-in image occlusion ([23.10](https://github.com/ankitects/anki/releases/tag/23.10)). 24.11 added the simulator, load balancing and Easy Days ([24.11](https://github.com/ankitects/anki/releases/tag/24.11)). 25.07 brought FSRS-6 ([25.07](https://github.com/ankitects/anki/releases/tag/25.07)) [official] (H)
  - Anki builds against the `fsrs` crate 6.6.2 ([Cargo.toml](https://github.com/ankitects/anki/blob/main/Cargo.toml)) [source] (H)
- **Mastery:** None. A leech is flagged when lapses reach 8: "tags the note as a leech and suspends the card" ([Leeches](https://docs.ankiweb.net/leeches.html)) [official] (H)
- **Mobile (AnkiMobile):** Tap the card to reveal. "2-4 answer buttons" show the next interval ("10m", "5d"). Taps are configurable. There is a scratchpad ([Study screen](https://docs.ankiweb.net/ankimobile/study-screen)) [official] (H)
- **Add-ons:** FSRS Helper offers Reschedule, Postpone, Advance, Load Balance, Easy Days (built in since 24.11), Disperse Siblings, and Remedy Hard Misuse ([FSRS Helper](https://github.com/open-spaced-repetition/fsrs4anki-helper)) [source] (H)
- **2026 change:** Damien Elmes is "gradually transitioning business operations and open source stewardship" to AnkiHub ([forum, 2026-02-02](https://forums.ankiweb.net/t/ankis-growing-up/68610)) [official] (H)
- **Evidence:** In-app True Retention is "expected to be close to your desired retention" ([Stats](https://docs.ankiweb.net/stats.html)). See also the FSRS section below.

### FSRS and open-source libraries
- **Model:** Retrievability is "The probability that the person can successfully recall". Stability is "The time, in days, required for R to decrease from 100% to 90%". Difficulty is "how difficult it is to increase memory stability". Claim: "20–30% fewer reviews than with SM-2 … to achieve the same retention level", which comes from simulation ([ABC of FSRS](https://github.com/open-spaced-repetition/awesome-fsrs/wiki/ABC-of-FSRS)) [official, simulation] (M)
- **Lineage:** Ye, Su and Cao, KDD 2022, "A Stochastic Shortest Path Algorithm for Optimizing Spaced Repetition Scheduling" (MaiMemo) ([dblp](https://dblp.org/rec/conf/kdd/YeSC22.html)) [paper] (H)
- **Benchmark** ([srs-benchmark](https://github.com/open-spaced-repetition/srs-benchmark)) [benchmark] (H). Log loss, no same-day reviews, ~10k Anki collections:

  | Model | Params | Log loss |
  |---|---|---|
  | RWKV-Instant | 2.76M | 0.2773 |
  | LSTM | 8,869 | 0.3332 |
  | FSRS-7 | 34 | 0.3401 |
  | FSRS-6 | 21 | 0.3460 |
  | DASH | 9 | 0.3682 |
  | HLR (Duolingo) | 3 | 0.4694 |

- **py-fsrs (Python):**
  - v6.3.2, MIT, Python ≥3.10 ([PyPI](https://pypi.org/project/fsrs/)).
  - Defaults: `desired_retention=0.9`, learning steps (1m, 10m), relearning (10m), max interval 36500, fuzzing on.
  - Ratings: Again = "forgot the card", Hard = "remembered the card with serious difficulty" ([py-fsrs](https://github.com/open-spaced-repetition/py-fsrs)).
  - `ReviewLog` has `review_duration` ("milliseconds … or None") ([review_log.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/review_log.py)).
  - Below 512 cross-day reviews, the optimizer returns `DEFAULT_PARAMETERS`. `compute_optimal_retention` raises "at least 512 ReviewLog objects are required" and also requires non-null durations ([optimizer.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/optimizer.py)) [source] (H)
- **ts-fsrs:** FSRS-v6 badge, MIT. `repeat()` "previews all four possible outcomes". Training is in `@open-spaced-repetition/binding` ([ts-fsrs](https://github.com/open-spaced-repetition/ts-fsrs)) [source] (H)
- **fsrs-rs:** "including Optimizer and Scheduler", BSD-3 ([fsrs-rs](https://github.com/open-spaced-repetition/fsrs-rs)) [source] (H)
- **swift-fsrs:** "A Swift implementation of FSRS-6.0 (FSRS-5.0 supported via 19-length `w`)". FSRS-5 is the default unless you pass 21 weights. Last commit 2026-05-25 ([swift-fsrs](https://github.com/open-spaced-repetition/swift-fsrs)) [source] (H). awesome-fsrs still lists it as v5, so that list is stale ([awesome-fsrs](https://github.com/open-spaced-repetition/awesome-fsrs)).
- **Other ports and apps:** Go, Java, Kotlin, Dart, Ruby, Elixir and Haskell ports. Users include RemNote (listed as FSRS-4.5), Mochi, Logseq and Obsidian plugins ([awesome-fsrs](https://github.com/open-spaced-repetition/awesome-fsrs)) [source] (M)

### SuperMemo
- **Card design canon (1999):** "Do not learn if you do not understand", "Stick to the minimum information principle", "Cloze deletion is easy and effective", "Avoid sets", "Avoid enumerations" ([20 rules](https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge)) [official] (H)
- **Algorithms:** SM-2 (1987) uses grades 0–5, EF starting at 2.5, intervals of 1 then 6 days, then ×EF. Later versions: SM-17 (2016), SM-20 (2026). Incremental reading arrived in SuperMemo 10 ([Wikipedia](https://en.wikipedia.org/wiki/SuperMemo)) [press] (M)
- **Current app:** Grades are "I know / Almost / I don't know". Target recall is "approx. 90%". The claim "save even hundreds of hours" comes with no study ([method](https://www.supermemo.com/en/supermemo-method)) [official, marketing] (M)
- **SM-20 API (2026):** "the latest generation". No published benchmark ([API about](https://api.supermemo.com/about)) [official] (M)
- **Gap:** The SM-17/18 pages returned 403, so the algorithm internals are not verified here.

### Orbit / Quantum Country
- **Session:** 112 Q&A cards embedded in a long essay. Readers answer them while reading. Later reviews are emailed, with intervals of 5 days, 2 weeks, 1 month and so on. A miss drops the card one level. Users don't write the cards ([TTFT, Matuschak & Nielsen 2019](https://numinous.productions/ttft/)) [practitioner] (H)
- **Evidence (descriptive, self-selected):**
  - By repetition 6, about 6,000 days of total demonstrated retention (~54 days per question), from ~95 minutes of review against ~4 hours of reading.
  - A small delay experiment: delayed group 91%→87%, regular group 89%→96%.
  - The authors flag the results as preliminary and retract one claim ([TTFT](https://numinous.productions/ttft/)).
  - "The median 2019H2 reader had demonstrated 2-week retention on 95%+ of QCVC prompts by session 9"; survivorship is acknowledged ([note](https://notes.andymatuschak.org/zRxhtQqHvLpatPLB4BvzMRB)) [practitioner] (M)
- **Prompt-writing principles:** focused, precise, consistent, tractable, effortful. "5 to 10 prompts" per first pass of a text ([How to write good prompts](https://andymatuschak.org/prompts/)) [practitioner] (H)
- **LLM generation:** "choosing what to write prompts about is much more difficult problem for a language model". "models generate much better prompts from sentences in personal notes" ([note](https://notes.andymatuschak.org/zPZqDQquq8TAxRVqCQTkxkq)). Generated prompts "reinforce information, not understanding" ([note](https://notes.andymatuschak.org/zmrbnm683nVZi9ut63vsr8BwYKEtATA6e4B3)) [practitioner] (M)
- **Orbit:** "an experimental platform … first and foremost a vehicle for research". Last main commit 2024-10-14, so likely dormant ([repo](https://github.com/andymatuschak/orbit)) [source] (M)

### RemNote
- **Schedulers:** "Exponential", "Anki SM-2" and "FSRS". Can be set per document ([help](https://help.remnote.com/en/articles/6958056-custom-schedulers)) [official] (H)
- **AI cards:** "Generate flashcards from your notes, PDFs, or any text with AI". The page also claims FSRS gives a "reduce … 20 to 40 percent" cut in reviews, with no source ([feature](https://www.remnote.com/feature/spaced-repetition)) [official, marketing] (M)
- **PDF Learn Mode:** "bite-sized sections, each learnable in 5-10 minutes". Each section has a summary, AI flashcards, a quiz and a tutor. Quizzes are multiple choice or free response. It "tracks your mastery … until you reach 100%". How free responses are graded is undocumented ([Learn any PDF](https://www.remnote.com/feature/learn-any-pdf)) [official, marketing] (M)

### Mochi
- **Grading:** Binary "Remembered" / "Forgot". A forgotten card goes to re-review. The docs suggest "an average of 10 cards per day at a maximum" ([Reviewing](https://mochi.cards/docs/reviewing/)) [official] (H)
- **FSRS:** Under FSRS it still records "either **Remembered** or **Forgot**". FSRS "can space easy cards out faster and hard cards more gently" ([FSRS](https://mochi.cards/docs/reviewing/fsrs/)) [official] (H)
- **Format:** Markdown cards, templates, cloze ([docs](https://mochi.cards/docs/)) [official] (H)
- **AI:** Only forum mentions of an "AI field" on Pro; I found no docs (L).

### Mnemosyne
- **Grading:** Grades 0–5. Grade 2 or higher marks a card memorised. 0–1 means failed. 5 means the card was shown too soon. Default of 10 non-memorised cards in rotation at once ([Getting started](https://mnemosyne-proj.org/help/getting-started.php)) [official] (H)
- **Algorithm:** Modified SM-2 ([Wikipedia](https://en.wikipedia.org/wiki/SuperMemo)) [press] (M)
- **Research data:** Opt-in anonymous logs "since 2006". The project is "no longer accepting any further collaborations" ([Memory research](https://mnemosyne-proj.org/help/memory-research)) [official] (H)

### Math Academy
- **Lesson:**
  - Each knowledge point "starts with a fully worked out example", followed by up to 5 practice problems.
  - "If the student gets two practice problems correct in a row, then they move on".
  - A quiz unlocks every 150 XP. Quizzes are timed, and misses become review. 1 XP ≈ "1-minute of focused effort" ([How it works](https://mathacademy.com/how-it-works)) [official] (H)
- **Adaptivity:**
  - Higher accuracy means fewer questions; too many errors halts the lesson.
  - Quizzes are tuned so students "score about 80% on average".
  - An adaptive diagnostic finds the "knowledge frontier" across "multiple thousands of interlinked topics" ([How our AI works](https://www.mathacademy.com/how-our-ai-works)) [official] (H)
- **Scheduling (FIRe):**
  - Credit for a review "trickle[s] down" an encompassing graph to simpler topics. Implicit credit is discounted when "too early".
  - Failures "flow forward to penalize" more advanced topics.
  - Learning speed per student and topic scales how much a repetition counts.
  - "We (Math Academy) don't have any official academic studies out" ([Skycak 2023](https://justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/)) [practitioner] (H)
  - Third-party summary of lesson structure: [Hecker](https://frankhecker.com/2025/02/12/math-academy-part-5/) [press] (M)
- **Answer formats:** Not documented on the pages I read.

### Duolingo (incl. Birdbrain, Max, Energy)
- **Session:**
  - Units, then short lessons, then exercises that move from recognition to typing. Example prompts: "Translate the word.", "Tap what you hear.", "Speak the correct response."
  - Each unit has personalised practice on "specific mistakes you've made".
  - Path, Score, streak, XP and leagues ([Duolingo 101, Dec 2024](https://blog.duolingo.com/duolingo-101-how-to-learn-a-language-on-duolingo)) [official] (H)
- **Pacing:** "Energy is a pacing system for free users that replaces Hearts … Each exercise uses a unit of energy, regardless of whether the answer is right or wrong, but learners get back energy when they get multiple answers correct in a row". On iOS it "increased DAUs, median time spent learning well, and subscriber conversion" ([Q2 2025 letter, SEC](https://www.sec.gov/Archives/edgar/data/1562088/000156208825000165/q2fy25duolingo6-30x25share.htm)) [official, self-reported] (M)
- **Birdbrain:**
  - Predicts per exercise "whether a learner will get a given exercise right", feeding the Session Generator. Personalised "over 20% of lessons" in 2020 ([blog 2020](https://blog.duolingo.com/learning-how-to-help-you-learn-introducing-birdbrain/)).
  - V1 was "a flavor of logistic regression inspired by item response theory", "a generalization of the Elo rating system".
  - V2 is an LSTM that compresses history "into a set of 40 numbers".
  - A/B tests vs heuristics "consistently caused both engagement and learning measures to increase", with no effect sizes given ([IEEE Spectrum, Feb 2023](https://spectrum.ieee.org/duolingo)) [official authors] (H)
- **HLR (2016):** "reducing error by 45%+ … improve Duolingo daily student engagement by 12% in an operational user study" ([Settles & Meeder, ACL](https://aclanthology.org/P16-1174.pdf)) [paper] (H)
- **LLM content:**
  - A Learning Designer sets theme, grammar, vocabulary and exercise type. The prompt template has fixed rules. The model outputs 10 exercises per batch. The designer selects and edits; experts have the final say ([blog, 2023-06-22](https://blog.duolingo.com/large-language-model-duolingo-lessons)) [official] (H)
  - 148 courses made with generative AI. Von Ahn: "Developing our first 100 courses took about 12 years" ([TechCrunch 2025-04-30](https://techcrunch.com/2025/04/30/duolingo-launches-148-courses-created-with-ai-after-sharing-plans-to-replace-contractors-with-ai)) [press] (H)
- **Max:**
  - GPT-4. "Humans write the scenarios" for Roleplay. Learners can report a wrong message by long-pressing it ([Max, 2023-03-14](https://blog.duolingo.com/duolingo-max)) [official] (H)
  - Explain My Answer has been free since 2026-01-01. It "crafts personalized feedback" and is opt-in per mistake. No outcome data ([blog](https://blog.duolingo.com/explain-my-answer-now-free)) [official] (H)
- **Efficacy:** n=225 self-selected, Duolingo-only learners reached "Intermediate Low in reading and Novice High in listening". This is comparable to the end of the 4th university semester. Duolingo-employed authors, no control group ([Jiang et al. 2021](https://experts.nau.edu/en/publications/evaluating-the-reading-and-listening-outcomes-of-beginning-level-/)) [paper] (M)

### Brilliant
- **Pedagogy:** "pretest on the material, letting the learner try to find a solution before learning the procedure". "Each interactive problem gives instant, custom feedback".
- **Spacing and habits:** Spaced repetition sits in "a generalized testing umbrella within which we test spaced repetition". "Review sets … rolled out on a course-by-course basis". "Streaks and Leagues".
- **Evidence:** "Based on our testing to date" — nothing published ([about](https://brilliant.org/about/)) [official] (H)
- **Lessons:** "carefully sequenced questions, visual models". Each section "begins with the simplest useful case". The practice system "uses learning history to select useful next problems". Review sets are "reviewed by people before release". Cites Roediger & Karpicke 2006 and others ([how Brilliant teaches math](https://brilliant.org/resources/choosing-brilliant/how-brilliant-teaches-math/)) [official] (H)
- **Koji AI tutor:** "identifies where they are stuck" ([llms.txt](https://brilliant.org/llms.txt)) [official] (H)
- **Not documented:** lesson length and grading details.

### Khan Academy / Khanmigo
- **Mastery levels:**
  - Attempted: under 70%.
  - Familiar: 70–99%.
  - Proficient: 100% on an exercise.
  - Mastered: already Proficient, then correct on a mixed-skill assessment.
  - Levels drop on later misses ([help, via Zendesk API](https://support.khanacademy.org/hc/en-us/articles/5548760867853)) [official] (H)
- **Khanmigo engineering (May 2026):**
  - Giving the tutor a summary of recent problem-solving "improved next-item correctness by 3.4%" across 608k threads.
  - Surfacing unmastered prerequisites: +2.7%.
  - Response-latency cuts. "Faster responses keep students focused".
  - Restricting the math agent to completed work "reduced giving away the answer by 50%" ([Khan blog](https://blog.khanacademy.org/?p=21314)) [official] (M; absolute vs relative not stated)
- **RCT (NBER w35620, Aug 2026; 18 Tennessee schools, 2 years):**
  - Configured "to coach rather than give answers". Effect of 0.06–0.08 SD per year, which "resemble those from Khan Academy practice without AI assistance".
  - "the median student messaged it on only a third of the days". Messages in "only 17 percent of the exercise sessions in which they made a mistake". "the binding constraint appears to be engagement" ([NBER](https://www.nber.org/papers/w35620)) [paper] (H)
  - Sal Khan's response: "rebuilt the classroom experience so that Khanmigo is part of practice" ([blog](https://blog.khanacademy.org/?p=22104)) [official] (H)

### Quizlet (incl. AI)
- **Learn:** "personalized study path … powered by machine learning". Settings for question types and grading strictness. Write and Spell modes are folded into Learn ([Learn](https://help.quizlet.com/hc/en-us/articles/360030986971)) [official] (H)
- **Grading options:**
  - Relaxed: "The general meaning of your answer is accepted as correct. Synonyms, rephrasing, and typos". Default when both sides are in the user's default language.
  - Moderate.
  - Strict: default for language pairs ([grading](https://help.quizlet.com/hc/en-us/articles/360048313652)) [official] (H)
- **Spaced repetition (new, created 2026-08-21):**
  - Buttons: Repeat = "returns within minutes"; Hard; Okay = "about a day"; Easy = "four or more days".
  - New cards/day setting. Daily reminder at 10 a.m.
  - "currently only available on the Quizlet website" ([Spaced Repetition](https://help.quizlet.com/hc/en-us/articles/48324742264077)) [official] (H)
- **Recall model (2017–18):**
  - Logistic-regression and recurrent power-law recall models. Learn mixes "cued recall, multiple choice, and self-graded (know or don't know) flashcard questions" and "greedily schedule[s] the KCs predicted to be least likely to be recalled correctly".
  - Guess factor = 1/(number of options): "0.25 for a 4-option multiple choice question and 0.5 for a true/false question". For cued recall "no chance of guessing".
  - Plus a per-format "difficulty factor" relative to cued recall ([Mooney, Sun, Bomgardner, Quizlet](https://arxiv.org/abs/1803.00111)) [paper] (H)
- **AI features:**
  - Smart Assist drafts cards "in a preview state where you can edit, delete, or add before publishing" ([Smart Assist](https://help.quizlet.com/hc/en-us/articles/39606772122509)).
  - AI Practice Tests ([Practice Tests](https://help.quizlet.com/hc/en-us/articles/25946589648013)).
  - Ask Quizlet (US, 14+) explains and generates flashcards ([Ask Quizlet](https://help.quizlet.com/hc/en-us/articles/42790350723725)) [official] (H)
  - Q-Chat was discontinued mid-2025 per a competitor blog ([Quizgecko](https://quizgecko.com/es/blog/best-q-chat-alternative)) (snippet) (L)

### NotebookLM / Gemini Notebook
- **Launch:** Flashcards and quizzes launched in September 2025, "grounded only in your sources", with adjustable difficulty ([Workspace Updates](https://workspaceupdates.googleblog.com/2025/09/flashcards-quizzes-reports-notebook-lm-google-education.html)) [official] (H)
- **Current:**
  - "Got it!" / "Missed it!". "Gemini Notebook will remember your progress".
  - Retake with "Only cards you missed". An "Explain" button. Quiz "Hint". CSV export.
  - No scheduling is documented ([help](https://support.google.com/notebooklm/answer/16958963?hl=en)) [official] (H)
- **Coming:** Short answer, multiple select and fill-in-the-blank are coming "soon". Edit questions; ask chat about your performance. No spaced repetition mentioned ([Google blog, 2026-09-15](https://blog.google/innovation-and-ai/products/gemini-notebook/new-study-tools-september-2026/)) [official] (H)

### Google LearnLM / Learn Your Way / Guided Learning
- **LearnLM:** Framed as "pedagogical instruction following". Expert raters preferred it by +31% over GPT-4o, +11% over Claude 3.5 Sonnet, and +13% over Gemini 1.5 Pro ([arXiv 2412.16429](https://arxiv.org/abs/2412.16429)) [paper] (H)
- **Learn Your Way (2025-09-16):**
  - Re-levels textbook text by grade and interest. Formats: immersive text with embedded questions, section quizzes that send students to "revisit specific content areas where they struggled", narrated slides, audio and mind maps.
  - RCT: n=60, ages 15–18. Immediate test +9%. Retention test after 3–5 days: 78% vs 67% ("11% higher" in the blog's words, which is 11 percentage points) ([Google Research](https://research.google/blog/learn-your-way-reimagining-textbooks-with-generative-ai/)) [official] (M; small n, run by Google)
- **Guided Learning (2025-09-23):** "powered by LearnLM". "it won't do it *for* you" ([Google blog](https://blog.google/products-and-platforms/products/gemini/guided-learning-google-gemini/)) [official] (H)

### ChatGPT study mode
- **Launch:** July 2025. "custom system instructions … encouraging active participation, managing cognitive load …".
- **Features:** Socratic questioning, hints, "Knowledge checks: Quizzes and open-ended questions, along with personalized feedback".
- **Admitted limits:** "inconsistent behavior and mistakes across conversations". Progress tracking across conversations is listed as future work ([OpenAI](https://openai.com/index/chatgpt-study-mode/)) [official] (H)
- **No scheduler. No outcome data.**

### Claude learning mode
- **Claude for Education (2025-04-02):** Learning mode inside Projects. "Guiding rather than answering", "Using Socratic questioning" ([Anthropic](https://www.anthropic.com/news/introducing-claude-for-education)) [official] (H)
- **Claude Code output styles:** Explanatory adds "Insight" blocks. Learning "leaves a few lines for you", marked `TODO(human)` ([docs](https://docs.claude.com/en/docs/claude-code/output-styles)) [official] (H)
- **Anthropic RCT (2026-01-29), n=52 developers learning Trio:**
  - The AI group scored 50% vs 67% on a follow-up quiz (d=0.738, p=0.01). The biggest gap was on debugging questions.
  - People who asked conceptual questions scored ≥65%. The "AI delegation" pattern scored below 40% ([Anthropic](https://www.anthropic.com/research/AI-assistance-coding-skills)) [paper/official] (H)

### Microsoft Copilot / GitHub Copilot
- **M365 Copilot Learning Agent (work):**
  - "AI-powered microlearning to get short, targeted learning moments from longer learning content".
  - Assessments: "Learning Agent generates a multiple-choice assessment. When you finish, you receive a summary of strengths and gaps" ([overview](https://learn.microsoft.com/en-us/viva/learning/learning-agent-overview), [assessments](https://support.microsoft.com/en-US/viva/learning/learning-agent-adaptive-learning), [microlearning](https://support.microsoft.com/en-US/viva/learning/learning-agent-micro-learning)).
  - Weekly streak. "If you miss one calendar week, your streak is paused instead of resetting" ([streaks](https://support.microsoft.com/en-US/viva/learning/learning-agent-streaks)).
  - Rolling out June 2026 ([MS Tech Community](https://techcommunity.microsoft.com/blog/microsoft-copilot-blog/what%E2%80%99s-new-in-microsoft-365-copilot--may-2026/4522010)) [official] (H)
- **Study and Learn Agent (Education A1/A3/A5, 13+):** "the learner does the thinking". Flashcards, quizzes ("Scored self-assessment with per-answer explanations"), matching, fill-in-the-blank. No progress tracking or spacing documented ([support](https://support.microsoft.com/en-us/education/copilot/study-learn-agent)) [official] (H)
- **Consumer Copilot "Learn Live":** Oct 2025, described as a Socratic voice tutor ([PureAI](https://pureai.com/Articles/2025/10/24/Microsoft-Expands-AI-Capabilities-with-Copilot-Fall-Release.aspx)) (snippet) (L)
- **GitHub Copilot:** No learning or quiz feature found. The 2026 changelog covers student plans and model selection only ([changelog](https://github.blog/changelog/2026-03-13-updates-to-github-copilot-for-students/)) (snippet) (M as an absence)
- **Gap:** No Microsoft page describes the "one atomic fact per card, then question cards" flow you described. Which Copilot surface you used is unconfirmed.

### Readwise
- **Mastery:** Turns highlights into Q&A cards. The algorithm is "admittedly a bit of a black box". "The initial half-life of a Mastery `soon` is 7 days. `Later` is 14 days. `Someday` is 28 days" ([docs](https://docs.readwise.io/readwise/docs/faqs/reviewing-highlights)) [official] (H)
- **Daily Review:** Actions are Discard, Master, Feedback, Keep. Frequency Tuning per document. Themed Reviews ([docs](https://docs.readwise.io/readwise/docs/faqs/reviewing-highlights)) [official] (H)

### Other prior art
- Learning-science background: practice testing and distributed practice are the only "high utility" techniques of the 10 reviewed ([APS on Dunlosky et al. 2013](https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html)) [paper] (H)

---

## Comparison table

| Product | Session shape | Content source | Formats | Grading | Learner signals | Scheduling | Mastery rule | Published evidence |
|---|---|---|---|---|---|---|---|---|
| Anki | Due queue: Q → reveal → 4 buttons | User | Basic, cloze, type-in, image occlusion | Self (typed diff is advisory) | Button, ms time | FSRS-6 or SM-2 | None (leech at 8 lapses) | FSRS benchmark; simulation claim |
| SuperMemo | Due queue; incremental reading | User/courses | Q&A, cloze | Self: 3 grades (app), 0–5 (SM-2) | Grade | SM-2 → SM-20 | None public | None verified (403) |
| Quantum Country / Orbit | Prompts inside essay, then emailed reviews | Author | Q&A | Self: remembered/forgot | Correctness | Fixed ladder 5d/2w/1m… | None | Descriptive, self-selected |
| RemNote | Notes → queue; PDF sections of 5–10 min | User + AI | Cards; MC/free-response quiz | Self; AI (undocumented) | Correctness | Exponential / SM-2 / FSRS | "Until 100%" (marketing) | None |
| Mochi | Due queue | User (+ AI field?) | Markdown, cloze | Binary self | Remembered/Forgot | Own algorithm or FSRS | None | None |
| Mnemosyne | Due queue | User | Q&A | Self 0–5 | Grade | Modified SM-2 | Grade ≥2 = memorised | Dataset, no findings published |
| Math Academy | Worked example → ≤5 problems; reviews; quizzes | Expert | Problems (format undocumented) | Auto | Correctness, speed per topic | FIRe over knowledge graph | 2 in a row; quizzes ~80% | Anecdotal only |
| Duolingo | Path → lesson of exercises; personalised practice | Experts + LLM drafts | Translate, listen, speak, etc. | Auto; AI feedback in Max | Per-exercise correctness, Energy | Birdbrain session generator (HLR historically) | Score/path (no explicit rule) | HLR paper; A/B without effect sizes; company efficacy study |
| Brilliant | Pretest → interactive problems; review sets | Expert | Interactive manipulatives | Auto, instant | History | "Testing" spaced repetition | None documented | None published |
| Khan / Khanmigo | Exercises; unit tests; tutor chat | Expert + LLM tutor | Exercises; chat | Auto; LLM tutor coaches | %, tutor threads | Mixed-skill tests | 70% / 100% / mixed test | RCT (NBER 2026); internal A/B |
| Quizlet | Learn rounds; new SRS flashcards (web) | User + AI drafts | Recall, MC, T/F, self-graded, spell | Auto with Relaxed/Moderate/Strict; self in SRS | Correctness by format; guess-corrected | ML recall model; 4-button SRS | Not documented | 2018 Quizlet paper (model fit) |
| NotebookLM | Generated deck or quiz from sources | LLM, grounded | Flashcards; MC (more formats coming) | Self (got/missed); auto quiz | Got/missed, progress | None | None | None |
| Learn Your Way | Re-levelled text + embedded Qs + section quizzes | LLM (LearnLM) | Embedded Qs, quizzes, fill-in-the-blank | Auto with feedback | Struggle areas | None | None | RCT n=60 |
| ChatGPT study mode | Socratic chat + knowledge checks | LLM | Open questions, quizzes | LLM | Chat memory | None | None | None |
| Claude learning mode | Socratic chat; code TODO(human) | LLM | Open | LLM | None | None | None | Related RCT on AI and skill (n=52) |
| M365 Learning Agent | Microlearning moments; MC assessment → plan | LLM over org content | MC | Auto | Strengths/gaps; weekly streak | None documented | None | None |
| MS Study & Learn Agent | Chat + activities | LLM | Flashcards, quiz, matching, fill-in | Quiz scored with explanations | None documented | None | None | None |
| Readwise | Daily Review of highlights; Mastery cards | User highlights | Q&A/cloze | Self: soon/later/someday | Feedback choice | Half-life 7/14/28 d initial | Master button | None |

---

## Where strong products agree, disagree, and what has evidence

**Common across strong products:**
- **Retrieval before seeing the answer.** Seen in every product. Backed by learning-science reviews ([APS](https://www.psychologicalscience.org/news/releases/which-study-strategies-make-the-grade.html)); no product publishes its own RCT of retrieval itself.
- **Short units.** RemNote 5–10 minutes; Quantum Country spreads reviews over weeks; Duolingo uses short lessons.
- **Immediate feedback.** Brilliant, Math Academy, Quizlet, NotebookLM, Duolingo.
- **Pass/fail at the core of grading.** Mochi and Quantum Country are binary. Anki endorses Again + Good. NotebookLM uses got/missed.
- **Model-based scheduling.** The dedicated SRS tools converge on FSRS: Anki, RemNote, Mochi, plus about 30 ports. Evidence: [srs-benchmark](https://github.com/open-spaced-repetition/srs-benchmark).
- **Human gate on LLM content.** Duolingo, Quizlet.

**Disagreements:**
- **Teach-then-test vs test-then-teach.** Math Academy and Quantum Country explain first; Brilliant pretests. No evidence published for either order in any of these products.
- **Self-grading vs auto/LLM grading.** Anki, Mochi and Readwise use self-grading. Quizlet (semantic "Relaxed" grading), Duolingo and Math Academy grade automatically. NotebookLM is mixed.
- **Number of grade buttons:** 2 (Mochi, Quantum Country), 3 (SuperMemo app, Readwise), 4 (Anki, Quizlet SRS), 6 (Mnemosyne).
- **Unit of scheduling.** The card (Anki and others), the exercise selected by a learner model (Duolingo), or the topic in a prerequisite graph with implicit credit (Math Academy).
- **Tutor posture.** All LLM modes are Socratic and withhold answers. The Khanmigo RCT shows students rarely engage with that, so the field is now moving toward embedding help in practice.

**Published evidence vs none:**
- *With evidence:*
  - FSRS vs other models (benchmark plus simulation).
  - HLR (operational A/B).
  - Birdbrain (A/B, no effect sizes).
  - Quizlet recall model (model fit).
  - Quantum Country (descriptive).
  - Khanmigo (RCT, null-ish vs non-AI practice).
  - Learn Your Way (small RCT).
  - LearnLM (expert preference ratings).
  - Energy (self-reported).
  - Anthropic's AI-and-skill RCT.
- *No published evidence:*
  - Brilliant pretesting, Math Academy FIRe and mastery rule, RemNote "100% mastery", NotebookLM, ChatGPT and Claude study modes, Microsoft agents, Readwise intervals, Mochi algorithm, SuperMemo marketing claims.

---

## Implications for a single-user card-lesson app (each tied to cited facts)

1. **Keep FSRS in the Python backend as the single scheduler.** `py-fsrs` 6.3.2 is maintained and MIT ([PyPI](https://pypi.org/project/fsrs/)). Anki itself uses the Rust sibling ([Cargo.toml](https://github.com/ankitects/anki/blob/main/Cargo.toml)). If the iPhone ever schedules offline, note that `swift-fsrs` defaults to FSRS-5 weights unless given 21 weights ([swift-fsrs](https://github.com/open-spaced-repetition/swift-fsrs)) [inference: two schedulers can drift].
2. **Map LLM grades mostly to Again vs Good. Use Hard and Easy sparingly.** Evidence: Anki's Again + Good guidance, Mochi's binary-under-FSRS design, and FSRS Helper's "Remedy Hard Misuse" ([Anki](https://docs.ankiweb.net/studying.html), [Mochi](https://mochi.cards/docs/reviewing/fsrs/), [Helper](https://github.com/open-spaced-repetition/fsrs4anki-helper)).
3. **Log `review_duration`, the format, hints used, and grader version on every review.** FSRS intervals use rating and timestamps only. But optimal-retention fitting needs durations and ≥512 logs. Parameter fitting silently returns defaults below 512 cross-day reviews ([optimizer.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/optimizer.py), [review_log.py](https://github.com/open-spaced-repetition/py-fsrs/blob/main/fsrs/review_log.py)).
4. **If lessons mix multiple choice and free recall, treat a correct MC answer as weaker evidence.** Either don't feed it to FSRS as Good, or schedule only from recall questions. This is the one documented precedent for discounting by format ([Quizlet paper](https://arxiv.org/abs/1803.00111)).
5. **Atomic cards follow a documented canon:** the minimum information principle and no sets or enumerations ([SuperMemo](https://www.supermemo.com/en/blog/twenty-rules-of-formulating-knowledge)); focused, precise, tractable ([Matuschak](https://andymatuschak.org/prompts/)). LLMs do well writing a prompt for a chosen fact but badly choosing the facts ([note](https://notes.andymatuschak.org/zPZqDQquq8TAxRVqCQTkxkq)). So keep a learner approval step or learner-chosen targets, as Duolingo and Quizlet do ([Duolingo](https://blog.duolingo.com/large-language-model-duolingo-lessons), [Smart Assist](https://help.quizlet.com/hc/en-us/articles/39606772122509)).
6. **For the "fact cards, then question cards" lesson flow, the closest documented relatives are:**
   - Quantum Country: prompts inside the explanation, answered on the first read ([TTFT](https://numinous.productions/ttft/)).
   - Math Academy: worked example, then practice until two in a row ([How it works](https://mathacademy.com/how-it-works)).
   - M365 Learning Agent: microlearning, then a multiple-choice assessment with a strengths/gaps summary ([assessments](https://support.microsoft.com/en-US/viva/learning/learning-agent-adaptive-learning)).

   A written mastery rule like "two in a row" is cheap and has precedent. Pretesting (Brilliant) is the documented alternative to compare against.
7. **Show the explanation on a wrong answer automatically.** Don't rely on an "ask the tutor" button: opt-in help was used in 17% of mistake sessions ([NBER](https://www.nber.org/papers/w35620)). Giving the tutor recent history raised next-item correctness by 3.4% in Khan's tests ([Khan](https://blog.khanacademy.org/?p=21314)). Duolingo's Explain My Answer is likewise offered right at the mistake ([Duolingo](https://blog.duolingo.com/explain-my-answer-now-free)).
8. **Make the learner answer before any AI explanation.** When AI did the work, people scored 50% vs 67%. When they asked conceptual questions, they scored ≥65% ([Anthropic](https://www.anthropic.com/research/AI-assistance-coding-skills)).
9. **Backlog and habit policy are app-level choices, not FSRS features.** Precedents: load balance and Easy Days ([Anki 24.11](https://github.com/ankitects/anki/releases/tag/24.11)); ≤10 new cards/day ([Mochi](https://mochi.cards/docs/reviewing/)); a streak that pauses rather than resets ([Microsoft](https://support.microsoft.com/en-US/viva/learning/learning-agent-streaks)); usage-based pacing in place of mistake penalties ([Duolingo Energy](https://www.sec.gov/Archives/edgar/data/1562088/000156208825000165/q2fy25duolingo6-30x25share.htm)).
10. **On mobile, the common pattern is:** tap anywhere to reveal, show 2–4 answer buttons with the next interval on each, and support keyboard 1–4 ([AnkiMobile](https://docs.ankiweb.net/ankimobile/study-screen)). Also "retake only missed" ([NotebookLM](https://support.google.com/notebooklm/answer/16958963?hl=en)).

---

## Earlier notes (`~/learn-deprecated/docs/research/`) checked

- **`scheduling-engine-research.md`:**
  - The benchmark numbers are stale. FSRS-7 is now 0.3401 log loss with 34 params, not 0.3437 with 35. The neural row is labelled "RWKV-Instant". The "~727M reviews from ~10k users" figure mixes the dataset total with the 349.9M reviews actually evaluated. Severity: low; confidence: high.
  - Its claim that "no established system does anything fancier" than "LLM grades, FSRS schedules" understates prior art. Quizlet discounts by format and guessing; Duolingo uses a learner model; Math Academy uses graph credit. Severity: medium; confidence: high.
  - Version update: `py-fsrs` is now 6.3.2 (2026-08-09).
- **`fsrs-benchmark/README.md`:** "py-fsrs's optimizer refuses to fit below 512 cross-day reviews" is slightly wrong. It returns default parameters silently; only `compute_optimal_retention` raises. Severity: low; confidence: high.
- **`engagement/04-product-mechanics.md`:**
  - Brilliant's "no A/B published" still holds, but Brilliant now has the Koji tutor and review sets.
  - Duolingo Hearts were replaced by Energy for free users (Q2 2025).
  - I did not re-verify its Streak Wager, Leagues or notification numbers.

## Gaps and uncertainties

- **SuperMemo** algorithm pages returned 403, so the SM-17/18/20 internals are unverified.
- **Copilot:** No Microsoft or GitHub page documents the card-then-question flow you described. Which product you used is unknown. Learn Live comes from a snippet only.
- **Unread sources:** Matuschak's efficacy-experiment and retry notes (404). Duolingo's investor release (403; used TechCrunch and the SEC letter instead).
- **Undocumented details:** Math Academy answer formats, Brilliant lesson length, RemNote free-response grading, Mochi AI features (forum only), Quizlet Q-Chat retirement (competitor blog only).
- **Evidence quality:** All Duolingo, Khan internal-test, Learn Your Way and Energy numbers are company-run. Quantum Country data is self-selected. No product publishes a confidence-rating signal; that is a search absence, so medium confidence.
- **Unfollowed thread:** Peer-reviewed comparisons of LLM-generated vs human-written flashcards were not found in one search.


## Sources not accessed

- SuperMemo algorithm pages (supermemo.guru, help.supermemo.org): 403.
- OpenAI study mode page: 403 directly; read through r.jina.ai.
- Khan help centre: Cloudflare; read through the Zendesk API.
- Duolingo investor press release: 403; used TechCrunch.
- Matuschak's Quantum Country efficacy-experiment and retry notes: 404 and fetch errors.
- No official launch post found for Microsoft consumer Copilot "Learn Live".
- No GitHub Copilot learning or quiz feature found.

