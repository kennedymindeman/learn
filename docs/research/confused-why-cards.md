# What to do when a card confuses the learner

Research for [#75](https://github.com/kennedymindeman/learn/issues/75), 2026-11-08.

## The case

A review card asked why `math.sqrt = lambda x: 42` in a test file changes `geometry.py`. The learner tapped "I don't get this". `CONFUSED_QUESTION` in `src/learn/lessons.py` tells the model to "Ask the same question three ways, each asking for the same answer", so both versions he saw restated the question. For him the answer read as obvious (the module is one shared object), so there was nothing to understand. He wasn't confused; the card asked him to explain what he already knew.

## Findings

Each claim links to where it was read. SRS-specific guidance comes from practitioners; no controlled study compares these fixes inside an SRS.

1. Pick the fix from the reason for failure. Matuschak: forgetting needs the answer plus practice; a hole in understanding needs explanation; a wrong belief needs diagnosis ([note](https://notes.andymatuschak.org/z2acdgVtyKCAvGWRWeQjkyZ)). He also describes prompts that "feel arbitrary and capricious ... it's not clear why the answer is meaningful or true. And there isn't a natural intervention available in current systems" ([note](https://notes.andymatuschak.org/z58xEZ2ojjRjm1sMcih4bfQ)).
2. After a failed attempt, show the correct answer. Pashler et al. 2005: answer feedback after an error raised final retention by 494%; feedback after correct answers did little ([PubMed](https://pubmed.ncbi.nlm.nih.gov/15641900/)).
3. Extra explanation by default has weak support. Wittwer & Renkl 2010, 21 studies: "the benefits of instructional explanations for example-based learning per se are minimal" ([Springer](https://link.springer.com/article/10.1007/s10648-010-9136-5)). Kalyuga et al. 2003: help that works for novices can hurt experienced learners ([paper](https://ro.uow.edu.au/cgi/viewcontent.cgi?article=1141&context=edupapers)).
4. Rewording helps only when the wording was the failure. Cummins et al. 1988: errors were "correct solutions to miscomprehended problems" ([paper](https://www.denisecummins.com/uploads/1/1/8/2/11828927/cummins_cogpsy1988.pdf)).
5. Rewrite, split, or add a prerequisite card. Anki manual on leeches: "change how the information is presented" ([manual](https://docs.ankiweb.net/manual/leeches.md)). Bjornstad: add the missing background as its own card ([post](https://controlaltbackspace.org/leech/)). Nielsen: splitting turned a question he kept missing into two he got right ([essay](http://augmentingcognition.com/ltm.html)).
6. A trivial card teaches little, but retiring it on the learner's say-so costs something. Pyc & Rawson 2009: easier retrievals give diminishing returns ([ERIC](https://eric.ed.gov/?id=EJ834321)). Kornell & Bjork 2008: letting learners drop cards had "small but consistently negative effects" ([PubMed](https://pubmed.ncbi.nlm.nih.gov/18286417/)). Rozenblit & Keil 2002: the illusion of knowing is strongest for explanations ([Wiley](https://onlinelibrary.wiley.com/doi/10.1207/s15516709cog2605_1)).
7. Contrast cases work. Alfieri et al. 2013, 57 experiments: comparing cases beat single-case study, d = .50 ([PDF](https://lrdc.pitt.edu/sites/default/files/assets/Nokes/alfieri_et_al.%2C_2013.pdf)). Dunlosky et al. 2013 give the standard why-prompt as "Why would this fact be true of this [X] and not some other [X]?" ([PDF](https://acs.ist.psu.edu/ist521/dunloskyRMNW13.pdf)).
8. No source gives a test for a mechanism "why" versus a convention "why". Practitioners attribute a reason that rests on a source's claim ([Matuschak, prompts](https://andymatuschak.org/prompts/)) and use a mnemonic for arbitrary facts. Williams, Lombrozo & Rehder 2013: asking "why" makes learners over-generalize when patterns have exceptions ([page](https://cognition.princeton.edu/publications/hazards-explanation-overgeneralization-face-exceptions)).
9. LLM-generated prompts "reinforce the surface ... information, not understanding", and the model can't know what the learner already knows ([Matuschak](https://notes.andymatuschak.org/zGkLPdiEs7Qohkesq7TNiBe), [second note](https://notes.andymatuschak.org/zPZqDQquq8TAxRVqCQTkxkq)).

## Recommendation

Replace the rephrase-three-ways flow with a reason picker. "I don't get this" asks one tap: why?

- "I don't know the answer": show the reference answer and its reason (finding 2). If the reason needs background he lacks, offer a prerequisite card (finding 5). The card stays scheduled.
- "The question is unclear": rewrite the question once, and flag the card for rewrite (findings 4 and 5).
- "This is obvious to me": rewrite the card toward a contrast case he could get wrong, e.g. why `from math import sqrt` does not see the patch (findings 6 and 7). Don't retire it silently.

Card generation should ask "why" only when the reason is a mechanism the learner can derive. For conventions it asks for the fact (finding 8). That rule belongs with the card audit from 2026-11-08.

Why this option: it is the only one that follows finding 1. Each branch uses the fix with the best support for that failure.
