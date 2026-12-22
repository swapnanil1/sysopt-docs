# 02 — Kernel and Secure Boot

[← 01 Setup](./01-setup.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 03 Tuning](./03-tuning.md)

[Personal signing](#personal-signing) · [EAC first](#eac-signing) · [Already using EAC](#existing-eac-installation) · [Rename or edit](#edit-the-daily-entry) · [Recovery](#recovery)

Start after [01 Setup](./01-setup.md) with x86-64 systemd-boot and the EFI system partition (ESP) at `/boot`. Run Bash examples from this guide's directory. Keep a working rescue USB. The daily entry is **CachyOS**. The gaming route adds **CachyOS (EAC)**.

## Check the installation

```bash
findmnt -M /boot
df -h /boot
sudo bootctl status
sudo bootctl list
cat /etc/kernel/cmdline
cat /proc/cmdline
findmnt -no SOURCE,FSTYPE,FSROOT /
```

Expect systemd-boot and a writable FAT ESP at /boot. On a fresh install confirm the working Type #2 Arch entry. Confirm space for both images and temporary build files. Stop for a different boot layout. Back up any existing presets before editing.

### Command line

Keep the working root, subvolume, encryption and resume options in `/etc/kernel/cmdline` on one line. For Btrfs preserve `rootflags=subvol=@` where applicable. Omit bootloader-supplied `initrd=` and `BOOT_IMAGE=`. Review the running kernel line before using any options. Keep hardware options required by [hardware setup](./01-setup.md#hardware-and-first-login). Use `lockdown=integrity` for the personal UKI if required by your policy. Confirm module compatibility first. UKI signing does not enroll DKMS module keys. Leave CPU tuning for [CPU profiles](./03-tuning.md#cpu-profiles).

## Secure Boot

Run diagnostic commands from the directory containing this guide. Choose one signing route. Both end with Secure Boot enabled in User Mode. Setup Mode is the temporary enrollment state. Switching enforcement off alone does not put firmware in Setup Mode.

| Situation | Next step |
|---|---|
| Daily kernel only, signed with your keys | [A — Personal Secure Boot](#personal-signing) |
| Gaming and daily use, install EAC first | [B — CachyOS EAC](#eac-signing) |
| EAC already works, stock kernel missing from menu | [Migrate the stock preset](#existing-eac-installation) |
| Failed update or firmware reset | [Recovery](#recovery) |

Before changing keys, keep working rescue media, disk passphrases, BitLocker recovery keys where applicable and an encrypted offline backup of existing `/var/lib/sbctl`. Record firmware settings and export existing keys using the firmware facilities. Review hardware and option ROM trust requirements. Keep Microsoft trust. Never reset a working enrollment as a routine update.

## Personal signing

For personal systemd-boot and owner-signed UKIs. **Stop if EAC is installed** or `pacman -Q systemd-boot-cachyos-signed` succeeds. Use [route B](#eac-signing) for that installation.

[Build the stock UKI](#build-the-stock-uki) first. Keep the working Arch UKI. With enforcement off, [test CachyOS once](#test-once) and return here.

### Personal keys

Review the [recovery prerequisites](#secure-boot). Check `sudo sbctl status` and `sudo sbctl list-files`. For an existing trusted owner setup, preserve keys and skip enrollment. For first enrollment only, use the board's documented Setup Mode procedure after backing up trust data. Confirm Setup Mode enabled and enforcement off. If firmware keys or required third-party certificates are uncertain, stop.

Create keys **only on a new installation without an existing key set** and back them up offline.

```bash
sudo sbctl create-keys
```

Sign the loader source to its paired output and register the stock UKI. This assumes the x86-64 loader at the standard location. Inspect errors before continuing. Avoid signing Microsoft files.

```bash
loader=/usr/lib/systemd/boot/efi/systemd-bootx64.efi
sudo sbctl sign -s -o "$loader.signed" "$loader"
sudo sbctl sign -s /boot/EFI/Linux/arch-linux-cachyos.efi
sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem "$loader.signed"
sudo bootctl update
```

Check both ESP copies with the owner certificate. If update skipped a same-version unsigned copy, first confirm systemd-boot owns the fallback path, back it up and review [recovery](#recovery) before reinstalling. Sign any retained recovery UKI separately, e.g. `sudo sbctl sign -s /boot/EFI/Linux/arch-linux.efi` for that exact existing image.

```bash
sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/systemd/systemd-bootx64.efi
sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/BOOT/BOOTX64.EFI
sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/Linux/arch-linux-cachyos.efi
```

Only for initial Setup Mode enrollment, after checking the planned trust set is sufficient for your hardware, run `sudo sbctl enroll-keys --microsoft`. Respect any firmware or option ROM warnings. Enable Secure Boot in firmware, confirm `sudo sbctl status` reports User Mode with enforcement on, then [test the signed UKI](#test-once) and [finish](#finish-after-verification).

Reference: [sbctl commands](https://man.archlinux.org/man/sbctl.8.en).

## EAC signing

Run [CachyOS EAC setup](https://wiki.cachyos.org/configuration/easy_anti_cheat/) from the working Arch kernel on a fresh system. Install the daily CachyOS kernel **after** the gaming boot works. An existing personal CachyOS UKI can also be the starting point. The script uses the running kernel options, so check `cat /proc/cmdline` for the correct root and avoid snapshots. If EAC already works, [skip setup](#existing-eac-installation).

| Artifact | Required signer |
|---|---|
| Stock UKI and other ordinary UKIs | Your sbctl owner key |
| EAC kernel, packaged signed systemd-boot and both ESP loader copies | CachyOS alone |
| EAC boot entry and separate initramfs | Generated by upstream tooling. Leave these outside UKI conversion. |

### Prepare

Review the [recovery prerequisites](#secure-boot). Enable UEFI, TPM 2.0 and IOMMU in firmware. Check the fallback loader path belongs to systemd-boot before letting setup replace it. Keep Microsoft trust.

- **Fresh installation** — prepare firmware Setup Mode with enforcement off. Review the enrollment prompt including Microsoft and CachyOS trust. Let the tool manage enrollment. Back up the new sbctl keys offline.
- **Already using personal sbctl keys** — keep Secure Boot enabled. Confirm the original keys including the KEK are available. The tool can append the CachyOS CA to db. It takes over systemd-boot signing and may replace the personally signed loader. If it cannot authorize the change, stop and investigate before changing firmware keys.

```bash
sudo pacman -S --needed cachyos-settings sbctl sbsigntools binutils python  # Setup and verification tools
sudo sbctl status      # Check firmware mode before enrollment
sudo sbctl list-files  # Review saved signing jobs before replacing the loader
sudo eac-setup         # Install the EAC kernel, signed loader, certificate and entry
```

Review output before rebooting. On this systemd-boot layout the upstream tool generates `cachyos-eac.conf`, pointing at `/vmlinuz-linux-cachyos-eac` and `/initramfs-linux-cachyos-eac.img`. This is the only split-image exception. The tool can sign ordinary bare kernels. Check the actual UKI separately.

### Verify EAC before removing anything

Confirm the owner certificate and CachyOS CA were enrolled by setup. Check the vendor signatures on the EAC kernel and both loader copies. Each must have exactly one signature and pass verification. Stop on any failure. Never use `sbctl sign-all` to repair this layout.

```bash
(
    set -eu  # Stop this check at the first failed command or unset variable.
    ca=/usr/share/cachyos-eac/cachyos-eac-ca.crt
    for image in /boot/vmlinuz-linux-cachyos-eac /boot/EFI/systemd/systemd-bootx64.efi /boot/EFI/BOOT/BOOTX64.EFI; do
        sudo sbverify --list "$image"  # Expect only signature 1
        sudo sbverify --cert "$ca" "$image"  # Verify CachyOS trust
    done
    sudo bootctl list  # Check cachyos-eac.conf and its initrd
)
```

If Secure Boot is off, enable it in firmware and select **CachyOS (EAC)** in the menu. If already enabled, save work and run `sudo eac-setup boot` for an immediate one-time reboot. In the gaming boot run

```bash
uname -r            # Must end in -cachyos-eac
sudo sbctl status   # Secure Boot enabled, Setup Mode disabled
sudo eac-status     # Review the EAC checks
sudo bootctl list   # Confirm cachyos-eac.conf is selected
```

Stop if any check fails. If the daily UKI already exists, [verify both entries](#verify) and [finish](#finish-after-verification). Otherwise keep the tested EAC entry as the temporary default with `sudo bootctl set-default cachyos-eac.conf`. Confirm it with `sudo bootctl list`, then [retire the Arch kernel](#retire-the-arch-kernel).

## Retire the Arch kernel

Skip removal if `pacman -Q linux` reports no package. Proceed only from the verified replacement with its boot entry set as default. On the EAC-first route this temporarily leaves only the gaming kernel.

```bash
uname -r                              # Check the running replacement again
sudo bootctl list                     # Record the old Arch entry's exact path
sudo cat /etc/mkinitcpio.d/linux.preset  # Identify the old kernel and image outputs
sudo sbctl list-files                 # Look for jobs referencing those exact paths
```

Remove only saved jobs for the retiring kernel, using the listed input path, for example `sudo sbctl remove-file /boot/EFI/Linux/arch-linux.efi` if listed. This removes a signing job, not the image. Review the package transaction and cancel if it removes anything still needed.

```bash
sudo pacman -Rns linux                # Remove only the original kernel and unused dependencies
sudo bootctl list                     # Check for a stale boot entry
sudo ls -l /boot /boot/EFI/Linux /etc/mkinitcpio.d  # Inspect remaining files
```

- A modified preset can remain as `linux.preset.pacsave`. Leave it alone. `mkinitcpio -P` loads only `*.preset`. An active `linux.preset` pointing to a missing kernel can break that command. The lowercase `-p linux-cachyos` builds only the named preset.
- For a suspected leftover, compare the exact path with the recorded preset, check `pacman -Qo /exact/path`, and inspect any UKI with `sudo bootctl kernel-inspect /exact/path`. An unowned file alone proves nothing. Only after confirming the old package is gone and no retained entry needs the file, move that specific stale image or active preset to a unique backup under `/root`. Recheck `sudo bootctl list`. Never use a wildcard for cleanup.

**EAC first:** [install the daily kernel](#existing-eac-installation). **Personal only:** [continue to tuning](./03-tuning.md).

## Existing EAC installation

Keep the verified EAC default while adding the daily kernel. Confirm the [root options](#command-line) in /etc/kernel/cmdline before building. Check `sudo sbctl list-files` for [protected registrations](#a-signature-looks-wrong) before package changes. If the daily kernel is missing or still generates a loose initramfs, [build the stock UKI](#build-the-stock-uki). If it already has a UKI, [edit the daily entry](#edit-the-daily-entry) only as needed. Leave the EAC preset, keys and loader intact.

## Build the stock UKI

```bash
sudo pacman -S --needed linux-cachyos sbctl sbsigntools binutils python
sudo mkdir -p /boot/EFI/Linux  # systemd-boot discovers UKIs here
sudo cp -an /etc/mkinitcpio.d/linux-cachyos.preset /root/linux-cachyos.preset.before-uki  # Keep first backup
```

Check `sudo bootctl list` before overwriting any existing image. Use the following daily entry settings.

### Edit the daily entry

The filename is the stable entry ID. The visible title comes from `PRETTY_NAME` inside the UKI. Without an override, the default is often **Arch Linux**. Use `sudoedit /etc/kernel/cachyos.os-release` to create this small metadata file. Change only the title to customize the menu. Leave the system's `/etc/os-release` untouched.

```ini
NAME="Arch Linux"
ID=arch
PRETTY_NAME="CachyOS"
```

Edit `sudoedit /etc/mkinitcpio.d/linux-cachyos.preset`. Keep one copy of each assignment. Disable `default_image` for this kernel. Merge any existing options into the options array.

```bash
ALL_kver="/boot/vmlinuz-linux-cachyos"  # Kernel used to build the image
PRESETS=('default')                     # Build only the daily image
default_uki="/boot/EFI/Linux/arch-linux-cachyos.efi"  # Stable signed output path
default_options=(--osrelease /etc/kernel/cachyos.os-release)  # Embed the menu title
```

For permanent kernel options use `sudoedit /etc/kernel/cmdline` and preserve the [root options](#command-line). Secure Boot ignores ordinary menu overrides for a UKI with an embedded command line. Never copy the EAC flags into the daily preset.

After changing the title, preset or parameters, run each command separately. Stop at any error.

```bash
sudo mkinitcpio -p linux-cachyos  # Rebuild only the daily UKI and run its signing hook
sudo bootctl kernel-inspect /boot/EFI/Linux/arch-linux-cachyos.efi  # Check kernel version and root
sudo bootctl list  # Confirm the title and Type #2 ID arch-linux-cachyos.efi
```

**Personal first install:** with enforcement off, [test once](#test-once), then [continue with key enrollment](#personal-keys). **EAC or existing Secure Boot:** [verify signatures](#verify) before rebooting. For a known new unsigned image only, sign that exact UKI with `sudo sbctl sign -s /boot/EFI/Linux/arch-linux-cachyos.efi` and verify again. Investigate unexpected signatures. Then [test once](#test-once) and [finish](#finish-after-verification).

### Test once

Check `sudo bootctl list` for the exact ID below. With enforcement enabled, first verify the UKI against your enrolled owner certificate as described in [maintenance](#maintenance). Save work before rebooting.

```bash
sudo bootctl set-oneshot arch-linux-cachyos.efi && sudo systemctl reboot
```

After boot, check the **selected** entry, kernel release and root options. Expect the stock `-cachyos` suffix. A return to the old kernel means the test failed.

```bash
sudo bootctl status
sudo bootctl list
uname -r
cat /proc/cmdline
```

## Finish after verification

With Secure Boot enabled, repeat the one-shot test if the earlier boot was unsigned. Confirm User Mode, the selected stock UKI, a working desktop, and the [signature checks](#verify). On route B test EAC too. Then make the stock UKI persistent. Keep a short menu timeout for manual selection.

```bash
sudo bootctl set-default arch-linux-cachyos.efi  # Select the tested daily UKI by ID
sudo bootctl set-timeout 3                       # Show the menu for three seconds
sudo bootctl list
```

After a normal reboot, check `uname -r` ends in `-cachyos`. Run `sudo python3 -I scripts/uki-check.py --daily` to check the title and default. For a custom title add `--title "My title"`. On the personal route [retire the Arch kernel](#retire-the-arch-kernel) if still present. For gaming use `sudo eac-setup boot` after saving work. [Continue to tuning](./03-tuning.md).

## Maintenance

### Verify

```bash
sudo bootctl status
sudo bootctl list
sudo sbctl list-files
sudo python3 -I scripts/uki-check.py
```

The [read-only checker](./scripts/uki-check.py) checks the documented stock UKI and standard loader paths. It detects the EAC preset automatically. Add `--eac` to require the mixed layout even if the preset is missing. It checks the firmware db for the exact public certificates, the files' signatures and menu discovery. Nonzero means failed or incomplete checks. It cannot prove firmware acceptance, game compatibility, or a successful boot. Confirm additional UKIs separately with `sudo sbverify --cert /var/lib/sbctl/keys/db/db.pem /boot/EFI/Linux/NAME.efi` using the actual filename.

### Updates and additional kernels

- Use normal full pacman updates. Before updating, inspect `sudo sbctl list-files`. On EAC systems exclude all EAC artifacts, the systemd-boot binary and its `.signed` output, and the normal and fallback loader copies. See [recovery](#recovery) if registered.
- The [mkinitcpio preset](https://man.archlinux.org/man/mkinitcpio.8.en) selects a UKI output. The EAC package's `/etc/initcpio/post/sbctl` skips CachyOS-signed images and delegates other images to `/usr/lib/initcpio/post/sbctl`. Check the signature after rebuilds. A hook signature alone need not create a saved job.
- The pacman sbctl hook already runs `sign-all -g` for saved jobs. Avoid manual blanket signing, including piping failed `sbctl verify` results into a signer. The owner key cannot validate a vendor signature. Use the CachyOS CA and count signatures on protected binaries.
- After a loader update verify both ESP copies. The EAC package hook for a separate `EFI/cachyos-eac` directory does not cover this layout. Check the packaged `.signed` source against the correct certificate first. For a verified newer signed source, `sudo bootctl update` uses the signed sibling. Verify again before rebooting.
- For ordinary kernel options, edit `/etc/kernel/cmdline`, rebuild only `sudo mkinitcpio -p linux-cachyos`, inspect with `sudo bootctl kernel-inspect /boot/EFI/Linux/arch-linux-cachyos.efi`, then verify. To refresh EAC options, run `sudo eac-setup` from a tested normal boot only after reviewing the options it will inherit.
- To try another ordinary kernel, install its package using pacman. Follow [the stock UKI procedure](#build-the-stock-uki) with its own package name, preset, vmlinuz and unique UKI path. Verify its owner signature and exact entry ID before a one-shot test. Keep stock as the default. Never convert the EAC preset.

## Recovery

### A build failed or the one-shot boot failed

Keep the working default. Hold Space at systemd-boot startup to choose the previously tested image. If still in Linux, clear a pending test with `sudo bootctl set-oneshot ""`. Check `findmnt -M /boot`, free space, the active preset, `/etc/kernel/cmdline` and `sudo bootctl list`. Correct the cause and rebuild just the affected preset. Always [verify](#verify) before retrying.

To undo the [stock preset migration](#existing-eac-installation), compare `sudo diff -u /root/linux-cachyos.preset.before-uki /etc/mkinitcpio.d/linux-cachyos.preset` first. If the only changes are the intended output and metadata options, restore the backup with `sudo cp -p /root/linux-cachyos.preset.before-uki /etc/mkinitcpio.d/linux-cachyos.preset`. This leaves the EAC preset and current ESP files intact. A stale UKI may remain discoverable. Keep it unselected until repaired or reviewed.

### A signature looks wrong

Check `sudo sbctl list-files`. If a protected binary is registered, use `sudo sbctl remove-file /exact/registered/path` with the saved input path. This removes a signing job. It cannot undo an extra signature. Do this before package changes. Leave ordinary UKI registrations intact.

For EAC, inspect the kernel and repeat for the packaged signed loader and both ESP copies.

```bash
sudo sbverify --list /boot/vmlinuz-linux-cachyos-eac
sudo sbverify --cert /usr/share/cachyos-eac/cachyos-eac-ca.crt /boot/vmlinuz-linux-cachyos-eac
```

Expect exactly one signature and successful vendor verification. For a damaged EAC chain use the [upstream repair procedure](https://wiki.cachyos.org/configuration/easy_anti_cheat/) from a working ordinary boot. Review `sudo eac-setup` prompts. It can reinstall packages, replace loader files and recreate the EAC entry. Verify both paths again. Never add a personal signature to a protected file.

For personal-only installations verify the owner-signed loader source before using `sudo bootctl update`. If the same-version copy was skipped, confirm that systemd-boot owns both destinations and back them up before `sudo bootctl --no-variables install`. This can replace the fallback loader. Verify both copies afterward.

### Firmware reset or no bootable entry

Check UEFI mode, boot order, TPM and Secure Boot state. A missing firmware entry and lost signing trust are different failures. Try the firmware file picker for the verified `EFI/systemd/systemd-bootx64.efi` or `EFI/BOOT/BOOTX64.EFI`. If rescue media requires it, temporarily disable enforcement while retaining keys. Have disk recovery credentials ready.

From trusted rescue media mount the correct root (including Btrfs subvolume if applicable) and the ESP at its installed location under that root before using arch-chroot. Confirm the mounted paths. Restore existing keys from encrypted backup if needed. Do not create replacement keys as a troubleshooting step. Check firmware enrollment and use the matching [personal](#personal-signing) or [EAC](#eac-signing) procedure. Re-enable enforcement and test both configured paths.

---

[← 01 Setup](./01-setup.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 03 Tuning](./03-tuning.md)
