#!/usr/bin/env python3
"""Print the GPU assigned to this Colab VM, then exit (colab run destroys the VM)."""
from __future__ import annotations

import argparse
import subprocess


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    res = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    print(res.stdout.strip(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
