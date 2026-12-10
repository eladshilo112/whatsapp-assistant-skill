"""Install only the reviewed skill files. No account or credential changes."""
from pathlib import Path
import argparse
import hashlib
import uuid
import shutil
import sys

FILES = ("SKILL.md", "scripts/assistant.py", "scripts/bridge.py", "scripts/kapso_transport.py", "scripts/connect.py")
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


# Hashes of the four prior public releases, normalized only for Git line endings.
PREVIOUS = [
    {
        "SKILL.md": "4903cbf7cf951f81512bcce4ed5c8ba80f4a931d32a588a13a0a974efef3b99f",
        "scripts/assistant.py": "175b2337c1a4acacf9eddefd69a3972f3c284c447f5be88b2fb8c3f8d481460a",
        "scripts/bridge.py": "bec7f33733cc5d7016928c009d12bbe04cc74e6e24b543fe46f2989bf74b35dd",
        "scripts/kapso_transport.py": "98933086cb9b1d0c95e9ae59fd8132599f3e2e3154f704e5e21ba3f384ff6d5f"
    },
    {
        "SKILL.md": "4903cbf7cf951f81512bcce4ed5c8ba80f4a931d32a588a13a0a974efef3b99f",
        "scripts/assistant.py": "175b2337c1a4acacf9eddefd69a3972f3c284c447f5be88b2fb8c3f8d481460a",
        "scripts/bridge.py": "d2ecc6b13ab8d512ce9ff1e1ec993c168e00e35aabd81c0ce5adcfd028f39029",
        "scripts/kapso_transport.py": "91767d3c16aa4c1e1aaa2eca763b3da6211ff3abaac3579d1486267b5e31357d"
    },
    {
        "SKILL.md": "60dbbb110d679f33be94223c1145249f8c744c15978530d21d459a86720c1c77",
        "scripts/assistant.py": "175b2337c1a4acacf9eddefd69a3972f3c284c447f5be88b2fb8c3f8d481460a"
    },
    {
        "SKILL.md": "60dbbb110d679f33be94223c1145249f8c744c15978530d21d459a86720c1c77",
        "scripts/assistant.py": "175b2337c1a4acacf9eddefd69a3972f3c284c447f5be88b2fb8c3f8d481460a"
    }
]


def upgrade(parent, preview=False):
    dest = parent.expanduser() / NAME
    if not dest.exists():
        return install(parent, preview)
    if dest.is_symlink() or not dest.is_dir() or dest.resolve()!=parent.expanduser().resolve()/NAME:
        raise SystemExit("Unexpected destination, no changes.")
    files = {}
    for item in dest.rglob("*"):
        if item.is_symlink() or item.resolve()!=dest.resolve()/item.relative_to(dest):
            raise SystemExit("Linked content. Inspect the installation.")
        if item.is_file():
            files[item.relative_to(dest).as_posix()] = item.read_bytes()
    source=Path(__file__).resolve().parent/"skills"/NAME
    if files=={k:(source/k).read_bytes() for k in FILES}:
        print("Already current.")
        return
    normalized={k:hashlib.sha256(v.replace(b"\r\n",b"\n")).hexdigest() for k,v in files.items()}
    if normalized not in PREVIOUS:
        raise SystemExit("Customized or unknown installation. Preserved unchanged.")
    token=uuid.uuid4().hex
    backup=dest.parent.parent/(".whatsapp-backup-"+token)
    print("Prior release found. Backup:",backup)
    if preview:
        return
    stage=dest.parent.parent/(".whatsapp-stage-"+token)
    install(stage,False)
    dest.rename(backup)
    try:
        if any((backup/k).read_bytes()!=data for k,data in files.items()):
            raise SystemExit("Prior release changed during update.")
        (stage/NAME).rename(dest)
    except BaseException:
        if not dest.exists():
            backup.rename(dest)
        raise
    stage.rmdir()
    print("Updated. Keep the backup outside the skills directory.")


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
