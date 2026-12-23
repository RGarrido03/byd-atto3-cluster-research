# Update and flashing

## USB update path

`UsbMonitorUpdate` (running as root from the rootfs) watches an inserted USB
disk:

1. mounts it on `/media/udisk`,
2. reads `/media/udisk/update`, looking for the `buildtime:` line,
3. compares it with the stored version, then runs
   `fw_setenv updatefromUsb yes` and reboots,
4. U-Boot sees `updatefromUsb=yes` and flashes the images from the USB root
   partition using the fixed file names (from U-Boot strings):
   `Nboot.bin`, `Stepldr.bin`, `uboot.bin`, `arkdata.ini`, `bootanimation`,
   `reversingtrack`, `zImage`, `rootfs.img`, `userdata.img`,
   `Unicode/Uuidcode.ini` (bootlogo handling is less obvious; keep the
   original files for it),
5. U-Boot erases the target MTD partition and writes the file raw.

The `update` manifest in the package lists the image names and
`buildtime:2023-06-15-17:09:19`; `UpConfig` contains `NBOOT_UPDATE` and
`UBOOT_UPDATE`.

No signature or hash verification was found in U-Boot - only CRC32 of the
loaded USB file and UBI/UBIFS internal CRCs.

## SD-card update path (bootloader)

There is no USB port wired to the cluster; the update path on the car is an
SD card handled by the bootloaders, not by Linux:

- U-Boot contains a media-update routine (`update_from_media_to_flash`) with a
  `fatload` wrapper supporting both `fatload mmc %d ...` and
  `fatload usb %d ...`, the `update` manifest, and the same image names as the
  USB update. The rootfs `UsbMonitorUpdate` daemon itself is USB-only
  (`/dev/sda1`, `/media/udisk/update`, sets `updatefromUsb=yes`).
- Nboot/Stepldr check a FAT32 SD card at power-on for bootloader update images
  (`Nboot.Bin`, `Stepldr.Bin`, `Uboot.bin`; strings: "Launch UBOOT from sd...",
  "Not found UBOOT.BIN", "Not found fatfs").
- The kernel ships `ark_dw_mmc.ko`; Linux mounts `/dev/mmcblk0p1` for media
  access (the commented line in `rcS`, Launcher DiskScanner).

So SD is a real mmc block device, not a USB emulation. Exact expected file
layout on the card (root vs subdirectory, manifest name) still needs to be
confirmed from `update_from_media_to_flash` or by a bench test.

## UBI geometry

From `rootfs.img`:

| Parameter | Value |
|---|---|
| PEB (NAND erase block) | 131072 bytes (128 KiB) |
| Min I/O unit / NAND page | 2048 bytes |
| VID header offset | 2048 |
| LEB size | 126976 bytes (124 KiB) |
| Rootfs volume | 648 LEBs |
| Total image | 650 PEBs = 85,196,800 bytes |

## Rebuilding `rootfs.img`

`tools/rebuild_ubi.sh <rootfs.img> <overlay-dir> <out.img>`:

1. extracts the original rootfs with permissions (`ubi_reader -k`) inside
   Linux,
2. copies the overlay tree over it,
3. builds UBIFS (`mkfs.ubifs -m 2048 -e 126976 -c 648 -x zlib`),
4. pads the UBIFS to the full 648-LEB volume with empty (0xFF) LEBs,
5. runs `ubinize -p 131072 -m 2048 -s 2048` with `vol_name=rootfs`,
   `vol_size=82280448`.

The padding step matters: `ubinize` alone produces a shorter image, but the
original is a full 650-PEB dump and the update writes it raw. Padding with
empty LEBs keeps the exact original size and layout.

Verified locally:

- unmodified round trip: rebuilt image re-extracts to all 642 real files,
  byte-identical;
- proof of concept: same image with only
  `usr/share/Launcher/Style1/WVGA/common/bg.rcc` replaced (background hue
  rotated) - re-extraction shows every other file identical.

## Risks and recovery

- A wrong `rootfs.img`/`zImage`/U-Boot can make the cluster unbootable. Keep
  the original package; recovery via USB update should work if U-Boot is
  intact (there is also a backup U-Boot partition).
- The 5" panel, its timing (`arkdata.ini`) and the MCU protocol are specific to
  this hardware generation; do not mix packages between models.
- Modifying firmware can void the warranty and is subject to BYD's terms.
