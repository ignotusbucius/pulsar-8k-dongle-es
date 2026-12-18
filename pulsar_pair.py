#!/usr/bin/env -S python3 -u
"""Native Linux replacement for Pulsar_Pair.exe (Wireless Dongle Pairing Tool v0.11).

Protocol taken from the decompiled tool: write a 64-byte vendor report
"HMRD" FC 24 to the dongle's interface 2, then watch the input reports;
status byte 2 = already paired, 3 = pair success, 4 = pair fail.
"""
import glob
import os
import select
import sys
import time

VID = 0x3710
PIDS = (0x5403, 0x5402, 0x5404)
IFACE = 2
CMD = bytes([0x48, 0x4D, 0x52, 0x44, 0xFC, 0x24])
STATUS = 6  # byte 7 on Windows, where the buffer starts with the report ID


def find_node():
    for sysdir in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        dev = os.path.realpath(os.path.join(sysdir, "device"))
        try:
            uevent = open(os.path.join(dev, "uevent")).read().upper()
            iface = int(open(os.path.join(dev, "..", "bInterfaceNumber")).read(), 16)
        except OSError:
            continue
        if iface == IFACE and any(f"0003:{VID:08X}:{p:08X}" in uevent for p in PIDS):
            return "/dev/" + os.path.basename(sysdir)
    return None


def read_report(fd, timeout):
    if select.select([fd], [], [], timeout)[0]:
        return os.read(fd, 64)
    return None


def main():
    listen_only = "--listen" in sys.argv
    timeout = 30.0
    node = find_node()
    if not node:
        sys.exit("No Pulsar dongle (3710:5402/5403/5404, interface 2) found.")
    print("Dongle:", node)
    fd = os.open(node, os.O_RDWR)
    try:
        while read_report(fd, 0.05) is not None:  # drop stale reports
            pass
        if not listen_only:
            os.write(fd, b"\x00" + CMD.ljust(64, b"\x00"))
            print("Pairing command sent. Put the mouse in pairing mode now.")
        end = time.monotonic() + timeout
        last = None
        while time.monotonic() < end:
            data = read_report(fd, 0.5)
            if data is None:
                continue
            if data != last:
                print(f"{timeout - (end - time.monotonic()):5.1f}s  {data[:16].hex(' ')}")
                last = data
            if listen_only or len(data) <= STATUS:
                continue
            if data[STATUS] == 2:
                print("Result: already paired.")
                return 0
            if data[STATUS] == 3:
                print("Result: PAIR SUCCESS.")
                return 0
            if data[STATUS] == 4:
                print("Result: pair failed (dongle reported failure).")
                return 1
        print("Result: timed out after 30 s without a success report.")
        return 1
    finally:
        os.close(fd)


if __name__ == "__main__":
    sys.exit(main())
