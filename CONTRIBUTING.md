# Contributing to Paradise City

Thank you for your interest in contributing to Paradise City!

## Getting Started

1. **Clone the repository**
   ```bash
   git clone https://github.com/idirectships/paradise-city.git
   cd paradise-city
   ```

2. **Set up the development environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

3. **Run tests to verify setup**
   ```bash
   pytest museum/tests streetsweeper/tests controltower/tests -v
   ```

## Project Structure

Paradise City is organized into 5 Annexes:

- **Command Annex**: Control Tower (decisions, directives, planning)
- **Port Annex**: Port, Customs, Immigration, Embassy (LLM interface)
- **Factory Annex**: Factory, R&D (task execution, research)
- **QA Annex**: Test Track, Repair Shop (testing, debugging)
- **Commons Annex**: Postal, Memory, Museum, Infrastructure, Locksmith, Street Sweeper

## Development Workflow

### 1. Create a branch

```bash
git checkout -b feature/your-feature-name
```

### 2. Make changes

- Follow existing code patterns
- Add tests for new functionality
- Update relevant PROTOCOL.md files

### 3. Run tests

```bash
# Run all tests
pytest -v

# Run specific building tests
pytest museum/tests -v

# Run Street Sweeper health check
python -m streetsweeper sweep quick
```

### 4. Submit a Pull Request

- Write a clear PR description
- Reference any related issues
- Ensure all tests pass

## Code Style

- **Python**: Follow PEP 8, use type hints
- **Rust** (Locksmith): Follow standard Rust conventions
- **Imports**: Use absolute imports from building root
- **Documentation**: Docstrings for all public functions

## Building Conventions

### PROTOCOL.md

Each building should have a `PROTOCOL.md` file documenting:
- Purpose and responsibilities
- Key entry points
- Integration patterns
- Current status

### CHARTER.md

Buildings with agent capabilities should have a `CHARTER.md` defining:
- Identity and relationship to humans
- Core behaviors with priorities
- Leverage patterns
- Output standards
- Failure modes to avoid

## Testing

### Unit Tests

Place in `<building>/tests/` directory.

### Functional Tests

Place in `testtrack/functional_tests/` for cross-building tests.

### Health Checks

Add to `streetsweeper/checks/` for system health monitoring.

## Swarm Profiles

For parallel execution tasks, create swarm profiles in `immigration/swarm_profiles/`:

```json
{
  "name": "PROFILE_NAME",
  "description": "What this swarm does",
  "waves": [
    {
      "name": "wave-1",
      "parallel": true,
      "agents": [...]
    }
  ],
  "validation_commands": [...]
}
```

## Questions?

- Check existing PROTOCOL.md files for patterns
- Look at `INTEGRATION_GUIDE.md` for building interactions
- Review `SECURITY.md` for security requirements

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
