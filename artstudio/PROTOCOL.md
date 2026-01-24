# Art Studio Protocol

**Building:** Art Studio
**Purpose:** Beautiful diagrams for Paradise City
**Status:** Active
**Last Updated:** 2026-01-23

---

## The Metaphor

Art Studio is the atelier where Paradise City’s architecture and flows become clear, readable diagrams. It produces **Mermaid** (for GitHub, Notion, docs) and **enhanced ASCII** for terminals and plain-text contexts.

---

## Capabilities

- **Predefined diagrams:** `city-map`, `self-improvement`, `port-routing`, `building-connections`
- **Formats:** Mermaid (flowchart) and ASCII
- **CLI:** `python -m artstudio <diagram> --format mermaid|ascii [--fence] [-o path]`
- **API:** `artstudio.render()` and direct use of `artstudio.diagrams` generators
- **Museum integration:** Cartographers can call Art Studio for “beautiful” output when generating maps for docs

---

## Commands

```bash
python -m artstudio city-map --format mermaid
python -m artstudio city-map --format mermaid --fence -o docs/city-map.md
python -m artstudio self-improvement --format ascii
python -m artstudio port-routing --format mermaid
python -m artstudio building-connections --format mermaid
```

---

## Integration

- **Museum / Cartographers:** Can use `artstudio.render()` or diagram generators when producing artifacts for README, INTEGRATION_GUIDE, or Museum archives.
- **Docs:** README and INTEGRATION_GUIDE use Art Studio–generated Mermaid where appropriate.

---

## Directory Layout

```
artstudio/
├── __init__.py
├── diagrams.py    # Mermaid + ASCII generators
├── renderer.py    # CLI + render()
└── PROTOCOL.md
```

---

## Known Issues

- None

## Future Enhancements

- Custom diagram specs via config
- SVG export (Mermaid → SVG)
- Art Studio cartographer for Museum
