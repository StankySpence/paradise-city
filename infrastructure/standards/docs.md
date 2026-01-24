# Paradise City - Documentation Standards

**Purpose:** Consistent documentation across all buildings  
**Last Updated:** 2026-01-23

---

## PROTOCOL.md Requirements

Every building must have a `PROTOCOL.md` with:

### Required Sections

1. **Header**
   - Building name
   - Purpose
   - Status: `Active` or `Draft`
   - Last Updated: date
   - Completion: percentage

2. **The Metaphor**
   - Brief explanation of the building's role

3. **Workflow**
   - ASCII diagram or list of stages
   - Stage descriptions

4. **Directory Structure**
   - Runtime directories (under `~/.autonomous/paradise-city/`)
   - Purpose of each directory

5. **Capabilities**
   - List of implemented features
   - Key files and classes

6. **Integration Points**
   - Which buildings send/receive from this building
   - Data flows

7. **Known Issues**
   - Current limitations or bugs
   - Or "None" if none

8. **Future Enhancements**
   - Planned improvements
   - Or "None" if complete

---

## Code Documentation

### Docstrings
- **Public classes/functions:** Required
- **Private helpers:** Recommended
- **Format:** Google-style (see `code.md`)

### README Files
- Building-level READMEs optional
- Root README required
- Include: quick start, architecture overview, commands

---

## API Documentation

### CLI Commands
- Document in PROTOCOL.md
- Include examples
- Show all subcommands

### Python APIs
- Docstrings are primary documentation
- Include usage examples in docstrings
- Type hints serve as inline documentation

---

## Architecture Documentation

### Museum Maps
- Building maps via Cartographer pattern
- City-wide maps via Museum Guide
- Flow diagrams for workflows

### Decision Records
- Control Tower decisions in `decisions/`
- Format: Markdown with context, decision, rationale

---

## Documentation Maintenance

- Update PROTOCOL.md when adding features
- Update CLAUDE.md when adding commands
- Update INTEGRATION_GUIDE.md when adding integrations
- Keep examples current

---

**Reference:** See `infrastructure/standards/code.md` for code style and `infrastructure/standards/comms.md` for communication patterns.
