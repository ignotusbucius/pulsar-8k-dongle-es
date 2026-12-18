#!/usr/bin/env python3
"""Small GUI for pulsar-8k-dongle-es. Unofficial, not affiliated with Pulsar. Use at your own risk."""
import collections, glob, os, queue, select, shutil, statistics, subprocess, sys, threading, time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

import prepare_images
import pulsar_dongle_flash as fl

DATA = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "pulsar-8k-dongle-es", "")
fl.IMG = DATA
RULES = '''SUBSYSTEM=="usb", ATTR{idVendor}=="3710", TAG+="uaccess"
KERNEL=="hidraw*", ATTRS{idVendor}=="3710", TAG+="uaccess"
SUBSYSTEM=="usb", ATTR{idVendor}=="484d", TAG+="uaccess"
KERNEL=="hidraw*", ATTRS{idVendor}=="484d", TAG+="uaccess"
'''
RULES_PATH = "/etc/udev/rules.d/70-pulsar.rules"


def images_ready():
    return all(os.path.exists(DATA + n) for n, _ in fl.IMAGES.values())


def dongle_state():
    """Return (text, usable) describing what is plugged in."""
    boot, app = fl.hidraws(*fl.BOOT), [h for h in fl.hidraws(*fl.APP) if h[0] == 2]
    if boot:
        node, text = boot[0][1], "Dongle is in bootloader mode (waiting for a flash)"
    elif app:
        node, text = app[0][1], "8K dongle connected"
    else:
        return "No Pulsar 8K dongle found - plug it in", False
    if not os.access(node, os.R_OK | os.W_OK):
        return text + ", but no permission - install the access rule", False
    return text, True


