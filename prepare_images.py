#!/usr/bin/env -S python3 -I
"""Build the firmware images for pulsar_dongle_flash.py from Pulsar's own updater.

No Pulsar firmware is shipped in this repository. Download the official 8K-generation
updater (Pulsar_Updater_v1017_v125, dongle firmware 1.25) from Pulsar's download page
and pass the .exe here. This script copies the two dongle images out of your copy and
derives the eS-timing radio image by changing 24 bytes of timing constants.

Usage: prepare_images.py /path/to/Pulsar_Updater_v1017_v125_T01.exe
"""
import hashlib, os, sys

UPDATER_SHA256 = "64260b82185aa80bcb70fcab427340139c115ae95f4e0fd2101e0bdf54ee30d5"
RADIO = (0x249F60, 0xD724, "afca67d75d0c07a41d4be5f8648f7a19a9682f0018414de60e07ff051248dc7e")
USB = (0x257690, 0x9B80, "1dadaa865314fe2fec085beb0856f6b0c04da6debe4ebeed45a58a158c613b72")
ES_SHA256 = "5440566447f87b29b88851542016033fd06afb7e6e3f572482477ac067676528"
PATCH = [  # (offset in radio image, 8K-family byte, eS-family byte)
    (0x4e36, 0x61, 0x48), (0x4fa0, 0x61, 0x48), (0x4fd6, 0x57, 0xe2), (0x507c, 0x61, 0x48),
    (0x515e, 0x61, 0x48), (0x51a8, 0x61, 0x48), (0x5218, 0x61, 0x48), (0x5250, 0x61, 0x48),
    (0x525a, 0x59, 0x40), (0x5262, 0x61, 0x48), (0x5282, 0x61, 0x48), (0x529b, 0xf6, 0xf2),
    (0x529c, 0x0d, 0xcd), (0x529d, 0x02, 0x12), (0x52d6, 0x61, 0x48), (0x53c3, 0xf6, 0xf2),
    (0x53c4, 0x31, 0xf1), (0x53c5, 0x03, 0x13), (0x53df, 0xf6, 0xf2), (0x53e0, 0x4a, 0x0a),
    (0x53e1, 0x04, 0x24), (0x5dfc, 0x5f, 0x83), (0xcdda, 0xb2, 0xb5), (0xcddc, 0xb3, 0xb6),
]

sha = lambda b: hashlib.sha256(b).hexdigest()


def build(exe_path, out):
    """Build the three images from the updater at exe_path into directory out. Raises ValueError."""
    exe = open(exe_path, "rb").read()
    if sha(exe) != UPDATER_SHA256:
        raise ValueError("This is not the updater build this tool knows (sha256 differs). Nothing written.")
    radio = exe[RADIO[0]:RADIO[0] + RADIO[1]]
    usb = exe[USB[0]:USB[0] + USB[1]]
    if sha(radio) != RADIO[2] or sha(usb) != USB[2]:
        raise ValueError("extracted images do not match the expected checksums")
    es = bytearray(radio)
    for off, old, new in PATCH:
        if es[off] != old:
            raise ValueError(f"unexpected byte at {off:#x}")
        es[off] = new
    if sha(es) != ES_SHA256:
        raise ValueError("patched image does not match the expected checksum")
    os.makedirs(out, exist_ok=True)
    names = []
    for name, data in (("xs_dongle_radio.bin", radio), ("xs_dongle_usb.bin", usb), ("es_dongle_radio.bin", bytes(es))):
        open(os.path.join(out, name), "wb").write(data)
        names.append(os.path.join(out, name))
    return names


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        for n in build(sys.argv[1], os.path.dirname(os.path.abspath(__file__)) + "/img/"):
            print("wrote", n)
    except ValueError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
