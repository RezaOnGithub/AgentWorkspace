---
name: card-writing
description: How to write spaced-repetition (Anki) cards for the user. Read before writing or changing any flashcard. The user extends it as they review cards.
---

# Writing cards

What makes a card good. It is short on purpose: the user adds a rule each time a card annoys them,
and those rules win over anything else here.

This personal skill hides a project skill of the same name. If the project you are in has its own
`.claude/skills/card-writing/SKILL.md`, read that too; where they differ, the project's wins.

## Rules the user has set

1. **True-or-false and other two-way questions.** The front reads `True or False? <statement>`, and
   the statement must not lead toward its answer. If a neutral statement comes out awkward, the item
   is not fit to be a card. Handle it another way, most likely as an exercise.
2. **Kana is a drill, not cards.**
3. **No model-written Japanese on a card.**

## Baseline, until the user replaces it

- One fact per card. One question, one short answer: a few words, a number, one command or flag.
- No lists, no "explain", no procedures of several steps.
- The fact is stable and reusable: a definition, a flag's meaning, a rule, a formula. Not a command
  built for one file, not a detail of one version, not an opinion.
- It can be memorized without first understanding a larger subject. If it cannot, it is not a card:
  note the subject for study instead.
- The front stands on its own months later: name the tool, language or subject in the question.
- Only facts you can vouch for. An answer taken from a chat may be wrong.
- No cards from course problems solved for the user, and nothing personal.

If an item is not fit to be a card, say so and say what it is instead: an exercise, a drill, a
problem, or a subject to study. Do not force it into a card.

## TODO: getting cards into Anki

Not settled; nothing here is a rule yet.

- [ ] Keep the definitions of the user's note kinds (fields, templates, styling) in this folder, so
      that cards are written for kinds that exist.
- [ ] Maybe: deliver a batch of cards as one Python script that adds them through AnkiConnect. The
      `headless-gui` skill has a small client to start from, `scripts/anki/roundtrip.py`.
