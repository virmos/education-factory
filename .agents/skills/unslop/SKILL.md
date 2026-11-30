---
name: unslop
description: Strip AI prose tells from PR descriptions, commit messages, and docs. Use for /unslop, "tighten this prose", or before sending a PR body.
disable-model-invocation: true
---

# Unslop

Rewrite prose so it says what the change does, not how it feels. Preserve meaning and match the intended tone.

## Rules

1. No trailing `-ing` phrases that add no fact ("highlighting...", "ensuring...").
2. No vague attributions ("experts believe"). Name the source or delete the claim.
3. No AI vocabulary: additionally, crucial, delve, enhance, foster, landscape, pivotal, showcase, testament, underscore, vibrant.
4. Say "is" or "has", not "serves as", "stands as", "boasts", "features".
5. No "not just X, but Y". State the point.
6. Do not force ideas into threes.
7. One name per thing. Repeat it.
8. No "from X to Y" unless X and Y sit on a real scale.
9. No em dashes or en dashes used as dashes, and no parentheses in their place. Use a period or a comma.
10. A colon goes before a list or an example, never mid-sentence as a connector.
11. Do not bold every proper noun or acronym.
12. No bold label and colon that restates its line. A bold lead-in that ends in a period and adds detail is fine.
13. Sentence case headings.
14. No decorative emojis. Straight quotes.
15. No chatbot phrases ("I hope this helps", "Let me know if").
16. No praise or agreement openers. Respond directly.
17. Cut filler. "In order to" becomes "to". Delete "it is important to note that".
18. One hedge at most.
19. No generic conclusions. State specific plans or facts.
20. No abstract metaphor nouns: substrate, wedge, vector, nexus, primitive, harness, surface, scaffolding, paradigm, ratchet, north star, flywheel. Use the concrete word.
21. Say what it does, not how it feels. Name the mechanism or the number. Cut a sentence that could appear unchanged in another project's docs.
22. One idea per sentence. Split a sentence the reader has to reread.
23. Active voice. Name the actor unless it is unknown or does not matter.
24. Cut adverbs or use a stronger verb. Give the number.
25. Use the plain word: "use", not "utilize" or "leverage".
26. No metaphor, aphorism, personified code, or figurative verb where a literal phrase exists.
27. Write whole sentences with their articles and verbs. Spell out arrows and abbreviations.

## Scope

PR bodies, commit messages, docs, and review replies. Not code, not test names.

## Check

Read the result aloud. Any sentence that a reader has to reread is either too long or missing a fact. Split it or add the number.
