#!/usr/bin/env -S python3 -I -u
"""Unofficial tool, not affiliated with Pulsar. Use at your own risk.

Flash the Pulsar 8K dongle (3710:5403) the way Pulsar's own updater does ("23DG" protocol).

Stage 1 writes the radio chip (nRF52) image, stage 2 the USB chip (NXP) image, exactly in
the order and framing of Pulsar_Updater_v1017_v125 (function at 0x140005370).

  --radio es   official 4K-eS-dongle radio image (sync cycle 12800 ticks, matches X2H eS mice)
  --radio xs   official 8K-dongle radio image (sync cycle 14400 ticks, factory state)
The USB chip image is always the official 8K dongle one (unchanged, bcdDevice 1.25).
"""
import argparse, glob, hashlib, os, select, sys, time

IMG = os.path.dirname(os.path.abspath(__file__)) + "/img/"
IMAGES = {
    "es": ("es_dongle_radio.bin", "5440566447f87b29b88851542016033fd06afb7e6e3f572482477ac067676528"),
    "xs": ("xs_dongle_radio.bin", "afca67d75d0c07a41d4be5f8648f7a19a9682f0018414de60e07ff051248dc7e"),
    "usb": ("xs_dongle_usb.bin", "1dadaa865314fe2fec085beb0856f6b0c04da6debe4ebeed45a58a158c613b72"),
}
MAGIC = b"23DG"
APP = (0x3710, 0x5403)
BOOT = (0x484D, 0x0002)
LOG = None
SINK = print   # the GUI replaces this


def log(*a):
    s = " ".join(str(x) for x in a)
    SINK(s)
    if LOG:
        LOG.write(time.strftime("%H:%M:%S ") + s + "\n"); LOG.flush()


def load(key):
    name, want = IMAGES[key]
    if not os.path.exists(IMG + name):
        sys.exit(f"{name} missing - run prepare_images.py first")
    b = open(IMG + name, "rb").read()
    got = hashlib.sha256(b).hexdigest()
    if got != want:
        sys.exit(f"{name}: sha256 mismatch ({got})")
    return b


def hidraws(vid, pid):
    out = []
    for s in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        d = os.path.realpath(s + "/device")
        try:
            if f"0003:{vid:08X}:{pid:08X}" not in open(d + "/uevent").read().upper():
                continue
            iface = int(open(d + "/../bInterfaceNumber").read(), 16)
            rdesc = open(d + "/report_descriptor", "rb").read()
        except OSError:
            continue
        out.append((iface, "/dev/" + os.path.basename(s), rdesc))
    return sorted(out)


def open_rw(node, tries=50):
    for _ in range(tries):
        try:
            return os.open(node, os.O_RDWR)
        except PermissionError:
            time.sleep(0.1)   # udev ACL not applied yet
    raise PermissionError(node)


def drain(fd):
    while select.select([fd], [], [], 0.05)[0]:
        os.read(fd, 64)


def write(fd, payload):
    assert len(payload) == 64
    n = os.write(fd, b"\x00" + payload)
    if n != 65:
        raise IOError(f"short write {n}")


def read(fd, timeout):
    if not select.select([fd], [], [], timeout)[0]:
        raise TimeoutError("no reply from bootloader")
    return os.read(fd, 64)


def cmd(fd, code, arg=b"", timeout=2.0):
    """Send MAGIC + code + FF (+arg); return the matching reply."""
    write(fd, (MAGIC + bytes([code, 0xFF]) + arg).ljust(64, b"\x00"))
    r = read(fd, timeout)
    if r[:6] != MAGIC + bytes([code, 0xFF]):
        raise IOError(f"cmd {code:02x}: unexpected reply {r[:16].hex(' ')}")
    return r


def send_image(fd, img, what):
    buf = bytearray(64)
    total = (len(img) + 63) // 64
    csum = 0
    for i in range(total):
        chunk = img[i * 64:(i + 1) * 64]
        buf[:len(chunk)] = chunk          # a short last chunk keeps the previous tail, like the updater
        csum = (csum + sum(buf)) & 0xFFFF
        write(fd, bytes(buf))
        r = read(fd, 2.0)
        seq = r[0] | r[1] << 8
        if seq != ((i + 1) & 0xFFFF):
            raise IOError(f"{what}: chunk {i + 1}/{total} acked as {seq} ({r[:8].hex(' ')})")
        if (i + 1) % 100 == 0 or i + 1 == total:
            log(f"  {what}: {i + 1}/{total} chunks")
    return csum


