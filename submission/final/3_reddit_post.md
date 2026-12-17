# Reddit link post (publish after the article is live)

The content guide asks for a **Link post** of your article (not a text post) on one of: r/LLMDevs, r/SideProject, r/AIAgents, r/AIMemory. Use **r/LLMDevs**; its readers build with LLMs and care about grounding and memory. If it removes the post or asks for more karma, post the same thing in r/AIAgents.

## Steps

1. Read the subreddit's rules in its sidebar (some only allow self-promotion on certain days).
2. Open https://www.reddit.com/r/LLMDevs/submit and choose **Link**.
3. Paste the title and your article URL below.
4. Pick a flair if asked (for example "Resource" or "Discussion").
5. Post, then add the author comment below as the first comment.
6. Copy the post's link (the **Share** button → **Copy link**) for the submission form.

## Title

```text
I built a handover agent with Hindsight memory that turns "I don't know" into the expert's next interview question
```

## URL

```text
<paste your article URL>
```

## First comment (as the author)

```text
Author here. RelayMind interviews someone before they leave a job, stores every answer in Hindsight memory with who said it and when, and answers their successor with a source.

Two things that surprised me while building it:

1. A similarity threshold can't decide "known vs unknown". An unrelated question scored 0.77 against a related-but-wrong fact, so I switched to a grounded LLM check over the recalled facts. No citation, no answer.
2. With gpt-4o-mini, catching contradictions ("backup at 11 PM" vs "1 AM") only became reliable once the "superseded facts" field came first in the JSON the model returns.

How are you deciding when your agent should say "I don't know"?

Code: https://github.com/ABINAV5/RelayMind
```

## Rules this post follows

- Link post pointing at the published article.
- No mention of the hackathon in the title, link or comment.
- The title is specific and has no hype words.
