"""Local Wi-Fi configuration and dedicated HTTPS form."""
import configparser
import hashlib
import hmac
import html
from ipaddress import IPv4Interface
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import ssl
import socket
import subprocess
from urllib.parse import parse_qs
import uuid

from ic7300_wifi_profile import keyfile
from ic7300_i18n import current_language, tr

CONFIG = Path.home() / ".config/ic7300-web"
HOTSPOT_PANEL_URL = "http://10.42.0.1:8080/IC-7300.html"
def local_origins():
    hosts = {"127.0.0.1", "localhost", socket.gethostname().lower(), socket.gethostname().lower()+".local"}
    try:
        for interface in json.loads(subprocess.check_output(["/usr/sbin/ip","-j","-4","address","show"],timeout=3)):
            hosts.update(address["local"] for address in interface.get("addr_info",[]) if address.get("family")=="inet")
    except (OSError,ValueError,subprocess.SubprocessError):
        pass
    return {"https://"+host+":8443" for host in hosts}



def authorized_hotspot():
    try:
        return str(uuid.UUID((CONFIG / "hotspot-authorized-uuid").read_text().strip()))
    except (OSError, ValueError):
        return None


def hotspot_command(identity, enable):
    command = ["/usr/bin/nmcli", "--wait", "12", "connection", "up" if enable else "down", "uuid", identity]
    if enable:
        command.extend(["ifname", "ap0"])
    return command


def networks(scan=False):
    command = ["/usr/bin/nmcli", "-t", "-f", "IN-USE,SSID,SECURITY", "device", "wifi", "list",
               "ifname", "wlan0", "--rescan"]
    result = subprocess.run(command + ["yes" if scan else "no"], capture_output=True, text=True, timeout=10)
    if scan and result.returncode:
        result = subprocess.run(command + ["no"], capture_output=True, text=True, timeout=6)
    result.check_returncode()
    found = {}
    for line in result.stdout.splitlines():
        fields = []
        token = ""
        escaped = False
        for character in line:
            if escaped:
                token += character
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == ":":
                fields.append(token)
                token = ""
            else:
                token += character
        fields.append(token)
        if len(fields) != 3:
            continue
        active, name, security = fields
        if not name or "802.1X" in security or "WEP" in security:
            continue
        mode = "wpa-psk" if "WPA1" in security or "WPA2" in security else "sae" if "WPA3" in security else "open"
        row = found.setdefault((name, mode), {"ssid": name, "security": mode, "active": False})
        row["active"] |= active == "*"
    return sorted(found.values(), key=lambda row: not row["active"])


def save(ssid, security, password, test=False, hotspot=False):
    profile = str(uuid.uuid4())
    content = keyfile({"ssid": ssid, "security": security, "password": password}, profile, hotspot)
    result = subprocess.run(
        ["/usr/bin/nmcli", "--offline", "connection", "modify", "connection.autoconnect", "no"],
        input=content, text=True, capture_output=True, timeout=8,
    )
    if result.returncode:
        raise ValueError("NetworkManager non ha accettato il profilo.")
    if test:
        return "Profilo verificato. Rete attiva invariata."
    directory = CONFIG / "wifi-profiles"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    kind = "hotspot" if hotspot else "wifi"
    path = directory / f"ic7300-{kind}-{profile}.nmconnection"
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as file:
        file.write(result.stdout)
    return "Profilo preparato. Importazione amministrativa necessaria."


def nm_value(*args):
    result = subprocess.run(["/usr/bin/nmcli", *args], capture_output=True, text=True, timeout=5)
    return result.stdout.strip() if result.returncode == 0 else ""


