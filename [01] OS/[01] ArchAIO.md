# Arch Minimal to CachyOS

Start with archinstall **Minimal**, systemd-boot, unified kernel images, the EFI partition mounted at `/boot`, NetworkManager and a user in `wheel`. The filesystem examples cover ext4 and Btrfs with `@` and `@home`. Use Bash for the command blocks and substitute your own device identifiers.

**Already running EAC?** [Add the stock CachyOS UKI](./arch/02-boot.md#existing-eac-installation) · [Check signatures](./arch/02-boot.md#verify) · [Recover a failed boot](./arch/02-boot.md#recovery)

## Fresh installation

Follow the files in numerical order. If you already have a desktop, start with 01 and skip the desktop installation section.

| Guide | What to do |
|---|---|
| [01 Setup](./arch/01-setup.md) | Check mounts, add CachyOS repositories, set up the desktop, drivers, shell and services. |
| [02 Boot](./arch/02-boot.md) | Choose personal signing or [EAC first](./arch/02-boot.md#eac-signing). Verify the daily CachyOS UKI before making it the default. |
| [03 Tuning](./arch/03-tuning.md) | Review CPU profiles, sysctl and optional services. |
| [04 Storage](./arch/04-storage.md) | Review filesystem options, add swap or HDD tuning if needed, then take a Timeshift baseline. |
| [05 Applications](./arch/05-apps.md) | Install Zed and the applications you use. |

For an existing installation, jump directly to [CPU profiles](./arch/03-tuning.md#cpu-profiles), [Timeshift](./arch/04-storage.md#timeshift) or [Zed](./arch/05-apps.md#zed-and-applications).
