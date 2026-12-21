#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check, apply or revert the Myron thermal HAL, RKPD, camera and SystemUI changes."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
PROJECTS = (
    ("hardware/qcom-caf/thermal", "thermal/myron-calibrated-skin.patch", {
        "thermalConfig.cpp": {
            # The second pair retains the Nezha profile in a shared checkout.
            "e8a6249fd8e7ec8aad04cafcb0d94cb1e65a667a": "b187e1c58ed3577391bc241ada6ecadea0dd38a0",
            "7ec0cb259b894d9f3e94b1a37e640da91909be52": "1be25753651b0e1cdfa13b428425190c9e612975",
        },
        "thermalCommon.cpp": {"2401e7a169dc79ab04e010f09c71851b4247c2e7": "411745766d9e224d65c376cfe7ff99cd12fc4877"},
        "thermalUtilsNetlink.cpp": {"2b4be75a1b4c368d752ff9925223d7124258483b": "9e796607c2f09ab91fa53d0cf154a0a3f6e049f8"},
    }),
    ("packages/modules/RemoteKeyProvisioning",
     "RemoteKeyProvisioning/0001-rkpd-bound-myron-widevine-network-attempt.patch", {
        "app/src/com/android/rkpdapp/provisioner/WidevineProvisioner.java": {
            "06821a12e1a14d1682ee92e29f33a8f72e038a07": "11ca08b56868c91e5933f2cf994d54581958a847",
        },
    }),
    ("frameworks/base", "frameworks-base/0001-myron-camera-streaming.patch", {
        "services/core/java/com/android/server/camera/CameraServiceProxy.java": {
            "7850d3e32f48b726c4e49b6eb13987bf2916ff20": "890a0281ff46a64a0d16c63b2717d0a5b0cac14e",
        },
    }),
    ("frameworks/base", "frameworks-base/0002-myron-keyguard-charge.patch", {
        "packages/SystemUI/src/com/android/systemui/statusbar/KeyguardIndicationController.java": {
            "b6f7769d497711ff76e2d06361092fd3fc99b078": "49dc364ee6aa9d91b7fc21c49edd9b5639e8e1d2",
        },
    }),
)


def blob(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Expected a regular file at {path}")
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def plan(top, revert):
    pending = []
    for project, patch, files in PROJECTS:
        directory = top / project
        src, dst = {}, {}
        for name, pairs in files.items():
            path = directory / name
            before = blob(path)
            table = {v: k for k, v in pairs.items()} if revert else pairs
            if before in table:
                src[path], dst[path] = before, table[before]
            elif before not in table.values():
                raise RuntimeError(f"Unrecognized {path} ({before}). Review local edits and platform revision.")
        if not src:
            print(project, "already at target")
            continue
        if len(src) != len(files):
            raise RuntimeError(f"Partial patch in {directory}")
        cmd = ["git", "-c", "core.autocrlf=false", "-C", str(directory), "apply", "--whitespace=error"]
        if revert:
            cmd.append("--reverse")
        subprocess.run(cmd + ["--check", str(HERE / patch)], check=True)
        print(project, "ready to revert" if revert else "ready to apply")
        pending.append((cmd + [str(HERE / patch)], src, dst))
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=Path, default=Path.cwd(), help="Android source root")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true")
    group.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    pending = plan(args.top.resolve(), args.revert)
    if not args.apply and not args.revert:
        return
    for cmd, src, dst in pending:
        if any(blob(p) != h for p, h in src.items()):
            raise RuntimeError("Source changed during preflight")
        subprocess.run(cmd, check=True)
        for p, h in dst.items():
            if blob(p) != h:
                raise RuntimeError(f"Result mismatch at {p}")
            print("Verified", p.name, h)


if __name__ == "__main__":
    main()
