# How my Hindsight agent turns "I don't know" into knowledge

![Memory off vs memory on: generic advice on the left, Ravi's fix with its source on the right](images/05-memory-off-vs-on.png)

The most useful sentence my agent says is "I don't know." The second most useful thing is what happens next: that unanswered question becomes the first thing the expert is asked in their next interview.

I built RelayMind to solve a boring, expensive problem. Every company runs on knowledge that lives in one person's head, and when that person leaves, it leaves with them. This post is about how I used [Hindsight agent memory](https://github.com/vectorize-io/hindsight) to capture that knowledge, answer only from it, and close the gaps it can't answer yet.

## The problem: the IT lead is leaving

Take Ravi. He has been the IT lead at a 150-person software company for ten years, and he leaves next month. Neha takes over. Ravi knows things no wiki has:

- When the FortiClient VPN drops every few minutes, you turn off IPv6 and set the MTU to 1400. Restarting the router does nothing.
- When both internet lines are down, you call Deepak, the Airtel account manager, on extension 410.
- Admin rights need Priya's written approval, because a contractor once installed pirated software and the company failed an audit.

A handover document written in his last week will miss most of this. A chatbot over the company wiki will miss all of it, because none of it is in the wiki.

## What RelayMind does

RelayMind has three agents that share one memory bank:

1. **Interviewer.** It runs short interview sessions with the expert. Before each question it checks what is already in memory, so it asks about what is missing.
2. **Answerer.** The successor asks in plain language and gets an answer with its source: who said it, in which session, and when.
3. **Updater.** The successor adds new facts after the expert has gone. Newer facts win, and older ones are kept as history.

The stack is deliberately plain: FastAPI, `gpt-4o-mini` with a `gpt-4o` fallback, and [Hindsight](https://hindsight.vectorize.io/) for memory. I don't use an agent framework. Each step is one structured LLM call, followed by checks in ordinary Python that I can unit test.

Each organisation gets its own Hindsight memory bank, and the server always picks the bank from the logged-in user, never from the request.

![Architecture: the Streamlit app calls a FastAPI backend; three agents retain and recall through Hindsight, one memory bank per organisation](images/01-architecture.png)

## Retain: an interview answer becomes cited facts

Ravi doesn't write documents. He answers questions, by typing or by voice, and each answer is saved the moment he sends it.

![Ravi's interview: his answers on the left, the facts RelayMind extracted on the right](images/03-ravi-interview.png)

I wanted a memory layer, not a document store. I don't chunk and embed Ravi's text. I hand it to Hindsight's `retain`, which extracts facts and entities and attaches the time and my metadata:

```python
self._client.retain(
    bank_id=self.bank_id,
    content=content,                    # Ravi's answer, as he said it
    context=context,                    # "IT handover interview, session 1"
    timestamp=timestamp or datetime.now(),
    metadata=source.to_metadata(),      # person, topic, session, date
    tags=source.to_tags(),              # e.g. "entity:forticlient", "topic:network"
    retain_async=not wait,
)
```

In a live run, one VPN answer came back from recall as three separate facts: the fix, the fact that restarting the router doesn't help, and that FortiClient is the VPN. Each one carries `person` and `session`, so the answer can say "Ravi, session 1" instead of "according to our documents".

![A live retain and recall: one answer becomes three facts, each with its source](images/04-retain-recall-terminal.png)

If you haven't thought about the difference between document retrieval and memory, Vectorize has a good explainer on [what agent memory is](https://vectorize.io/what-is-agent-memory).

## Recall, and the dead end I hit first

My first "I don't know" used a similarity threshold: if the best match scored below some number, refuse. It failed quickly. In an accounts-payable test bank, "What is the vendor's bank account number?" matched the rule about verifying bank-detail changes with a semantic score of 0.77. Related, yes. An answer, no.

A score tells you that a fact is about the same thing, not that it answers the question. So the decision moved to a grounded LLM check. The model sees only the numbered facts Hindsight recalled, and must say whether they answer this question and which facts it used:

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

Fact numbers the model invents are dropped, because they can't be mapped back to a real memory. An answer that cites nothing is never shown. "No citation, no answer" keeps the agent honest.

## Before and after

Same question, same model, memory off and on (the screenshot at the top):

> **Neha:** My VPN keeps dropping every few minutes. What should I do?
>
> **Memory off:** Check your internet connection, change the VPN server, update your VPN software, adjust the protocol settings.
>
> **Memory on:** Turn off IPv6 on your laptop's Wi-Fi adapter and set the MTU to 1400. *Source: Ravi, session 1.*

The first is generic advice. The second is the company's own fix, with a name Neha can trust.

## Closing the loop: "I don't know" becomes the next question

Now the part I like most. Neha asks something Ravi never covered:

![RelayMind says "I don't know" and logs the question as a knowledge gap](images/06-i-dont-know.png)

When Ravi opens his next interview, the Interviewer gets the open gaps alongside what is already in memory, and its instructions say to ask "an open successor question first". Even when the model returns nothing usable, the fallback question is the gap itself:

```python
if ctx.open_gaps:
    return f"Your successor asked: \"{ctx.open_gaps[0]}\" How should they handle that?"
```

Ravi answers in one sentence. The same LLM call reports which open gaps the answer resolves, so Neha's question is marked as resolved:

![Ravi's next interview opens with Neha's question; his answer resolves it](images/08-gap-resolved.png)

A minute later, Neha asks again:

![The same question, now answered from Ravi's interview with its source](images/09-answered-with-source.png)

The agent gets better exactly where people got stuck, not where I guessed they might.

![The learning loop](images/02-learning-loop.png)

## When facts change

Knowledge goes stale. In session 3, Ravi said the nightly backup runs at 11 PM. In session 4 he says 1 AM, and the interview flags it on the spot:

![The interview flags that 1 AM contradicts what Ravi said in session 3](images/10-contradiction-flagged.png)

Because Hindsight stores when each fact was stated, the Answerer receives both with dates and returns a `superseded_facts` list. Neha gets the newest value, with the old one kept as history:

![The answer gives 1 AM and keeps 11 PM as history, both cited](images/11-newer-fact-wins.png)

One honest lesson: with `gpt-4o-mini`, contradiction detection was unreliable until I put `superseded_facts` as the **first** field of the JSON. After the answer, the model had already committed and skipped the comparison. Field order is part of the prompt.

## Results

On a 20-question test set built from five interview sessions, every answer contained the expected terms and cited the right session (20/20), averaging 2.8 seconds. The backend has 134 tests covering empty memory, services going down, malformed model output and organisation isolation.

![Knowledge map: facts, interviews, entities and open questions](images/12-knowledge-map.png)

## What I'd tell you before you build one

1. **Don't let a similarity score decide whether you know something.** It measures relatedness, not answerability.
2. **Make citation a hard rule.** If an answer can't point to a stored fact, don't show it.
3. **Store who said it and when, at write time.** Sources, "newer wins" and history then come almost for free.
4. **Log what you couldn't answer, and feed it back.** Your misses are the best list of what to capture next.
5. **Retain is not instant.** Extraction takes a few seconds, so the live interview uses `retain_async`.

The expert leaves. The knowledge stays. The code is on GitHub: [RelayMind](https://github.com/ABINAV5/RelayMind). If you're building agents that need to remember, start with the [Hindsight docs](https://hindsight.vectorize.io/).
