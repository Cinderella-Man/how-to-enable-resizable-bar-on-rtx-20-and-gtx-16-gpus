# How to enable Resizable BAR on RTX 20 and GTX 16 cards on Linux

Give an RTX 2060, RTX 2070, RTX 2080 Ti, GTX 1660, GTX 1650 or any other RTX 20 / GTX 16 card a memory window as
large as its memory. No vBIOS flash, no modified motherboard firmware, no Resizable BAR option in the BIOS needed.

- **What you get:** the card's whole memory reachable through its window (BAR1) instead of 256 MB. An RTX 2060 6 GB
  got an 8 GB window, a GTX 1650 SUPER a 4 GB one. It happens at every boot, and a boot without it is stock again.
- **Who it is for:** Linux owners of an RTX 20 or GTX 16 card who need the large window. These cards offer only
  256 MB, and the usual Linux resize fails on them with `No space left on device`. This guide fixes exactly that.
- **What you need first:** Linux (tested on Ubuntu 26.04, kernel 7.0) with NVIDIA's driver installed, root, and a
  BIOS with an "Above 4G Decoding" setting. One reboot.

<a id="the-trick"></a>
**The trick, in one sentence:** these cards carry a small USB-C controller next to the GPU, and it sits in the very
address window the GPU's memory window has to grow into; take it out before the resize, and the resize works.

I found this on 2026-11-23 on my test machine and first published it the same day, as step T2 of
[how-to-enable-p2p-on-nvidia-gpus](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus)
([commit 55e19b7](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus/commit/55e19b7)). This repository
gives it a page of its own. It is experimental: it worked on the machine below, and every report from another
machine is welcome.

## What the large window is good for

The window (BAR1, the "Region 1" in `lspci`) is how the CPU and other cards reach a card's memory. With 256 MB they
see only a small slice of it. A window as large as the memory is what these need:

- **CUDA P2P between two cards**, so they copy straight into each other's memory. The patched driver of
  [how-to-enable-p2p-on-nvidia-gpus](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus) requires a
  window at least as large as the card's memory. With it, my RTX 2060 and GTX 1650 SUPER copied into each other at
  5.5 GB/s both ways at once, against 3.3 through system RAM, and 1.3 TB of test copies arrived without an error.
