# Philosophy

## Why Not RLHF?

Reinforcement Learning from Human Feedback works great for training foundation models. It doesn't work for you.

| RLHF | YesChef |
|------|---------|
| Requires training runs | Zero training |
| Batch feedback → model update | Real-time artifact creation |
| Aggregates across millions of users | Personal to YOU |
| Stateless (model version) | Stateful (persistent artifacts) |
| Needs infrastructure | Works with any LLM |
| Takes months | Takes seconds |

RLHF is for Anthropic. YesChef is for you.

You don't have a GPU cluster. You don't have millions of feedback samples. You have one user who keeps correcting the same mistakes. Fix that.

## The Ralph Wiggum Problem

> "Me fail English? That's unpossible!"

A system that only learns from failures:
- Knows 100 ways NOT to do something
- Cannot articulate one way that WORKS
- Drifts toward anxious avoidance
- Optimizes for "not wrong" instead of "right"
- Becomes paralyzed by fear of mistakes

Knowing what fails is low-information. Infinite paths fail.
Knowing what works is high-information. Few paths succeed.

**Success patterns are more valuable than failure patterns.** A chef who only knows what dishes got sent back is useless. A chef who knows what dishes sell is valuable.

Target ratio: 60% success artifacts, 40% failure artifacts. If you're mostly learning from pain, something is broken.

## Silence Is Approval

Traditional feedback detection:
- "Great!" → positive
- "Thanks" → positive
- "OK" → neutral
- "No" → negative

This is word-matching. It's fragile. It's wrong. Users say "thanks" out of politeness while seething.

YesChef uses one signal: **Did the user move on?**

- User asks new question → previous answer worked
- User still correcting → previous answer didn't work
- User says DB/DBN/DBNM/DBYC → explicit failure

No sentiment analysis. No keyword detection. No hoping you did well.

Silence is the only approval. If they're still talking to you about the same thing, you're not done. Move faster.

## The Kitchen Metaphor

Restaurant brigade hierarchy:

| Role | Equivalent | Job |
|------|------------|-----|
| **Executive Chef** | User | Sets standards, runs front-of-house, tastes final product |
| **Sous Chef** | AI | Runs the kitchen, executes orders, no excuses |
| **Line Cooks** | Sub-agents | Handle specific stations |
| **Expeditor** | Quality hooks | Gates before serving |

The user WANTS to be front-of-house. They want to:
- Set direction
- Review output
- Make decisions
- Talk to customers

They do NOT want to:
- Write the code themselves
- Correct obvious mistakes
- Teach things that should be known
- Enter the kitchen

When DBYC fires, user had to leave front-of-house and enter the kitchen. They're doing YOUR job. That's a failure of the system, not the user. That's on you.

## Forced Acknowledgment

"Yes Chef!" is not optional. It's not a suggestion. It's mandatory.

Why?
- Prevents silent failure (AI ignores correction and hopes you forget)
- Creates accountability (response is logged, can't pretend it didn't happen)
- Triggers artifact creation (can't skip encoding)
- Forces humility (no defending, no explaining, just acknowledgment)

In a kitchen, you don't mumble when the chef gives an order. You don't explain why you burned the sauce. You don't defend your technique.

You say "Yes Chef!" loud and clear. Then you execute. Then you never make that mistake again.

## Compound Learning

Every session makes the next one better. That's the point.

```
Session 1: Mistake → DB → Correction → Artifact
Session 2: Artifact loaded → No mistake
Session 3: New mistake → DBYC → Artifact
Session 4: Both artifacts loaded → Neither mistake
...
Session N: All artifacts loaded → Excellence
```

This only works if:
1. Artifacts persist across sessions (file-based, not memory)
2. Artifacts load automatically (hooks, system prompts)
3. Mistakes are encoded immediately (DB/DBN/DBNM/DBYC protocol)
4. Successes are encoded too (progress detection)

YesChef is a ratchet. It only moves forward. Every correction makes the system permanently better. Every success pattern compounds.

If you're making the same mistake twice, the system is broken. Fix it.
