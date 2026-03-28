# Utils Package

Shared utility modules for the Competitive Intelligence War Room.

## Logging Formatter

Provides WCAG-compliant colored logging with formal icon system.

### Features:
- ✅ WCAG-compliant output
- ✅ Formal icon system ([*], [+], [!], [.], [=], { }, etc.)
- ✅ High contrast colors for accessibility
- ✅ Mode-specific formatting (scheduler vs main)
- ✅ Optional timestamps
- ✅ Automatic filtering of verbose technical messages

### Usage:

```python
from utils.logging_formatter import setup_colored_logging

# Setup for scheduler
setup_colored_logging(show_timestamps=False, mode="scheduler")

# Setup for main MCP server
setup_colored_logging(show_timestamps=False, mode="main")
```

### Icon System:
- `++` - Action or event log
- `!!` - Ongoing action or process (auto-tracked for completion)
- `..` - Completed action that was ongoing
- `>>` - Calculated output or result
- `{value}` - Variable or value dumps (encloses actual value in curly braces)
- `$$` - Error or failure
- `??` - Warning or attention needed

### Examples:
- `{hourly}` - Variable dump showing hourly interval
- `{multi-threaded}` - Variable dump showing threading mode
- `{rate limiting}` - Variable dump showing rate limiting status
- `{monitoring}` - Variable dump showing number of industries
- `{cache}` - Variable dump showing cache information (no special icon)

### Smart Features:
- **Auto-completion tracking**: Ongoing actions (`!!`) are automatically tracked and marked as completed (`..`) when corresponding completion messages are detected
- **Logical grouping**: Cache and other data types use variable format instead of special icons
- **Consistent semantics**: Each icon has a clear, single purpose
