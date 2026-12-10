"""Verified local setup. Live OAuth and delivery stay in the guided session."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from install import FILES, NAME, install


def setup(client, parent, preview):
    dest = parent.expanduser() / NAME
    source = Path(__file__).resolve().parent / "skills" / NAME
    if dest.exists() or dest.is_symlink():
        if dest.is_symlink() or not dest.is_dir():
            raise SystemExit("Unexpected destination. Inspect it first.")
        for name in FILES:
            path = dest / name
            if (not path.is_file() or path.resolve() != dest.resolve() / name
                    or path.read_bytes() != (source / name).read_bytes()):
                raise SystemExit("Existing installation differs. No changes made.")
        print("Matching skill found:", dest)
    else:
        install(parent, preview)
    if preview:
        return
    result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8",
                             str(dest / "scripts/assistant.py"), "check"],
                            check=True, capture_output=True, encoding="utf8")
    report = json.loads(result.stdout)
    print(json.dumps({"client": client, "local": "verified", "sqlite": report["sqlite"],
                      "cli_on_path": report["cli_on_path"][client], "live": "unverified"}))
    print("Continue with START.md step 3. Never paste credentials into chat.")


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["codex", "claude"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = ".agents" if args.client == "codex" else ".claude"
    setup(args.client, Path.home() / root / "skills", args.dry_run)
