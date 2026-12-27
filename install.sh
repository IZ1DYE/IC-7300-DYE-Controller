#!/bin/bash
set -euo pipefail
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd)
app_user=ic7300
app_home=/home/ic7300
headless=0
update_action=""
for option in "$@"; do
    case "$option" in
      --headless) headless=1 ;;
      --update|--rollback) update_action="$option" ;;
      *) echo "Opzione non valida: $option" >&2; exit 2 ;;
    esac
done
if [ "$(id -u)" -ne 0 ]; then
    echo "Avvia il file con sudo." >&2; exit 1
fi
prepare_deepcw() {
    # The installer directory is private to root. Pass only the helper on stdin.
    # Optional runtime failures must leave the conventional decoder available.
    if ! (cd / && timeout -k 5s 120s runuser -u "$app_user" -- /usr/bin/env -i \
            HOME="$app_home" PATH=/usr/bin:/bin LANG=C.UTF-8 /usr/bin/python3 -I -B -) \
            < "$here/app/ic7300_deepcw_runtime.py"; then
        echo "AI CW opzionale non disponibile. CW standard attivo. Riprova con AI CW ON. / Standard CW active. Retry with AI CW ON." >&2
    fi
}
if [ -n "$update_action" ]; then
    if [ "$update_action" = --update ]; then
        python3 "$here/system/ic7300-update-files" --update "$here"
        prepare_deepcw
        exit 0
    fi
    exec python3 "$here/system/ic7300-update-files" --rollback
fi
if [ "$(dpkg --print-architecture)" != armhf ]; then
    echo "Richiesto Raspberry Pi OS 32 bit (armhf)." >&2; exit 1
fi
. /etc/os-release
if [ "${VERSION_CODENAME:-}" != trixie ]; then
    echo "Richiesto Raspberry Pi OS 13 Trixie, compatibile con i binari inclusi." >&2; exit 1
fi
if [ ! -e /boot/firmware/config.txt ]; then
    echo "Configurazione di boot Raspberry Pi non rilevata." >&2; exit 1
fi
if systemctl is-active --quiet ic7300-panel.service; then
    if ! python3 - <<'PY'
import json,urllib.request
try:
    with urllib.request.urlopen("http://127.0.0.1:8080/state",timeout=4) as response:
        s=json.load(response)
    assert s.get("transmitting") is False
    assert not any(s.get(k) for k in ("ft8TxBusy","mskTxBusy","js8TxBusy","swrScanRunning","antennaMeasuring","antennaComparing","marineRx"))
except Exception:
    raise SystemExit(1)
PY
    then echo "Interrompi MARINE RX o eventuali sequenze TX e riprova in RX." >&2; exit 1; fi
fi
echo "Installazione dipendenze Raspberry Pi OS…"
export DEBIAN_FRONTEND=noninteractive
apt-get update
packages=(python3 python3-numpy python3-pil python3-serial python3-dbus python3-gi python3-gi-cairo python3-cairo python3-requests libhamlib-utils wsjtx wsjtx-data direwolf alsa-utils network-manager iw dnsmasq-base avahi-daemon openssl sudo libfftw3-single3 libcurl4t64 libqt5core5t64 libqt6core6t64 libgfortran5 tesseract-ocr tesseract-ocr-eng fonts-dejavu-core fonts-dejavu-mono)
if [ "$headless" = 0 ]; then
    packages+=(rpd-wayland-core lightdm labwc wlopm gir1.2-gtk-3.0 gir1.2-webkit2-4.1 pipewire-pulse libqrencode4)
fi
apt-get install -y "${packages[@]}"
if ! id "$app_user" >/dev/null 2>&1; then
    useradd --create-home --home-dir "$app_home" --shell /bin/bash "$app_user"
fi
if [ "$(getent passwd "$app_user" | cut -d: -f6)" != "$app_home" ]; then
    echo "L'account ic7300 ha una home diversa da $app_home." >&2; exit 1
