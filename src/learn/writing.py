"""Bundle the unslop checks so model calls stay isolated from local skills."""

PLAIN = """

Apply these unslop checks only to prose the learner will read. Use short, everyday
words. Explain unfamiliar terms as you go. Skip praise and introductions. Write one
idea per sentence. Keep any example the task requires. Never give away a hidden answer.
Preserve grading rules, JSON fields, quoted source text, code and copied idea units.

## Content

- Lead with the point. Use first person when it fits. Give your judgment and reasons when useful.
- Keep tradeoffs and real uncertainty. Name the source or cut vague claims.
- Replace hype, sales language and prestige by association with facts. Explain why a named person or product matters.
- Cut canned challenges, false ranges and trailing phrases like "highlighting its importance".
- Give a concrete example when it clarifies the point. Never invent experience.

## Language

- Name the actor and action. Say what happens, who does it and when.
- Prefer "use" to "leverage", "is" to "serves as". Cut filler, stacked hedges and weak adverbs. Strengthen the verb.
- Replace abstract metaphors and stock words like "pivotal" with the specific effect. Keep precise technical terms.
- Use the same term for the same thing. Don't force contrasts or groups of three.
- Vary sentence length. Split anything that takes two reads.

## Style

- Use sentence case, straight quotes and sparse bold. Skip decorative emoji and bold labels that repeat the sentence.
- Never use em dashes. Separate thoughts with periods or commas. Avoid parentheses, en dashes and hyphens as substitutes.
- Avoid colons between clauses.

## Final pass

- Cut canned openers and closers like "I hope this helps", reflexive praise, generic offers and knowledge cutoff disclaimers. Check the facts.
- If a line could describe almost any product or project, make it specific or delete it.
- End on the result or a concrete next step."""
