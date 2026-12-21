"""Generate a NetworkManager keyfile for an inactive Wi-Fi profile."""
import hashlib
import re


def keyfile(data, profile, hotspot=False):
    ssid = data["ssid"].encode("utf-8")
    password = data["password"]
    security = data["security"]
    if not 1 <= len(ssid) <= 32 or b"\0" in ssid:
        raise ValueError("Il nome della rete deve occupare da 1 a 32 byte.")
    if security not in ("open", "wpa-psk", "sae"):
        raise ValueError("Sicurezza Wi-Fi non supportata.")
    if hotspot and security != "wpa-psk":
        raise ValueError("L’hotspot richiede una password WPA2.")
    if security == "open" and password:
        raise ValueError("La rete aperta non usa una password.")
    secret = ""
    if security == "wpa-psk":
        if re.fullmatch(r"[a-fA-F0-9]{64}", password):
            secret = password.lower()
        elif 8 <= len(password) <= 63 and all(32 <= ord(c) <= 126 for c in password):
            secret = hashlib.pbkdf2_hmac("sha1", password.encode("ascii"), ssid, 4096, 32).hex()
        else:
            raise ValueError("Per WPA usa da 8 a 63 caratteri ASCII o 64 cifre esadecimali.")
    elif security == "sae":
        if not 1 <= len(password.encode("utf-8")) <= 63 or any(ord(c) < 32 for c in password):
            raise ValueError("Password WPA3 non valida.")
        secret = password.replace("\\", "\\\\").replace(" ", "\\s")

    octets = "".join(f"{byte};" for byte in ssid)
    label = "Hotspot" if hotspot else "Wi-Fi"
    mode = "ap" if hotspot else "infrastructure"
    lines = ["[connection]", f"id=IC7300 {label} {profile[:8]}", f"uuid={profile}", "type=wifi",
             f"interface-name={'ap0' if hotspot else 'wlan0'}", "autoconnect=false", "", "[wifi]",
             f"mode={mode}", f"ssid={octets}"]
    if hotspot:
        lines += ["band=bg", "", "[ipv4]", "method=shared", "address1=10.42.0.1/24",
                  "", "[ipv6]", "method=disabled"]
    else:
        lines += ["", "[ipv4]", "method=auto", "", "[ipv6]", "method=auto"]
    if secret:
        lines += ["", "[wifi-security]", f"key-mgmt={security}", f"psk={secret}"]
        if hotspot:
            lines += ["proto=rsn;"]
    return "\n".join(lines) + "\n"
