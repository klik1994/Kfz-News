"""Holt einmal täglich die neuesten Kfz-Meldungen aus Newsfeeds und schreibt sie in news.json.

Läuft automatisch über GitHub Actions (.github/workflows/update.yml).
Neue Quellen: einfach unten in QUELLEN ergänzen (Name + Adresse des RSS-Feeds).
Nur Python-Standardbibliothek, nichts muss installiert werden.
"""
import html
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

QUELLEN = [
    ("kfz-betrieb", "https://www.kfz-betrieb.vogel.de/rss/news.xml"),
    ("electrive", "https://www.electrive.net/feed/"),
    ("Google News: Kfz-Werkstatt", "https://news.google.com/rss/search?q=Kfz-Werkstatt+when:7d&hl=de&gl=DE&ceid=DE:de"),
    ("Google News: Kfz-Gewerbe", "https://news.google.com/rss/search?q=Kfz-Gewerbe+OR+ZDK+when:7d&hl=de&gl=DE&ceid=DE:de"),
    ("Google News: Autoindustrie", "https://news.google.com/rss/search?q=Autoindustrie+when:3d&hl=de&gl=DE&ceid=DE:de"),
    ("Google News: Elektromobilität", "https://news.google.com/rss/search?q=Elektroauto+Neuzulassungen+OR+Ladeinfrastruktur+when:7d&hl=de&gl=DE&ceid=DE:de"),
    ("Google News: Hochvolt & Diagnose", "https://news.google.com/rss/search?q=Hochvolt+OR+Fahrzeugdiagnose+Werkstatt+when:14d&hl=de&gl=DE&ceid=DE:de"),
    ("Google News: Kfz-Ausbildung", "https://news.google.com/rss/search?q=Kfz-Mechatroniker+Ausbildung+when:14d&hl=de&gl=DE&ceid=DE:de"),
]

# Reihenfolge = Priorität: die erste passende Kategorie gewinnt.
KATEGORIEN = [
    ("ausbildung", r"ausbild|azubi|lehrling|auszubild|fachkr[aä]ft|meisterprüf|meisterschul|gesellenprüf|berufsschul|nachwuchs|\bülu\b|berufsorientier"),
    ("werkstatt", r"werkstatt|diagnose|reparatur|hochvolt|wartung|ersatzteil|teilehandel|reifen|karosserie|lackier|aftermarket|batteriepass|kalibrier|\badas\b|hauptuntersuchung|\bhu\b|tüv|dekra|gtü|rückruf|kfz-handwerk|kfz-gewerbe|innung"),
    ("politik", r"\beu\b|eu-|gesetz|bundesregierung|ministerium|bundestag|bundesrat|verordnung|co2|verbrenner|euro 7|richtlinie|zölle|zoll|kfz-steuer|förder|prämie|\bzdk\b|\bbiv\b|\bvda\b|urteil|gericht|brüssel"),
    ("hersteller", r"volkswagen|\bvw\b|mercedes|bmw|audi|porsche|stellantis|opel|ford|toyota|tesla|byd|hyundai|\bkia\b|renault|skoda|bosch|\bzf\b|continental|schaeffler|mahle|stellenabbau|stellen|jobs|werk\b|werke|tarif|streik|ig metall|quartal|umsatz|gewinn"),
    ("markt", r"zulassung|\bkba\b|e-auto|elektroauto|elektro|lade|strom|akku|batterie|hybrid|neuwagen|gebrauchtwagen|markt|absatz|preis|leasing|autohaus|autohandel"),
]

MAX_ALTER_TAGE = 21
MAX_MELDUNGEN = 150
MAX_JE_QUELLE = 20  # pro Abruf höchstens so viele neue Meldungen je Quelle
FACHPORTALE = {"kfz-betrieb", "electrive"}  # deren Meldungen bleiben auch ohne passendes Thema

# Meldungen mit diesen Wörtern im Titel passen nicht zur Seite (Polizeiberichte, Unfälle usw.)
STOERWOERTER = r"polizei|einbruch|eingebrochen|dieb|diebstahl|gestohlen|festnahme|festgenommen|\bbrand\b|brandstift|großbrand|feuer|\bunfall\b|verkehrsunfall|verletzt|\btote?\b|blitzer|raser|betrunken|alkohol am steuer|horoskop|gewinnspiel"
ZIEL = Path(__file__).resolve().parent.parent / "news.json"


def text_ohne_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def kuerzen(t, n=260):
    if len(t) <= n:
        return t
    cut = t.rfind(" ", 0, n)
    return t[: cut if cut > 80 else n].rstrip(",;:- ") + " …"


