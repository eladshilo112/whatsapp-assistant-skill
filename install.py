"""Install only the reviewed skill files. No account or credential changes."""
from pathlib import Path
import argparse
import shutil
import sys

FILES = ("SKILL.md", "scripts/assistant.py", "scripts/bridge.py", "scripts/kapso_transport.py")
NAME = "whatsapp-assistant"


def install(parent, preview):
    source = Path(__file__).resolve().parent / "skills" / NAME
    dest = parent.expanduser() / NAME
    if dest.exists() or dest.is_symlink():
        raise SystemExit("Already present. Inspect your existing installation first.")
    for name in FILES:
        if not (source / name).is_file() or (source / name).resolve() != source / name:
            raise SystemExit("Missing or linked source file: " + name)
    print("Preview:" if preview else "Installing:", dest)
    if preview:
        return
    dest.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        output = dest / name
        output.parent.mkdir(exist_ok=True)
        with (source / name).open("rb") as src, output.open("xb") as out:
            shutil.copyfileobj(src, out)
        if output.read_bytes() != (source / name).read_bytes():
            raise SystemExit("Verification failed: " + name)
    print("Verified. Restart the client. Account connection is a separate step.")


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["codex", "claude"])
    parser.add_argument("--skills-dir", type=Path, help="Override the parent skills directory")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = ".agents" if args.client == "codex" else ".claude"
    install(args.skills_dir or Path.home() / root / "skills", args.dry_run)