class App:
    def __init__(self, root):
        self.root, self.q, self.busy = root, queue.Queue(), False
        root.title("Pulsar 8K dongle - eS timing tool (unofficial)")
        pad = dict(padx=8, pady=3)
        tk.Label(root, justify="left", wraplength=560, text=(
            "Makes a Pulsar 8K dongle work with the X2H eS (PAW3395) by writing the eS radio timing.\n"
            "Unofficial. This rewrites dongle firmware - you use it at your own risk.")).pack(anchor="w", **pad)
        self.status = tk.Label(root, anchor="w", fg="#004a99")
        self.status.pack(fill="x", **pad)
        self.buttons = []
        rows = (
            ("1. Install access rule (asks for admin password)", self.install_rule),
            ("2. Choose Pulsar updater .exe (Pulsar_Updater_v1017_v125)", self.choose_updater),
            ("3. Flash eS timing (for X2H eS)", lambda: self.flash("es")),
            ("4. Pair mouse (mouse must blink yellow)", self.pair),
            ("5. Test link (move the mouse)", self.rate),
            ("Restore stock 8K firmware", lambda: self.flash("xs")),
        )
        for text, fn in rows:
            b = tk.Button(root, text=text, anchor="w", command=fn)
            b.pack(fill="x", **pad)
            self.buttons.append(b)
        self.logbox = scrolledtext.ScrolledText(root, height=14, width=78, state="disabled")
        self.logbox.pack(fill="both", expand=True, **pad)
        fl.SINK = self.log
        self.log("Images folder: " + DATA)
        self.tick()

    # --- plumbing -------------------------------------------------------
    def log(self, *a):
        self.q.put(" ".join(str(x) for x in a))

    def tick(self):
        while not self.q.empty():
            self.logbox.configure(state="normal")
            self.logbox.insert("end", self.q.get() + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
        if not self.busy:
            text, _ = dongle_state()
            self.status.configure(text=text + ("" if images_ready() else "   |   images not prepared yet (step 2)"))
        for b in self.buttons:
            b.configure(state="disabled" if self.busy else "normal")
        self.root.after(500, self.tick)

    def run(self, fn):
        if self.busy:
            return
        self.busy = True

        def work():
            try:
                fn()
            except SystemExit as e:
                self.log("STOPPED:", e.code)
            except Exception as e:  # shown to the user, never silently dropped
                self.log("FAILED:", repr(e))
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    # --- actions --------------------------------------------------------
    def install_rule(self):
        if not shutil.which("pkexec"):
            messagebox.showinfo("Access rule", "pkexec not found. Create %s as root with:\n\n%s" % (RULES_PATH, RULES))
            return

        def work():
            script = "cat > %s && udevadm control --reload && udevadm trigger" % RULES_PATH
            r = subprocess.run(["pkexec", "sh", "-c", script], input=RULES.encode(), capture_output=True)
            self.log("Access rule installed. Replug the dongle." if r.returncode == 0
                     else "Installing the rule failed: " + r.stderr.decode(errors="replace").strip())
        self.run(work)

    def choose_updater(self):
        path = filedialog.askopenfilename(title="Pulsar_Updater_v1017_v125 .exe", filetypes=[("Windows program", "*.exe"), ("All files", "*")])
        if not path:
            return

        def work():
            for n in prepare_images.build(path, DATA):
                self.log("prepared", n)
            self.log("Images are ready.")
        self.run(work)

    def flash(self, key):
        if not images_ready():
            messagebox.showwarning("Images missing", "Do step 2 first.")
            return
        text, ok = dongle_state()
        if not ok:
            messagebox.showwarning("Dongle", text)
            return
        what = "eS timing (for X2H eS)" if key == "es" else "stock 8K firmware"
        if not messagebox.askyesno("Rewrite dongle firmware?", "Write %s to the dongle?\n\nTakes about 20 seconds. Do not unplug the dongle while it runs. "
                                   "A failed flash can leave the dongle unusable." % what, icon="warning"):
            return

        def work():
            try:
                fl.flash(key)
                self.log("Finished. Unplug and replug the dongle, then pair the mouse (step 4).")
            except (IOError, OSError, TimeoutError) as e:
                self.log("FAILED:", repr(e))
                self.log("If the dongle is in bootloader mode, press the flash button again to retry.")
        self.run(work)

    def pair(self):
        def work():
            hs = [h for h in fl.hidraws(*fl.APP) if h[0] == 2]
            if not hs:
                self.log("Dongle not found.")
                return
            fd = fl.open_rw(hs[0][1], tries=5)
            try:
                fl.drain(fd)
                os.write(fd, b"\x00" + bytes([0x48, 0x4D, 0x52, 0x44, 0xFC, 0x24]).ljust(64, b"\x00"))
                self.log("Pairing started. Hold left + wheel + right on the mouse until it blinks yellow (30 s).")
                end = time.monotonic() + 31
                while time.monotonic() < end:
                    if not select.select([fd], [], [], 0.5)[0]:
                        continue
                    d = os.read(fd, 64)
                    if len(d) > 6 and d[:6] == b"HMRD\xfc\x24" and d[6] in (2, 3, 4):
                        self.log({2: "Dongle says: already paired.", 3: "PAIR SUCCESS.", 4: "Pairing failed - no mouse answered."}[d[6]])
                        return
                self.log("Pairing timed out.")
            finally:
                os.close(fd)
        self.run(work)

    def rate(self):
        def work():
            hs = [h for h in fl.hidraws(*fl.APP) if h[0] == 0]
            if not hs:
                self.log("Dongle not found.")
                return
            fd = os.open(hs[0][1], os.O_RDONLY)
            try:
                self.log("Measuring for 15 s - move the mouse in circles now.")
                t0, per, gaps, last = time.monotonic(), collections.Counter(), [], None
                while time.monotonic() - t0 < 15:
                    if select.select([fd], [], [], 0.2)[0]:
                        os.read(fd, 64)
                        t = time.monotonic()
                        per[int(t - t0)] += 1
                        if last is not None and t - last < 0.2:
                            gaps.append(t - last)
                        last = t
                if not gaps:
                    self.log("No movement seen through the dongle.")
                    return
                best = max(per.values())
                self.log("Best second: %d reports, median gap %.2f ms -> %s" % (
                    best, statistics.median(gaps) * 1000, "link looks GOOD" if best > 400 else "link is still throttled"))
            finally:
                os.close(fd)
        self.run(work)


def main():
    os.makedirs(DATA, exist_ok=True)
    root = tk.Tk()
    App(root)
    if "--smoke-test" in sys.argv:      # build check: open, draw, close
        root.after(1500, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
