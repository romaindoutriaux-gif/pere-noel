"""Met à jour data.json à partir de l'adresse iCal secrète de l'agenda (secret ICS_URL).

Ne publie que des prénoms : jamais de nom de famille ni d'adresse e-mail.
"""
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

EVENT_UID = "56oas68les8ava7qn2mmof4b9v"
END = datetime(2026, 12, 15, 21, 0, tzinfo=ZoneInfo("Europe/Paris"))
EXCLUDED = {"f14258decc4de1b4", "b6f99f1889ae442c"}  # Romain (perso et pro)
# Prénoms connus, indexés par empreinte SHA-256 de l'e-mail (aucune adresse dans le dépôt).
KNOWN = {
    "e5624e5ecf02b660": "Marie",
    "605590f3049377ef": "Guillaume",
    "0ac7369cbe90fe7b": "Gaëlle",
    "1f61563fa9998ac7": "Guillaume",
    "3a7e561023fc12cf": "Adrien",
    "0feb1d61a204d06b": "Charlotte",
    "4ea8fca7b212e4a9": "Yannig",
    "a0334709296c816c": "Eugène",
    "de1d6f507c9ae8cf": "Roy",
    "a3f8b27323776eca": "Peggy",
    "874703e5dd07a583": "Julie",
    "3aa7cc7c90d56a3a": "Geoffrey",
    "57d80e6a064325b5": "Flora",
    "d1d7f263cb74b45a": "Selma",
    "7ed2877095d58d4f": "Alexis",
    "300aaf7bbf74813e": "Sophie",
    "4c653df87f5c03de": "Ségolène",
    "5d30af61def9006b": "Timothée",
}
# Réponses reçues hors Google Agenda (ex. réponse depuis une autre adresse), forcées à la main.
OVERRIDES = {
    "1f61563fa9998ac7": "yes",  # Guillaume a répondu oui depuis une autre adresse le 2/12
}
STATUS = {"ACCEPTED": "yes", "TENTATIVE": "maybe", "DECLINED": "no"}
GENERIC = {"hello", "contact", "info", "advisory", "bonjour", "hi", "mail", "me"}


def key(email):
    return hashlib.sha256(email.encode()).hexdigest()[:16]


def first_name(email, cn):
    if key(email) in KNOWN:
        return KNOWN[key(email)]
    if cn and "@" not in cn:
        return cn.split()[0].capitalize()
    local = re.split(r"[._\-+0-9]", email.split("@")[0])[0]
    if local and local not in GENERIC and len(local) > 1:
        return local.capitalize()
    return "Invité mystère"


def main():
    now = datetime.now(ZoneInfo("Europe/Paris"))
    if now > END:
        print("Soirée passée, rien à faire.")
        return
    url = os.environ.get("ICS_URL", "").strip()
    if not url:
        print("::notice::Secret ICS_URL absent, rien à faire.")
        return

    with urllib.request.urlopen(url, timeout=30) as r:
        raw = r.read().decode("utf-8")
    text = re.sub(r"\r?\n[ \t]", "", raw)  # dé-pliage des lignes iCal

    event = None
    for block in re.findall(r"BEGIN:VEVENT\r?\n(.*?)END:VEVENT", text, re.S):
        if re.search(r"^UID:" + re.escape(EVENT_UID), block, re.M):
            event = block
            break
    if event is None:
        sys.exit("Événement introuvable dans le flux iCal.")

    lists = {"yes": [], "maybe": [], "no": [], "pending": []}
    for line in event.splitlines():
        if not line.startswith("ATTENDEE"):
            continue
        params, _, value = line.partition(":mailto:")
        email = value.strip().lower()
        if not email or key(email) in EXCLUDED:
            continue
        p = dict(re.findall(r";([A-Z\-]+)=(\"[^\"]*\"|[^;]*)", params))
        cn = p.get("CN", "").strip('"')
        status = OVERRIDES.get(key(email)) or STATUS.get(p.get("PARTSTAT", "").upper(), "pending")
        name = unicodedata.normalize("NFC", first_name(email, cn))
        if any(name in v for v in lists.values()):
            continue  # même personne invitée sous deux adresses
        lists[status].append(name)

    if not any(lists.values()):
        sys.exit("Aucun invité lu dans le flux iCal.")

    path = os.path.join(os.path.dirname(__file__), "..", "data.json")
    with open(path, encoding="utf-8") as f:
        current = json.load(f)
    if all(current.get(k) == v for k, v in lists.items()):
        print("Pas de changement.")
        return

    lists["updated"] = now.isoformat(timespec="seconds")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(lists, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("data.json mis à jour :", {k: len(v) for k, v in lists.items() if k != "updated"})


if __name__ == "__main__":
    main()
