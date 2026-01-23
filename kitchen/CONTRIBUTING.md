# Contributing

## The Protocol is Simple

YesChef has four correction commands: DB, DBN, DBNM, DBYC. That's it. Don't overcomplicate it.

If you're thinking "what if we added another tier" - no. Stop. The protocol is minimal by design. Four correction levels, one confirmation, one iteration. Done.

## What We Accept

- Bug fixes to `metrics/`
- Platform implementations (Cursor, Windsurf, VS Code, Aider, etc.)
- Example session transcripts showing the protocol in action
- Documentation improvements that don't add complexity

## What We Don't Accept

- Additional command tiers (DB, DBN, DBNM, DBYC are enough)
- "Smart" detection systems (progress is the only signal - stop overthinking it)
- Integrations that require training or fine-tuning
- Positive reinforcement mechanisms (that's not what this is)
- Anything that makes the protocol harder to explain in 30 seconds

## How to Contribute

1. Fork the repo
2. Create a branch: `git checkout -b feature/cursor-implementation`
3. Make changes
4. Test with your AI assistant
5. Submit PR with example of the protocol working

No issues for discussion. Code or don't. This is a kitchen, not a committee.

## Platform Implementations

Want to add YesChef support for a new platform? Do it.

Update README.md with setup instructions under "Platform Setup."

If the platform needs a different file format, add a note. But `yeschef.md` should work for most things - it's just markdown.

The implementation must:
- Respond "Yes Chef!" to DB, DBN, DBNM, and DBYC
- Create artifacts on correction (or document how users should)
- Track dissonance (optional but recommended)

## Code Style

For `metrics/` and any automation:
- Python 3.10+
- Type hints required
- No dependencies unless absolutely necessary
- Must work offline

## Questions?

Read the docs first. Then open an issue. Keep it concise.
