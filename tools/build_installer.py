"""Build the single-file Raspberry Pi installer from release sources."""
import ast
import gzip
import hashlib
import io
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "IC-7300_DYE_Controller.run"
HEADER = r'''#!/bin/bash
set -euo pipefail
umask 077
case "${1:-}" in
  --help|-h)
    echo "IC-7300 DYE Controller VERSION_TAG"
    echo "sudo bash IC-7300_DYE_Controller.run [--headless|--update|--rollback]"
    echo "bash IC-7300_DYE_Controller.run --verify"
    exit 0 ;;
  ""|--verify|--headless|--update|--rollback) ;;
  *) echo "Invalid option. Use --help." >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { echo "Invalid options." >&2; exit 2; }
workspace=$(mktemp -d)
trap 'rm -rf -- "$workspace"' EXIT
start=$(awk '/^__IC7300_PAYLOAD__$/ {print NR+1; exit}' "$0")
[ -n "$start" ] || { echo "Payload missing" >&2; exit 1; }
tail -n +"$start" "$0" > "$workspace/payload.tar.gz"
expected=PAYLOAD_HASH
actual=$(sha256sum "$workspace/payload.tar.gz" | cut -d' ' -f1)
[ "$actual" = "$expected" ] || { echo "SHA-256 verification failed." >&2; exit 1; }
tar -xzf "$workspace/payload.tar.gz" -C "$workspace"
bash -n "$workspace/install.sh"
python3 - "$workspace" <<'PY'
import ast,sys
from pathlib import Path
root=Path(sys.argv[1])
for p in [*root.joinpath("app").glob("*.py"), root/"system/ic7300-update-files", root/"system/ic7300-authorize-update"]:
    ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
PY
if [ "${1:-}" = --verify ]; then
    echo "Package verified. Payload SHA-256: $actual"
    exit 0
fi
bash "$workspace/install.sh" "$@"
exit 0
__IC7300_PAYLOAD__
'''


def build():
    tree = ast.parse((ROOT / "app/ic7300_updates.py").read_text(encoding="utf-8"))
    version = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "VERSION" for target in n.targets))
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid version")
    files = sorted((ROOT / "app").glob("*.py")) + [ROOT / "app/FT8-geografia.zip"]
    files += [ROOT / "app" / name for name in (
        "ic7300_deepcw_narrow.onnx", "ic7300_deepcw_narrow.onnx.json", "ic7300_deepcw_LICENSE.txt")]
    files += [ROOT / "bin" / name for name in ("ic7300-ft8-preview", "ic7300-js8-rx", "msk144decoder")]
    files += [ROOT / "lib/ic7300-js8" / name for name in ("js8", "pack-tx", "unpack-multi")]
    files += [ROOT / "system" / name for name in ("ic7300-connect-client", "ic7300-display-boot", "ic7300-display-profile.service", "ic7300-update-files", "ic7300-authorize-update")]
    files += [ROOT / "install.sh", ROOT / "README.txt", ROOT / "LICENSE", ROOT / "THIRD_PARTY_NOTICES.md"]
    files += sorted((ROOT / "licenses").glob("*.txt"))
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for path in sorted(files):
                name = path.relative_to(ROOT).as_posix()
                contents = path.read_bytes()
                executable = name.startswith(("bin/", "lib/")) or name in ("install.sh", "system/ic7300-update-files", "system/ic7300-authorize-update", "system/ic7300-connect-client", "system/ic7300-display-boot")
                if path.suffix in (".py", ".sh", ".service", ".txt") or name in ("system/ic7300-update-files", "system/ic7300-authorize-update", "system/ic7300-connect-client", "system/ic7300-display-boot", "bin/ic7300-js8-rx"):
                    contents = contents.replace(b"\r\n", b"\n")
                if path.suffix == ".py" or name in ("system/ic7300-update-files", "system/ic7300-authorize-update"):
                    ast.parse(contents, filename=name)
                info = tarfile.TarInfo(name)
                info.size = len(contents)
                info.mode = 0o755 if executable else 0o644
                archive.addfile(info, io.BytesIO(contents))
    payload = buffer.getvalue()
    digest = hashlib.sha256(payload).hexdigest()
    header = HEADER.replace("VERSION_TAG", "V" + version).replace("PAYLOAD_HASH", digest)
    data = header.encode() + payload
    OUTPUT.write_bytes(data)
    result = hashlib.sha256(data).hexdigest()
    for path in (ROOT / "docs/INSTALLAZIONE.md", ROOT / "docs/INSTALLATION.md"):
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"(?m)^[0-9a-f]{64}$", result, text), encoding="utf-8")
    print(f"Version {version}; payload {digest}; installer {result}; {len(data)} bytes")


if __name__ == "__main__":
    build()