def enter_bootloader():
    cur = hidraws(*BOOT)
    if cur:
        log("dongle is already in bootloader mode")
        return
    app = [h for h in hidraws(*APP) if h[0] == 2]
    if not app:
        sys.exit("8K dongle (3710:5403) not found")
    fd = open_rw(app[0][1])
    drain(fd)
    log("sending enter-bootloader to", app[0][1])
    write(fd, (MAGIC + bytes([0x22, 0x00, 0x11, 0xCC])).ljust(64, b"\x00"))
    try:
        os.close(fd)
    except OSError:
        pass
    for _ in range(100):
        if hidraws(*BOOT):
            return
        time.sleep(0.1)
    sys.exit("bootloader device 484d:0002 did not appear within 10 s (dongle state unchanged?)")


def pick_boot_node():
    hs = hidraws(*BOOT)
    for iface, node, rdesc in hs:
        log(f"bootloader hid: {node} if={iface} rdesc={rdesc.hex()}")
    if len(hs) == 1:
        return hs[0]
    vend = [h for h in hs if len(h[2]) > 2 and h[2][0] == 0x06 and h[2][2] == 0xFF]
    if len(vend) == 1:
        return vend[0]
    sys.exit("cannot decide which bootloader interface to use; nothing was written")


def flash(radio_key, boot_only=False):
    """Run the whole update. Raises IOError/OSError/TimeoutError or SystemExit on failure."""
    global LOG
    radio, usb = load(radio_key), load("usb")
    LOG = open(IMG + time.strftime("flash-%Y%m%d-%H%M%S.log"), "w")
    log(f"radio image: {IMAGES[radio_key][0]} ({len(radio)} bytes)   usb image: {IMAGES['usb'][0]} ({len(usb)} bytes)")

    enter_bootloader()
    time.sleep(0.5)
    iface, node, rdesc = pick_boot_node()
    if bytes([0x95, 0x40]) not in rdesc:
        sys.exit("bootloader report descriptor has no 64-byte reports; nothing was written")
    if boot_only:
        log("stopping after bootloader entry as requested")
        return
    fd = open_rw(node)
    drain(fd)

    r = cmd(fd, 0x01, timeout=8.0)
    if r[6] != 1:
        raise IOError(f"start refused: {r[:12].hex(' ')}")
    log("bootloader accepted start")

    for what, img, c_size, c_sum in (("radio", radio, 0x02, 0x03), ("usb", usb, 0x05, 0x06)):
        r = cmd(fd, c_size, len(img).to_bytes(4, "little"))
        if r[6] != 1:
            raise IOError(f"{what}: size refused: {r[:12].hex(' ')}")
        time.sleep(0.01)
        csum = send_image(fd, img, what)
        r = cmd(fd, c_sum, timeout=5.0)
        dev = r[6] | r[7] << 8
        if dev != csum:
            raise IOError(f"{what}: checksum mismatch, ours {csum:04x} device {dev:04x}")
        log(f"  {what}: checksum {csum:04x} confirmed by device")
        time.sleep(0.01)

    write(fd, (MAGIC + bytes([0x07, 0xFF])).ljust(64, b"\x00"))
    log("finish command sent; waiting for the dongle to come back")
    try:
        os.close(fd)
    except OSError:
        pass
    for _ in range(150):
        if [h for h in hidraws(*APP) if h[0] == 2]:
            log("dongle is back as 3710:5403 — done")
            return
        time.sleep(0.1)
    log("dongle did not re-appear as 3710:5403 within 15 s")
    sys.exit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--radio", choices=["es", "xs"], required=True)
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    ap.add_argument("--boot-only", action="store_true", help="enter bootloader, show its HID interface, stop")
    a = ap.parse_args()
    if not a.yes and not a.boot_only:
        print("This rewrites the firmware of the Pulsar 8K dongle (3710:5403). Do not unplug it while it runs.")
        if input("Type YES to continue: ").strip() != "YES":
            sys.exit("aborted, nothing was written")
    flash(a.radio, a.boot_only)


if __name__ == "__main__":
    try:
        main()
    except (IOError, OSError, TimeoutError) as e:
        log("FAILED:", repr(e))
        log("The dongle is left in bootloader mode; rerun this tool to retry.")
        sys.exit(1)