def connect_client(ssid, security, password):
    current, ip, _ = client_status()
    if current == ssid and ip:
        return "Rete già connessa."

    keyfile({"ssid": ssid, "security": security, "password": password}, str(uuid.uuid4()))
    result = subprocess.run(
        ["/usr/bin/sudo", "-n", "--", "/usr/local/sbin/ic7300-connect-client"],
        input=json.dumps({"ssid": ssid, "security": security, "password": password}),
        capture_output=True, text=True, timeout=40,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Connessione Wi-Fi non riuscita.")
    current, ip, _ = client_status()
    return f"Connesso a {current} · {ip}" if ip else "Connessione avviata. IP in attesa."

def client_status():
    fields = nm_value("-e", "no", "-g", "GENERAL.CON-UUID,IP4.ADDRESS", "device", "show", "wlan0").splitlines()
    if not fields or fields[0] == "--":
        return "", "", ""
    ssid = nm_value("-e", "no", "-g", "802-11-wireless.ssid", "connection", "show", "uuid", fields[0])
    ip = str(IPv4Interface(fields[1]).ip) if len(fields) > 1 and fields[1] != "--" else ""
    return ssid, ip, f"http://{ip}:8080/IC-7300.html" if ip else ""


def hotspot_status():
    client = nm_value("-g", "GENERAL.CONNECTION", "device", "show", "wlan0")
    active = nm_value("-g", "GENERAL.CON-UUID", "device", "show", "ap0")
    status = {"client": client if client != "--" else "", "ssid": "", "active": False,
              "problem": "Prepara prima un profilo hotspot."}
    profiles = sorted((CONFIG / "wifi-profiles").glob("ic7300-hotspot-*.nmconnection"),
                      key=lambda profile: profile.stat().st_mtime, reverse=True)
    if not profiles:
        return status
    authorized = authorized_hotspot()
    preferred = active if active not in ("", "--") else authorized
    preferred_path = CONFIG / "wifi-profiles" / f"ic7300-hotspot-{preferred}.nmconnection"
    if preferred_path in profiles:
        profiles.remove(preferred_path)
        profiles.insert(0, preferred_path)
    for index, path in enumerate(profiles):
        profile = configparser.ConfigParser(interpolation=None)
        profile.read(path, encoding="utf-8")
        connection = profile["connection"]
        identity = str(uuid.UUID(connection["uuid"]))
        if index and active != identity:
            continue
        raw_name = profile.get("wifi", "ssid")
        if raw_name.endswith(";") and all(part.isdecimal() for part in raw_name[:-1].split(";")):
            ssid = bytes(map(int, raw_name[:-1].split(";"))).decode("utf-8")
        else:
            ssid = raw_name
        status.update(ssid=ssid, identity=identity, active=active == identity,
                      psk=profile.get("wifi-security", "psk", fallback=""))
        if status["active"]:
            break
    imported = nm_value("-g", "connection.interface-name,802-11-wireless.mode",
                        "connection", "show", "uuid", status["identity"]).splitlines()
    if imported != ["ap0", "ap"]:
        status["problem"] = "Importa in NetworkManager il profilo hotspot per l’interfaccia ap0."
    elif not nm_value("-g", "GENERAL.DEVICE", "device", "show", "ap0"):
        status["problem"] = "L’interfaccia hotspot ap0 deve essere configurata sul controller."
    else:
        status["problem"] = "" if status["identity"] == authorized else "Questo profilo non è autorizzato per il pannello."
    return status


def switch_hotspot(enable, password):
    status = hotspot_status()
    if status["problem"]:
        raise ValueError(status["problem"])
    if bool(enable) == status["active"]:
        raise ValueError("L’hotspot è già nello stato richiesto.")
    if re.fullmatch(r"[a-fA-F0-9]{64}", password):
        candidate = password.lower()
    elif 8 <= len(password) <= 63 and all(32 <= ord(char) <= 126 for char in password):
        candidate = hashlib.pbkdf2_hmac("sha1", password.encode("ascii"),
                                        status["ssid"].encode("utf-8"), 4096, 32).hex()
    else:
        candidate = "-"
    if not hmac.compare_digest(candidate, status["psk"]):
        raise ValueError("Inserisci la password del profilo hotspot.")
    command = ["/usr/bin/sudo", "-n", "--", *hotspot_command(status["identity"], enable)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=16)
    if result.returncode or hotspot_status()["active"] != enable:
        raise ValueError("NetworkManager non ha confermato il cambio di stato dell’hotspot.")
    return "Hotspot attivo." if enable else "Hotspot disattivato."


class WifiPage(BaseHTTPRequestHandler):
    def update_panel(self):
        from ic7300_web_update import handle
        handle(self, local_origins(), current_language())

    def qrz_panel(self):
        # Credentials are accepted only on the TLS listener, never on port 8080.
        from ic7300_qrz_panel import handle
        handle(self, local_origins(), current_language())

    def page(self, message="", status=200, scan=False):
        hotspot = self.path == "/hotspot"
        language = current_language()

        def ui(source):
            return html.escape(tr(source, language))

        try:
            options = []
            for row in (() if hotspot else networks(scan)):
                name = row["ssid"]
                label = name + (" · attiva" if row["active"] else "")
                data = json.dumps([name, row["security"]])
                options.append(f'<option value="{html.escape(data, quote=True)}">{html.escape(label)}</option>')
        except (OSError, subprocess.SubprocessError):
            options = []
            message = message or "Elenco Wi-Fi non disponibile."
        notice = (
            f'<p class="notice {"error" if status >= 400 else ""}" role="status">{html.escape(message)}</p>'
            if message else ""
        )
        title = ui("Hotspot Wi-Fi" if hotspot else "Configurazione Wi-Fi")
        alternate = f'<a href="/">{ui("Reti Wi-Fi")}</a>' if hotspot else '<a href="/hotspot">Hotspot</a>'
        network_field = (f'<label>{ui("Nome hotspot (SSID)")}<input name="ssid" value="IC-7300" maxlength="32" required></label>'
                         if hotspot else f'<label>{ui("Rete")}<select name="network" required>'
                         f'<option value="" selected disabled>{ui("Scegli una rete")}</option>' + ''.join(options) + '</select></label>')
        scan_button = '' if hotspot else f'<button name="action" value="scan" formnovalidate>{ui("Aggiorna reti")}</button>'
        connect_button = "" if hotspot else f'<button name="action" value="connect">{ui("Connetti")}</button>'
        purpose = ("Prepara un access point WPA2 senza attivarlo." if hotspot else
                   "Prepara un profilo senza cambiare la rete attiva del controller.")
        if hotspot:
            try:
                profiles = hotspot_status()
            except (OSError, ValueError, KeyError, configparser.Error, subprocess.SubprocessError):
                profiles = {"client": "", "ssid": "", "active": False, "problem": "Stato hotspot non disponibile."}
            client_name = html.escape(profiles["client"] or "Privo di connessione")
            hotspot_name = html.escape(profiles["ssid"] or "Da preparare")
            hotspot_state = "attivo" if profiles["active"] else "non attivo"
            profile_summary = (f'<dl class="profiles"><div><dt>Client Wi-Fi</dt><dd>{client_name}</dd></div>'
                               f'<div><dt>Hotspot</dt><dd>{hotspot_name} · {hotspot_state}</dd></div></dl>')
            enable = " disabled" if profiles["problem"] or profiles["active"] else ""
            disable = " disabled" if profiles["problem"] or not profiles["active"] else ""
            switch = (f'<div class="actions"><button name="action" value="enable" formnovalidate{enable}>{ui("Attiva hotspot")}</button>'
                      f'<button name="action" value="disable" formnovalidate{disable}>{ui("Disattiva hotspot")}</button></div>')
            if profiles["problem"]:
                switch += f'<p class="hint">{html.escape(profiles["problem"])}</p>'
        else:
            switch = ""
            try:
                ssid, ip, url = client_status()
            except (OSError, ValueError, subprocess.SubprocessError):
                profile_summary = '<p class="hint">Stato Wi-Fi non disponibile.</p>'
            else:
                profile_summary = '<p class="hint">Nessuna rete Wi-Fi connessa.</p>'
                if ssid:
                    profile_summary = f'<p class="hint"><strong>Attiva:</strong> {html.escape(ssid)}</p>'
                    if ip:
                        profile_summary += (
                            f'<p class="hint">IP assegnato: {ip}<br>'
                            f'Pagina web: <a href="{url}">{url}</a></p>'
                        )
        panel_link = (
            f'<p class="hint">Dal telefono collegato all’hotspot, apri il pannello radio.<br>'
            f'<a href="{HOTSPOT_PANEL_URL}">{HOTSPOT_PANEL_URL}</a></p>' if hotspot else ""
        )
        host = self.headers.get("Host","").lower()
        radio_url = "http://"+host.rsplit(":",1)[0]+":8080/" if "https://"+host in local_origins() else "http://127.0.0.1:8080/"
        document = f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Wi-Fi · IC-7300</title>
<style>
:root{{color-scheme:dark;font:16px system-ui;background:#10171d;color:#e7f2f6}}
*{{box-sizing:border-box}}body{{margin:0}}main{{max-width:43rem;margin:clamp(1rem,6vh,3rem) auto;padding:0 1rem}}
a{{color:#aaf2da}}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{{outline:2px solid #aaf2da;outline-offset:3px}}
.navigation{{display:flex;align-items:center;justify-content:space-between;gap:.7rem;flex-wrap:wrap;margin-bottom:1rem}}
.back,.navigation>a{{display:inline-flex;align-items:center;gap:.45rem;padding:.45rem .65rem;
border:1px solid #3a5660;border-radius:.55rem;text-decoration:none}}
.panel{{padding:clamp(1rem,4vw,2rem);background:#091114;border:1px solid #33515b;
border-radius:1.15rem;box-shadow:0 14px 36px #0005}}
header{{border-bottom:1px solid #294047;margin-bottom:1.2rem;padding-bottom:1rem}}
h1{{font-size:clamp(1.45rem,4vw,2rem);margin:0}}p{{line-height:1.45}}.hint{{color:#afc2cb;font-size:.88rem;margin:.5rem 0 0}}
form{{display:grid;gap:1rem}}label{{display:grid;gap:.4rem;font-weight:600}}
input,select,button{{font:inherit;border:1px solid #48636d;border-radius:.55rem;background:#14252d;color:inherit}}
input,select{{min-height:2.7rem;width:100%;padding:.55rem .7rem}}
select{{min-width:0}}button{{padding:.58rem .85rem;cursor:pointer}}button:hover,.back:hover{{background:#224149}}
.actions{{display:flex;flex-wrap:wrap;gap:.55rem;border-top:1px solid #294047;padding-top:1rem}}
.primary{{margin-left:auto;background:#aaf2da;color:#0c2821;border-color:#aaf2da;font-weight:700}}
.primary:hover{{background:#cbfaeb;color:#0c2821}}
.notice{{padding:.7rem .85rem;border-radius:.55rem;background:#12362f;border:1px solid #366b5f}}
.notice.error{{background:#3a2521;border-color:#885b4d;color:#ffd9c9}}
.profiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:.6rem}}
.profiles div{{background:#14252d;border-radius:.55rem;padding:.65rem .8rem}}
.profiles dt{{font-size:.84rem;color:#afc2cb}}.profiles dd{{margin:.25rem 0 0;overflow-wrap:anywhere}}
button:disabled{{opacity:.55;cursor:default}}
@media(max-width:440px){{.primary{{margin-left:0;flex-basis:100%}}}}
:root{{background:#08111b;color:#eef5fc}}
.panel{{background:#101f2d;border-color:#30485a;border-radius:13px}}
header{{background:#194577;border-bottom:3px solid #5cd8ff;border-radius:8px 8px 0 0;padding:.8rem 1rem}}
header .hint{{color:#d2e7fa}}
input,select,button,.profiles div{{background:#182e40;border-color:#30485a}}
.navigation a,.back{{color:#9cf1d5;border-color:#30485a}}
.primary{{background:#287edc;border-color:#77bdff;color:#fff}}
.primary:hover,button:hover,.back:hover{{background:#234565;color:#eef5fc}}
</style></head><body><main>
<nav class="navigation" aria-label="Navigazione"><a class="back" href="{radio_url}"><span aria-hidden="true">←</span> {ui("Indietro al pannello radio")}</a>{alternate}</nav>
<section class="panel" aria-labelledby="wifi-title">
<header><h1 id="wifi-title">{title}</h1><p class="hint">{purpose}</p></header>
{notice}
{profile_summary}
{panel_link}
<form method="post" action="{self.path}">
{network_field}
<label>{ui("Password Wi-Fi")}<input name="password" type="password" autocomplete="off"></label>
<div class="actions">
{scan_button}
{connect_button}
<button name="action" value="test">{ui("Verifica")}</button>
<button class="primary" name="action" value="save">{ui("Prepara profilo")}</button>
</div>{switch}</form>
<p class="hint">Il profilo resta privato sul controller, in attesa di importazione amministrativa.</p>
</section></main></body></html>""".encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(document)))
        self.end_headers()
        self.wfile.write(document)

    def do_GET(self):
        if self.path == "/qrz":
            self.qrz_panel()
        elif self.path in ("/updates", "/updates.json"):
            self.update_panel()
        elif getattr(self.server, "qrz_only", False):
            self.send_error(404)
        elif self.path in ("/", "/hotspot"):
            self.page()
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/qrz":
            self.qrz_panel()
            return
        if self.path == "/updates.json":
            self.update_panel()
            return
        if getattr(self.server, "qrz_only", False):
            self.send_error(404)
            return
        if self.headers.get("Origin", "").lower() not in local_origins():
            self.page("Apri il modulo dalla pagina Wi-Fi del controller.", 403)
            return
        try:
            if self.path not in ("/", "/hotspot"):
                self.send_error(404)
                return
            if not 1 <= int(self.headers.get("Content-Length", "0")) <= 4096:
                raise ValueError("Richiesta non valida.")
            fields = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode(), keep_blank_values=True)
            action = fields["action"][0]
            hotspot = self.path == "/hotspot"
            if action == "scan" and not hotspot:
                self.page(scan=True)
                return
            if hotspot and action in ("enable", "disable"):
                self.page(switch_hotspot(action == "enable", fields["password"][0]))
                return
            if action not in ("test", "save") and not (action == "connect" and not hotspot):
                raise ValueError("Operazione non valida.")
            ssid, security = (fields["ssid"][0], "wpa-psk") if hotspot else json.loads(fields["network"][0])
            password = fields["password"][0]
            if action == "connect":
                self.page(connect_client(ssid, security, password))
            else:
                self.page(save(ssid, security, password, test=action == "test", hotspot=hotspot))
        except (KeyError, OSError, ValueError, subprocess.SubprocessError) as error:
            self.page(str(error) if isinstance(error, ValueError) else "Configurazione Wi-Fi non completata.", 400)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--qrz-only", metavar="LAN_IP", help="Serve QRZ and updates on this address without exposing Wi-Fi settings")
    args = parser.parse_args()
    with HTTPServer((args.qrz_only or "0.0.0.0", 8443), WifiPage) as server:
        server.qrz_only = bool(args.qrz_only)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(CONFIG / "wifi-cert.pem", CONFIG / "wifi-key.pem")
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        server.serve_forever()
