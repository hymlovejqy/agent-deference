import argparse
import os
import fcntl
import time
import subprocess as sp
from pool import loop
from batch import now
from scan import wd

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Send four prompts per new Doubao Work conversation"
    )
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--limit", type=int, default=1, choices=range(1, 25))
    args = parser.parse_args()
    if not args.live or not __debug__:
        parser.error("Live desktop actions require --live and Python without -O")
    os.umask(0o077)
    lock = (wd / "batch.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for attempt in range(7):
        try:
            loop(3, args.limit)
            break
        except sp.CalledProcessError as e:
            if e.returncode != 4:
                raise
            print(now(), "foreground changed, stopped before click", flush=True)
            time.sleep(1.4)
    else:
        raise RuntimeError("Focus unavailable")
