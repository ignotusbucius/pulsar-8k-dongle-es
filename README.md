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

## How to use

You need the official Pulsar updater `Pulsar_Updater_v1017_v125` (dongle firmware 1.25) from Pulsar's download page. Download it first; you do not need to run it.

### The GUI way (recommended)

1. Download `pulsar-8k-dongle-es` from the [Releases](../../releases) page and start it:

   ```
   chmod +x pulsar-8k-dongle-es
   ./pulsar-8k-dongle-es
   ```

2. Plug in the 8K dongle and press the buttons in order:
   - **1. Install access rule** — once, asks for your admin password. Replug the dongle afterwards.
   - **2. Choose Pulsar updater .exe** — pick the file you downloaded.
   - **3. Flash eS timing** — about 20 seconds. Do not unplug the dongle.
3. Unplug and replug the dongle.
4. Put the mouse in pairing mode (wireless, hold left + wheel + right for 3–4 s until the LED blinks yellow) and press **4. Pair mouse**.
5. Press **5. Test link** and move the mouse. It should say the link looks good.

To undo everything, press **Restore stock 8K firmware** and pair again.

The GUI is a single file for 64-bit Linux (glibc 2.31 or newer, X11 or XWayland). It was confirmed to start; its buttons were not each exercised against a dongle. The flashing code is the same as the manual tool below.

### The manual way (command line)

Needs Python 3. Clone this repository, then:

1. Install the access rule and replug the dongle:

   ```
   sudo cp 70-pulsar.rules /etc/udev/rules.d/ && sudo udevadm control --reload
   ```

2. Build the images from the updater you downloaded (the script refuses any file whose checksum it does not know):

   ```
   ./prepare_images.py /path/to/Pulsar_Updater_v1017_v125_T01.exe
   ```

3. Flash the dongle (about 20 seconds, do not unplug):

   ```
   ./pulsar_dongle_flash.py --radio es
   ```

4. Unplug and replug the dongle. Put the mouse in pairing mode (hold left + wheel + right until it blinks yellow) and run:

   ```
   ./pulsar_pair.py
   ```

5. Check the link while moving the mouse:

   ```
   ./pulsar_rate.py
   ```

To go back to stock: `./pulsar_dongle_flash.py --radio xs`, then pair again.

### If a flash is interrupted

The dongle stays in bootloader mode (`484d:0002` in `lsusb`). Run the flash again, from the GUI or the command line.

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
