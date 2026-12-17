# I taught my agent to say "I don't know" with Hindsight

The most dangerous answer an internal knowledge agent can give is a confident, plausible, wrong one. I learned that the hard way while building RelayMind, an agent that interviews retiring employees and then answers their successors' questions. Getting it to answer was easy. Getting it to *refuse* at the right moments was the actual engineering.

## The problem: tribal knowledge walks out the door

Every team runs on things nobody wrote down. In an accounts payable team, that's "Lakshmi Chemicals always prints HSN code 2915 on its invoices; the correct code is 2905, so fix it before uploading or the GST portal rejects it." When the person who knows that retires, the knowledge leaves with them, and the handover document (if there is one) doesn't contain it.

RelayMind fixes this in three loops:

1. **Capture:** an interviewer agent runs short sessions with the expert, asks follow-ups and catches contradictions.
2. **Answer:** the successor asks in plain language and gets an answer from what the expert said, with the source: *Suresh · Session 4 · 20 Nov*.
3. **Grow:** anyone can add what they learn later; newer facts win, history stays.

All of the knowledge lives in [Hindsight](https://github.com/vectorize-io/hindsight), Vectorize's agent memory system. The LLM (`gpt-4o-mini`) only reasons over what Hindsight returns.

## Why I didn't just use a vector database

My first instinct was plain RAG: chunk the transcripts, embed, retrieve. It answers the easy questions. It falls over on the ones that matter:

- When the CFO approval limit changed from 5 lakh to 10 lakh between two sessions, both chunks sat side by side and the model picked one.
- It didn't know that "Lakshmi Chem" and "Lakshmi Chemicals" are the same vendor.
- It had no idea which statement was newer.

[Hindsight](https://hindsight.vectorize.io/) does the work I would otherwise have built badly. On every `retain` it extracts discrete facts and entities, timestamps them and links them. `recall` searches four ways at once (semantic, keyword, entity graph, time) and re-ranks. That's what [agent memory](https://vectorize.io/what-is-agent-memory) means in practice: not a bucket of embeddings, but structured knowledge with history.

Here is the single function every piece of knowledge goes through:

```python
self._client.retain(
    bank_id=self.bank_id,
    content=content,                     # "Interviewer: ...\nSuresh: ..."
    context=context,
    timestamp=timestamp or datetime.now(),
    document_id=document_id,             # stable id: reloading updates, never duplicates
    metadata=source.to_metadata(),       # person, session, date, topic, entity
    tags=source.to_tags(),               # person:suresh, topic:gst-hsn, ...
    retain_async=not wait,
)
```

The `metadata` is what makes citations possible: it comes back with every recalled fact. The `tags` are what I filter on, because Hindsight filters on tags, not metadata.

## The 0.77 problem

My first Answerer used a threshold: if the best recalled fact scored above X, answer; otherwise say "I don't know". I measured it before trusting it, and that saved me.

Hindsight's `final` score is a rank: the top hit is always 1.0, even for "What is the maternity leave policy?" in an accounts payable memory. Fine, I switched to the absolute `semantic` score. Then I ran my 20 test questions and found this:

- Real answers scored between **0.63 and 0.87**.
- "What is Lakshmi Chemicals' bank account number?" scored **0.77**.

The memory contains facts about *changing a vendor's bank details* (a fraud-check process), so the question is semantically close to real knowledge. A threshold anywhere useful would have let the agent "answer" a question it has no answer to. For an accounts payable agent, inventing a bank account number is about the worst possible failure.

So the decision moved from a number to a judgment. The LLM sees **only** the numbered facts Hindsight recalled and must return structured JSON: does this actually answer the question, which facts did you use, and how confident are you. Then the code enforces the rules, not the model:

```python
# Never show an answer that can't be traced to memory, or that the
# model itself rates as only partly supported.
if not decision["known"] or not used or decision["confidence"] == "low":
    return self._unknown(question)
```

If the model claims an answer but cites no real fact (or invents a fact number), the answer is thrown away. An answer without a source never reaches the user.

## Citations forced one more decision

Hindsight consolidates related facts into background summaries ("observations"). They're useful, but they don't carry my metadata, so I couldn't say who said them. I restricted recall to the citable types:

```python
CITABLE_TYPES = ["world", "experience"]
```

Every sentence the agent shows can be traced to a person and a session. That constraint is the whole trust model of the product.

## "I don't know" is the start of a loop, not a dead end

The part I'm proudest of is what happens next. An unanswered work question is logged as a knowledge gap. Off-topic questions ("What is the capital of France?") get a polite refusal and are **not** logged; a separate, cheap scope check handles that, because mixing it into the answer prompt made the small model reject legitimate questions.

The next time the expert opens an interview, the interviewer reads the open gaps from the database and the empty topics from Hindsight's tags, and its **first question is the successor's unanswered one**. The expert answers; it's retained; the gap is marked resolved. Ask again a minute later and the answer comes back, cited to the new session. I verified this end to end: unknown → interview → cited answer in about 10 seconds after the expert spoke.

## Results

| Before (plain LLM) | After (Hindsight memory) |
|---|---|
| "Invoices can be rejected for discrepancies in the amount or missing PO numbers. Contact the vendor." | "Lakshmi Chemicals prints HSN 2915; the correct code is 2905. Correct it in SAP B1 before posting." 📎 Suresh · Session 4 |

On my 20-question test set, including three questions that *must* get "I don't know" and two facts that changed between sessions, the agent gets **20/20** at about 3 seconds per answer. When a fact changed, it gives the newest value and shows the older one with its source: *"Note: this was updated. Earlier, Suresh said 5 lakh (Session 2)."*

## Lessons

1. **Measure your retrieval scores before you build logic on them.** My threshold idea died on one data point: 0.77 for a question with no answer.
2. **Let the model judge, let the code enforce.** The LLM decides relevance; deterministic code drops anything uncited.
3. **Design for citations from the first `retain`.** Metadata you don't store can't be shown later.
4. **"I don't know" is a product feature.** Logged gaps became the best interview questions.
5. **Use a memory system that understands time.** Knowledge changes; Hindsight keeps the history so you can show it.

*Screenshots to add: the Memory OFF vs ON comparison on the Ask page; an "I don't know" answer with "logged as a knowledge gap"; the interview opening with the successor's question; the architecture diagram from the README.*
