# Step 6: Install, verify, change later

## What this step is

The install itself, what to check on the fresh desktop, and how to change the answer file afterwards.

## Install day checklist

**Test in a VM first if you can.** VirtualBox or Hyper-V with a 450 GB dynamically-allocated disk (it only uses what it writes), EFI enabled, 4 GB RAM. The whole run takes 15 minutes and shows you every window the real install will show. Tick the matching *VM guests* option in section 19 for that test file only.

On the real machine:

1. **Back up** the entire target disk. Confirming `WIPE` erases all of its partitions.
2. **Disconnect disks you want to keep.** WinPE can list several eligible disks, and its disk numbers may differ from the ones you see in Windows.
3. **BIOS:** UEFI mode on, CSM off, Secure Boot on, fTPM / PTT on, boot from USB. On most ASUS, MSI and Gigabyte boards these are under Boot and Advanced → CPU Configuration.
4. **Ethernet cable connected.** Wi-Fi setup is skipped.
5. Boot the stick. Ventoy: pick the ISO, then **Boot with autounattend.xml template**. Rufus: it just starts.
6. In the **Windows Setup - Disk chooser** window, check the image and answer file. Compare the target disk's model, capacity and serial number if shown, then enter its disk number. Press **Enter** at the size prompt to give Windows the rest of the disk, or type a size in GiB to leave space unallocated. Review the layout and type `WIPE` followed by the disk number, for example `WIPE 1`. Press `Q` at any chooser prompt to cancel before formatting.
7. Setup formats the disk, applies Windows and reboots. If the PC returns to the USB menu, remove the USB and choose the installed drive from the UEFI boot menu. For an error, read the message before retrying. [Disk chooser troubleshooting](03-disk-script.md#troubleshooting)
8. Specialize pass: a few PowerShell windows appear and close on their own. Do not close them.
9. Desktop appears, signed in as your user. Three PowerShell windows run in sequence, Explorer restarts. **Reboot once more** when they finish; several policies only take effect after that.

**If the Ventoy boot hangs at a black screen or "no drivers found",** press Ctrl+W in the Ventoy menu to switch to WIMBOOT mode and boot the ISO again.

---

## After the install

1. Read `C:\post-install-logs\perf.log`, `privacy.log` and `interface.log`. Review errors, including any warnings about Defender preference changes.
2. Install the chipset driver and the GPU driver from the vendor's site (AMD, Intel or NVIDIA). Windows Update will not touch them (section 26).
3. Install a browser. There is no Edge.
4. Install a launcher. Windows search is off in this build, so typing in Start finds nothing. The build expects [Open-Shell](https://github.com/Open-Shell/Open-Shell-Menu) as the Start menu. In its installer keep only *Open-Shell Menu*. Everything or pinned apps work too. Skip this if you deleted the search-off lines in step 4.
5. Install a text editor if you left Notepad out in step 1 (Notepad++ is one download), and winget if you left App Installer out (see step 1 section 3).
6. Run **Windows Update** and install applicable updates.
7. Open **Windows Security → Virus & threat protection**. Verify that real-time protection is on and security intelligence is current. Review Defender's reported cloud and sample preferences in `privacy.log`. Under **Device security → Core isolation**, memory integrity reflects the option you chose in step 2, section 18. **App & browser control → Smart App Control** shows **Off** with the guide's default settings.
8. If you change your mind about memory integrity, flip it in Windows Security → Device security → Core isolation and reboot. Section 18 says what it costs.
9. In **Disk Management**, verify that the chosen disk is GPT and has only the EFI System Partition and the Windows partition. The EFI size should match the chooser's confirmation, normally 200 MiB. Expect unallocated space after Windows only if you selected a custom size, aside from alignment and GPT overhead. In **Settings → Time & language**, check **India**, **English (India)** regional format, **India Standard Time**, and the US keyboard. Keep the USB for recovery. For Safe Mode, tap F8 right after the firmware logo.
10. Optional: add the firewall allowlist from [07-firewall.md](07-firewall.md).

---

## Changing something later

In the generator, choose **Import .xml file** and open your `autounattend.xml`. Change the setting and download a fresh file to replace the copy on the stick. Paste edits to `pe.cmd` back into section 3 and edits to a FirstLogon script into section 26 before downloading.
