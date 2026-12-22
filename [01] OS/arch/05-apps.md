# 05 — Applications

[← 04 Storage and snapshots](./04-storage.md) · [Arch guide](../%5B01%5D%20ArchAIO.md)

[Zed](#zed-and-applications) · [Other applications](#other-applications) · [Android webcam](#android-webcam)

## Zed and applications

After the [baseline snapshot](./04-storage.md#timeshift), choose the applications you need. The examples use `paru` and `game-performance` from guide 01.

### Primary IDE — Zed

Install the Arch package and give its `zeditor` executable two short names. Skip `z` if you use zoxide. Keep `~/.local/bin` on your shell's PATH.

```bash
sudo pacman -S --needed zed
mkdir -p ~/.local/bin
command -v zed >/dev/null || ln -s /usr/bin/zeditor ~/.local/bin/zed
command -v z >/dev/null || ln -s /usr/bin/zeditor ~/.local/bin/z
export PATH="$HOME/.local/bin:$PATH"
zed --version
zed .    # open the current folder, also available as z .
```

For the i3 setup with the `focus-or-launch` helper, replace the editor matcher and Mod+i binding in `~/.config/i3/config`. Keep the existing workspace 2 assignment.

```i3
set $editor (?i)^(dev[.]zed[.]Zed|zed)$
bindsym $mod+i exec --no-startup-id $tools/focus-or-launch 2 '$editor' zeditor
```

Validate and reload with `i3 -C -c ~/.config/i3/config && i3-msg reload`. Terminal editors and file associations remain independent.

### Other applications

For a phone camera in browsers, OBS or calls, see the optional [Android USB webcam guide](#android-webcam).

```bash
# Steam / Proton
sudo pacman -S --needed lib32-vulkan-radeon ttf-liberation steam
sudo pacman -S --needed proton-cachyos-slr                      # per-game; keep Valve Proton as global default
sudo pacman -S --needed protonplus                              # GE-Proton fetcher (GTK) — KDE: protonup-qt ([cachyos], not AUR)
sudo pacman -S --needed mangohud lib32-mangohud gamescope lib32-gamescope
sudo pacman -S --needed umu-launcher lutris heroic-games-launcher-bin protontricks
sudo pacman -S --asdeps --needed wine-mono wine-gecko           # wine got pulled by protontricks; no lib32 tiers needed (new-WoW64)

# browsers / dev
sudo pacman -S --needed firefox                                 # chromium | brave-bin | zen-browser-bin | vivaldi
sudo pacman -S --needed neovim intellij-idea-community-edition nodejs npm uv go rustup && rustup default stable
sudo pacman -S --needed docker docker-compose && sudo systemctl enable --now docker.socket && sudo usermod -aG docker "$USER"

# media / comms / utils
sudo pacman -S --needed mpv obs-studio spotify-launcher telegram-desktop vesktop keepassxc qbittorrent syncthing localsend fastfetch btop nvtop
sudo pacman -S --needed coolercontrol && sudo systemctl enable --now coolercontrold      # [cachyos], not the AUR -bin
paru -S rustdesk-bin
sudo pacman -S --needed android-tools android-file-transfer && sudo usermod -aG adbusers "$USER"
sudo pacman -S --needed libreoffice-fresh                       # or onlyoffice-bin ([cachyos])

```

`~/.config/MangoHud/MangoHud.conf`:

```
fps
frametime
frame_timing=1
cpu_stats
cpu_temp
gpu_stats
gpu_temp
ram
vram
position=top-left
toggle_hud=Shift_L+F2
background_alpha=0.2
font_size=20
```

`~/.config/environment.d/gaming.conf`: `MESA_SHADER_CACHE_MAX_SIZE=12G`

Steam launch options (one `%command%`):

```
game-performance mangohud %command%
gamescope -W 1920 -H 1080 -r 144 -f --mangoapp -- %command%
PROTON_FSR4_UPGRADE=1 %command%            # GE / CachyOS Proton
PROTON_NO_NTSYNC=1 %command%               # opt-OUT; NTSync is default-on
PROTON_LOG=1 / DXVK_HUD=fps,frametimes,compiler / MESA_VK_WSI_PRESENT_MODE=immediate
```

## Android webcam

Try the phone's native USB webcam mode first. Otherwise use Android 12+, scrcpy 2.2+, a USB data cable and a kernel-supplied, trusted `v4l2loopback` module. Keep Secure Boot and lockdown enabled.

```bash
sudo pacman -Syu --needed scrcpy android-tools android-udev v4l-utils psmisc mpv
```

If the kernel changed, [verify the UKI](./02-boot.md#verify) and reboot first.

```bash
uname -r
sudo sbctl status
cat /sys/kernel/security/lockdown
modinfo v4l2loopback | grep -E 'filename|vermagic|signer'
pacman -Qo "$(modinfo -n v4l2loopback)"
v4l2-ctl --list-devices
lsmod | grep v4l2loopback
```

Check the kernel version matches, the module is supplied by the kernel package and `/dev/video10` is free. Choose another number throughout if needed. For an unloaded module, test once. Stop if the load fails. A UKI signature alone cannot establish module trust.

```bash
sudo modprobe v4l2loopback devices=1 video_nr=10 card_label="Android Rear Camera" exclusive_caps=1
v4l2-ctl --list-devices
```

For persistence after a successful test, first check that neither configuration file already exists.

```bash
printf '%s\n' \
  'options v4l2loopback devices=1 video_nr=10 card_label="Android Rear Camera" exclusive_caps=1' \
  | sudo tee /etc/modprobe.d/android-webcam.conf
```

Load the virtual camera automatically at boot:

```bash
printf '%s\n' 'v4l2loopback' \
  | sudo tee /etc/modules-load.d/android-webcam.conf
```

Enable USB debugging, approve this PC on the phone and confirm `adb devices -l` says `device`. Pick the rear camera ID from the list. Start the stream before opening the browser or OBS camera selector.

```bash
adb devices -l
scrcpy --list-cameras
scrcpy \
  --video-source=camera \
  --camera-id=0 \
  --max-size=1280 \
  --camera-ar=16:9 \
  --camera-fps=30 \
  --video-codec=h264 \
  --no-audio \
  --no-video-playback \
  --v4l2-sink=/dev/video10
```

Select **Android Rear Camera**. Test with `mpv av://v4l2:/dev/video10`. For an unsupported mode check `scrcpy --list-camera-sizes`. For module errors check `sudo journalctl -k -b`. Stop with Ctrl+C. To undo persistence, remove only the two `android-webcam.conf` files you created and reboot. Revoke USB debugging authorization when done.

[Camera options](https://github.com/Genymobile/scrcpy/blob/master/doc/camera.md) · [V4L2 output](https://github.com/Genymobile/scrcpy/blob/master/doc/v4l2.md)

---

[← 04 Storage and snapshots](./04-storage.md) · [Arch guide](../%5B01%5D%20ArchAIO.md)
