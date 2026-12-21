#!/usr/bin/env python3
"""Update the bilingual README counters from the official GitHub REST API."""

import datetime
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPO = "IZ1DYE/IC-7300-DYE-Controller"
INSTALLER = "IC-7300_DYE_Controller.run"


def get_json(path, token=""):
    headers = {"User-Agent": "DYE-Controller", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"https://api.github.com/repos/{REPO}{path}", headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def update():
    token = os.environ.get("GITHUB_TOKEN", "")
    stars = get_json("", token)["stargazers_count"]
    downloads = 0
    version_downloads = []
    page = 1
    while True:
        releases = get_json(f"/releases?per_page=100&page={page}", token)
        for release in releases:
            if not release["draft"]:
                installers = [asset for asset in release["assets"] if asset["name"] == INSTALLER]
                count = sum(asset["download_count"] for asset in installers)
                downloads += count
                version_downloads.append((release, count, installers))
        if len(releases) < 100:
            break
        page += 1

    traffic_token = os.environ.get("TRAFFIC_READ_TOKEN", "")
    traffic = None
    if traffic_token:
        try:
            traffic = get_json("/traffic/views", traffic_token)
            print("GitHub traffic fetched successfully.")
        except (HTTPError, URLError) as error:
            print(f"::warning::GitHub traffic unavailable ({error}); retaining last verified traffic counts.")
    else:
        print("::warning::Traffic token not configured; retaining last verified traffic counts.")
    today = datetime.datetime.now(datetime.timezone.utc).date()
    for lang, name in (("IT", "README.md"), ("EN", "README.en.md")):
        path = ROOT / name
        old = path.read_text(encoding="utf-8")
        match = re.search(r"<!-- traffic:start -->\n(.*?)\n<!-- traffic:end -->", old, re.S)
        if not match:
            raise RuntimeError(f"Statistics block missing in {name}")
        lines = match.group(1).split("\n\n")
        if lang == "IT":
            public = f"**Download installer:** {downloads} · **Stelle:** {stars}"
            current = (f"**Traffico GitHub (ultimi 14 giorni):** {traffic['count']} visualizzazioni · "
                       f"{traffic['uniques']} visitatori unici · aggiornato {today:%d/%m/%Y} UTC.") if traffic else lines[1]
        else:
            public = f"**Installer downloads:** {downloads} · **Stars:** {stars}"
            current = (f"**GitHub traffic (last 14 days):** {traffic['count']} views · "
                       f"{traffic['uniques']} unique visitors · updated {today:%Y-%m-%d} UTC.") if traffic else lines[1]
        if lang == "IT":
            table = ["**Download per versione**", "", "| Versione | Data UTC | Download installer | Scarica |", "| --- | --- | ---: | --- |"]
            label = "Installer"
        else:
            table = ["**Downloads by version**", "", "| Version | Date UTC | Installer downloads | Download |", "| --- | --- | ---: | --- |"]
            label = "Installer"
        for release, count, installers in version_downloads:
            published = release["published_at"][:10]
            link = installers[0]["browser_download_url"] if installers else release["html_url"]
            download_label = label if installers else ("Release" if lang == "EN" else "Versione")
            table.append(f"| [{release['tag_name']}]({release['html_url']}) | {published} | {count} | [{download_label}]({link}) |")
        new = old[:match.start(1)] + public + "\n\n" + current + "\n\n" + "\n".join(table) + old[match.end(1):]
        if new != old:
            path.write_text(new, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    update()