fi
for group in dialout audio video input render tty spi gpio i2c; do
    if getent group "$group" >/dev/null; then usermod -aG "$group" "$app_user"; fi
done
group=$(id -gn "$app_user")
config="$app_home/.config/ic7300-web"
install -d -m 755 -o "$app_user" -g "$group" "$app_home/.local/bin" "$app_home/.local/lib/ic7300-js8"
install -d -m 700 -o "$app_user" -g "$group" "$config" "$config/wifi-profiles" "$app_home/sstv-images"
prepare_deepcw
backup="/var/backups/IC-7300_DYE_Controller/$(date -u +%Y%m%d-%H%M%SZ)"
install -d -m 700 "$backup"
save_existing() {
    if [ -e "$1" ]; then
        mkdir -p "$backup$(dirname "$1")"
        cp -a -- "$1" "$backup$1"
    fi
}
for item in "$here"/app/*; do
    [ -f "$item" ] || continue
    target="$app_home/$(basename "$item")"
    save_existing "$target"
    install -m 644 -o "$app_user" -g "$group" "$item" "$target"
done
for item in "$here"/bin/*; do
    target="$app_home/.local/bin/$(basename "$item")"
    save_existing "$target"
    install -m 755 -o "$app_user" -g "$group" "$item" "$target"
done
for item in "$here"/lib/ic7300-js8/*; do
    target="$app_home/.local/lib/ic7300-js8/$(basename "$item")"
    save_existing "$target"
    install -m 755 -o "$app_user" -g "$group" "$item" "$target"
done
for executable in rigctl jt9 wsprd ft8code msk144code arecord aplay direwolf; do
    command -v "$executable" >/dev/null || { echo "Manca $executable" >&2; exit 1; }
done
for executable in "$app_home/.local/bin/ic7300-ft8-preview" "$app_home/.local/bin/msk144decoder" "$app_home/.local/lib/ic7300-js8/js8" "$app_home/.local/lib/ic7300-js8/unpack-multi" "$app_home/.local/lib/ic7300-js8/pack-tx"; do
    if ldd "$executable" | grep -q 'not found'; then
        echo "Librerie mancanti per $executable" >&2; exit 1
    fi
done
# Nuove installazioni usano il collegamento CI-V rapido; le preferenze esistenti sono preservate.
if [ ! -e "$config/civ-baud" ]; then
    printf '115200\n' > "$config/civ-baud"
    chown "$app_user:$group" "$config/civ-baud"
fi
save_existing /usr/local/sbin/ic7300-connect-client
install -m 755 "$here/system/ic7300-connect-client" /usr/local/sbin/ic7300-connect-client
save_existing /usr/local/sbin/ic7300-authorize-update
install -m 755 -o root -g root "$here/system/ic7300-authorize-update" /usr/local/sbin/ic7300-authorize-update
printf '%s\n' 'ic7300 ALL=(root) NOPASSWD: /usr/local/sbin/ic7300-connect-client ""' > "$here/client.sudoers"
visudo -cf "$here/client.sudoers" >/dev/null
save_existing /etc/sudoers.d/ic7300-client
install -m 440 "$here/client.sudoers" /etc/sudoers.d/ic7300-client
if [ ! -s "$config/wifi-cert.pem" ] || [ ! -s "$config/wifi-key.pem" ]; then
    hostname_short=$(hostname)
    openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=$hostname_short" -addext "subjectAltName=DNS:$hostname_short,DNS:$hostname_short.local,DNS:localhost,IP:127.0.0.1" -keyout "$config/wifi-key.pem" -out "$config/wifi-cert.pem"
    chown "$app_user:$group" "$config/wifi-key.pem" "$config/wifi-cert.pem"
    chmod 600 "$config/wifi-key.pem"; chmod 644 "$config/wifi-cert.pem"
fi
# Inizializza un profilo hotspot privato, inattivo, senza cambiare la rete client.
if [ ! -s "$config/hotspot-authorized-uuid" ]; then
    identity=$(cat /proc/sys/kernel/random/uuid)
    install -d -m 700 /etc/ic7300
    password=$(openssl rand -hex 12)
    printf '%s\n' "$password" > /etc/ic7300/hotspot-password
    chmod 600 /etc/ic7300/hotspot-password
    profile="$config/wifi-profiles/ic7300-hotspot-$identity.nmconnection"
    PYTHONPATH="$app_home" python3 - "$identity" > "$profile" <<'PY'
import sys
from pathlib import Path
from ic7300_wifi_profile import keyfile
password=Path("/etc/ic7300/hotspot-password").read_text().strip()
print(keyfile({"ssid":"IC-7300","security":"wpa-psk","password":password},sys.argv[1],True),end="")
PY
    chown "$app_user:$group" "$profile"; chmod 600 "$profile"
    install -m 600 "$profile" "/etc/NetworkManager/system-connections/$(basename "$profile")"
    printf '%s\n' "$identity" > "$config/hotspot-authorized-uuid"
    chown "$app_user:$group" "$config/hotspot-authorized-uuid"
    unset password
fi
identity=$(cat "$config/hotspot-authorized-uuid")
if ! [[ "$identity" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]]; then
    echo "UUID hotspot non valido: controlla la configurazione." >&2; exit 1
fi
printf 'ic7300 ALL=(root) NOPASSWD: /usr/bin/nmcli --wait 12 connection up uuid %s ifname ap0, /usr/bin/nmcli --wait 12 connection down uuid %s\n' "$identity" "$identity" > "$here/hotspot.sudoers"
visudo -cf "$here/hotspot.sudoers" >/dev/null
save_existing /etc/sudoers.d/ic7300-hotspot
install -m 440 "$here/hotspot.sudoers" /etc/sudoers.d/ic7300-hotspot
cat > "$here/ic7300-ap0" <<'EOF'
#!/bin/sh
set -eu
if ! iw dev ap0 info >/dev/null 2>&1 && iw dev wlan0 info >/dev/null 2>&1; then
    iw dev wlan0 interface add ap0 type __ap || echo "Interfaccia AP non supportata dal dispositivo Wi-Fi" >&2
fi
EOF
save_existing /usr/local/sbin/ic7300-ap0
install -m 755 "$here/ic7300-ap0" /usr/local/sbin/ic7300-ap0
write_unit() {
    save_existing "/etc/systemd/system/$1"
    install -m 644 "$here/$1" "/etc/systemd/system/$1"
}
cat > "$here/ic7300-ap0.service" <<'EOF'
[Unit]
Description=IC-7300 virtual Wi-Fi access point
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/ic7300-ap0
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF
cat > "$here/ic7300-panel.service" <<'EOF'
[Unit]
Description=IC-7300 DYE Controller
Wants=network-online.target
After=network-online.target

[Service]
User=ic7300
WorkingDirectory=/home/ic7300
ExecStart=/usr/bin/python3 -u /home/ic7300/ic7300-web.py --bind 0.0.0.0
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
cat > "$here/ic7300-wifi.service" <<'EOF'
[Unit]
Description=IC-7300 Wi-Fi settings HTTPS
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
User=ic7300
WorkingDirectory=/home/ic7300
ExecStart=/usr/bin/python3 -u /home/ic7300/ic7300_wifi.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
write_unit ic7300-ap0.service
write_unit ic7300-panel.service
write_unit ic7300-wifi.service
if [ "$headless" = 0 ]; then
    save_existing /usr/local/sbin/ic7300-display-boot
    install -m 755 "$here/system/ic7300-display-boot" /usr/local/sbin/ic7300-display-boot
    # Keep an existing working overlay. For new boards fetch the pinned vendor file.
    if [ ! -f /boot/firmware/overlays/tft35a.dtbo ]; then
        python3 - "$here/tft35a-vendor.dtbo" <<'PY'
import hashlib
from pathlib import Path
import sys
from urllib.request import urlopen

url = "https://raw.githubusercontent.com/goodtft/LCD-show/8cb161e14073db9073bb1076cf86d61b8b55ed30/usr/tft35a-overlay.dtb"
expected = "601ea7056da5d7864648798fd3656b4205f01d6b9a6a8a5cfad6ca5601bbbe1e"
with urlopen(url, timeout=30) as response:
    data = response.read(65537)
if hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit("TFT35A vendor overlay checksum mismatch")
Path(sys.argv[1]).write_bytes(data)
PY
        install -m 644 "$here/tft35a-vendor.dtbo" /boot/firmware/overlays/tft35a.dtbo
    fi
    save_existing /boot/firmware/config.txt
    if ! grep -Eq '^dtparam=spi=on([[:space:]]|$)' /boot/firmware/config.txt; then
        printf '\n[all]\ndtparam=spi=on\n' >> /boot/firmware/config.txt
    fi
    save_existing /etc/systemd/system/ic7300-display-profile.service
    install -m 644 "$here/system/ic7300-display-profile.service" /etc/systemd/system/ic7300-display-profile.service
    install -d -m 755 -o "$app_user" -g "$group" "$app_home/.config/autostart"
    save_existing "$app_home/.config/autostart/ic7300-display.desktop"
    cat > "$app_home/.config/autostart/ic7300-display.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=IC-7300 DYE Controller
Exec=/usr/bin/python3 /home/ic7300/ic7300-display.py
Terminal=false
EOF
    chown "$app_user:$group" "$app_home/.config/autostart/ic7300-display.desktop"
    install -d -m 755 /etc/lightdm/lightdm.conf.d
    save_existing /etc/lightdm/lightdm.conf.d/90-ic7300-autologin.conf
    cat > /etc/lightdm/lightdm.conf.d/90-ic7300-autologin.conf <<'EOF'
[Seat:*]
autologin-user=ic7300
autologin-user-timeout=0
autologin-session=rpd-labwc
EOF
    # Main LightDM config may override drop-ins on an existing system.
    if [ -f /etc/lightdm/lightdm.conf ] && grep -q '^autologin-user=' /etc/lightdm/lightdm.conf; then
        save_existing /etc/lightdm/lightdm.conf
        sed -i 's/^autologin-user=.*/autologin-user=ic7300/;s/^autologin-session=.*/autologin-session=rpd-labwc/' /etc/lightdm/lightdm.conf
    fi
    systemctl set-default graphical.target
    systemctl enable ic7300-display-profile.service lightdm.service
