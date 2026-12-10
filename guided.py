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
    print("Never paste credentials into chat. Use --connect in a private terminal.")


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=["codex", "claude"])
    parser.add_argument("--dry-run", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--connect",action="store_true",help="Private interactive setup and optional test")
    mode.add_argument("--doctor",action="store_true",help="Read-only checks of an existing installation")
    mode.add_argument("--upgrade",action="store_true",help="Back up and update an unmodified prior release")
    parser.add_argument("--transport",choices=["oauth","rest"])
    parser.add_argument("--config",type=Path)
    parser.add_argument("--skills-dir",type=Path)
    args = parser.parse_args()
    if args.dry_run and (args.connect or args.doctor):
        parser.error("Separate preview from connection checks")
    root = ".agents" if args.client == "codex" else ".claude"
    parent = args.skills_dir or Path.home() / root / "skills"
    if args.doctor and not (parent / NAME).is_dir():
        raise SystemExit("Missing installation. Run --connect.")
    if args.upgrade:
        from install import upgrade
        upgrade(parent,args.dry_run)
    else:
        setup(args.client, parent, args.dry_run)
    if args.connect or args.doctor:
        sys.path.insert(0,str(Path(__file__).resolve().parent / "skills" / NAME / "scripts"))
        import connect
        connect.run(args.client,args.config or connect.HOME/"bridge.json",args.doctor,args.transport)
