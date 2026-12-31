# RalzOptimizer Project Rules

## Tech Stack
- **Language:** Python 3.11+
- **UI Framework:** PySide6 (Qt for Python)
- **Styling:** Custom QSS (Windows 11 Dark Theme / Fluent Design)
- **Backend:** PowerShell / CMD wrappers via `subprocess`

## Development Rules & Safety
- **STRICT SECURITY:** The agent is PROHIBITED from executing actual optimization scripts, registry modifications (`regedit`), system file deletions, or service changes directly on the host machine.
- **Dry-Run Mode:** Every optimization function MUST have a `dry_run` parameter (default: `True`). In this mode, the app only logs what *would* happen without executing the actual command.
- **State Preservation:** Every modification must include a mechanism to save the "Current State" before application. Users must be able to revert changes with a single click.
- **System Integrity:** Never touch critical system components (Windows Update, Microsoft Store, Defender, Audio drivers, Network stack).

## Architecture Philosophy
- **Safety First:** Only include reversible optimizations (DNS cache, power plans, safe temp cleanup, non-critical telemetry).
- **User Experience:** UI must be visually stunning. Use cards, smooth switches, and clear indicators.
- **Restore Points:** Include a mandatory "Create System Restore Point" step before performing high-impact (but still safe) operations.

## Development Workflow
1. Define the logic in `src/core/`.
2. Implement the UI component in `src/ui/`.
3. Verify the "Dry-Run" output in logs before moving to any real implementation.
4. All shell commands must be validated against a whitelist.
