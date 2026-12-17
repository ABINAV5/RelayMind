# How my Hindsight agent turns "I don't know" into knowledge

The most useful sentence my agent says is "I don't know." The second most useful thing is what happens next: that unanswered question becomes the first thing the expert is asked in their next interview.

I built RelayMind to solve a boring, expensive problem. Every company runs on knowledge that lives in one person's head, and when that person leaves, it leaves with them. This post is about how I used [Hindsight agent memory](https://github.com/vectorize-io/hindsight) to capture that knowledge, answer only from it, and close the gaps it can't answer yet.

## The problem: the IT lead is leaving

Take Ravi. He has been the IT lead at a 150-person software company for ten years, and he leaves next month. Neha takes over. Ravi knows things no wiki has:

- When the FortiClient VPN drops every few minutes, you turn off IPv6 and set the MTU to 1400. Restarting the router does nothing.
- When both internet lines are down, you call Deepak, the Airtel account manager, on extension 410.
- Admin rights need Priya's written approval, because a contractor once installed pirated software and the company failed an audit.

A handover document written in his last week will miss most of this. A chatbot over the company wiki will miss all of it, because none of it is in the wiki. And a general LLM will confidently tell Neha to restart her router.

## What RelayMind does

RelayMind has three agents that share one memory bank:

1. **Interviewer.** It runs short interview sessions with the expert. Before each question it checks what is already in memory, so it asks about what is missing.
2. **Answerer.** The successor asks in plain language and gets an answer with its source: who said it, in which session, and when.
3. **Updater.** The successor adds new facts after the expert has gone ("Our Airtel manager is now Kavitha"). Newer facts win, and older ones are kept as history.

The stack is deliberately plain: FastAPI, `gpt-4o-mini` with a `gpt-4o` fallback, and [Hindsight](https://hindsight.vectorize.io/) for memory. I don't use an agent framework. Each step is one structured LLM call, followed by checks in ordinary Python that I can unit test.

Each organisation gets its own Hindsight memory bank, and the server always picks the bank from the logged-in user, never from the request. One company can't search another company's knowledge, even by accident.

*[Screenshot 1: architecture diagram]*

## Retain: an interview answer becomes cited facts

I wanted a memory layer, not a document store, and that choice shaped everything else. When Ravi answers a question, I don't chunk and embed his text. I hand it to Hindsight's `retain`, which extracts facts and entities (FortiClient, Airtel, Deepak) and attaches the time and my metadata to them:

```python
self._client.retain(
    bank_id=self.bank_id,
    content=content,                    # Ravi's answer, as he said it
    context=context,                    # "IT handover interview, session 1"
    timestamp=timestamp or datetime.now(),
    metadata=source.to_metadata(),      # person, topic, session, date
    tags=source.to_tags(),              # e.g. "entity:airtel", "topic:network"
    retain_async=not wait,
)
```

The metadata is what makes citation possible. Every fact that comes back from recall carries `person`, `session` and `date`, so the answer can say "Ravi, session 1" instead of "according to our documents".

If you haven't thought about the difference between retrieval over documents and memory, Vectorize has a good explainer on [what agent memory is](https://vectorize.io/what-is-agent-memory). In practice it meant I got entity links and time awareness without building them.

## Recall, and the dead end I hit first

My first version of "I don't know" used a similarity threshold: if the best match scored below some number, refuse. It failed quickly. In an accounts-payable test bank, "What is the vendor's bank account number?" matched the rule about verifying bank-detail changes with a semantic score of 0.77. That is high, and the fact is clearly related, but it doesn't answer the question.

A score can tell you that a fact is about the same thing. It cannot tell you that it answers the question. So the decision moved to a grounded LLM check. The model sees only the numbered facts Hindsight recalled, and must say whether they answer this specific question and which facts it used:

```python
facts = [m for m in self.memory.recall(question) if (m.semantic or 0.0) >= MIN_SEMANTIC]
if not facts:
    return self._unknown(question)

decision = self._grounded_decision(question, facts)
used = [facts[i - 1] for i in decision["used_facts"] if 1 <= i <= len(facts)]

# Never show an answer that can't be traced to memory.
if not decision["known"] or not used or decision["confidence"] == "low":
    return self._unknown(question)
```

Two details matter here. Fact numbers the model invents are dropped, because they can't be mapped back to a real memory. And an answer that cites nothing is never shown. "No citation, no answer" is the rule that keeps the agent honest.

## Before and after

Same question, same model, with memory off and on:

> **Neha:** My VPN keeps dropping every few minutes. What should I do?
>
> **Memory off:** Check your internet connection, switch to a different VPN server, update your VPN software, and adjust the VPN protocol settings.
>
> **Memory on:** Turn off IPv6 on your laptop's Wi-Fi adapter and set the MTU to 1400. Restarting the router doesn't help. *Source: Ravi, session 1.*

The first answer is generic advice. The second is the company's own fix, with a name Neha can trust.

*[Screenshot 2: the side-by-side comparison, with the source expanded]*

## Closing the loop: "I don't know" becomes the next question

Now the part I like most. Neha asks:

> A new employee needs a Microsoft Teams phone number. How do I set that up?

Ravi never covered this, so RelayMind says it doesn't know and logs the question as a knowledge gap. When Ravi opens his next interview, the Interviewer gets the open gaps alongside what is already in memory, and its instructions say to ask "an open successor question first, then a topic not yet covered". Even when the model returns nothing usable, the fallback question is the gap itself:

```python
if ctx.open_gaps:
    return f"Your successor asked: \"{ctx.open_gaps[0]}\" How should they handle that?"
```

Ravi answers in one sentence: Teams numbers come through the reseller Softline, take two working days, and Priya approves the cost. The same LLM call reports which open gaps that answer resolves, so Neha's question is marked as answered. A minute later she asks again and gets a cited answer.

*[Screenshot 3: "I don't know", then the same question answered with Ravi's source]*

That is the loop I care about. The agent gets better in the places where people actually got stuck, not where I guessed they might.

## When facts change

Knowledge goes stale. In session 1, Ravi said the nightly backup runs at 11 PM. Later he says 1 AM. Because Hindsight stores when each fact was stated, the Answerer receives both facts with dates and returns a `superseded_facts` list. The answer gives the newest value and shows the old one as history, both cited.

One honest lesson: with `gpt-4o-mini`, contradiction detection was unreliable until I put `superseded_facts` as the **first** field in the JSON the model returns. When it came after the answer, the model had already committed to an answer and often skipped the comparison. Field order is part of the prompt.

## Results

On a 20-question test set built from five interview sessions, every answer contained the expected terms and cited the right session (20/20), with an average response time of 2.8 seconds. The backend has 134 tests using fake LLM and memory clients, covering empty memory, services going down, malformed model output and organisation isolation.

## What I'd tell you before you build one

1. **Don't let a similarity score decide whether you know something.** It tells you relatedness, not answerability. Use a grounded check over the recalled facts.
2. **Make citation a hard rule, not a style.** If an answer can't point to a stored fact, don't show it.
3. **Store who said it and when, at write time.** With metadata on every fact, sources, "newer wins" and history come almost for free.
4. **Log what you couldn't answer, and feed it back.** Your misses are the best list of what to capture next.
5. **Retain is not instant.** Fact extraction takes a few seconds, so the live interview uses `retain_async` and keeps moving.

The expert leaves. The knowledge stays. The code is on GitHub: [RelayMind](https://github.com/ABINAV5/RelayMind). If you're building agents that need to remember, start with the [Hindsight docs](https://hindsight.vectorize.io/).