def datum_lesen(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def kategorie(t):
    t = t.lower()
    for kat, muster in KATEGORIEN:
        if re.search(muster, t):
            return kat
    return "sonst"


def feed_lesen(xml_bytes, quellname):
    root = ET.fromstring(xml_bytes)
    atom = "{http://www.w3.org/2005/Atom}"
    eintraege = root.findall(".//item") or root.findall(f".//{atom}entry")
    out = []
    for e in eintraege:
        def g(*tags):
            for tag in tags:
                el = e.find(tag)
                if el is not None and (el.text or "").strip():
                    return el.text.strip()
            return ""
        link = g("link")
        if not link:
            el = e.find(f"{atom}link")
            link = el.get("href", "") if el is not None else ""
        titel = text_ohne_html(g("title", f"{atom}title"))
        quelle = quellname
        src = e.find("source")
        if quellname.startswith("Google News"):
            if src is not None and (src.text or "").strip():
                quelle = src.text.strip()
            i = titel.rfind(" - ")
            if i > 20:
                if quelle == quellname:
                    quelle = titel[i + 3:]
                titel = titel[:i]
        text = text_ohne_html(g("description", f"{atom}summary", f"{atom}content"))
        if quellname.startswith("Google News") or text.lower().startswith(titel.lower()[:30]):
            text = ""  # Google liefert nur Linklisten als Beschreibung
        out.append({
            "titel": titel,
            "text": kuerzen(text),
            "url": link,
            "quelle": quelle,
            "datum": datum_lesen(g("pubDate", f"{atom}published", f"{atom}updated")),
        })
    return out


def abrufen(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Kfz-News-Seite; GitHub Actions)"})
    for versuch in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as fehler:
            if fehler.code != 429 or versuch == 2:
                raise
            time.sleep(20 * (versuch + 1))  # Google bremst bei vielen Abrufen kurz hintereinander


def schluessel(titel):
    return re.sub(r"[^a-z0-9äöüß]", "", titel.lower())[:70]


def main():
    jetzt = datetime.now(timezone.utc)
    grenze = jetzt - timedelta(days=MAX_ALTER_TAGE)

    alt = {}
    if ZIEL.exists():
        try:
            alt = json.loads(ZIEL.read_text(encoding="utf-8"))
        except ValueError:
            alt = {}

    roh, status = [], []
    for nr, (name, url) in enumerate(QUELLEN):
        if nr:
            time.sleep(4)
        try:
            liste = feed_lesen(abrufen(url), name)
            liste.sort(key=lambda m: m["datum"] or grenze, reverse=True)
            liste = liste[:MAX_JE_QUELLE]
            for m in liste:
                m["fach"] = name in FACHPORTALE
            roh.extend(liste)
            status.append({"name": name, "ok": True, "anzahl": len(liste)})
        except Exception as fehler:  # eine kaputte Quelle soll die anderen nicht stoppen
            status.append({"name": name, "ok": False, "anzahl": 0, "fehler": type(fehler).__name__})
            print(f"Quelle nicht erreichbar: {name}: {fehler}")

    # bisherige Meldungen behalten (damit auch ältere, ausgewählte Meldungen bleiben)
    for m in alt.get("meldungen", []):
        d = datum_lesen(m.get("datum"))
        roh.append({**m, "datum": d})

    gesehen, meldungen = set(), []
    # neueste zuerst, damit bei Dubletten die aktuellste Fassung bleibt
    roh.sort(key=lambda m: m["datum"] or grenze, reverse=True)
    for m in roh:
        if not m.get("titel") or not str(m.get("url", "")).startswith("http"):
            continue
        if m["datum"] and m["datum"] < grenze:
            continue
        k = schluessel(m["titel"])
        if k in gesehen or re.search(STOERWOERTER, m["titel"].lower()):
            continue
        kat = m.get("kat") or kategorie(m["titel"] + " " + m.get("text", ""))
        if kat == "sonst" and not (m.get("fach") or m.get("quelle") in FACHPORTALE):
            continue
        gesehen.add(k)
        eintrag = {
            "titel": m["titel"],
            "text": m.get("text", ""),
            "url": m["url"],
            "quelle": m.get("quelle", ""),
            "datum": (m["datum"] or jetzt).isoformat(timespec="minutes"),
            "kat": kat,
        }
        if m.get("unterricht"):
            eintrag["unterricht"] = m["unterricht"]
        meldungen.append(eintrag)

    # Meldungen mit Unterrichtshinweis haben Vorrang, der Rest nach Datum
    if len(meldungen) > MAX_MELDUNGEN:
        wichtig = [m for m in meldungen if m.get("unterricht")]
        rest = [m for m in meldungen if not m.get("unterricht")][: MAX_MELDUNGEN - len(wichtig)]
        meldungen = sorted(wichtig + rest, key=lambda m: m["datum"], reverse=True)
    if status and not any(s["ok"] for s in status) and alt.get("meldungen"):
        print("Keine Quelle erreichbar – bisheriger Stand bleibt erhalten.")
        alt["quellen"] = status
        meldungen = alt["meldungen"]

    daten = {"stand": jetzt.isoformat(timespec="minutes"), "quellen": status, "meldungen": meldungen}
    ZIEL.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(meldungen)} Meldungen gespeichert, {sum(s['ok'] for s in status)}/{len(status)} Quellen erreichbar.")


if __name__ == "__main__":
    main()
