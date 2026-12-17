# Final submission kit (deadline: December 17, 11:59 PM)

Everything below is a DRAFT generated from this repo, as the content guide suggests.
Edit it so it sounds like you, add screenshots, then publish.

> ⚠️ Disqualification rule: articles and social posts must NOT mention the hackathon anywhere
> (title, body or hashtags). These drafts don't. Keep it that way when you edit.

## Who does what

| Member | Article | LinkedIn post |
|---|---|---|
| Member 1 | `article_1.md`: answering only from memory and saying "I don't know" | post 1 in `linkedin_posts.md` |
| Member 2 | `article_2.md`: interviewing a retiring expert and closing knowledge gaps | post 2 |
| Member 3 (frontend) | `article_3.md`: one private memory bank per organisation, plus voice input | post 3 |
| Whole team | **1 video** on YouTube: `video_script.md` | |

Each person publishes their **own** article and **own** post. Put your name in the article if the
platform doesn't show it.

## Checklist

### Article (each member)
- [ ] Edit the draft (first person, your own experience). 800–1,500 words.
- [ ] Add screenshots (list at the bottom of each article draft) + the architecture diagram from the README.
- [ ] Check the 3 Hindsight links work: GitHub, docs, agent memory page.
- [ ] Publish publicly on **Medium / Dev.to / Hashnode / Substack / LinkedIn Articles**. Not a Google Drive link.
- [ ] Tag **Code.in** where the platform allows.
- [ ] Share the article as a **Link post** on one subreddit: r/llmdevs, r/sideproject, r/aiagents or r/aimemory.

### LinkedIn post (each member, after the article is live)
- [ ] Post text from `linkedin_posts.md` (under 800 characters) + **link to the GitHub repo in the post**.
- [ ] First comment: your **article URL**.
- [ ] Another comment: `Try Hindsight here: https://github.com/vectorize-io/hindsight`
- [ ] Tag **Code.in**.

### Video (one per team)
- [ ] Run `python -m scripts.prepare_demo --yes --warm http://127.0.0.1:8000` from `backend/` first.
- [ ] Record 1080p, 2–5 min (OBS / Loom). Talking head + screen preferred.
- [ ] Upload to **YouTube, public**, with a title from `video_script.md` and a thumbnail (Nano Banana prompt included).

### Forms
- [ ] **Profile Review Form: EVERY member, mandatory** (teams aren't reviewed without it):
      https://forms.gle/oPr1ga2WYzjrmZzf9
- [ ] **Final Project Submission** (ONE per team, everyone agrees first). The latest message links
      https://forms.gle/7eSw5Dz2oT2MhymX7 (an earlier message had https://forms.gle/7P6UU6i7Yje7wE8j9;
      confirm with the organisers which one is current). Have these ready before opening it:

| Form field | What to enter |
|---|---|
| Email ID · Phone Number | team leader's |
| Team Name | exactly as registered |
| Team Members | full names of all members |
| GitHub Repository | https://github.com/ABINAV5/RelayMind |
| Social Media Post on LinkedIn | LinkedIn post URL(s) |
| Article link | published article URL(s) (Medium / Dev.to / …) |
| Video Link | the **public YouTube** URL |
| Reddit Post Link | the link post in r/llmdevs, r/sideproject, r/aiagents or r/aimemory |
| Feedback | a sentence or two |

If a field allows only one link, put the team leader's and list the others in Feedback (or ask the
organisers). The Hindsight explanation is in the repo: `docs/HINDSIGHT.md`.

### Live demo to judges
- Follow `docs/DEMO_SCRIPT.md`. Backup: offline switch on the Try the demo page.
