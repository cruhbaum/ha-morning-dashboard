# Morgen-Dashboard für Home Assistant

Ein Dashboard für den Schulmorgen: **Restzeit bis zur Abfahrt**, eine **Checkliste für den Schulranzen** und
**automatische Zusatzpunkte aus dem Stundenplan** (z. B. Sportbeutel am Sporttag, Blockflöte dienstags).
Eigene Lovelace-Card inklusive, Stundenplan-Anbindung an die
[stundenplan-card](https://github.com/fabel-smith/stundenplan-card) bzw.
[stundenplan-suite](https://github.com/fabel-smith/stundenplan-suite).

Alles läuft lokal in deinem Home Assistant. Es gibt keine Cloud-Verbindung und keine Telemetrie.

![Aufbau](https://img.shields.io/badge/HA-2025.1%2B-blue)

## Funktionen

- **Restzeit** bis zur Abfahrt als Live-Countdown mit Ampelfarben (grün → gelb → rot), Schwellen einstellbar
- **Abfahrtszeit einstellbar**: Standardzeit direkt im Dashboard, optional je Wochentag, einmalig für heute überschreibbar,
  oder automatisch aus der ersten nicht ausgefallenen Stunde berechnet
- **Checkliste** als echte HA-Todo-Liste (funktioniert mit Sprachassistenten und der Companion-App):
  dauerhafte Punkte, einmalige Punkte und Punkte aus dem Stundenplan; Haken setzen sich jeden Tag zurück
- **Stundenplan-Regeln**: „Sport → Sportbeutel“, „dienstags → Blockflöte“, optional nur in geraden/ungeraden Wochen;
  fällt die Stunde aus, verschwindet der Punkt
- **Vorabend-Modus**: Ab einer einstellbaren Uhrzeit (Standard 15 Uhr) zeigt das Dashboard den nächsten Schultag
  (Wochenenden und freie Tage werden übersprungen), damit schon abends gepackt werden kann
- **Freie Tage** über einen Kalender (Ferien, Brückentage) und ein Schalter „Keine Schule“ für Krankheitstage
- **Mehrere Kinder**: ein Eintrag pro Kind, jeweils mit eigenen Regeln und Zeiten

## Installation

**Über HACS (benutzerdefiniertes Repository):** HACS → ⋮ → *Benutzerdefinierte Repositories* → URL dieses
Repositories, Kategorie *Integration* → installieren → Home Assistant neu starten.

**Manuell:** Den Ordner `custom_components/morgen_dashboard` nach `<config>/custom_components/` kopieren und
Home Assistant neu starten.

Danach: *Einstellungen → Geräte & Dienste → Integration hinzufügen → Morgen-Dashboard*.
Die Card `morgen-card` wird von der Integration automatisch in alle Dashboards geladen. Eine Ressource muss
nicht eingetragen werden. Nach dem ersten Start einmal den Browser-Cache leeren (Strg+F5).

## Einrichtung

1. **Kind hinzufügen:** Name, Standard-Abfahrtszeit und optional den Stundenplan-Sensor wählen.
2. **Konfigurieren** (Zahnrad am Eintrag) öffnet ein Menü:

| Menüpunkt | Inhalt |
|---|---|
| Allgemein & Stundenplan-Quelle | Sensor, Schultage, Umschaltzeit am Nachmittag, Ampel-Schwellen, Kalender für freie Tage, automatische Abfahrt |
| Abfahrtszeiten je Wochentag | z. B. Mittwoch später (leer = Standard) |
| Dauerhafte Checkliste | ein Punkt pro Zeile |
| Regel hinzufügen | Auslöser über Fach und/oder Wochentag |
| Regeln entfernen | |
| Fertig | schließt den Dialog |

Jede Änderung wird sofort gespeichert und übernommen. Der Dialog kann jederzeit geschlossen werden.

### Regeln

Eine Regel hat einen Namen („Sportbeutel“), ein Symbol und mindestens einen Auslöser:

| Auslöser | Beispiel | Verhalten |
|---|---|---|
| nur Fach | Fach `Sport, Sp` | Punkt erscheint an jedem Tag, an dem eines der Fächer im Stundenplan steht |
| nur Wochentag | Dienstag | Punkt erscheint dienstags, ganz ohne Stundenplan |
| Fach + Wochentag | `Sport` + Mittwoch | nur wenn beides zutrifft |

Der Fachname wird **vollständig** verglichen (Groß-/Kleinschreibung und Punkte egal). Teiltreffer gibt es nicht,
deshalb stehen Kürzel wie `Sp` und der volle Name getrennt durch Komma im Feld. Mit „Nicht anzeigen, wenn die Stunde
ausfällt“ verschwindet der Punkt bei „Entfällt“. Die Kalenderwochen-Option unterscheidet gerade und ungerade
ISO-Kalenderwochen (für A/B-Wochen).

## Stundenplan-Anbindung

Die Stundenplan-Card ist nur eine Anzeige. Die Integration liest deshalb **dieselbe Datenquelle**, nicht die Card:

| Du nutzt … | Vorgehen |
|---|---|
| **stundenplan-suite** (Stundenplan24, Schulmanager) | Denselben `*_woche`-Sensor wählen, den du in der Stundenplan-Card unter *Datenquellen → Stundenplan Suite* eingestellt hast. Bei A/B-Wochen den Sensor nehmen, der die gewählte Woche selbst liefert (`rows_table`). Es wird immer die Woche gelesen, die der Sensor gerade anzeigt. |
| **JSON-/REST-Sensor** | Den Sensor wählen. Enthält er die Stunden in einem Attribut mit `rows`/`cells`, wird es erkannt. |
| **manuellen Plan in der Card** | Der Plan steckt in der Dashboard-Konfiguration und ist für Integrationen nicht lesbar. Nutze **Wochentags-Regeln** („Dienstag → Blockflöte“) oder pflege den Plan zusätzlich in einem Sensor. |

Die Integration sucht automatisch ein Attribut, das eine Liste mit Einträgen im Format der Card enthält
(`time`, `cells` pro Wochentag, optional `cell_times` und `cell_styles`). Wird nichts gefunden, steht unter
*Entwicklerwerkzeuge → Zustände* im Status-Sensor das Attribut `schedule_state` (`no_rows` = Sensor ohne passende
Stunden; dann unter *Allgemein* den Namen des Attributs eintragen). Ausfälle erkennt sie am Text „Entfällt …“ und an
der roten Zellfarbe der Suite.

## Entitäten (pro Kind)

Die Entity-IDs beginnen mit dem Namen des Kindes (hier `max`) und folgen der Sprache deiner HA-Installation.

| Entität | Zweck |
|---|---|
| `sensor.max_status` | Hauptsensor der Card: `ok`, `soon`, `urgent`, `departed`, `off`. Attribute enthalten alle Daten. |
| `sensor.max_restzeit` | Minuten bis zur Abfahrt |
| `sensor.max_abfahrt` | Zeitpunkt der Abfahrt (Zeitstempel) |
| `sensor.max_zusatzlich_mitnehmen` | Anzahl der Stundenplan-Punkte, Attribut `names` für Texte/TTS |
| `binary_sensor.max_ranzen_komplett` | an, wenn alles abgehakt ist |
| `todo.max_schulranzen` | die Checkliste |
| `time.max_abfahrtszeit` | Standard-Abfahrtszeit |
| `switch.max_keine_schule` | für den angezeigten Tag findet keine Schule statt |

### Aktionen

| Aktion | Wirkung |
|---|---|
| `morgen_dashboard.set_departure_override` | andere Abfahrtszeit für den angezeigten Tag; ohne `time` wird sie zurückgenommen |
| `morgen_dashboard.add_item` | einmaligen Punkt hinzufügen (optional mit `date`) |
| `morgen_dashboard.clear_checked` | alle Haken zurücksetzen |

Alle Aktionen zielen auf den Status-Sensor (`target.entity_id`). Dauerhafte Punkte und Regeln werden bewusst nur im
Options-Dialog geändert. Über die Todo-Liste (und damit per Sprache) lassen sich einmalige Punkte anlegen,
umbenennen, löschen und abhaken.

## Card

```yaml
type: custom:morgen-card
entity: sensor.max_status     # Pflicht
title: Schulranzen            # optional
ring_minutes: 60              # optional: Länge des Rings
show_skip: true               # optional: Knopf „Keine Schule“
layout: side                  # optional: side = Uhr links, Liste rechts (Standard) | stacked = untereinander
```

Die Card zeigt die Uhr links und die Liste rechts. Erst bei sehr schmalen Karten (unter ca. 400 px) stapelt sie sich automatisch, mit `layout: stacked` immer.

Ein Tipp auf „Abfahrt 07:30 Uhr“ öffnet die Zeit-Entität zum Ändern. Ein komplettes Beispiel mit der
Stundenplan-Card steht in `examples/dashboard.yaml`, Automationen (Erinnerung bei unvollständigem Ranzen,
Vorabend-Hinweis) in `examples/automations.yaml`.

## Hinweise und Grenzen

- **Freie Tage:** Der Kalender sollte nur schulfreie Tage enthalten (Ferien, Brückentage). Jeder Eintrag zählt als freier
  Tag. Er wird stündlich für die nächsten vier Wochen gelesen.
- **Automatische Abfahrt** braucht Startzeiten im Stundenplan. Fehlen sie, gilt die feste Zeit.
- **Wochenwechsel:** Die Suite zeigt je nach Einstellung die aktuelle oder eine andere Woche. Am Wochenende gilt für
  „Montag“ der Plan, den der Sensor gerade liefert.
- Nicht alle Quellen liefern Ausfälle zuverlässig. Wichtige Änderungen im Zweifel an der Schulquelle prüfen.
- Die Card ist auf Deutsch. Backend und Dialoge gibt es auf Deutsch und Englisch.

## Entwicklung und Tests

```bash
python -m venv venv && . venv/bin/activate
pip install pytest-homeassistant-custom-component==0.13.205 home-assistant-frontend==20250109.2
pytest
```

Die Tests prüfen die reine Logik (`tests/test_logic.py`) sowie Einrichtung, Entitäten, Todo-Liste, Dialoge, Persistenz
und Zeitverläufe gegen ein echtes Home Assistant 2025.1 (`tests/test_integration.py`).
