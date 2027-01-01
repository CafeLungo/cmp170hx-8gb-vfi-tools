"""Plan-file SHA gate, controller side.

The reviewed plan files and the bench copies must match byte for byte before a
boot spends a power cycle on a stale plan. Both sides are hashed here with one
hashlib implementation: the bench copies are pulled over ssh as a single tar
stream. ssh transport integrity means the bytes hashed are the bytes on the
bench, which proves the same property as hashing on the bench and comparing,
while keeping controller tooling out of a security gate: stock macOS has no
sha256sum, third-party builds vary in output format, and BSD wc left-pads its
count, which broke the string comparison this gate used to make.

The bench-side guard at burn exec time (cimp_burn.py, sha256sum -c, exit 73)
is separate and unchanged.

The three status strings are part of the documented contract (bootrun.sh exit
4, the hunter's stop messages, docs/walkthrough/RECOVERY.md and KNOWN_ISSUES.md
quote them verbatim): keep them byte-identical.
"""
import hashlib
import io
import os
import shlex
import subprocess
import sys
import tarfile

STATUS_LOCAL = "PLAN SHA FAILED (local hash): stop"
STATUS_BENCH = "PLAN SHA FAILED (bench hash): stop"
STATUS_MISMATCH = "PLAN SHA MISMATCH: stop"


def _unsafe_name(name):
    return (not name or name.startswith("-") or name.startswith("/")
            or ".." in name.split("/"))


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fetch(ssh_bin, host, plan_remote, names, timeout_s):
    """One ssh round trip: a tar stream of the bench copies. None when it cannot be fetched."""
    cmd = "cd %s && tar cf - %s" % (shlex.quote(plan_remote),
                                    " ".join(shlex.quote(n) for n in names))
    try:
        p = subprocess.run([ssh_bin, host, cmd], capture_output=True, timeout=timeout_s)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if p.returncode != 0:
        return None
    return p.stdout


def _hash_tar(blob, names):
    """{name: sha256} for the requested members of a tar stream; None when it cannot be read."""
    try:
        tf = tarfile.open(fileobj=io.BytesIO(blob), mode="r:")
    except tarfile.TarError:
        return None
    out = {}
    try:
        for m in tf.getmembers():
            if m.isfile() and m.name in names:
                out[m.name] = hashlib.sha256(tf.extractfile(m).read()).hexdigest()
    except (OSError, tarfile.TarError, AttributeError):
        return None
    finally:
        tf.close()
    return out


def verify_plan_files(plan_local, plan_files, ssh_host, plan_remote, *,
                      ssh_bin="ssh", timeout_s=120, card="", fetch=None):
    """True when every plan file exists on both sides and the bytes match.

    plan_files is word-split, the semantics the gate's unquoted sha256sum call
    always had. fetch(ssh_bin, host, plan_remote, names, timeout_s) returns tar
    bytes or None; injectable for tests. Returns (ok, lines): the caller prints
    the lines (bootrun.sh tees them into the run log).
    """
    fetch = fetch or _fetch
    names = plan_files.split()
    for n in names:
        if _unsafe_name(n):
            return False, ["plan sha: refusing unsafe plan file name %r" % n, STATUS_LOCAL]
    if not names:
        return False, ["plan sha: no plan files listed", STATUS_LOCAL]
    local = {}
    for n in names:
        try:
            local[n] = _sha256_file(os.path.join(plan_local, n))
        except OSError:
            return False, ["plan sha: cannot read %s in %s" % (n, plan_local), STATUS_LOCAL]
    blob = fetch(ssh_bin, ssh_host, plan_remote, names, timeout_s)
    if blob is None:
        return False, [STATUS_BENCH]
    members = _hash_tar(blob, names)
    if members is None:
        return False, ["plan sha: the bench tar stream could not be read", STATUS_BENCH]
    for n in names:
        if n not in members:
            return False, ["plan sha: the bench copy of %s is missing" % n, STATUS_BENCH]
    for n in names:
        if local[n] != members[n]:
            return False, ["plan sha: %s differs from the reviewed plan" % n, STATUS_MISMATCH]
    return True, ["PLAN SHA MATCH (%s)" % card if card else "PLAN SHA MATCH"]


def main(argv):
    if len(argv) < 4:
        print("usage: cimp_plansha.py PLAN_LOCAL PLAN_FILES SSH_HOST PLAN_REMOTE [CARD [SSH_BIN]]",
              file=sys.stderr)
        return 1
    plan_local, plan_files, ssh_host, plan_remote = argv[:4]
    card = argv[4] if len(argv) > 4 else ""
    ssh_bin = argv[5] if len(argv) > 5 else "ssh"
    ok, lines = verify_plan_files(plan_local, plan_files, ssh_host, plan_remote,
                                  ssh_bin=ssh_bin, card=card)
    for ln in lines:
        print(ln)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))