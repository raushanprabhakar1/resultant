# Write-up

## How I thought about this

My definition: two records describe the same company when the evidence from name, address, and website, taken together, makes that more likely than not. Looking similar is not enough on its own to count. Looking different is not enough to rule it out either.

We never see directly whether two records are the same company. We only see a few messy fields that give hints. So instead of asking "how similar do these look," I asked "how much evidence does this agreement give me?"

These are different questions. Two records both using the word "Solutions" is weak evidence, since many companies use that word. Two records sharing the exact website `globex.io` is strong evidence, since two different companies are unlikely to share a website by accident. A similarity score cannot tell these two cases apart. Weighing each agreement by how surprising it would be by pure chance can.

This approach has a name: Fellegi–Sunter record linkage, from 1969. It is normally used without labeled training data. That fits this problem well, since there is no answer key here either.

Here is how it works. For each field, I ask two questions: how often do real duplicates agree on this field, and how often would two unrelated companies agree on it just by chance? Agreement adds evidence for a match. A clear disagreement adds evidence against a match — both fields present, and genuinely different, not just one of them missing. Evidence from each field simply adds up. A missing field adds nothing at all, so I never have to guess a value for it. The total turns into a probability. Two records are only grouped together if every pair inside the group clears a threshold. This stops a chain of weak matches from linking unrelated companies.

The specific numbers I plugged in for "how often" are my own estimates, not learned from data. There are not nearly enough records here to learn them properly. What I can defend is their order: a shared website should always count for more than a shared common word.

## What I tried and rejected

- **A ready-made fuzzy-matching library** (tools like fuzzywuzzy or dedupe). These would work, but I need to explain every decision. A library's similarity score is hard to explain — I cannot point to a line of code and say why it gave a number.
- **A simple weighted average of name, address, and website similarity.** I built this version first. It worked until I tested two unrelated companies sharing a common name. An average can only make a score smaller. It can never say "this is evidence against a match." That gap is why I moved to the evidence-based approach instead, where disagreement can push the score down as a real negative number.
- **Union-find clustering.** Here, two records merge the moment one pair clears the threshold, and the merge spreads to their neighbors. I rejected this because it can chain records the wrong way: a weak match between A and B, plus a weak match between B and C, can group A and C together even though they don't look alike at all.
- **A hand-picked stoplist of "generic" words** (Solutions, Systems, Group). My first version used a list like this. I was not happy with it, because there was no clear reason to pick those words and not others.

  I replaced it with a simple rule: count how many records each word appears in. A word that shows up in only a few records is rare, so a match on that word counts as strong evidence. A word that shows up in many records is common, so a match on it counts as weak evidence.

  Here is a real example from the data. The word "globex" appears in only 2 of the 15 records, so it counts as strong evidence. The word "systems" appears in 3 records — Globed Systems, and two unrelated companies I made up that are both called Delta Systems — so it counts as weaker evidence. This is why "Globex Inc" and "Globex Incorporated" match strongly: the one word they share, "globex," is rare. It is also why sharing the word "systems" is not enough on its own to prove two records are the same company, since two unrelated companies in my test data share that same word by coincidence.


## Where this breaks

- **Two unrelated companies, both named "Delta Systems"** (a test case I made myself). They score 49.6% — almost an even split. They stay separate by default, but only just: a small change to the cost setting flips them to merged. I think that is honest, not wrong. This really is a close call, since the two share only a name and nothing else. It is exactly the score range I would send to a person for review, instead of deciding automatically.
- **Real businesses with more than one location.** A franchise with a different address and website at each location looks exactly like two companies that happen to share a name. Fixing this needs a new signal entirely, like a shared parent-company ID — no amount of tuning the current fields would solve it.
- **Rebrands, acquisitions, and non-English names.** None of these are handled. There is no idea of time or language in this model, so a real rebrand looks exactly like two unrelated companies. With more time, I would add a time dimension (when did this name change?) and basic support for translated or transliterated names.
- **Scale.** The clustering step compares every group against every other group, which gets slow fast. That is fine for a few dozen records, but not for a real database. I would add a cheap filter first — for example, only comparing records that share a website domain.
- **Name and website evidence are not fully independent, and I treat them as if they were.** A website is often based on the company name. So a matching name and a matching website can be the same fact counted twice, not two separate ones. This is not a problem in this small dataset, but it would matter more where that pattern is common. With more time, I would discount the website evidence when the domain looks like it was derived from the name.
- **An exact website match assumes the website is close to unique to one company.** That is true for something like `globex.io`, but false for a shared address like `gmail.com`. Two unrelated small businesses could share a generic website by coincidence, and this model would wrongly read that as very strong evidence. I would fix this with a short blocklist of known shared domains, like the major free email providers.