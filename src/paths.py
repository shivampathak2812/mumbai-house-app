"""Where the project keeps its files. Every other file asks here, so a folder is renamed in one place only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REPORTS = ROOT / "reports"
SECRETS = ROOT / ".streamlit" / "secrets.toml"
