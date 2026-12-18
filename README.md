# pulsar-8k-dongle-es

Make a **Pulsar 8K dongle** (`3710:5403`) work with a **Pulsar X2H eS** (PAW3395, `484d:1001`) — a combination Pulsar lists as not compatible.

Unofficial. Not affiliated with or endorsed by Pulsar Gaming Gears. "Pulsar" and product names are trademarks of their owner and are used only to say what this works with.

## What the problem is

Out of the box the X2H eS pairs with the 8K dongle, but the cursor is extremely sluggish (about 24 reports per second instead of 1000).

The dongle has two chips: a radio chip and a USB chip. The radio firmware of the 8K dongle and of Pulsar's "4K dongle for eS series" turned out to be the same program. Only 24 bytes differ, and they are timing constants: the radio sync cycle is 12800 timer ticks for the older eS mice and 14400 for the newer XS-1 mice. The mouse and the dongle must agree on that value.

This tool writes the eS timing into the 8K dongle's radio chip. The USB chip keeps its stock 8K firmware.

## Status

- Tested on exactly one dongle (firmware 1.25) and one X2H eS (firmware 1.23), on Linux.
- Result there: up to 948 reports/s with a 1.00 ms median gap at the 1000 Hz setting. Higher polling rates were not tested.
- Other eS-series mice with the PAW3395 (X2 eS, X2A eS, Xlite v3 eS) use the same firmware package and probably behave the same. Untested.
- After the change, the dongle no longer suits XS-1 mice (X2 v3, Xlite v4, …) until you restore it.
- It is reversible: `--radio xs` puts the stock radio image back.
- It does not turn the dongle into the regular (non-eS) 4K dongle, and it does not turn a 4K dongle into an 8K one. Neither was examined.

## Risk

This rewrites firmware. It worked here, it uses the same update sequence as Pulsar's own updater, and both images are checksum-verified by the dongle. It can still go wrong and leave you with a dead dongle. You do this at your own risk, and it very likely voids any warranty.

Do not run Pulsar's own 8K dongle updater afterwards; it would put the 8K timing back.

## No firmware is included

This repository contains no Pulsar firmware. `prepare_images.py` takes the official updater that you download yourself from Pulsar, copies the dongle images out of your copy, and changes the 24 timing bytes locally.

The purpose is interoperability: getting two devices you own to work together.

## Easy way: the GUI

Download `pulsar-8k-dongle-es` from the [Releases](../../releases) page, then:

```
chmod +x pulsar-8k-dongle-es
./pulsar-8k-dongle-es
```

It is a single file for 64-bit Linux (needs glibc 2.31 or newer and an X11 or XWayland display) and walks through the same steps as below with buttons: install the access rule, pick the Pulsar updater you downloaded, flash, pair, test. The flashing code is the same as the command-line tool. The GUI was confirmed to start; its buttons were not each exercised against a dongle.

## How to use from the command line (Linux)

1. Install the udev rule so your user can talk to the devices, then replug the dongle:

   ```
   sudo cp 70-pulsar.rules /etc/udev/rules.d/ && sudo udevadm control --reload
   ```

2. Download Pulsar's 8K-generation updater `Pulsar_Updater_v1017_v125` (dongle firmware 1.25) from Pulsar's download page and build the images:

   ```
   ./prepare_images.py /path/to/Pulsar_Updater_v1017_v125_T01.exe
   ```

   The script refuses any file whose checksum it does not know.

3. Plug in the 8K dongle and flash it (about 20 seconds, do not unplug):

   ```
   ./pulsar_dongle_flash.py --radio es
   ```

4. Unplug and replug the dongle. Put the mouse in pairing mode (wireless, hold left + wheel + right for 3–4 s until the LED blinks yellow) and run:

   ```
   ./pulsar_pair.py
   ```

5. Check the link while moving the mouse:

   ```
   ./pulsar_rate.py
   ```

To go back to stock: `./pulsar_dongle_flash.py --radio xs`, then re-pair.

If a flash is interrupted, the dongle stays in bootloader mode (`484d:0002` in `lsusb`); run the flash command again.

## Files

| File | Purpose |
|---|---|
| `prepare_images.py` | builds the images from your copy of Pulsar's updater |
| `pulsar_dongle_flash.py` | flashes the dongle (`--radio es` or `--radio xs`) |
| `pulsar_pair.py` | starts pairing on the dongle, like Pulsar's Windows pairing tool |
| `pulsar_rate.py` | counts reports per second through the dongle |
| `pulsar_dongle_gui.py` | the GUI (needs Python with tkinter if run from source) |
| `70-pulsar.rules` | udev access rule |

## License

MIT for the code in this repository. No warranty of any kind.
