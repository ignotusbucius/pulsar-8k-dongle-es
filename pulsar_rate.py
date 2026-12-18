#!/usr/bin/env -S python3 -I -u
"""Measure how many mouse reports per second arrive through the Pulsar dongle.

Usage: pulsar-rate [seconds]     (default 20; move the mouse in circles while it runs)
A healthy link shows roughly the mouse's polling rate (e.g. ~1000/s at 1000 Hz).
"""
import collections, glob, os, select, statistics, sys, time

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 20


def node():
    for s in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        d = os.path.realpath(s + "/device")
        try:
            if "0003:00003710:" in open(d + "/uevent").read().upper() and \
                    int(open(d + "/../bInterfaceNumber").read(), 16) == 0:
                return "/dev/" + os.path.basename(s)
        except OSError:
            pass


n = node()
if not n:
    sys.exit("dongle (3710:xxxx) not found")
fd = os.open(n, os.O_RDONLY)
print(f"listening on {n} for {secs} s — move the mouse now")
t0 = time.monotonic(); per = collections.Counter(); gaps = []; last = None
while (now := time.monotonic()) - t0 < secs:
    if select.select([fd], [], [], 0.2)[0]:
        os.read(fd, 64)
        t = time.monotonic()
        per[int(t - t0)] += 1
        if last is not None and t - last < 0.2:
            gaps.append(t - last)
        last = t
print("reports/s:", " ".join(str(per.get(i, 0)) for i in range(secs)))
if gaps:
    print(f"best second: {max(per.values())} reports   median gap: {statistics.median(gaps) * 1000:.2f} ms")
    verdict = "GOOD" if max(per.values()) > 400 else "still throttled"
    print("link looks:", verdict)
else:
    print("no movement seen")
