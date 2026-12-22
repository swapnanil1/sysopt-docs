# 01 — Setup

[Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 02 Kernel and Secure Boot](./02-boot.md)

[Repositories](#cachyos-repositories) · [Desktop](#desktop) · [Hardware](#hardware-and-first-login) · [Shell](#shell-and-tools) · [Services](#cachyos-services)

Start here after booting Arch Minimal. If your desktop is already installed, keep it and skip the desktop choices. Check the mounts before installing packages or changing the kernel.

```bash
findmnt -M /
findmnt -M /boot
sudo findmnt --verify --verbose
```

Confirm the EFI partition is mounted at `/boot` and resolve any mount errors first. Keep the working root options. Optional filesystem changes come in guide 04.

## CachyOS repositories

```bash
/lib/ld-linux-x86-64.so.2 --help | grep supported      # need: x86-64-v3 (supported, searched)
curl https://mirror.cachyos.org/cachyos-repo.tar.xz -o cachyos-repo.tar.xz
tar xvf cachyos-repo.tar.xz && cd cachyos-repo
sudo ./cachyos-repo.sh          # imports key, installs CachyOS pacman + mirrorlists, inserts repos ABOVE [core], runs pacman -Syu
cd ..
```

`sudoedit /etc/pacman.conf`:

```ini
[options]
Color
ILoveCandy
VerbosePkgLists
ParallelDownloads = 5

[multilib]                      # uncomment both — needed for steam / lib32-*
Include = /etc/pacman.d/mirrorlist
```

Mirrors + cache:

```bash
sudo pacman -S --needed cachyos-rate-mirrors pacman-contrib   # ranks Arch AND CachyOS mirrors; never install reflector
sudo cachyos-rate-mirrors
sudo systemctl enable --now cachyos-rate-mirrors.timer paccache.timer
echo "PACCACHE_ARGS='-k2'" | sudo tee -a /etc/conf.d/pacman-contrib
```

Repo order beats version number (by design).

## Desktop

Choose **one** desktop. Skip these alternatives if you already have i3 configured. Return here after the hardware reboot for the first-login commands.

<details>
<summary>KDE Plasma</summary>

```bash
# Tier 0: core (+ the two providers named so nothing prompts)
sudo pacman -S --needed plasma-desktop qt6-multimedia-ffmpeg pipewire-pulse pipewire-jack

# login manager — ONE of:
sudo pacman -S --needed plasma-login-manager && sudo systemctl enable plasmalogin.service   # KDE's SDDM fork, Arch's default since 6.7, Wayland greeter
# sudo pacman -S --needed sddm sddm-kcm && sudo systemctl enable sddm.service                # mature, pulls xorg-server

# Tier 1: only optional deps of plasma-desktop → must be named
sudo pacman -S --needed \
  kscreen plasma-nm plasma-pa kwallet-pam \
  breeze-gtk kde-gtk-config \
  konsole dolphin kio-admin ffmpegthumbs kate ark 7zip unrar \
  spectacle plasma-systemmonitor \
  power-profiles-daemon python-gobject
sudo systemctl enable power-profiles-daemon.service

# Tier 2: pick
sudo pacman -S --needed gwenview okular kcalc kwalletmanager filelight partitionmanager kinfocenter
sudo pacman -S --needed bluedevil && sudo systemctl enable bluetooth.service
sudo pacman -S --needed kdeconnect kdeplasma-addons plasma-browser-integration plasma-disks kdegraphics-thumbnailers
sudo pacman -S --needed flatpak discover flatpak-kcm        # Discover for Flatpak/fwupd only — never packagekit-qt6
sudo pacman -S --needed cups print-manager && sudo systemctl enable cups.socket
```

After first login:

```bash
# wallet wizard: "classic blowfish", login password  → kwallet-pam unlocks it
balooctl6 suspend && balooctl6 disable      # FAST / HDD root: no file indexing

# HDD root: profile-sync-daemon. cachyos-settings' 10 s user-service stop timeout kills the shutdown write-back of a big Firefox profile → next boot restores the last hourly copy (browser logins gone). Raise it BEFORE enabling.
sudo pacman -S --needed profile-sync-daemon
mkdir -p ~/.config/systemd/user/psd.service.d && printf '[Service]\nTimeoutStopSec=120\n' > ~/.config/systemd/user/psd.service.d/override.conf
systemctl --user daemon-reload && systemctl --user enable --now psd.service
# check after the first reboot: journalctl --user -u psd.service | grep -E 'timed out|Ungraceful'   → must be empty
```

Dolphin: one extra right-click entry for archives, *Extract here, merged (terminal)* — what Ark's *Extract here* doesn't do: multi-select, every archive unpacked as-is into the current folder with no per-archive subfolder (same-named folders merge), one terminal per archive ending with "Press any key to close". Files: [`kde/extract-here-flat`](./kde/extract-here-flat) + [`kde/extract-here-flat.desktop`](./kde/extract-here-flat.desktop).

```bash
install -Dm755 kde/extract-here-flat ~/.local/bin/extract-here-flat
sed "s|@HOME@|$HOME|g" kde/extract-here-flat.desktop | install -Dm755 /dev/stdin ~/.local/share/kio/servicemenus/extract-here-flat.desktop
```

Autologin: `/etc/plasmalogin.conf` → `[Autologin]` `User=<user>` `Session=plasma` (same keys in `/etc/sddm.conf.d/autologin.conf`).

</details>

<details>
<summary>GNOME</summary>

```bash
# Tier 0
sudo pacman -S --needed \
  gnome-shell gdm gnome-control-center gnome-keyring gnome-backgrounds \
  noto-fonts wireplumber pipewire-jack power-profiles-daemon
sudo systemctl enable gdm.service power-profiles-daemon.service
sudo systemctl enable bluetooth.service        # bluez is pulled by gnome-control-center

# Tier 1
sudo pacman -S --needed \
  gnome-console gnome-text-editor loupe papers file-roller 7zip unrar gnome-calculator \
  gnome-disk-utility gnome-system-monitor gnome-tweaks seahorse \
  extension-manager gnome-shell-extension-appindicator \
  gst-plugin-pipewire gst-thumbnailers gst-libav noto-fonts-emoji

# Tier 2: pick
sudo pacman -S --needed showtime decibels snapshot gst-plugins-bad gst-plugins-ugly gst-plugin-va
sudo pacman -S --needed gnome-clocks gnome-weather gnome-characters gnome-font-viewer gnome-logs baobab
sudo pacman -S --needed gnome-calendar gnome-contacts          # pulls evolution-data-server
sudo pacman -S --needed gvfs-mtp gvfs-smb dconf-editor
sudo pacman -S --needed gnome-shell-extension-dash-to-dock gnome-shell-extension-no-overview gnome-shell-extension-caffeine gnome-shell-extension-vitals
sudo pacman -S --needed flatpak                                # CLI only; do NOT install gnome-software
sudo pacman -S --needed cups system-config-printer && sudo systemctl enable cups.socket
```

Keyring: nothing to configure. Arch's `gdm` ships `pam_gnome_keyring.so` in `/etc/pam.d/gdm-password` and `gdm-autologin` (auth, `password … use_authtok`, `session … auto_start`), and `gnome-keyring` (Tier 0) provides the module + libsecret. `~/.local/share/keyrings/login.keyring` is created at the first password login; Chromium/Electron apps encrypt their cookies with it, so a keyring that fails to unlock = every browser logged out. `seahorse` (Tier 1) is the only tool to fix a drifted keyring password — change the login password via Settings → Users, never bare `passwd`, or the two drift.

After first login:

```bash
# keyring check: must list login.keyring and return with NO unlock dialog
ls ~/.local/share/keyrings/ && secret-tool lookup x y
#   dialog appears → keyring password ≠ login password → Seahorse → Login → Change Password

gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type 'nothing'
gsettings set org.gnome.desktop.wm.preferences button-layout ':minimize,maximize,close'
systemctl --user enable --now gcr-ssh-agent.socket
# FAST / HDD root: no indexing
gsettings set org.freedesktop.Tracker3.Miner.Files index-recursive-directories "[]"
gsettings set org.freedesktop.Tracker3.Miner.Files index-single-directories "[]"
gsettings set org.freedesktop.Tracker3.Miner.Files enable-monitors false
cp /etc/xdg/autostart/localsearch-3.desktop ~/.config/autostart/ && echo Hidden=true >> ~/.config/autostart/localsearch-3.desktop

# HDD root: profile-sync-daemon. cachyos-settings' 10 s user-service stop timeout kills the shutdown write-back of a big Firefox profile → next boot restores the last hourly copy (browser logins gone). Raise it BEFORE enabling.
sudo pacman -S --needed profile-sync-daemon
mkdir -p ~/.config/systemd/user/psd.service.d && printf '[Service]\nTimeoutStopSec=120\n' > ~/.config/systemd/user/psd.service.d/override.conf
systemctl --user daemon-reload && systemctl --user enable --now psd.service
# check after the first reboot: journalctl --user -u psd.service | grep -E 'timed out|Ungraceful'   → must be empty
```

Autologin: `/etc/gdm/custom.conf` → `[daemon]` `AutomaticLoginEnable=True` `AutomaticLogin=<user>`.

</details>

<details>
<summary>Sway</summary>

```bash
# Tier 0 (ttf-dejavu first: sway needs a ttf-font provider)
sudo pacman -S --needed ttf-dejavu sway swaybg foot wmenu polkit-gnome \
  xdg-desktop-portal-wlr xdg-desktop-portal-gtk xorg-xwayland ly pipewire-pulse pipewire-jack
sudo systemctl enable ly@tty1.service && sudo systemctl disable getty@tty1.service

# Tier 1
sudo pacman -S --needed \
  waybar ttf-jetbrains-mono-nerd otf-font-awesome \
  mako swayidle swaylock wl-clipboard cliphist swappy \
  pavucontrol network-manager-applet blueman \
  thunar thunar-volman thunar-archive-plugin xarchiver gvfs gvfs-mtp tumbler \
  mousepad swayimg gnome-keyring xdg-user-dirs xdg-utils \
  nwg-look qt6ct kvantum autotiling jq
# laptop: brightnessctl kanshi      Qt5 apps: qt5ct qt5-wayland kvantum-qt5      launcher alternatives: fuzzel | wofi

# Tier 2: pick
sudo pacman -S --needed wlsunset wdisplays swayosd sway-contrib wtype wlogout
# HDD root: profile-sync-daemon. cachyos-settings' 10 s user-service stop timeout kills the shutdown write-back of a big Firefox profile → next boot restores the last hourly copy (browser logins gone). Raise it BEFORE enabling.
sudo pacman -S --needed profile-sync-daemon
mkdir -p ~/.config/systemd/user/psd.service.d && printf '[Service]\nTimeoutStopSec=120\n' > ~/.config/systemd/user/psd.service.d/override.conf
systemctl --user daemon-reload && systemctl --user enable --now psd.service
# check after the first reboot: journalctl --user -u psd.service | grep -E 'timed out|Ungraceful'   → must be empty
```

Pulled in (don't list / don't enable): wlroots, seatd (**never enable seatd.service**), polkit, grim, slurp, xdg-desktop-portal. Don't install: xf86-video-*, xorg-xhost, flameshot.

`cp /etc/sway/config ~/.config/sway/config`, then add:

```
set $menu wmenu-run
font pango:JetBrainsMono Nerd Font 11
output * bg /usr/share/backgrounds/sway/Sway_Wallpaper_Blue_1920x1080.png fill
output DP-1 mode 1920x1080@144Hz adaptive_sync on      # swaymsg -t get_outputs
input type:pointer { accel_profile flat pointer_accel 0 }
input type:keyboard xkb_numlock enabled
exec /usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1
exec mako
exec nm-applet --indicator
exec blueman-applet
exec wl-paste --watch cliphist store
exec_always autotiling
exec swayidle -w timeout 600 'swaylock -f -c 000000' timeout 900 'swaymsg "output * power off"' resume 'swaymsg "output * power on"' before-sleep 'playerctl pause; swaylock -f -c 000000'
bindsym $mod+Shift+s exec grim -g "$(slurp)" - | swappy -f -
bindsym Print        exec grim -g "$(slurp)" - | wl-copy
bindsym $mod+v       exec cliphist list | wmenu | cliphist decode | wl-copy
bar { swaybar_command waybar }
for_window [app_id="pavucontrol"] floating enable
include /etc/sway/config.d/*        # keep: env import + portal activation ships here
```

`/etc/environment`:

```
QT_QPA_PLATFORMTHEME=qt6ct
QT_QPA_PLATFORM=wayland;xcb
QT_WAYLAND_DISABLE_WINDOWDECORATION=1
_JAVA_AWT_WM_NONREPARENTING=1
```

Do **not** create `~/.config/xdg-desktop-portal/portals.conf` (sway ships one), no `exec gnome-keyring-daemon` (PAM starts it), no `MOZ_ENABLE_WAYLAND`/`GDK_BACKEND`/`ELECTRON_OZONE_PLATFORM_HINT` (obsolete).

</details>

## Hardware and first login

```bash
# audio (pipewire/wireplumber/pipewire-pulse came with the DE)
sudo pacman -S --needed pipewire-alsa pipewire-jack alsa-utils
sudo pacman -S --needed rtkit                 # SAFE: realtime priority for audio threads via RTKit

# AMD GPU (mesa is pulled by the compositor; RADV is not)
sudo pacman -S --needed vulkan-radeon lib32-mesa lib32-vulkan-radeon
sudo pacman -S --needed vulkan-tools mesa-utils libva-utils nvtop      # optional diagnostics
sudo pacman -S --needed lact && sudo systemctl enable --now lactd.service    # fan curve / power limit / monitoring (corectrl replacement)

# Bluetooth (bluez pulled by bluedevil / gnome-control-center / blueman)
sudo pacman -S --needed bluez-utils && sudo systemctl enable --now bluetooth.service

# fonts (noto-fonts came with the DE)
sudo pacman -S --needed noto-fonts-emoji ttf-liberation ttf-dejavu ttf-jetbrains-mono ttf-nerd-fonts-symbols-mono
# optional: noto-fonts-cjk (299 MiB) · paru -S ttf-ms-fonts

# storage & archives
sudo pacman -S --needed exfatprogs smartmontools 7zip unrar zip unzip
sudo pacman -S --needed hdparm                # HDD boxes: activates cachyos-settings' no-spindown rule
# GNOME: sudo pacman -S --needed gvfs-mtp gvfs-smb     KDE: kio-extras already covers mtp:/ smb:/

# For local setup. Allow required remote access before enabling the firewall.
sudo pacman -S --needed ufw
sudo ufw default deny incoming && sudo ufw default allow outgoing && sudo ufw enable

# flatpak (optional; Flathub remote is added by the package)
sudo pacman -S --needed flatpak
```

LACT fan curves on RDNA3/4 need OverDrive — add to the cmdline in guide 02 (SAFE value = default mask | 0x4000):

```bash
printf 'amdgpu.ppfeaturemask=0x%x\n' "$(( $(cat /sys/module/amdgpu/parameters/ppfeaturemask) | 0x4000 ))"
```

Reboot into the desktop after installing its drivers and services:

```bash
sudo reboot
```

Log in, complete your chosen desktop guide's **after first login** section if it has one, then continue to [shell and CLI tools](#shell-and-tools).

## Shell and tools

```bash
# Optional: sudo pacman -S --needed fish && chsh -s /usr/bin/fish       # your user only; never root's shell
sudo pacman -S --needed paru                                   # [cachyos] binary — no makepkg
sudo pacman -S --needed man-db man-pages git rsync openssh eza bat fd ripgrep fzf zoxide btop usbutils lm_sensors wl-clipboard
sudo pacman -S --needed fastfetch duf dust tealdeer jq doggo mtr dmidecode wget && tldr --update
sudo sensors-detect
sudo pacman -S --needed neovim tree-sitter-cli lazygit      # LazyVim needs tree-sitter-cli; not pynvim/nodejs
```

For Bash, include `export PATH="$HOME/.local/bin:$PATH"` in `~/.bashrc`. Reserve `z` for Zed if you use that shortcut.

<details>
<summary>Optional fish and paru preferences</summary>

`~/.config/fish/config.fish`:

```fish
set -gx EDITOR nvim
set -gx VISUAL nvim
fish_add_path -g ~/.local/bin
if status is-interactive
    set -g fish_greeting
    abbr -a update  'sudo pacman -Syu && paru -Sua'
    abbr -a pi      'sudo pacman -S --needed'
    abbr -a prs     'sudo pacman -Rns'
    abbr -a ps      'pacman -Ss'
    abbr -a pq      'pacman -Qs'
    abbr -a orphans 'sudo pacman -Rns (pacman -Qtdq)'
    abbr -a pa      'paru -S'
    abbr -a vim     nvim
    if type -q eza
        alias ls  'eza --group-directories-first --icons=auto'
        alias ll  'eza -l --group-directories-first --icons=auto --git'
        alias la  'eza -la --group-directories-first --icons=auto --git'
        alias lt  'eza --tree --level=2 --icons=auto'
    end
    type -q bat;    and alias cat 'bat --paging=never'
    type -q fzf;    and fzf --fish | source
end
```

`~/.config/paru/paru.conf`:

```ini
[options]
PgpFetch
Devel
Provides
DevelSuffixes = -git -cvs -svn -bzr -darcs -always -hg -fossil
BottomUp
SudoLoop
CleanAfter
RemoveMake = ask
NewsOnUpgrade
UpgradeMenu
```

</details>

<details>
<summary>Optional zsh preferences</summary>

zsh `~/.zshrc` (write it before the first launch or `zsh-newuser-install` runs):

```zsh
export EDITOR=nvim VISUAL=nvim
typeset -U path; path=(~/.local/bin $path)
HISTFILE=~/.zsh_history; HISTSIZE=50000; SAVEHIST=50000
setopt HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE SHARE_HISTORY AUTO_CD
autoload -Uz compinit && compinit
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}'
alias update='sudo pacman -Syu && paru -Sua' pi='sudo pacman -S --needed' prs='sudo pacman -Rns' pq='pacman -Qs' vim=nvim
alias orphans='sudo pacman -Rns $(pacman -Qtdq)'
command -v eza >/dev/null && alias ls='eza --group-directories-first --icons=auto' ll='eza -l --group-directories-first --icons=auto --git' la='eza -la --group-directories-first --icons=auto --git'
command -v bat >/dev/null && alias cat='bat --paging=never'
command -v fzf    >/dev/null && source <(fzf --zsh)
source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh   # last
```

</details>

## CachyOS services

```bash
sudo pacman -S --needed cachyos-settings power-profiles-daemon python-gobject   # pulls zram-generator, ananicy-cpp, cachyos-ananicy-rules
sudo systemctl enable --now ananicy-cpp.service power-profiles-daemon.service systemd-resolved.service systemd-timesyncd.service
# point applications at the resolver only after its service is running
sudo ln -sf ../run/systemd/resolve/stub-resolv.conf /etc/resolv.conf
# optional, decoration only: sudo pacman -S cachyos-hello
```

This enables zram and Ananicy. For a temporary performance profile, run `game-performance <command>`.

The reboot in guide 02 activates zram.

Do **not** install: `cachyos-hooks` (rebrands `/etc/os-release`), `chwd`, `cachyos-kernel-manager`, any `*-meta`, `gamemode` (conflicts with ananicy-cpp).

---

[Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 02 Kernel and Secure Boot](./02-boot.md)
