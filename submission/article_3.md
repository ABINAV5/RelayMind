# One Hindsight memory bank per company: building tenant-safe agent memory

The moment your agent's memory holds real company knowledge, a new question becomes more important than accuracy: **whose memory is this?** A front-desk lead at a clinic and an IT lead at a software company might use the same app on the same day. If either one ever sees the other's knowledge, the product is dead.

This post is about how I built RelayMind, a knowledge-handover agent for retiring employees, so that every organisation's memory is completely separate, and about the smaller problem that followed: making voice input understand each company's own vocabulary. Both lean on [Hindsight](https://github.com/vectorize-io/hindsight) as the memory layer.

## How the product works

- An **admin** registers the organisation and picks its department type (25 options, from Accounts Payable to Clinic Front Desk to Restaurant Kitchen). Each type has its own topic checklist.
- The admin **invites** experts and successors by email. Nobody receives a generated password; each person sets their own.
- **Experts** are interviewed by an agent that asks about the topics still missing, or they "share freely", typing or speaking.
- **Successors** ask questions and get answers built only from their organisation's memory, each with its source.

## The isolation rule: the server picks the memory, never the client

Every organisation gets its own [Hindsight memory bank](https://hindsight.vectorize.io/) at registration, with a random id and a mission written from its department and description:

```python
team = Team(organization=org, name=dept.label, department=dept.slug,
            hindsight_bank_id=f"org-{uuid.uuid4().hex[:16]}")
```

The mission matters: Hindsight uses it to guide fact extraction, so a clinic bank pays attention to TPAs and appointment rules while an IT bank focuses on VPNs and licences.

The important part is what the API **doesn't** do: no endpoint accepts a bank id. Every request carries a login token, the user is re-loaded from the database on every call, and the team, organisation and bank are taken from that user record. A crafted request can't point the agent at someone else's memory, because there's nothing in the request to point with.

The same rule goes all the way down. An expert's interview session is loaded only if it belongs to *that expert in that organisation*:

```python
def _session(db, expert, session_id):
    s = db.get(InterviewSession, session_id)
    if s is None or s.team_id != expert.team.team_id or s.expert_id != expert.user_id:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    return s
```

It returns 404, not 403. "Not found" tells an attacker nothing about whether the session exists.

## Two stores, on purpose

I keep **knowledge** in Hindsight and **app records** in a normal database (SQLite locally, Postgres in production): users, roles, session numbers, unanswered questions, conflict logs. That split isn't about performance. Hindsight runs LLM extraction on everything you retain and searches by meaning. Putting "user X is an admin" in there would cost credits and could surface in an answer as if it were company knowledge. Records that need exact lookups and unique constraints belong in a database. [Agent memory](https://vectorize.io/what-is-agent-memory) is for what the agent should *know*.

## Testing that nothing leaks

I treated the isolation tests as part of the feature, not an afterthought. Two organisations, each with an admin, an expert and a successor. Among the checks:

- Org A's admin sees only org A's members; editing org B's member returns 404.
- Org A's successor asks a question; only org A's bank is opened (I record bank ids in a fake memory store).
- A knowledge gap logged in org A never appears on org B's map.
- A second expert *in the same org* can't touch a colleague's session.
- Deactivating a member invalidates their existing token immediately.

Then I ran it live against real services: an IT company and a clinic registered side by side. The IT successor asked "The VPN keeps disconnecting. What should I do?" and got the fix with a citation to the IT lead's session. The clinic asked the exact same question and got **"I don't know"**. That's the result I wanted to see.

## Voice: memory makes transcription better

Experts talk faster than they type, so both experts and successors can speak. The first version used the browser's built-in speech recognition. It was free and it was bad: names came out wrong, and Chrome on Android sent phrases twice.

I moved transcription to the server (`gpt-4o-mini-transcribe`, falling back to `whisper-1`) and used memory to help. Before transcribing, the backend builds a short vocabulary hint from the organisation's own Hindsight memory: the most frequent entity names (vendors, people, systems) plus member names and the department's topics. The speech model sees "Lakshmi Chemicals, Madhavi, HDFC corporate banking portal, TPA…" before it hears the clip.

Before: "Ready Logistics sends invoices after the 25th". After: "Reddy Logistics sends invoices after the 25th". One more safety net made that reliable: if a known multi-word name still comes out slightly wrong, it's corrected. "Ready Logistics" becomes "Reddy Logistics". Only names of two or more words are matched, so ordinary words are never "corrected". In my tests, English, Hindi and Telugu clips came back word for word, codes like "HSN 2905" and "extension 305" included. Answers also come back in the language the user asks in.

## Lessons

1. **Never accept a tenant id from the client.** Derive it from the authenticated user on every request.
2. **Return 404 for other tenants' objects.** Don't confirm they exist.
3. **Keep knowledge and records in different stores.** Memory systems are for meaning; databases are for facts about users.
4. **Isolation tests are part of the feature.** It's the one bug you can't apologise for.
5. **Your memory is a vocabulary.** The names an organisation already taught the agent are exactly the words speech-to-text gets wrong.

*Screenshots to add: the Register page with the department picker; the Members page showing "Invited · not set up yet"; the Set up account page; the voice recorder with the language selector; the same question answered in one org and "I don't know" in another.*