fi
systemctl daemon-reload
systemctl enable ic7300-panel.service ic7300-wifi.service ic7300-ap0.service
# No hotspot activation or RF transmission is performed.
nmcli connection reload || true
systemctl start ic7300-ap0.service
systemctl restart ic7300-panel.service ic7300-wifi.service
systemctl is-active --quiet ic7300-panel.service
systemctl is-active --quiet ic7300-wifi.service
echo "IC-7300 DYE Controller $(PYTHONPATH="$app_home" python3 -c 'from ic7300_updates import VERSION; print("V"+VERSION)') installato."
echo "Web: http://$(hostname).local:8080/ oppure http://<IP-Raspberry>:8080/"
echo "Config Wi-Fi: https://$(hostname).local:8443/"
echo "Hotspot: http://10.42.0.1:8080/IC-7300.html, quando attivato."
if [ -s /etc/ic7300/hotspot-password ]; then
    echo "Password hotspot generata: sudo cat /etc/ic7300/hotspot-password"
fi
echo "Imposta nominativo e locator; calibra il touchscreen al primo avvio."
echo "CI-V iniziale 115200 baud; modifica nel pannello se la radio usa un'altra velocità."
if [ "$headless" = 0 ]; then echo "Riavvia con sudo reboot per avviare il display."; fi
echo "Backup dei file sostituiti: $backup"
