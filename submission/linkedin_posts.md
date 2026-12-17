# LinkedIn posts (one per member, each under 800 characters)

Before posting: add the GitHub link where shown, tag Code.in, then
- first comment: your article URL
- second comment: Try Hindsight here: https://github.com/vectorize-io/hindsight

---

## Post 1 (Member 1: "I don't know")

My knowledge agent's most important answer is "I don't know."

A question with no answer in memory scored 0.77 similarity, as high as real answers. A threshold would have made it invent a bank account number.

What fixed it:
→ Hindsight memory stores facts with who said them and when
→ The LLM sees only recalled facts and must cite them
→ Code drops any answer without a real source
→ Unanswered questions become the expert's next interview question

Before: "Check the PO and contact the vendor."
After: "Use HSN 2905, not 2915." Cited to Suresh, session 4.

Code: https://github.com/ABINAV5/RelayMind

#AIAgents #Hindsight #AgentMemory #LLM

---

## Post 2 (Member 2: the interviewer)

Handover documents fail because nobody knows what to ask.

So I built an agent that interviews retiring experts. Choosing Hindsight as its memory made the hard part simple:

→ Topic coverage = counting tags in Hindsight memory. Zero facts = next question
→ New answers are checked against old ones: "In session 1 you said Friday, now Thursday. Which is correct?"
→ Answers are stored async, so the next question comes in ~4 s
→ Questions successors couldn't get answered open the next session

Before: a generic "tell me about payments", asked again.
After: "Anjali couldn't get an answer on customs duty. How do you pay it?"

Code: https://github.com/ABINAV5/RelayMind

#AIAgents #Hindsight #AgentMemory #AI

---

## Post 3 (Member 3: tenant isolation + voice)

If your agent remembers company knowledge, the first question isn't accuracy. It's: whose memory is this?

How I kept every organisation's memory separate:
→ One Hindsight memory bank per org, created at sign-up (the best decision we made)
→ The server picks the bank from the logged-in user; no request can name one
→ Other orgs' objects return 404, not 403
→ Same VPN question: one company gets the fix, the other gets "I don't know"

Bonus: the org's memory feeds speech-to-text as a hint.
Before: "Ready Logistics". After: "Reddy Logistics".

Code: https://github.com/ABINAV5/RelayMind

#AIAgents #Hindsight #AgentMemory #AIMemory
