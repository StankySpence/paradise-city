# Paradise City - Code Standards

**Purpose:** Consistent code style and patterns across all buildings  
**Last Updated:** 2026-01-23

---

## Python Standards

### Type Hints
- **Required** for all function parameters and return types
- Use `typing` module types: `Optional`, `List`, `Dict`, `Union`, etc.
- Use `dataclasses` for structured data
- Example:
```python
from typing import Optional, List, Dict
from dataclasses import dataclass

@dataclass
class WorkItem:
    id: str
    building: str
    status: str

def process_item(item: WorkItem) -> Optional[str]:
    """Process a work item and return result."""
    pass
```

### Code Organization
- One class per file (or related classes)
- Public API at module level
- Private helpers prefixed with `_`
- Constants in `UPPER_CASE`

### Error Handling
- Use exceptions for error conditions
- Provide clear error messages
- Log errors with context
- Example:
```python
try:
    result = risky_operation()
except SpecificError as e:
    logger.error(f"Operation failed: {e}", extra={"context": {...}})
    raise
```

### Testing
- Unit tests for all public methods
- Use `pytest` for testing
- Test files: `tests/test_*.py`
- Aim for >80% coverage on critical paths

### Documentation
- Docstrings for all public classes and functions
- Use Google-style docstrings:
```python
def example_function(param: str) -> int:
    """Brief description.
    
    Longer description if needed.
    
    Args:
        param: Description of parameter
        
    Returns:
        Description of return value
        
    Raises:
        ValueError: When param is invalid
    """
    pass
```

---

## Rust Standards (Locksmith)

### Error Handling
- Use `Result<T, E>` for fallible operations
- Custom error types with `thiserror` or `anyhow`
- Example:
```rust
use anyhow::Result;

fn operation() -> Result<String> {
    // ...
    Ok(result)
}
```

### Code Organization
- Modules in `src/` directory
- Public API in `lib.rs`
- Unit tests in same file with `#[cfg(test)]`
- Integration tests in `tests/`

### Documentation
- Doc comments with `///` for public items
- Example:
```rust
/// Processes a credential request.
///
/// # Arguments
/// * `provider` - The credential provider name
///
/// # Returns
/// The credential value or an error
pub fn get_credential(provider: &str) -> Result<String> {
    // ...
}
```

---

## Code Review Checklist

- [ ] Type hints present
- [ ] Docstrings for public APIs
- [ ] Error handling appropriate
- [ ] Tests added/updated
- [ ] No hardcoded secrets
- [ ] Follows building's patterns
- [ ] Integration points documented

---

**Reference:** See `infrastructure/standards/docs.md` for documentation standards and `infrastructure/standards/comms.md` for communication patterns.
