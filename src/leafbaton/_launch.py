"""Entry point written into agent configs. Run with `python -I` so nothing in the current
directory (a project being worked on) can shadow this package."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from leafbaton.cli import main  # noqa: E402

raise SystemExit(main())
