import csv
import json
import time
from urllib.request import urlopen
from pathlib import Path

class Roster:
    def __init__(self, path):
        self.path = Path(path)
        try:
            self.members = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.members = {}

    def refresh(self):
        def rows(name):
            with urlopen("https://www.marconiclub.it/" + name, timeout=20) as response:
                return list(csv.reader(response.read().decode("utf-8-sig", errors="replace").splitlines(), delimiter=";"))
        members = {r[1].strip().upper(): r[0].strip() for r in rows("List_Members_MC.csv")[1:] if len(r)>1 and r[0].startswith("MC")}
        sk = {r[0].strip().upper() for r in rows("sk.csv")[1:] if r}
        if len(members)<500 or not sk:
            raise ValueError("Incomplete Marconi Club roster")
        members = {call: number for call, number in members.items() if call not in sk}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(members))
        temporary.replace(self.path)
        self.members = members

    def run(self):
        while True:
            try:
                self.refresh()
                time.sleep(86400)
            except Exception:
                time.sleep(300)
