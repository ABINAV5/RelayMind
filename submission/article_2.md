# I built a Hindsight interviewer that learns what to ask

When a senior employee retires, companies ask them to "write a handover document". What they get is a rushed list of passwords and a few process notes. The knowledge that actually matters, like *which vendor always gets the tax code wrong* or *why the report goes out on the 7th and not the 5th*, never makes it onto paper, because nobody thinks to ask.

So I built an agent whose job is to ask, and gave it real [agent memory](https://vectorize.io/what-is-agent-memory). RelayMind interviews the expert across several short sessions, remembers everything with [Hindsight](https://github.com/vectorize-io/hindsight), and gets better at choosing questions as its memory fills up. This post is about that interviewer: how it decides what to ask, how it catches contradictions, and how memory makes it smarter every session.

## What makes a good next question?

A human interviewer does three things a chatbot doesn't:

- They remember what you already told them, so they don't ask again.
- They notice when you contradict yourself.
- They steer toward what's still missing.

All three need memory. Every turn, my interviewer reads [Hindsight memory](https://hindsight.vectorize.io/) three ways before writing a single question:

| Read | Hindsight call | Used for |
|---|---|---|
| What's known about this answer's subject | `recall(question + answer)` | contradictions, avoiding repeats |
| Which topics have no facts yet | `list_memories` + `topic:*` tags | gaps |
| What was said in earlier sessions | `recall("most important things ...")` | linking back ("Last time you said...") |

## Topics as tags, coverage as a query

Each organisation chooses a department type when it signs up: Accounts Payable, IT Support, Clinic Front Desk, Restaurant Kitchen, 25 in total. Each comes with a topic checklist. Every fact stored in Hindsight gets a `topic:<slug>` tag, so measuring coverage is just counting tags:

```python
def topic_coverage(facts, topics=None) -> dict[str, int]:
    counts = Counter()
    for m in facts:
        for tag in m.tags:
            if tag.startswith("topic:"):
                counts[tag.removeprefix("topic:")] += 1
    return {t.slug: counts.get(t.slug, 0) for t in _topics(topics)}
```

For our accounts payable team, 15 of 18 topics were covered after five sessions; "Imports & customs", "Employee expenses" and "Audits" were at zero. Those zeros are what the interviewer goes after next, and the coverage is always true to what memory actually contains, because it's computed *from* memory.

## One LLM call per turn

I kept each turn to a single structured call. Given the checklist with coverage, the successor's open questions, the related existing facts (numbered, with sources), the recent conversation and the latest answer, the model returns JSON:

```json
{"facts": ["..."], "topic": "payments", "entity": "HDFC portal",
 "contradictions": [{"existing_fact": 3, "new_statement": "..."}],
 "resolved_gaps": [1], "next_question": "...", "next_topic": "..."}
```

The next question follows a strict priority: **clarify a contradiction**, then **follow up** on an exception or vendor the expert mentioned, then **cover a gap**, starting with questions successors asked that nobody could answer.

Two failures taught me to be careful with this prompt. First, my example JSON contained realistic values, and the model copied them into real turns: an expert's answer about payment runs was "extracted" as my example sentence about customs duty. I replaced every example value with placeholders like `<fact from the latest answer>`. Second, after the expert clarified a contradiction ("Sorry, Friday is correct"), the model flagged the same contradiction again. One rule fixed it: if the last question was a clarification, the answer *resolves* the conflict.

## Catching contradictions

Here's a real exchange from my test run:

> 👤 Expert: *Actually, payment runs happen every Thursday now, not Friday.*
> ⚠️ Contradiction: earlier "Payment runs occur every Friday…" [Session 1]
> 🎤 *In session 1 you said Friday, but now Thursday. Which is correct?*
> 👤 *Sorry, Friday is correct. Thursday is only when Friday is a bank holiday.*
> 💾 *Payment runs occur every Friday, unless Friday is a bank holiday, then Thursday.*

The model only gets to cite existing facts by number, and the code maps those numbers back to real memories; an invented number is dropped. So a contradiction alert always points to something the expert really said, with its session and date.

## Storing answers without slowing the conversation

Hindsight runs fact extraction on every `retain`, which takes a few seconds. For a live interview that's too slow to block on, so interview answers are stored asynchronously:

```python
self.memory.store_fact(
    content=f"Interviewer: {question}\n{ctx.expert}: {answer}",
    source=FactSource(person=ctx.expert, session=ctx.session_number,
                      date=date.today().isoformat(), topic=topic, entity=entity),
    document_id=f"{ctx.expert.lower()}-s{ctx.session_number}-t{turn_number}",
    wait=False,   # retain_async: the next question appears in ~3–5 s
)
```

Hindsight finishes extraction while the expert reads and types. The `document_id` makes every turn idempotent: re-loading a session updates memories instead of duplicating them.

## Before and after memory

| Without memory (a generic interviewer) | With Hindsight memory |
|---|---|
| "Tell me about your payment process." (asked again in session 6) | "Welcome back to session 6. Anjali couldn't get an answer on customs duty: how do you pay it?" |
| Accepts "payment runs are on Thursday" as a new fact | "In session 1 you said Friday, now Thursday. Which is correct?" |
| No idea what's still missing | Knows 3 of 18 topics have zero facts and goes there next |

## The loop that makes it learn

The interviewer's best questions don't come from the checklist; they come from the successor's failures. When a successor asks something memory can't answer, the answer is "I don't know" and the question is logged. The next interview opens with it:

> 🎤 *Welcome back to session 6! Can you explain how to process import duty payments at customs?*

The expert answers, the gap is marked resolved, and the successor gets a cited answer the next time they ask. The agent gets smarter exactly where it was weakest.

## Lessons

1. **Compute state from memory, don't duplicate it.** Topic coverage is a query over Hindsight tags, so it can never drift from the truth.
2. **Never put realistic values in example JSON.** Small models copy them.
3. **Make the model cite by number, and let code resolve the numbers.** Hallucinated references get dropped automatically.
4. **Async writes keep conversations fluid.** Memory can catch up while the human types.
5. **Your users' failed questions are your best interview plan.**

*Screenshots to add: the expert's topic chooser (covered vs "New" topics); an interview turn with saved facts; the contradiction warning; the Knowledge map with empty topics.*
