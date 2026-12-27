"""Optional ONNX CPU runtime for DeepCW. Run as the panel user, never as root."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile
import time
from urllib.request import urlopen

# Debian 13 (trixie/main, armhf). Pin both length and SHA-256 from the
# Packages index. Never resolve a newer package or run maintainer scripts.
BASE = "https://deb.debian.org/debian/"
PACKAGES = (
    ("pool/main/a/abseil/libabsl20240722_20240722.0-4_armhf.deb", 457808,
     "2e811d146ecb5b936f7ee08401705aaf2a6a8daba226f945dd37513bf35badc7"),
    ("pool/main/c/cpuinfo/libcpuinfo0_0.0~git20250327.39ea79a-1_armhf.deb", 26204,
     "638461b4446cfcf04e492765e66ff5e5045ae1fbba3b7d86734d15b948de548c"),
    ("pool/main/f/flatbuffers/python3-flatbuffers_23.5.26+dfsg-4_all.deb", 31676,
     "125e908986052e960fbdcedf66560f34ad27ec83bd0f011433f52c06f46a6afc"),
    ("pool/main/o/onnx/libonnx1t64_1.17.0-3+b1_armhf.deb", 1128456,
     "b9defa4662a908eba24fe9a96c6d4ae6ea93e5c6ed08f4ab4f908f7e0e68ab15"),
    ("pool/main/o/onnxruntime/libonnxruntime1.21_1.21.0+dfsg-1_armhf.deb", 3513052,
     "944d80021062bb87130ee0b42b54503701199a4a03f3eee83b222b3318be4a0c"),
    ("pool/main/o/onnxruntime/python3-onnxruntime_1.21.0+dfsg-1_armhf.deb", 4259792,
     "9a0fb691ef597990174cd47abb67116c4d602f7447e7e738b1a2b74ab0ae81db"),
    ("pool/main/p/protobuf/libprotobuf32t64_3.21.12-11+deb13u1_armhf.deb", 870904,
     "a84fde4c5aa651e50e9f2ac1801502f523f7d881704b7b67a175ede8f4659597"),
    ("pool/main/p/protobuf/python3-protobuf_3.21.12-11+deb13u1_armhf.deb", 238992,
     "1a17128837b0852750aa6bb60c8eedfd949b96f11c7e4d8e1f82dfabfdbbcfff"),
    ("pool/main/p/pthreadpool/libpthreadpool0_0.0~git20240616.560c60d-1_armhf.deb", 22112,
     "af9c10de4ed05fc75bbe698ff939e22de3921a86c27b0d66971762769aa14ecb"),
    ("pool/main/p/python-packaging/python3-packaging_25.0-1_all.deb", 56568,
     "d70c8469f6e9c6105e1ebcd3ebdc963f11dadbeddd89d2d1a2a3cb1c97d2ecbc"),
    ("pool/main/r/re2/libre2-11_20240702-3+b1_armhf.deb", 140324,
     "18c66135082b1fdc3040948786c2ae7f824cb827656ca05bb4049ee82ba51a58"),
    ("pool/main/x/xnnpack/libxnnpack0.20241108_0.0~git20241108.4ea82e5-2_armhf.deb", 375784,
     "e60ff37e5ed339c4fb70118a7c64a62cadba6ef852e85e3ef076f03dd87a84f7"),
)
PRIVATE = "deepcw-runtime-1.21-armhf"
LEGACY = "deepcw-runtime"


def worker_env(runtime=None):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP")
           if k in os.environ}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMEXPR_NUM_THREADS="1", PYTHONNOUSERSITE="1")
    if runtime is not None:
        env.update(LD_LIBRARY_PATH=str(runtime / "usr/lib/arm-linux-gnueabihf"),
                   PYTHONPATH=str(runtime / "usr/lib/python3/dist-packages"))
    return env


def works(runtime):
    # A missing shared object or an incompatible CPU must not crash the panel.
    try:
        probe = subprocess.run(
            [sys.executable, "-B", "-s", "-c",
             "import numpy, onnxruntime as rt; "
             "assert 'CPUExecutionProvider' in rt.get_available_providers()"],
            cwd="/", env=worker_env(runtime), timeout=15, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return probe.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def supported():
    return (sys.version_info[:2] == (3, 13)
            and sysconfig.get_config_var("MULTIARCH") == "arm-linux-gnueabihf"
            and sys.platform == "linux"
            and 'VERSION_CODENAME=trixie' in Path("/etc/os-release").read_text().splitlines())


def fetch(package, dest, deadline):
    path, size, expected = package
    digest = hashlib.sha256()
    remaining = size
    with urlopen(BASE + path, timeout=10) as response, dest.open("xb") as stream:
        if not response.geturl().startswith("https://"):
            raise ValueError("DeepCW requires HTTPS")
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError("DeepCW download timed out")
            chunk = response.read(min(65536, remaining + 1))
            if not chunk:
                break
            remaining -= len(chunk)
            if remaining < 0:
                raise ValueError("Oversized DeepCW package")
            digest.update(chunk)
            stream.write(chunk)
    if remaining or digest.hexdigest() != expected:
        raise ValueError("Invalid DeepCW package")


def install_private(parent):
    target = parent / PRIVATE
    deadline = time.monotonic() + 90
    with tempfile.TemporaryDirectory(dir=parent, prefix=".deepcw-") as tmp:
        stage = Path(tmp) / "runtime"
        stage.mkdir(mode=0o700)
        archive = Path(tmp) / "package.deb"
        for package in PACKAGES:
            fetch(package, archive, deadline)
            subprocess.run(["/usr/bin/dpkg-deb", "--extract", str(archive), str(stage)],
                           check=True, timeout=15, stdin=subprocess.DEVNULL)
            archive.unlink()
        if not works(stage):
            raise RuntimeError("Private ONNX CPU runtime failed validation")
        # A previous, unusable copy is kept for diagnosis. Never touch LEGACY.
        previous = None
        if target.exists() or target.is_symlink():
            previous = parent / (PRIVATE + ".old-" + str(time.time_ns()))
            target.rename(previous)
        try:
            stage.rename(target)
        except OSError:
            if previous is not None:
                previous.rename(target)
            raise
    return target


def prepare():
    """Return a verified private path, or None for a working system runtime."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        raise PermissionError("Run as the controller account")
    parent = Path.home() / ".local/share/ic7300"
    for candidate in (parent / PRIVATE, parent / LEGACY):
        if candidate.is_dir() and works(candidate):
            return candidate
    if works(None):
        return None
    if not supported():
        raise RuntimeError("Automatic ONNX installation requires Trixie armhf and Python 3.13")
    import fcntl
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (parent / ".deepcw-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        target = parent / PRIVATE
        if target.is_dir() and works(target):
            return target
        return install_private(parent)


if __name__ == "__main__":
    try:
        path = prepare()
        print("AI CW · ONNX Runtime OK", path or "(system)")
    except Exception as exc:
        print("AI CW · ONNX Runtime unavailable", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
