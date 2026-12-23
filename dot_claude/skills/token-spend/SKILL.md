---
name: token-spend
description: Show where Claude Code usage went, from the transcripts on this machine - cost by model, by kind of agent and by category, and what cache misses cost. Runs only when the user types /token-spend.
disable-model-invocation: true
argument-hint: "[days, or a question about usage]"
---

# Token spend

The user wants to know where their usage went. Read-only: the scripts read the transcripts in
`~/.claude/projects` and send nothing anywhere.

```bash
S=${CLAUDE_SKILL_DIR}/scripts
python3 -I $S/spend.py 7    # the last 7 days; without a number, all time
python3 -I $S/misses.py     # why the cache was missed, forks, sizes of contexts (all time)
python3 -I $S/waits.py      # what workers waited on while their cache expired (all time)
```

What the user typed: $ARGUMENTS

Start with `spend.py`: the number of days they gave, or 7 days and all time if they gave none. Run the
other two only if misses or subagents turn out to matter, or if the question is about them. With many
transcripts each takes up to a minute.

## Reading the numbers

- Dollars are **what the API would charge**. On a subscription they are a proxy: how plan limits weigh
  cache reads is not published. Say so once.
- **"unpriced models skipped"** means the total is too low. Look up the prices, on the page named at
  the top of `spend.py`, add the model to `RATES` and run it again.
- Cache reads usually lead. They come from long threads: every request reads the whole context again.
- A miss is avoidable cost only for the difference between writing and reading. The usual causes are a
  subagent idle past its 5-minute cache, a main thread idle for more than an hour, a switch of
  model, and compaction.
- Transcripts are deleted after a while (`cleanupPeriodDays`), and only this machine's are here. Cloud
  sessions and other machines are missing.

## The answer

Lead with what the user can act on: the largest item, its share, and what would change it. One table at
most. Tell what was measured from what you infer. Where a change would save money, estimate how much
from these numbers, and say when the saving is too small to bother.
