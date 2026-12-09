# Kfz-Branche aktuell

Täglich aktualisierte Übersicht über Meldungen aus der Kfz-Branche (Markt, Hersteller, Werkstatt, Politik, Ausbildung).

- **Seite:** `index.html` (wird über GitHub Pages veröffentlicht)
- **Meldungen:** `news.json` – wird jeden Morgen automatisch neu erstellt
- **Abruf der Meldungen:** `scripts/update_news.py`, gestartet von `.github/workflows/update.yml`

## Von Hand aktualisieren
Auf GitHub: Reiter **Actions** → „Kfz-News aktualisieren“ → **Run workflow**.

## Quellen ändern
In `scripts/update_news.py` die Liste `QUELLEN` bearbeiten (Name und Adresse des RSS-Feeds).

© Kevin Kliebert
