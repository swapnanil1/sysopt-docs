# Step 3: Choose and format the Windows disk

## Add the script to the answer file

The example answer file already embeds the chooser. If you build the form from scratch or edit the script, open **Windows PE stage** in section 3 of the generator. Select **Provide your own .cmd script**, paste the whole file, and download a fresh XML. The other section 3 controls grey out because the pasted script controls this stage. Setup loads the chooser from the generated answer file. [Disk script](unattend/pe.cmd) [Example answer file](unattend/autounattend.example.xml)

## Select the disk at boot

Boot the installer in **UEFI mode**. Back up the disk and disconnect drives you want to keep. The chooser lists the disk number, model, capacity, partition count and serial number where available.

1. Enter the number of the disk to erase. Use `R` to refresh the list or `Q` to cancel.
2. At the `C: size` prompt, press **Enter** to give Windows the remaining space. To leave free space for later, type a whole number in GiB within the displayed range. Custom sizing adds a small buffer for filesystem overhead and display rounding. Use `B` to return to the disk list.
3. Read the selected model and layout again. Type `WIPE` followed by the listed number, such as `WIPE 1`, to **erase every partition on that disk**. An incorrect confirmation returns to the disk list. `Q` cancels and WinPE shuts down.

The script excludes USB and removable disks as reported to WinPE and protects the physical drives it identifies behind the install image, answer file, storage drivers and Ventoy. It checks the selected disk's identity and eligibility again after confirmation, immediately before running DiskPart.

## What Setup creates

| Partition | Size | Format | Letter in WinPE |
|---|---|---|---|
| EFI System Partition | 200 MiB for disks reporting 512-byte logical sectors. 300 MiB for native 4K or unknown sector size. | FAT32 with Windows default allocation units | `S:` |
| Windows | Remaining usable space by default, or your custom size plus buffer | NTFS with 8 KiB (8,192-byte) allocation units | `W:` |

This is a custom GPT layout with no Microsoft Reserved (MSR) or dedicated recovery partition. Keep the installer USB for recovery. Microsoft's standard layout includes both omitted partitions. [Microsoft UEFI/GPT partition guidance](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-uefigpt-based-hard-drive-partitions?view=windows-11)

Before applying Windows, the script checks that both volumes are on the chosen disk, have the expected filesystems, and meet their size checks. It applies the image with DISM and copies the answer file to `W:\Windows\Panther\unattend.xml`. BCDBoot writes to the selected disk's EFI partition. The script ensures `\EFI\Boot\bootx64.efi` exists so the firmware can boot from that disk. If the system comes back to USB, choose the installed drive in the UEFI boot menu. [Microsoft BCDBoot documentation](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcdboot-command-line-options-techref-di?view=windows-11)

## Troubleshooting

| What you see | What to check |
|---|---|
| Legacy BIOS or CSM error | Boot the USB's UEFI entry. |
| Multiple image drives, root answer files or driver folders | Disconnect extra installation sources and reboot. The script also checks the Windows Setup registry for the active answer file before looking for a root copy. |
| No eligible disks | Confirm the disk is visible to the firmware. If WinPE cannot see the storage controller, add its extracted WinPE-compatible drivers to `$WinPEDriver$` at the root of the installer media. |
| `S:` or `W:` already in use | Disconnect the device using the letter or free it in WinPE before restarting. |
| The chooser fails to start | A custom WinPE image needs WMI and Windows Script Host support. |
| DiskPart or DISM fails after wiping starts | Read the message before pressing a key. Disk changes may already have occurred. WinPE checks the image name before wiping, while DISM verifies the payload during apply. Keep all `install*.swm` parts together if you use a split image. |

## Custom images and region

The chooser works with `sources\install.wim`, `install.esd` or `install.swm`. It looks for exactly one of `Windows 11 Pro` and `Windows 10 Pro`. For a differently named image, get the exact name with `DISM /English /Get-ImageInfo /ImageFile:<path>`, set `IMAGE_NAME` in `pe.cmd`, and regenerate the answer file.

The script sets the installed device region to India (GeoID `113`) before first boot. The answer file sets the locale and time zone, and the WinPE console uses the US keyboard. [Windows geographical IDs](https://learn.microsoft.com/en-us/windows/win32/intl/table-of-geographical-locations)

Continue with the first-logon scripts. [Step 4](04-first-logon-scripts.md)