- **Memory sharing with [VRAMShare](https://github.com/Cinderella-Man/vramshare)**, wherever CUDA P2P does not work:
  any two cards on an Intel Core CPU, cards of different generations, or an NVIDIA card beside an AMD card. A
  card shares only what fits its window: up to about 224 MiB at 256 MB, all of it with the large window.
Not measured: whether games or other programs get faster on Linux with it. I make no claim there.

## Why the usual resize fails on these cards

Linux can enlarge a card's window at boot. The tool for that on GeForce cards is
[geforce-bar1-resize](https://github.com/noon-at-cgn/geforce-bar1-resize) by noon-at-cgn. It makes the card offer a
larger window (through its frame-buffer size setting at `0x610`), then lets the kernel resize it. On RTX 30 cards that
just works. On my RTX 20 and GTX 16 cards it failed:

```
resize failed (No space left on device)
```

The reason is a neighbour. RTX 20 and GTX 16 cards have a USB-C controller (PCI function `.2`) and a UCSI function
(`.3`, the USB-C port's controller interface) next to the GPU, for the USB-C port some of these cards have for VR
headsets. Their address ranges sit in the same bridge window as the GPU's memory window. The kernel cannot grow a bridge
window that still holds another device's range, so the resize fails.

The fix is to remove those two functions just before the resize. Then the kernel grows every window up to the CPU by
itself, also for a card behind the motherboard's chipset. Nothing else on the board is touched. The script that does
it, [`scripts/gpu-usbc-off`](scripts/gpu-usbc-off), removes only NVIDIA functions of the USB-C (`0c0330`) and UCSI
(`0c8000`) kinds that share a slot with an NVIDIA GPU.

**The one side effect:** the card's own USB-C port, if it has one, does not work while this is in place. Your other
USB ports are not affected.

## The steps

Each step says what it does, the command, and what you should see. Run them in order. Commands with `sudo` need your
password.

### 1. Turn on Above 4G Decoding in the BIOS

This lets the firmware place memory windows above 4 GB. Without it no card can get a window larger than 256 MB, and
the resize fails with `No space left on device` whatever else you do.

The setting's name differs between board makers. MSI: *Above 4G memory/Crypto Currency mining*. ASUS, Gigabyte and
ASRock: *Above 4G Decoding*. Turn it on, save, and boot Linux. If your BIOS has a *Re-Size BAR Support* option, you can
leave it as it is: an RTX 20 or GTX 16 card offers no more than 256 MB either way.

### 2. Look at each card's window now

```bash
for d in $(lspci -D -d 10de::0300 | awk '{print $1}'); do echo "$d $(sudo lspci -vv -s $d | grep -oE 'Region 1:.*|BAR 1: current size.*' | tr '\n' ' ')"; done
```

Expected on an RTX 20 or GTX 16 card: `Region 1: ... [size=256M]`. The first column is the card's address, for
example `0000:04:00.0`. Note it for step 4.

- **It already shows the card's memory or more** (`[size=8G]` on a 6 or 8 GB card): you are done.
- **It shows nothing at all:** the system sees no NVIDIA card. Check that NVIDIA's driver is installed and the card
  is seated.

### 3. Get geforce-bar1-resize

This is the tool that does the resize at every boot, before NVIDIA's driver loads. I use my fork of noon-at-cgn's
tool: upstream's `5346660` plus fixes. I reviewed its code: no network access, no writes outside its documented
files. This pins the reviewed commit:

```bash
sudo apt install -y git
cd ~
git clone https://github.com/Cinderella-Man/geforce-bar1-resize.git
cd geforce-bar1-resize
git checkout 0fe3e4b2a62fde1dcf1e0c32ebdead6db1d43737
```

Expected: `HEAD is now at 0fe3e4b`.

### 4. Ask the tool what it would do (changes nothing)

Run this once per card, with the card's memory size and its address from step 2:

```bash
sudo scripts/geforce-bar1-resize check --vram 6G 0000:04:00.0
```

Use `6G` for a 6 GB card, `8G` for an 8 GB card, `4G` for a 4 GB card, and so on. Expected: six lines starting with
`ok` (S1 to S6), then a `PLAN` line:

| Card memory | `PLAN` line |
|---|---|
| 4 GB (GTX 1650, GTX 1650 SUPER) | `arm 0x610 VAL=6, resize to 4096 MiB` |
| 6 or 8 GB (RTX 2060, GTX 1660, RTX 2070, RTX 2080) | `arm 0x610 VAL=7, resize to 8192 MiB` |

A larger card gets a larger plan; the tool prints it. A card in a chipset slot also prints
`behind a PCIe switch: yes` and a note that the plain resize usually fails there. Step 7 is what makes it work.

If a line starts with something other than `ok`, stop and open an issue with the output.

### 5. Install the tool

A dry run first. It shows what the installer would write and writes nothing:

```bash
sudo ./install.sh --dry-run --layout off --enable
```

Then the real install. It records each card's memory while NVIDIA's driver runs, so that the next boot enlarges it:

```bash
sudo ./install.sh --layout off --enable --yes
```

Then switch NVIDIA's static BAR1 off on every card. Programs that map a lot of video memory need this to use the
large window (it writes `RMForceStaticBar1=0` into the driver's options):

```bash
sudo sed -i 's/^DRIVER_OPTION=auto$/DRIVER_OPTION=on/' /etc/geforce-bar1-resize.conf
sudo geforce-bar1-resize driver-option --write
```

### 6. Keep NVIDIA's driver out of the boot image

The resize has to run before NVIDIA's driver loads. If the boot image (the initramfs) carries the driver, the driver
loads first and the resize is skipped. A fresh Ubuntu 26.04 adds it there. Check:

```bash
lsinitramfs /boot/initrd.img-$(uname -r) | grep -E '(^|/)nvidia(-drm|-modeset|-uvm|-peermem)?\.ko' || echo none
```

Expected: `none`. If it lists NVIDIA modules instead, leave them out and rebuild the image:

```bash
echo 'omit_drivers+=" nvidia nvidia-drm nvidia-modeset nvidia-uvm nvidia-peermem "' | sudo tee /etc/dracut.conf.d/90-omit-nvidia.conf
sudo update-initramfs -u -k "$(uname -r)"
```

Then run the check again: it must print `none`.

### 7. Add the USB-C step (the trick)

This installs the script and makes it run right before the resize at every boot. It adds a small drop-in file to the
tool's boot service. The tool's own files stay unchanged.

```bash
cd ~
git clone https://github.com/Cinderella-Man/how-to-enable-resizable-bar-on-rtx-20-and-gtx-16-gpus.git
sudo install -m 0755 how-to-enable-resizable-bar-on-rtx-20-and-gtx-16-gpus/scripts/gpu-usbc-off /usr/local/sbin/gpu-usbc-off
sudo mkdir -p /etc/systemd/system/geforce-bar1-resize.service.d
printf '[Service]\nExecStartPre=/usr/local/sbin/gpu-usbc-off\n' | sudo tee /etc/systemd/system/geforce-bar1-resize.service.d/10-gpu-usbc-off.conf
sudo systemctl daemon-reload
```

Expected: the `tee` line prints the two lines it wrote, `[Service]` and `ExecStartPre=/usr/local/sbin/gpu-usbc-off`.

### 8. Reboot and check

```bash
sudo reboot
```

After the reboot, see what the script and the tool did:

```bash
journalctl -b -u geforce-bar1-resize --no-pager -o cat | grep -E 'gpu-usbc-off|resized|skip|failed'
```

Expected, here from my two cards:

```
gpu-usbc-off: removing 0000:04:00.2 (class 0x0c0330) next to GPU 0000:04:00.0
gpu-usbc-off: removing 0000:04:00.3 (class 0x0c8000) next to GPU 0000:04:00.0
gpu-usbc-off: removing 0000:2b:00.2 (class 0x0c0330) next to GPU 0000:2b:00.0
gpu-usbc-off: removing 0000:2b:00.3 (class 0x0c8000) next to GPU 0000:2b:00.0
... 0000:04:00.0 armed and resized to 8192 MiB
... 0000:2b:00.0 armed and resized to 4096 MiB
```

Then the windows themselves, with the command of step 2. Expected: each card's `Region 1` is at least its memory
(`[size=8G]` on the 6 GB card, `[size=4G]` on the 4 GB one).

Last, check that NVIDIA's driver started on every card with its new window:

```bash
sudo dmesg | grep -E 'RmInitAdapter failed|kbusVerifyBar2' || echo clean
```

Expected: `clean`. You are done: the large window comes back at every boot.

## If something does not match

- **Still `resize failed (No space left on device)`:** check Above 4G Decoding first (step 1). It is the most common
  cause on any card. Then check that the journal has the four `gpu-usbc-off: removing` lines. If it has none, the
  drop-in of step 7 did not run: run `systemctl cat geforce-bar1-resize` and look for the `ExecStartPre=` line.
- **`already bound to nvidia, skip`:** NVIDIA's driver loaded before the resize. Do step 6, reboot.
- **`gpu-usbc-off: could not remove ...`:** open an issue with the output of the `journalctl` line of step 8.
- **The driver fails after the resize** (`RmInitAdapter failed`, or `kbusVerifyBar2 ... returned garbage`): the
  windows moved to addresses the CPU does not pass on to the cards. Seen once, on an Intel X79 board (a reader's
  report). Undo (below), and open an issue with the `dmesg` lines.
- **Anything else:** open an issue with the output of every check above. A failure report is as useful as a success.

## Undo

This takes everything out again: the USB-C step, the tool, its driver option and the boot image change.

```bash
sudo rm -r /etc/systemd/system/geforce-bar1-resize.service.d /usr/local/sbin/gpu-usbc-off
cd ~/geforce-bar1-resize && sudo ./uninstall.sh
sudo rm -f /etc/dracut.conf.d/90-omit-nvidia.conf
sudo update-initramfs -u -k "$(uname -r)"
sudo reboot
```

After the reboot each card has its 256 MB window again, and its USB-C port works.

<a id="what-did-not-work"></a>
## What did not work before the trick

All of these were tried on my test machine, so you do not have to:

| Tried | What happened |
|---|---|
| The resize tool alone | `resize failed (No space left on device)` on both cards: the cards' own USB-C functions sat in the windows. |
| The tool's layout module (`--layout dryrun`) | It would refuse: the chipset's USB and SATA controllers and the cards' USB-C functions already have drivers when it runs. |
| Arm `0x610`, then a warm reboot, hoping the firmware sizes the window | The firmware still assigned 256 MB. |
| Remove the whole chipset root port and rescan | **Hard freeze**, a power cycle needed. Do not try this. |
| Smaller windows | No help: P2P needs a window at least as large as the memory, and there was no room above 256 MB anyway. |

<a id="where-it-was-verified"></a>
## Where it was verified

### RTX 2060 + GTX 1650 SUPER, MSI B550, one card behind the chipset (works)

**In short:** both cards got a window as large as their memory with the USB-C step, the card behind the chipset
included. With the windows in place, CUDA P2P ran between the two cards with every byte checked.

| | |
|---|---|
| Cards | RTX 2060 6 GB in the B550's chipset slot (PCIe 3.0 x4); GTX 1650 SUPER 4 GB in a CPU slot |
| Board | MSI MPG B550 GAMING PLUS, AMD Ryzen 9 3900X; Above 4G Decoding on |
| Software | Ubuntu 26.04, NVIDIA's driver 615 (patched for P2P), geforce-bar1-resize, `gpu-usbc-off` before it |
| Who, when | my test machine, 2026-11-23 |

**Result:** 256 MB to 8 GB on the RTX 2060 and to 4 GB on the GTX 1650 SUPER, at every boot. The P2P results with
these windows: [how-to-enable-p2p-on-nvidia-gpus, Turing pair](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus/blob/main/docs/results/setups.md).

**Not tested:** RTX 2080 Ti, GTX 1660 and the other RTX 20 / GTX 16 models; Intel boards; other Linux distributions.
Yours is welcome: open an issue with the output of steps 2, 4 and 8.

## Credit, and what is new here

- **The resize itself** is [geforce-bar1-resize](https://github.com/noon-at-cgn/geforce-bar1-resize) by noon-at-cgn,
  which makes GeForce cards offer a larger window at boot (`0x610`). It already reached 4 GB on a user's GTX 1650.
  Its author also wrote the P2P driver patch.
- **Larger windows on these cards in other ways:** [NvStrapsReBar](https://github.com/terminatorul/NvStrapsReBar) by
  terminatorul does it by flashing a modified firmware onto the motherboard.
- **New here:** making room where the resize fails for lack of it, by taking the card's own USB-C functions out of the
  way. No flashing, no kernel patches and no boot options, also for a card behind the chipset. I found no earlier
  report of it.

## License

The guide and `scripts/gpu-usbc-off` are free to use, change and share under the [MIT license](LICENSE).
geforce-bar1-resize is a separate project with its own license.
