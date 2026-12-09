# 10 — Streaks, habits and engagement in a voluntary learning app

*Compiled 2026-10-17. Each claim links its source. Provenance tags: **[paper]** peer-reviewed or preprint; **[official]** company blog, docs or SEC filing; **[practitioner]** named builder's account; **[snippet]** search-result or secondary summary only, page not read; **[inference]** my reading. **Vendor-run** marks a company studying its own product. Evidence strength is strong, moderate, weak or contested. Confidence that I have the claim right is H/M/L.*

## Summary (most actionable first)

1. **Never show a broken streak as a failure. Offer a repair or reserve.** Across 7 studies, highlighting an intact streak raised continued engagement and highlighting a broken one lowered it. A broken streak shown in the log did worse than no log at all: 45.2% vs 60.9% continued. A repairable break recovered most of the gap: 85.2% vs 68.7% for a plain break and 93.1% for an intact streak ([Silverman & Barasch 2023](https://doi.org/10.1093/jcr/ucac029)). Moderate. (H)
2. **Build slack in from the start.** Habit formation was not "materially" affected by missing one day ([Lally et al. 2010](https://doi.org/10.1002/ejsp.674)). In a step-goal field experiment, a 7-day goal with 2 optional skips beat both a 7-day goal with no skips and an easier 5-day goal, giving up to 40% more goal days ([Sharif & Shu](https://marketing.wharton.upenn.edu/wp-content/uploads/2016/10/Designing-More-Effective-Goals-by-Using-Emergency-Reserves-A-Field-Experiment.pdf)). Moderate. (H)
3. **Weekly streaks and pauses are documented, and one has been tested.** A weekly streak message raised the share of weeks students connected by 9.4 points and showed no discouragement after breaks, in an RCT of 60,000 Peruvian 4th–6th graders ([Aulagnon et al. 2025](https://doi.org/10.1016/j.econedurev.2025.102721)). Apple ([newsroom](https://www.apple.com/newsroom/2024/06/watchos-11-brings-powerful-health-and-fitness-insights/)) and Microsoft ([Learning Agent](https://support.microsoft.com/en-us/viva/learning/learning-agent-streaks)) pause rather than reset. Moderate for children; untested in adults. (H)
4. **Expect minimum-effort days, and measure them.** At the end of long GitHub streaks, over 40% of days had a single contribution; after the counter was removed, about 36% did ([Moldon et al. 2021](https://arxiv.org/abs/2006.02371)). Run streakers kept their streaks with 1-mile runs, sometimes while injured ([Curran et al. 2024](https://doi.org/10.1080/21642850.2024.2416505)). Moderate. (H)
5. **Reward coming back, not just staying.** The best of 54 interventions in a 61,293-person gym megastudy paid a micro-bonus for returning after a missed workout: +27% weekly visits. Only 8% of all interventions had effects that lasted past four weeks ([Milkman et al. 2021](https://doi.org/10.1038/s41586-021-04128-4)). Strong for the short-term effect; weak for persistence. (H)
6. **Make sessions enjoyable in themselves; don't lean on the counter.** Immediate enjoyment predicted persistence at long-term goals better than delayed benefits did ([Woolley & Fishbach 2017](https://doi.org/10.1177/0146167216676480)). Measuring an activity raised how much people did but cut enjoyment and later engagement ([Etkin 2016](https://doi.org/10.1093/jcr/ucv095)). Moderate. (H)
7. **Use one cue the learner chooses; don't build a stream of reminders.** Reminders "supported repetition but hindered habit development", while event-based cues raised automaticity ([Stawarz et al. 2015](https://doi.org/10.1145/2702123.2702230)). Prompt effects decayed about 2% per day ([Klasnja et al.](https://doi.org/10.1093/abm/kay067)). Moderate. (H)
8. **Handle a review backlog by capping and reordering, not by showing the count.** Anki's guidance: stop new cards while behind, cap reviews per day, sort by lowest retrievability ([Anki manual](https://docs.ankiweb.net/deck-options.html)). In FSRS, a late review that succeeds gives a larger stability gain ([FSRS wiki](https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm)). 75% of surveyed medical students never or rarely kept up with reviews from previous modules once a module ended (deck abandonment, not current backlog), and 82% found Anki overwhelming ([Nour & Harris 2025](https://doi.org/10.7759/cureus.95674)). Weak to moderate. (H)
9. **Gamification's learning benefit is real on average but small and uneven.** Pooled effects: g = 0.49 cognitive, 0.36 motivational and 0.25 behavioural ([Sailer & Homner 2020](https://doi.org/10.1007/s10648-019-09498-w)). Newer meta-analyses report g = 0.78–0.82 with high heterogeneity, which suggests inflation. The effect dipped after about 4 weeks and partly recovered between weeks 6 and 10 ([Rodrigues et al. 2022](https://doi.org/10.1186/s41239-021-00314-6)). Contested. (H)
10. **No study tests whether a learning-app streak crowds out relationships.** The nearest evidence is self-reports: 59% of app users had "gone out of their way" for a streak ([Silverman & Barasch](https://doi.org/10.1093/jcr/ucac029)), run streakers described social costs, and medical students lost sleep. Weak. (H that it's a gap)

---

## Findings by subtopic

### 1. Do streaks raise return rates? Independent studies

- **Intact vs broken streaks (7 studies plus a field dataset).** [paper] [Silverman & Barasch 2023, JCR 49(6):1095–1117](https://doi.org/10.1093/jcr/ucac029) ([accepted manuscript](https://udspace.udel.edu/items/42ce576b-8e1f-429a-8541-e29e48dbcfbb)). Abstract: "intact streaks highlighted via behavioral logs increase consumers' subsequent engagement in that behavior, relative to when broken streaks are highlighted… this effect is independent of *actual* past behavior." Strength: moderate. (H)
  - *Study 1, field:* 980 university employees in a step challenge with an in-app streak log. Odds of meeting the next day's goal: intact vs broken contrast b = 0.38; intact alone b = 0.25; broken alone b = −1.01 (all p < .001).
  - *Study 3, MTurk, vocabulary app:* With an intact streak, 92.5% continued when it was shown vs 64.9% when not (OR 6.63). With a broken streak, 45.2% continued when it was shown vs 60.9% when not (OR 0.53). **Showing a broken streak was worse than showing nothing.**
  - *Study 6:* Breaks the person blamed on themselves hurt more. 28.9% continued after a self-attributed break vs 42.0% after an external one and 53.2% with an intact streak.
  - *Study 7:* Repair. Intact 93.1%, broken 68.7%, repairable broken 85.2%. The authors note repair "did not fully eliminate the effect… possibly because participants perceived a repaired streak as less valuable or authentic."
  - *Streak length:* Studies S3a and S3b found the effect "somewhat categorical and insensitive to streak length" up to 20 in a row.
  - *Mechanism:* Sense of accomplishment mediated the effect; negative emotion did not.
  - *Authors' recommendations:* avoid "sending notifications to alert them when they break their streak"; consider "flexibility in the time periods that count towards a streak (i.e., whether streaks are calculated at the daily or weekly level)". They also warn that broadening the definition "may also decrease the value and meaning of maintaining a streak."
  - *Population caveat:* Studies 2–7 are short MTurk sessions; only Study 1 is a field dataset.
- **Weekly streak messages in an RCT.** [paper] [Aulagnon, Cristia, Cueto & Malamud 2025, Economics of Education Review 109](https://doi.org/10.1016/j.econedurev.2025.102721) ([NBER w34173](https://www.nber.org/papers/w34173)). About 60,000 Peruvian students in grades 4–6 using a weekly math platform, randomised over 6 weeks. Strength: moderate for use; weak for learning. (H)
  - Streak messages raised the fraction of weeks connected, among those who connected at least once, by **9.4 percentage points**, vs 6.9 for personalised reminders and 2.5 for generic reminders.
  - Personalised reminders did better at getting a first connection: 3.8 vs 2.8 percentage points.
  - "We do not observe a discouragement effect from highlighting streaks." Runs of weeks without connecting were no longer in the streak arm.
  - Learning: +0.13 to 0.17 SD vs control. But only 2.3% (about 1,500 students) took the endline test, and the difference from the other arms was not significant.
  - Effects were "concentrated on days when messages are sent."
  - The message text was gain-framed: "Today, you could reach 3 consecutive weeks…"
- **Paying for consecutive tasks.** [paper] [Mehr, Silverman, Sharif, Barasch & Milkman 2025, OBHDP 187:104391](https://doi.org/10.1016/j.obhdp.2025.104391). Six preregistered studies, N = 4,493: "people actually complete more work when compensated with streak incentives than with larger, stable incentives." The authors trace this to the consecutive requirement itself, not to the rising pay. Strength: moderate (online work tasks with money). (H)
- **Removing a streak counter: GitHub natural experiment.** [paper] [Moldon, Strohmaier & Wachs, ICSE 2021](https://arxiv.org/abs/2006.02371). After GitHub's 2016 removal of profile streak counters, "Long-running streaks of activity were abandoned and became less common. Weekend activity decreased and days in which developers made a single contribution became less common." Among streaks of at least 14 days, the share passing 100 days fell from 4.4% to 2.0%. Strength: moderate (regression discontinuity, very large sample, one platform). (H)
- **Streak highlighting in a social-media-limiting app.** [snippet] Hillegass, Silverman, Gershon et al., [SSRN 5939795](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5939795) (2026). A search summary describes a 6-week field experiment with 799 users. Highlighted streaks of resisting raised attempts to open social media, overall use fell, and fewer users dropped the app. I could not read the page (403). Weak until read. (L)
- **Loss-framed gamification for exercise.** [paper] [Patel et al. 2019, JAMA Intern Med](https://doi.org/10.1001/jamainternmed.2019.3505). RCT, 602 adults with BMI ≥25, 24-week game "with points and levels." Competition arm: +920 steps/day vs control (95% CI 513–1328). In the 12 weeks after the game ended, only the competition arm stayed significantly above control. The design of 70 points given upfront each week and lost on missed days is from [Healio](https://www.healio.com/news/primary-care/20190909/gamification-may-improve-effectiveness-of-weight-loss-interventions) [snippet]. Strength: strong for a loss-framed points game; not a streak test. (H for the abstract numbers)

### 2. What companies report (vendor-run)

All Duolingo numbers are **vendor-run**, relative lifts, with no confidence intervals or baselines unless stated.

- **Streak wager:** Day-7 retention +14%. **Weekend Amulet:** learners were "4% more likely to come back a week later and 5% less likely to lose their streak." Weekend DAU "decline by as much as 5-10%." Learners "who binge… were much more likely to abandon the app than learners who pace themselves." [official] [Loh 2017](https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals/) (H)
- **Lower minimum: one lesson extends the streak, decoupled from the daily XP goal.** Day-14 retention +3.3%; daily active learners +1%; share of daily learners on a streak +10.5%, and +19% among new learners. The cost the company stated: "fewer learners were actually reaching their daily goals without the motivation of the streak." Its framing: "lowering the barriers to building a consistent daily habit is more important… than how much you learn each day, at least early on." [official] [Yu 2020](https://blog.duolingo.com/improving-the-streak) (H)
- **Two equippable freezes instead of one:** daily active learners +0.38%. Milestone animations: new-learner Day-7 retention +1.7%. Learners with a 7-day streak "are 3.6 times more likely to complete their course" (correlational). The post admits "the fear of losing a streak could prevent learners from even attempting one", and that breaking a streak "can… feel quite demotivating." [official] [Mansur 2022](https://blog.duolingo.com/how-duolingo-streak-builds-habit) (H)
- **Scale (SEC filings):**
  - 2.3M DAUs with a 365+ day streak and 10M with 7+ days ([Q3 2022](https://www.sec.gov/Archives/edgar/data/1562088/000156208822000163/q3fy22duolingoshareholde.htm)).
  - "over 70% of DAUs have a streak longer than one week" ([Q3 2023](https://www.sec.gov/Archives/edgar/data/1562088/000156208823000219/q3fy23shareholderletter.htm)).
  - "one out of every five of our DAUs has a streak longer than 365 days" ([Q2 2024](https://www.sec.gov/Archives/edgar/data/1562088/000156208824000203/q2fy24duolingo06-30x24shar.htm)).
  - "one-third of our DAUs have a Friend Streak" ([Q4 2024](https://www.sec.gov/Archives/edgar/data/1562088/000156208825000039/q4fy24duolingo12-31x24shar.htm)).
  - About 43M DAUs with 7+ days and about 15M with 365+ days at 2025-12-31; Streak Freezes are sold as in-app purchases ([10-K FY2025](https://www.sec.gov/Archives/edgar/data/1562088/000162828026012494/duol-20251231.htm)).
  - **Streak Revival (June 2026):** a one-time event that let learners "restore their longest-ever streak by opting in and completing three lessons". "15.4 million learners revived their streaks, including nearly 8 million users who had no active streak" ([Q2 2026](https://www.sec.gov/Archives/edgar/data/1562088/000162828026053299/q2fy26duolingo6-30x26share.htm)).
  - [official] (H)
- **Returning learners:** about 5% of users come back after 30+ days away, and they are "roughly 20% less likely than a new user to be retained." [official] [Walsh 2017](https://blog.duolingo.com/back-from-the-brink-what-duolingo-learned-about-its-resurrected-users) (H)
- **600+ streak experiments.** [practitioner] [Lenny's podcast, Shuttleworth, 2024-12-15](https://www.lennysnewsletter.com/p/behind-the-product-duolingo-streaks). The page itself lists only chapters. A third-party summary says a one-exercise minimum "did not raise DAU" and "was capturing the least engaged users" [snippet]. Not verified. (L)
- **Time-of-day clusters:** Burr Settles reported that consistent bedtime learners ranked above 52.9% of users and learners with no routine above 47.8% (2018, [WEF reprint](https://www.weforum.org/stories/2018/02/the-best-time-of-day-to-learn-a-new-language-according-duolingo-data/)). [snippet]; the page returned 403. Observational and vendor-run. Weak. (M)

### 3. Design variants: freezes, repairs, pauses, weekly units, low minimums, wagers

- **Reserves (pre-set skips).** [paper] [Sharif & Shu field experiment](https://marketing.wharton.upenn.edu/wp-content/uploads/2016/10/Designing-More-Effective-Goals-by-Using-Emergency-Reserves-A-Field-Experiment.pdf) (published as [JMR 2017 54:495–509](https://doi.org/10.1509/jmr.15.0231)). 273 adults on a pedometer for 4 weeks. Four arms: Hard (7/7 days), Easy (5/7), Reserve-Weekly (7/7 with 2 skips per week) and Reserve-Monthly (8 skips per month). Goal days per week: Easy 3.11, Hard 2.83, Reserve-Weekly 4.00, Reserve-Monthly 3.82. Follow-up: "framing goals with emergency reserves… can motivate individuals to persist after subgoal failures" ([OBHDP 2021 163:17–29](https://doi.org/10.1016/j.obhdp.2019.01.004)). Duolingo's 2022 post cites this line of work for freezes. Strength: moderate. (H)
- **Repair.** Silverman & Barasch Study 7, above. Moderate (lab). (H)
- **Pause instead of reset.**
  - Apple watchOS 11 lets users "pause their rings for a day, week, month, or more… without affecting their award streaks", and "customize their Activity ring goals by the day of the week" [official] ([Apple 2024](https://www.apple.com/newsroom/2024/06/watchos-11-brings-powerful-health-and-fitness-insights/)).
  - Microsoft Learning Agent counts a streak by **calendar week**. One missed week pauses it; two missed weeks end it [official] ([support page](https://support.microsoft.com/en-us/viva/learning/learning-agent-streaks)).
  - Peloton: "If you skip seven consecutive days (starting on Monday), your weekly streak will reset" [official] ([Peloton blog](https://www.onepeloton.com/blog/secret-to-workout-streaks)).
  - No outcome data is published for any of these. (H for what they do)
- **Weekly vs daily.** The only causal test is the weekly-streak RCT in children (Aulagnon et al.). One Duolingo interviewee, quoted in [Hadi Mogavi et al. 2022](https://arxiv.org/abs/2203.16175) [paper, qualitative]: "I can only use Duolingo on weekends, and the [daily] streak function is completely unusable for me… Maybe a weekly streak [would] be better." No adult study compares daily and weekly units. (H that the gap exists)
- **Flexible vs routine timing.** [paper] [Beshears et al. 2021, Management Science 67(7)](https://doi.org/10.1287/mnsc.2020.3706). Paying for gym visits only inside a planned daily 2-hour window produced fewer visits, both during and after the incentive period, than paying for a visit at any time. Moderate. (M; abstract-level via repository summaries)
- **Range goals.** [paper] [Scott & Nowlis 2013, JCR 40(3)](https://doi.org/10.1086/670766): "consumers are more likely to reengage a goal when they have set a high-low range goal (e.g., lose 2–4 pounds this week) than… a single number goal." Moderate. (H)
- **Low minimums.** Duolingo's one-lesson change raised retention but lowered daily-goal attainment (vendor). GitHub and run streaks show minimum-effort days. No study links the minimum to learning outcomes. Contested. (H for the facts)
- **Wagers and commitment devices.**
  - Duolingo's wager gave +14% Day-7 retention (vendor).
  - Independent: a smoking commitment contract had 11% take-up, and those offered it were 3 points more likely to pass a 6-month nicotine test, which persisted at 12 months [paper] ([Giné, Karlan & Zinman 2010](https://doi.org/10.1257/app.2.4.213)).
  - Gym commitment contracts had high take-up and raised exercise, but "Approximately half of the people who take up commitment contracts for higher gym attendance also take up commitment contracts for lower gym attendance". Structurally, "offering our commitment contracts lowers consumer surplus" [paper] ([Carrera et al. 2022, REStud](https://doi.org/10.1093/restud/rdab056)).
  - Strength: contested for welfare. (H)
- **Fresh starts.** [paper] [Dai, Milkman & Riis 2014](https://doi.org/10.1287/mnsc.2014.1901). Gym visits and goal commitments rise after temporal landmarks, which "relegate past imperfections to a previous period." Moderate (archival). (H)
- **Rewarding the return.** Milkman et al. 2021, above: 125 points (about $0.09) for returning after a missed workout gave +0.40 weekly visits (+27%) vs placebo. Strong for the 4-week window. (H)

### 4. Habit formation research applied to learning apps

- **Missing a day doesn't derail habit formation, and habits take months.** [paper] [Lally et al. 2010, EJSP 40(6)](https://doi.org/10.1002/ejsp.674).
  - Design: 96 volunteers, 84 days, one self-chosen daily behaviour in a fixed context.
  - Model fits: 82 analysable, 62 fitted, 39 good fits.
  - Time to 95% of the automaticity ceiling ranged from 18 to 254 days.
  - "Missing one opportunity to perform the behaviour did not materially affect the habit formation process."
  - Strength: moderate (small sample, self-reported automaticity). (H)
- **Pooled timing.** [paper] [Singh et al. 2024, Healthcare 12(23):2488](https://doi.org/10.3390/healthcare12232488). 20 studies, N = 2,601. Medians 59–66 days, means 106–154 days, range 4–335 days. Stronger habits went with morning practice, self-chosen habits and a "stable pattern… within a consistent context." Moderate (only 4 studies reported timing). (H)
- **Large field data.** [paper] [Buyalskaya et al. 2023, PNAS 120(17)](https://doi.org/10.1073/pnas.2216115120). Gym: 30,110 members, 12M check-ins, median time to habit 122–226 days. Handwashing: about 9–10 shifts. Days since last visit was the top gym predictor: for 76% of people, the longer the gap, the less likely they were to go. "There is no magic number." A [correction](https://doi.org/10.1073/pnas.2312763120) exists that I could not read. Strong for gym data. (H)
- **Implementation intentions.** [paper] [Gollwitzer & Sheeran 2006](https://doi.org/10.1016/S0065-2601(06)38002-1): "94 independent tests… medium-to-large magnitude (d = .65) on goal attainment" (via the [Konstanz record](https://kops.uni-konstanz.de/entities/publication/2e749bfb-8533-437c-8203-7e788c910c5f)). Strong for goal attainment generally; not tested inside learning apps. (H)
- **Reminders vs cues in apps.** [paper] [Stawarz, Cox & Blandford 2015, CHI](https://doi.org/10.1145/2702123.2702230). A 4-week study plus a review of 115 apps: "relying on reminders supported repetition but hindered habit development, while the use of event-based cues led to increased automaticity; positive reinforcement was ineffective." Moderate (small study; abstract-level). (H)
- **App dependency.** [paper] [Renfree et al. 2016, CHI EA](https://doi.org/10.1145/2851581.2892495). 16 Lift users: reminders and streaks "are effective at supporting repetition… but at the same time create a dependency"; users "often abandon the app and subsequently disengage with their new behaviors." One participant: "I don't want to face up to the fact I'm failing… then I… stop doing any of them." Weak (qualitative). (H)
- **Digital habit interventions rarely measure habit.** [paper] [Zhu et al. 2024, JMIR 26:e54375](https://doi.org/10.2196/54375). 41 studies: prompts and cues appeared in 80% and time-based cues in 54%. None of the extracted outcomes was habit strength, and 36 of 41 ran under 6 months. (H)
- **Habits in student learning.** [paper] [Fiorella 2020, Educ Psychol Rev 32:603–625](https://doi.org/10.1007/s10648-020-09525-1). Theory review: apparent "failures of motivation or self-control" are often context-driven habits. (M; abstract via secondary)

### 5. Downsides: anxiety, compulsion, minimum-effort days, what-the-hell, displacement

- **Going out of one's way.** Silverman & Barasch pilot (n = 100, MTurk): 59% "had 'gone out of their way' to maintain… their streaks", and 27% did offline behaviour to keep a logged streak. One example: "a quick 7-minute workout in the back of a bar." [paper] (H)
- **Run streakers.**
  - [paper] [Curran et al. 2024, Health Psychol Behav Med 12(1)](https://doi.org/10.1080/21642850.2024.2416505), 21 runners. Motivation was "fueled by anticipated regrets"; "many run streakers reported running through injuries"; "streak-stress increased over the course of a day when the goal… had not been met"; streaks interfered with spontaneous social plans; all accepted a 1-mile minimum.
  - [paper, preprint] [Ingalls et al.](https://doi.org/10.1101/2024.12.26.24319676), 17 runners who ended a 100+ day streak. They reported sadness, anger, relief, and "a 'grieving process'", amplified in those most attached to the streak. But "All physically capable runners continued to run regularly with most starting a new streak", and "No long-term negative consequences were reported."
  - Weak (qualitative); the two studies partly disagree. (H)
- **Spaced-repetition burden.** [paper] [Nour & Harris 2025, Cureus 17(10):e95674](https://doi.org/10.7759/cureus.95674). 89 of 120 first-year medical students; 94% used Anki. Overwhelming: 82.1%. Anxious: 67.9%. Lost sleep: 34.5%. Forgot to eat: 36.9%. Skipped exercise: 52.5%. "The majority of students did not use it after completing a module, as 75% of students never or rarely kept up with daily reviews" (table row: "never/rarely keep up with daily reviews from previous modules", n = 63). This is deck abandonment after a module, not current-backlog prevalence. Weak (single-site, cross-sectional, high-stakes cohort, not voluntary learning). (H)
- **"Gamification misuse."** [paper] [Hadi Mogavi et al. 2022, L@S](https://arxiv.org/abs/2203.16175). Content analysis of Duolingo forums plus 15 interviews: misuse "wastes users' precious time and negatively impacts their learning performance." Quote: "My brother lost his 110-day streak, and now [he] is an abandoned account." Weak (qualitative). (H)
- **Minimum-effort days.** GitHub single-contribution days: over 40% at the end of long streaks before the change vs about 36% after (Moldon et al.). Duolingo's lowered minimum cut daily-goal attainment (vendor). Moderate. (H)
- **What-the-hell effect.** Snippet sources describe it as dieters' "disinhibition" after a lapse. I did not read the primary sources ([Cochran & Tesser 1996]; Herman & Polivy) — see Sources not accessed. The closest streak evidence: broken streaks lowered next-day goal attainment in field data (b = −1.01), especially when self-blamed (Silverman & Barasch). The Peru RCT found no discouragement. Days since last visit predicts lower gym attendance (Buyalskaya). Contested. (M)
- **Self-control and displacement.** [paper] [Allcott, Gentzkow & Song 2022, AER 112(7)](https://doi.org/10.1257/aer.20210867): "self-control problems cause 31 percent of social media use"; temporary incentives had "persistent effects, suggesting social media are habit forming." This is not about learning apps; it shows that habit-forming apps can outrun users' own preferences. No study measures displacement of relationships by a learning-app streak. (H that the gap exists)
- **Dark-pattern framing.** [snippet] Zagal, Björk & Lewis 2013, ["Dark Patterns in the Design of Games"](https://research.chalmers.se/en/publication/177148), names "playing by appointment" as a temporal dark pattern. Not read. (L)

### 6. Gamification meta-analyses: learning vs engagement, novelty, SDT, overjustification

- **Meta-analyses.**
  - [paper] [Sailer & Homner 2020, Educ Psychol Rev 32:77–112](https://doi.org/10.1007/s10648-019-09498-w): cognitive g = .49 [0.30, 0.69], k = 19; motivational g = .36, k = 16; behavioural g = .25, k = 9. Only the cognitive effect held up among high-rigour studies. Game fiction and social interaction moderated behavioural outcomes.
  - [paper] [Bai, Hew & Huang 2020](https://doi.org/10.1016/j.edurev.2020.100322): g = 0.504 [0.284, 0.723], 30 interventions, N = 3,202.
  - [paper] [Zeng et al. 2024, BJET](https://doi.org/10.1111/bjet.13471): g = 0.782, 22 studies.
  - [paper] [Li, Ma & Shi 2023, Front Psychol 14](https://doi.org/10.3389/fpsyg.2023.1253549): g = 0.822 [0.567, 1.078], 41 studies, 5,071+ participants. The paper found significant moderators for duration of the gameful experience and for user type.
  - [paper] [Koivisto & Hamari 2019](https://doi.org/10.1016/j.ijinfomgt.2018.10.013), 819 studies: "results in general lean towards positive… the amount of mixed results is remarkable."
  - Almost all of these are classroom studies, not voluntary adult apps. Contested on size; moderate that the average effect is positive. (H)
- **Novelty decay.**
  - [paper] [Rodrigues et al. 2022](https://doi.org/10.1186/s41239-021-00314-6), N = 756 CS1 students over 14 weeks: "the gamification's effect started to decrease after four weeks, decrease that lasted between two to six weeks… shifted to an uptrend between six and 10 weeks."
  - [paper] [Tsay et al. 2020, JCAL 36:128–146](https://doi.org/10.1111/jcal.12385): "high activity during the gamified system's introduction followed by a drop… a few weeks later." Second-year cohorts sustained engagement.
  - Duolingo's notification bandit found that new templates win briefly through a "novelty effect" ([Yancey & Settles 2020](https://doi.org/10.1145/3394486.3403351)).
  - Moderate. (H)
- **Overjustification and SDT.**
  - [paper] [Deci, Koestner & Ryan 1999, Psych Bull 125(6)](https://doi.org/10.1037/0033-2909.125.6.627), 128 studies. Engagement-, completion- and performance-contingent rewards undermined free-choice intrinsic motivation (d = −0.40, −0.36, −0.28). "Positive feedback enhanced both free-choice behavior (d = 0.33) and self-reported interest (d = 0.31)." Unexpected tangible rewards: d = 0.01. Strong (but contested by Cameron & Pierce).
  - [paper] [Cerasoli, Nicklin & Ford 2014, Psych Bull 140(4)](https://doi.org/10.1037/a0035661), k = 183, N = 212,468: "intrinsic motivation predicted more unique variance in quality of performance, whereas incentives were a better predictor of quantity." Strong.
  - [paper] [Etkin 2016, JCR 42(6)](https://doi.org/10.1093/jcr/ucv095), 6 experiments: "measurement increases how much of an activity people do… it can simultaneously reduce how much people enjoy those activities… measurement can decrease continued engagement… and subjective well-being." Moderate. This is the closest evidence on a counter that pays nothing.
  - [paper] [Mekler et al. 2017, CHB 71](https://doi.org/10.1016/j.chb.2015.08.048). Points, levels and leaderboards raised output but "did not significantly affect competence or intrinsic motivation" (abstract via secondary).
  - [paper] [Hanus & Fox 2015, C&E 80](https://doi.org/10.1016/j.compedu.2014.08.019). A 16-week course with a leaderboard and required badges showed lower motivation, satisfaction and exam scores (secondary).
  - [paper] [Ryan, Rigby & Przybylski 2006, Motiv Emot 30:344–360](https://doi.org/10.1007/s11031-006-9051-8): autonomy, competence and relatedness "independently predict enjoyment and future game play" (secondary).

### 7. Making learning enjoyable for adults without a quota

- **Immediate enjoyment drives persistence.** [paper] [Woolley & Fishbach 2017, PSPB 43(2)](https://doi.org/10.1177/0146167216676480): "immediate rewards are more strongly associated with actual persistence in a long-term goal", including in studying, over both 1-week and 3-month frames. Moderate. (H)
- **Curiosity.** [paper] [Gruber, Gelman & Ranganath 2014, Neuron 84:486–496](https://doi.org/10.1016/j.neuron.2014.08.060): "improved memory for information that they were curious about, and also for incidental material learned during states of high curiosity." Moderate (lab, fMRI). (H)
- **Choice.** [paper] [Patall, Cooper & Robinson 2008, Psych Bull 134(2)](https://doi.org/10.1037/0033-2909.134.2.270), 41 studies: choice "enhanced intrinsic motivation, effort, task performance, and perceived competence." The effect was stronger "when 2 to 4 successive choices were given", "when rewards were not given after the choice", and "for children compared to adults." Strong. (H)
- **Variety.** [paper] [Sylvester et al. 2016, J Behav Med 39:214–224](https://doi.org/10.1007/s10865-015-9688-4). RCT with 121 inactive students over 6 weeks: high variety support led to higher exercise adherence, mediated by perceived variety (abstract via repository). Moderate. (M)
- **Boredom is worse than frustration.** [paper] [Baker et al. 2010, IJHCS 68:223–241](https://doi.org/10.1016/j.ijhcs.2009.12.003): boredom "was very persistent… and was associated with poorer learning"; frustration was "less persistent, less associated with poorer learning." Moderate. (M; abstract via secondary)
- **Desirable difficulty feels bad.** [paper] [Kirk-Johnson, Galla & Fraundorf 2019, Cogn Psychol 115](https://doi.org/10.1016/j.cogpsych.2019.101237): learners read effort as a sign of poor learning and avoided effortful strategies that worked better (abstract via secondary). This conflicts directly with "fun." Moderate. (M)
- **Challenge raises engagement.** [paper] [Hamari et al. 2016, CHB 54](https://doi.org/10.1016/j.chb.2015.07.045), 173 players: perceived challenge was the strongest predictor of learning, both directly and through engagement (secondary). Weak to moderate. (M)
- **Optimal difficulty.** [paper] [Wilson et al. 2019, Nat Commun](https://doi.org/10.1038/s41467-019-12552-4): about 85% accuracy is optimal **for gradient-descent learners**; it is a theory and model result, not a human trial. Weak for humans. (H)
- **Self-pacing.** Duolingo's own data: bingers abandon more than pacers (vendor; see §2).

### 8. Missed days and review backlogs in spaced repetition

- **Anki's guidance.** [official] [Anki deck options](https://docs.ankiweb.net/deck-options.html):
  - With a backlog, "it is recommended that you stop introducing new cards until you catch up."
  - The maximum-reviews limit means "Anki will not show any more review cards for the day, even if there are more waiting."
  - Sort by "Relative overdueness" or, under FSRS, "Ascending retrievability" when the backlog is large.
  - Easy Days, for when "you want to spend less time on Anki on some days of the week."
  - Anki 24.11 added "Load balancing: within your fuzz range, Anki will now try to pick days that have fewer reviews waiting" ([release notes](https://github.com/ankitects/anki/releases/tag/24.11)).
  - (H)
- **Late reviews are less wasteful than they feel.** [official/source] [FSRS algorithm wiki](https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm): "The smaller the value of R, the larger the SInc value." A successful overdue review raises stability more. Forgotten cards still need relearning. (H for the model; a model claim, not a trial)
- **Prevalence of falling behind.** Nour & Harris: 75% never or rarely kept up with reviews from previous modules after finishing them (above). That measures deck abandonment, not current-backlog prevalence. Weak. (H)
- **Vacation modes.** WaniKani's vacation mode freezes review timers ([forum](https://community.wanikani.com/t/my-cautionary-tale-about-vacation-mode/31755)) [snippet; community only]. SuperMemo's Postpone and Mercy tools were not accessible (403). (L)
- **Returning after a lapse.** Duolingo: returners after 30+ days are about 20% less likely to be retained than new users, and Streak Revival brought back 15.4M (vendor; §2).

### 9. Notifications and reminders

- **Content optimisation gains are small.** [paper, vendor-run] [Yancey & Settles 2020, KDD](https://doi.org/10.1145/3394486.3403351): "a 0.5% increase in total daily active users… and a 2% increase in new user retention over a strong baseline." The reward counted only lessons done "within two hours of the notification." Templates shown recently got a recency penalty because of the novelty effect. Strong for the setting. (H)
- **Timing.** [paper] [Bidargaddi et al. 2018, JMIR mHealth](https://doi.org/10.2196/10123), micro-randomised trial, 1,255 users over 89 days:
  - Overall +3.9% engagement in the next 24 hours (RR 1.039, 95% CI 1.01–1.08).
  - Weekend +8.7%. Weekday +2.5%, with a CI of 0.98–1.07 that includes no effect.
  - Peak +11.8% at 12:30 on weekends (90% CI).
  - Moderate. (H)
- **Frequency.** [paper] [Morrison et al. 2017, PLoS ONE](https://doi.org/10.1371/journal.pone.0169162). n = 77: daily or "intelligent" groups viewed more notifications (d = .44–.47), but "Notification group had no meaningful effects on… usage." 53% stopped using the app within 2 weeks. One participant: "I've done this already—come on." Weak to moderate. (H)
- **Decay.** [paper] [Klasnja et al., Ann Behav Med 53:573–582](https://doi.org/10.1093/abm/kay067). 44 adults over 6 weeks: suggestions gave +14% 30-minute step count (p = .06). The effect "diminished linearly over time at 2% per day" and was gone by about day 28. Moderate. (H)
- **Attention costs.** [paper] [Kushlev et al. 2016, CHI](https://doi.org/10.1145/2858036.2858359). n = 221 crossover: alerts on led to more inattention and hyperactivity. [paper] [Fitz et al. 2019, CHB 101:84–94](https://doi.org/10.1016/j.chb.2019.07.016). RCT, n = 237: batching notifications three times a day improved attention, mood and control; no notifications at all raised anxiety and fear of missing out. Moderate. (H)
- **Framing.** [paper] [Gallagher & Updegraff 2012, Ann Behav Med](https://doi.org/10.1007/s12160-011-9308-7): gain-framed messages beat loss-framed ones for prevention behaviours, but only slightly (r = 0.083). Silverman & Barasch advise against notifying users about broken streaks. Weak for this context. (H)
- **Reminders vs automaticity.** Stawarz 2015 (§4).

---

## Disagreements and open questions

- **Does a break cause quitting?** In the lab and in field step data, yes, especially when self-blamed (Silverman & Barasch). In the Peru RCT, which used a weekly unit and gain framing, there was no discouragement. Run streakers grieved but kept running (Ingalls). Duolingo says breaks "can… feel quite demotivating." Likely moderators: daily vs weekly unit, attachment, attribution, and whether a repair exists. Untested in adults over months.
- **Is repair good?** It attenuates the drop. But repaired streaks feel "less valuable or authentic" (Silverman & Barasch), and Sharif reportedly cautioned against too much slack [snippet]. One search summary claimed users are "less motivated to keep their streaks when they know they can repair them". **That claim is not in the paper**; treat it as an error.
- **Routine vs flexibility.** Consistent context builds automaticity (Lally, Singh, Stawarz). Yet flexible timing beat a fixed 2-hour window for later gym persistence (Beshears). One reconciliation: a stable cue ("after X") with a flexible day. That reconciliation is my inference.
- **Low minimum vs learning quality.** Duolingo traded daily goal attainment for consistency. GitHub showed real minimum-effort days. No study measures whether streak-minimum days teach anything.
- **Effect sizes.** Older meta-analyses give g = 0.25–0.5; newer ones give 0.78–0.82 with high heterogeneity. I read the larger numbers as inflated (inference).
- **Engagement vs learning.** The only learning effect from streaks is the fragile Peru estimate, based on 2.3% of students taking the test. Company gains are DAU and retention.
- **Notifications.** Frequent notifications did not deter use (Morrison) but cost attention (Kushlev, Fitz) and slow automaticity (Stawarz).
- **Open:**
  - Adult RCTs of freeze vs none, pause vs reset, and daily vs weekly units.
  - Whether a streak in a **private, single-user** app with no social or commercial pressure behaves like the company cases.
  - A long-run (6–12 month) streak effect on retention and proficiency.
  - Whether a streak displaces social time.
  - What the Buyalskaya correction changed.

## Implications for a single-user voluntary learning app with a streak

These are what the evidence suggests. They are not a design.

1. **Count the streak with built-in slack: weekly, or daily with pre-earned reserves.** Grounds: Lally (one miss doesn't matter for habit), Sharif & Shu (7/7 with 2 skips beat 5/7), Aulagnon (a weekly streak worked with no discouragement), Duolingo (+0.38% from a second freeze), Silverman & Barasch's own suggestion. Trade-off: looser rules may feel less meaningful (Silverman & Barasch).
2. **Give a one-tap pause that can be set in advance for trips, visitors and busy weeks.** Grounds: Apple and Microsoft practice; run-streakers' social and stress costs (Curran). This directly serves "don't crowd out friends." No outcome data exists for pauses.
3. **When a streak breaks, don't announce it. Show something that doesn't reset, such as total days, best run, or days this month, and frame the next session as a fresh start.** Grounds: a shown broken streak did worse than no log (Silverman & Barasch Study 3); fresh-start landmarks (Dai et al.).
4. **Offer a repair that takes real practice, for example a few sessions.** Grounds: repair recovered most of the drop (Silverman & Barasch Study 7); Duolingo's Streak Revival required 3 lessons.
5. **Reward the return, not just the run.** Grounds: Milkman's top intervention (+27%). Expect small persistence effects (only 8% of interventions lasted).
6. **Make the minimum qualifying action small but real, and log how often days only hit the minimum.** Grounds: GitHub single-contribution days; Duolingo's goal attainment falling under a lower minimum; Etkin. If minimum-only days dominate, the streak is driving activity, not learning (inference).
7. **Use at most one reminder, at a time and cue the learner picks (an if-then plan), gain-framed, and stop after repeated non-response.** Grounds: Stawarz (reminders hinder automaticity; event cues help), Gollwitzer & Sheeran (d = .65), Klasnja (decay), Morrison (frequency doesn't raise use), Kushlev and Fitz (attention cost), Gallagher & Updegraff. Never send loss-framed "your streak is about to die" messages (Silverman & Barasch advise against break notices).
8. **Build fun into the session itself: a real choice of topic or path, varied card types, curiosity hooks, and no padding.** Keep effortful recall, and tell the learner that effort is the signal it's working. Grounds: Woolley & Fishbach, Patall (2–4 choices), Sylvester, Gruber, Baker (avoid boredom), Kirk-Johnson.
9. **Treat the streak as information, not a prize. Skip points, XP and leaderboards for one user.** Grounds: Deci (positive feedback +0.33; contingent rewards undermine), Cerasoli (incentives drive quantity, not quality), Etkin (measurement lowers enjoyment), Mekler. Leaderboards need other people; their risks are documented in Hanus & Fox.
10. **Handle backlog quietly: cap daily reviews, sort by lowest retrievability, pause new material when behind, offer easy days, and never show a raw overdue count as a debt.** Grounds: the Anki manual and 24.11 notes, FSRS (late successes gain more), Nour & Harris (82% overwhelmed).
11. **Expect a dip after about 4 weeks and a habit only after months. Judge the streak at 2–3 months, not 2 weeks.** Grounds: Rodrigues, Tsay, Buyalskaya, Singh.
12. **Watch for compulsion signals: late-night sessions, sessions on paused days, skipped plans.** Let the learner hide the counter. Grounds: Silverman pilot (59% went out of their way), Curran, Allcott (self-control share of use). This is the only check on the "friends first" constraint, since no study covers it (inference).

## References

Peer-reviewed or preprint [paper]:
- Silverman & Barasch 2023, JCR — https://doi.org/10.1093/jcr/ucac029 (lab plus field; MTurk adults and 980 employees)
- Aulagnon, Cristia, Cueto & Malamud 2025, Econ Educ Rev 109 — https://doi.org/10.1016/j.econedurev.2025.102721 ; NBER w34173 https://www.nber.org/papers/w34173 (RCT; 60k children)
- Mehr et al. 2025, OBHDP 187 — https://doi.org/10.1016/j.obhdp.2025.104391 (6 preregistered studies)
- Moldon, Strohmaier & Wachs 2021, ICSE — https://arxiv.org/abs/2006.02371 (natural experiment)
- Milkman et al. 2021, Nature — https://doi.org/10.1038/s41586-021-04128-4 (megastudy, 61,293)
- Beshears et al. 2021, Management Science — https://doi.org/10.1287/mnsc.2020.3706 (field RCT)
- Sharif & Shu 2017, JMR — https://doi.org/10.1509/jmr.15.0231 ; field paper PDF https://marketing.wharton.upenn.edu/wp-content/uploads/2016/10/Designing-More-Effective-Goals-by-Using-Emergency-Reserves-A-Field-Experiment.pdf
- Sharif & Shu 2021, OBHDP 163 — https://doi.org/10.1016/j.obhdp.2019.01.004
- Scott & Nowlis 2013, JCR — https://doi.org/10.1086/670766
- Dai, Milkman & Riis 2014, Management Science — https://doi.org/10.1287/mnsc.2014.1901
- Giné, Karlan & Zinman 2010, AEJ Applied — https://doi.org/10.1257/app.2.4.213
- Carrera et al. 2022, REStud — https://doi.org/10.1093/restud/rdab056
- Patel et al. 2019, JAMA Intern Med — https://doi.org/10.1001/jamainternmed.2019.3505
- Lally et al. 2010, EJSP — https://doi.org/10.1002/ejsp.674
- Singh et al. 2024, Healthcare — https://doi.org/10.3390/healthcare12232488
- Buyalskaya et al. 2023, PNAS — https://doi.org/10.1073/pnas.2216115120
- Gollwitzer & Sheeran 2006 — https://doi.org/10.1016/S0065-2601(06)38002-1
- Stawarz, Cox & Blandford 2015, CHI — https://doi.org/10.1145/2702123.2702230
- Renfree et al. 2016, CHI EA — https://doi.org/10.1145/2851581.2892495
- Zhu et al. 2024, JMIR — https://doi.org/10.2196/54375
- Fiorella 2020, Educ Psychol Rev — https://doi.org/10.1007/s10648-020-09525-1
- Curran et al. 2024, Health Psychol Behav Med — https://doi.org/10.1080/21642850.2024.2416505
- Ingalls et al., medRxiv — https://doi.org/10.1101/2024.12.26.24319676
- Nour & Harris 2025, Cureus — https://doi.org/10.7759/cureus.95674
- Hadi Mogavi et al. 2022, L@S — https://arxiv.org/abs/2203.16175
- Etkin 2016, JCR — https://doi.org/10.1093/jcr/ucv095
- Deci, Koestner & Ryan 1999, Psych Bull — https://doi.org/10.1037/0033-2909.125.6.627
- Cerasoli, Nicklin & Ford 2014, Psych Bull — https://doi.org/10.1037/a0035661
- Sailer & Homner 2020 — https://doi.org/10.1007/s10648-019-09498-w
- Bai, Hew & Huang 2020 — https://doi.org/10.1016/j.edurev.2020.100322
- Zeng et al. 2024, BJET — https://doi.org/10.1111/bjet.13471
- Li, Ma & Shi 2023, Front Psychol — https://doi.org/10.3389/fpsyg.2023.1253549
- Koivisto & Hamari 2019 — https://doi.org/10.1016/j.ijinfomgt.2018.10.013
- Rodrigues et al. 2022 — https://doi.org/10.1186/s41239-021-00314-6
- Tsay et al. 2020, JCAL — https://doi.org/10.1111/jcal.12385
- Mekler et al. 2017, CHB — https://doi.org/10.1016/j.chb.2015.08.048
- Hanus & Fox 2015, C&E — https://doi.org/10.1016/j.compedu.2014.08.019
- Christy & Fox 2014, C&E 78 — https://doi.org/10.1016/j.compedu.2014.05.005
- Ryan, Rigby & Przybylski 2006 — https://doi.org/10.1007/s11031-006-9051-8
- Patall, Cooper & Robinson 2008 — https://doi.org/10.1037/0033-2909.134.2.270
- Woolley & Fishbach 2017, PSPB — https://doi.org/10.1177/0146167216676480
- Gruber, Gelman & Ranganath 2014, Neuron — https://doi.org/10.1016/j.neuron.2014.08.060
- Wilson et al. 2019, Nat Commun — https://doi.org/10.1038/s41467-019-12552-4
- Kirk-Johnson et al. 2019 — https://doi.org/10.1016/j.cogpsych.2019.101237
- Hamari et al. 2016, CHB — https://doi.org/10.1016/j.chb.2015.07.045
- Baker et al. 2010, IJHCS — https://doi.org/10.1016/j.ijhcs.2009.12.003
- Sylvester et al. 2016, J Behav Med — https://doi.org/10.1007/s10865-015-9688-4
- Yancey & Settles 2020, KDD (vendor-run) — https://doi.org/10.1145/3394486.3403351
- Settles & Meeder 2016, ACL (vendor-run; "+12%" engagement verified) — https://aclanthology.org/P16-1174/
- Bidargaddi et al. 2018 — https://doi.org/10.2196/10123
- Morrison et al. 2017 — https://doi.org/10.1371/journal.pone.0169162
- Klasnja et al. — https://doi.org/10.1093/abm/kay067
- Kushlev et al. 2016 — https://doi.org/10.1145/2858036.2858359
- Fitz et al. 2019 — https://doi.org/10.1016/j.chb.2019.07.016
- Gallagher & Updegraff 2012 — https://doi.org/10.1007/s12160-011-9308-7
- Allcott, Gentzkow & Song 2022, AER — https://doi.org/10.1257/aer.20210867
- Rixen et al. 2023 (sessions mostly end for reasons outside the app; N = 46) — https://doi.org/10.1145/3604275

Company and official [official]:
- Duolingo blog: Loh 2017 https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals/ ; Yu 2020 https://blog.duolingo.com/improving-the-streak ; Mansur 2022 https://blog.duolingo.com/how-duolingo-streak-builds-habit ; Walsh 2017 https://blog.duolingo.com/back-from-the-brink-what-duolingo-learned-about-its-resurrected-users
- Duolingo SEC filings: Q3 2022, Q3 2023, Q2 2024, Q4 2024, Q2 2026 letters and the FY2025 10-K (URLs in §2)
- Apple newsroom 2024 — https://www.apple.com/newsroom/2024/06/watchos-11-brings-powerful-health-and-fitness-insights/
- Microsoft Learning Agent streaks — https://support.microsoft.com/en-us/viva/learning/learning-agent-streaks
- Peloton blog — https://www.onepeloton.com/blog/secret-to-workout-streaks
- Anki manual — https://docs.ankiweb.net/deck-options.html ; Anki 24.11 — https://github.com/ankitects/anki/releases/tag/24.11
- FSRS wiki — https://github.com/open-spaced-repetition/awesome-fsrs/wiki/The-Algorithm
- Lenny's podcast page (Shuttleworth) — https://www.lennysnewsletter.com/p/behind-the-product-duolingo-streaks

## Sources not accessed

- **Abstract or summary only; full text not read:**
  - SSRN Hillegass et al. 2026 (403).
  - The ScienceDirect version of Aulagnon et al. (403). I read the NBER PDF instead.
  - Springer full texts of Sailer & Homner and Rodrigues (blocked). Abstracts came via repositories and Semantic Scholar.
  - Hanus & Fox, Mekler et al., Kirk-Johnson et al., Hamari et al. 2016, Baker et al., Sylvester et al., Ryan et al. 2006 and Fitz et al.: secondary or abstract-level only.
  - Gollwitzer & Sheeran 2006: abstract via the Konstanz record.
  - Beshears et al. 2021: repository summaries.
- **Not accessed at all:**
  - The Buyalskaya et al. PNAS correction (https://doi.org/10.1073/pnas.2312763120; 403).
  - The Ingalls et al. medRxiv full text (403); I used the OpenAlex abstract.
  - SuperMemo docs on Overload, Postpone and Mercy (403).
  - Stawarz 2015 full text (403).
  - Lenny's podcast transcript.
  - The original Duolingo time-of-day post (WEF reprint returned 403).
  - Cochran & Tesser 1996 and Herman & Polivy on the what-the-hell effect (search returned no primary text).
  - Zagal et al. 2013 full text.
  - Attali & Arieli-Attali 2015 (https://doi.org/10.1016/j.compedu.2014.12.012) abstract.
  - Huang et al. 2020 ETR&D abstract.

## Earlier notes checked (learn-deprecated/docs/research/engagement/02 and 03)

- **02, "No peer-reviewed RCT isolating the streak mechanism": outdated.** Silverman & Barasch 2023 (seven experiments), Aulagnon et al. 2025 (RCT) and Mehr et al. 2025 (preregistered) now exist.
- **02, Bidargaddi "+2.5% to +11.8%": incomplete.** The overall effect was +3.9%. The weekday +2.5% had a CI of 0.98–1.07, which includes no effect. The 11.8% peak used a 90% CI.
- **02, Lally "median 66 days":** the abstract reports only the 18–254 day range; the 66-day median is in the body, which I did not re-read. Singh 2024 corroborates medians of 59–66. The "39/96" good fits are more precisely 39 of 62 fitted, out of 82 analysable. The 21-day-myth origin was not re-verified.
- **02, Anki study:** the citation was missing. It is Nour & Harris, Cureus 2025;17(10):e95674. Verified figures: 82.1% overwhelmed, 67.9% anxious, 34.5% lost sleep, 36.9% forgot to eat. New: 75% never or rarely kept up with reviews from previous modules. The r = 0.62 claim is verified: the abstract gives r = 0.621 between Anki's share of study strategy and perceived success.
- **02, verified as stated:** Duolingo wager (+14% D7) and Amulet (4%/5%); weekend 5–10% dip; Yancey & Settles (0.5% DAU, 2% new-user retention); Morrison (d values, 53% stopped within 2 weeks, the "come on" quote); Gollwitzer & Sheeran (d = .65, 94 tests; "8,000+ participants" not verified); Giné et al. (3 points; take-up was 11%); Settles & Meeder (+12% engagement, vendor-run).
- **02, not re-verified:** Ashraf et al. 2006, Milkman 2014 temptation bundling, Royer 2015, the MOOC dropout chapter, and the grey-literature "review debt" claims.
- **03, Christy & Fox DOI is wrong.** 10.1016/j.compedu.2014.04.005 resolves to a different paper (Huggins et al.). The correct DOI is 10.1016/j.compedu.2014.05.005.
- **03, Rodrigues DOI:** the flag said "verify". It is correct (10.1186/s41239-021-00314-6). Precise wording: the decline began after 4 weeks and lasted 2–6 weeks; recovery came between weeks 6 and 10.
- **03, attributing the "spike then drop at ~4 weeks" to Koivisto & Hamari 2019:** not supported by that abstract. Tsay 2020 says "a few weeks" and reports a sustained second year.
- **03, verified:** Sailer & Homner numbers; Bai g = 0.504 (its moderator and qualitative claims not re-verified); Li 2023 g = 0.822 (authors Li, Ma & Shi); Zeng 2024 g = 0.782 with 22 studies; Deci et al. d values. Ryan, Rigby & Przybylski pages 344–360 match Crossref.
- **03, not verified:** Attali & Arieli-Attali "speed not accuracy"; Huang 2020 g = 0.464; the Kurnaz 2025, 2026 K-12 STEM and 2025 ETR&D meta-analyses.
- **04 (product mechanics), Duolingo Q2 2024 "over 20% of DAUs >1-year streak":** previously snippet-only. Now verified: "one out of every five of our DAUs has a streak longer than 365 days." The Q3 2022 figures are re-verified.
- **Search-summary error to avoid:** "users are less motivated to keep their streaks when they know they can repair them" is attributed to Silverman & Barasch but is not in the paper.
