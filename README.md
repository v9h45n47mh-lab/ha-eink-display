# E-Ink Display Manager

Eine lokale Home-Assistant-Integration für das **Seeed reTerminal E1001 (800 × 480)**. Fahrplan, Wetter, Kalender und freie Texte werden direkt als Schwarzweißbild erzeugt. Puppet, Chromium, Screenshots einer Dashboardansicht und eine zusätzliche Cloud werden nicht benötigt.

**Version 0.2.0 – Wochenplan und Kalenderregeln.** Lokale Oberfläche mit HA UI Kit 1.18.1, eigener Aktualisierung und Inhaltsauswahl je Zeitintervall. Geprüft mit Home Assistant 2026.12.1. Die unveränderte Empfängerfirmware aus 0.1.0 kann weiterverwendet werden: **für dieses Update ist kein erneutes Flashen nötig**. Details: [Prüfprotokoll](docs/validation.md).

![Fahrplan mit Beispieldaten](docs/previews/fahrplan.png)

Weitere Vorschauen: [Wetter](docs/previews/wetter.png), [Kalender](docs/previews/kalender.png), [Text](docs/previews/text.png).

## Bedienung

Nach der Einrichtung erscheint **E-Ink Display Manager** in der Home-Assistant-Seitenleiste. Die **Übersicht** zeigt Vorschau, aktiven Inhalt und aktive Zeitregel. Im Reiter **Zeitplan** legst du Intervalle fest; hinter dem **Zahnrad** liegen Datenquellen, Darstellung und „Display einmalig verbinden“. Die Oberfläche verwendet das lokal mitgelieferte HA UI Kit 1.18.1. Pro Display stehen folgende Inhalte bereit:

- **Fahrplan:** die vorhandene VRN-Schulbahn-Entität. Linie, Abfahrt, Ankunft, Gleise, Verspätung und Ausfall; Bahnhöfe in normaler Schrift, Linie und Abfahrt fett.
- **Wetter:** eine `weather.*`-Entität mit aktuellen Werten und, sofern unterstützt, drei Tagesvorhersagen.
- **Kalender:** bis zu zehn `calendar.*`-Entitäten; gemeinsame Agenda der nächsten sieben Tage, einschließlich ganztägiger Termine.
- **Text:** einen Titel und einen frei bearbeitbaren Text.
- **Seitenwechsel:** automatischer Wechsel zwischen den konfigurierten Inhalten.

Weitere Einstellungen: Schriftgröße, Zeitfenster und Aktualisierungsintervalle. Die Bildvorschau nutzt die volle Displaybreite. Schriften liegen lokal bei; die Ausgabe ist ein natives 1-Bit-PNG ohne Dithering und ohne nachträgliche Vergrößerung. Das verbessert die Kontrolle über Schrift und Ränder, erhöht aber nicht die physische Auflösung des Panels.

## Installation über HACS

1. In HACS das Menü **Benutzerdefinierte Repositories** öffnen.
2. `https://github.com/v9h45n47mh-lab/ha-eink-display` hinzufügen, Kategorie **Integration**.
3. **E-Ink Display Manager** herunterladen und Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **E-Ink Display Manager** suchen.
5. Einen Namen und die vom Display erreichbare lokale Home-Assistant-Basisadresse angeben, beispielsweise `http://homeassistant.local:8123` oder die LAN-IP mit Port 8123. Kein Dashboardpfad und nicht der Puppet-Port.
6. Die neue Seitenleistenansicht öffnen, Datenquellen auswählen und speichern.

Alternativ den Ordner `custom_components/eink_display` nach `/config/custom_components/eink_display` kopieren und bei Schritt 3 fortfahren.

## Display einmalig umstellen

Das E1001 braucht weiterhin eine Gerätefirmware, die WLAN und das Panel ansteuert. Hier übernimmt das eine kleine ESPHome-Empfängerfirmware. **Der normale Betrieb benötigt weder den laufenden ESPHome Device Builder noch Puppet.** Firmwareupdates lassen sich später weiterhin über ESPHome durchführen.

1. In der Seitenleistenansicht **Zahnrad → Display einmalig verbinden** öffnen.
2. Optional WLAN-Name und Passwort eingeben. Sie werden ausschließlich im Browser in die heruntergeladene Datei eingesetzt. Alternativ die vorhandenen ESPHome-Secrets `wifi_ssid` und `wifi_password` verwenden.
3. **Empfänger-Konfiguration herunterladen** wählen.
4. Die YAML-Datei in ESPHome Device Builder importieren oder den Inhalt in eine neue Gerätekonfiguration einsetzen.
5. Einmal installieren. Beim Umstieg von einer bisherigen Firmware am einfachsten **per USB**. Für eine drahtlose Erstinstallation muss das OTA-Passwort noch zu der derzeit auf dem Display installierten Firmware passen; danach gilt das Passwort aus der neuen Datei.
6. Im Manager prüfen, ob **Display zuletzt verbunden** und anschließend **Bild vom Gerät bestätigt** erscheinen.

Inhalte, Schriftgröße, Seiten und Zeitplan werden anschließend ausschließlich in Home Assistant geändert. Nur bei Änderungen der HA-Serveradresse oder des Geräteschlüssels muss die Empfängerkonfiguration angepasst werden.

Die YAML-Datei enthält einen nur für dieses Display gültigen Zugriffsschlüssel, eine ESPHome-API-Verschlüsselung und ein OTA-Passwort. Nicht öffentlich hochladen. Für die HA-Bilder ist kein weitreichendes Home-Assistant-Zugriffstoken erforderlich. Die Geräteendpunkte akzeptieren ausschließlich den passenden `X-Eink-Key`-Header.

## Aktualisierungszeiten und Datenalter

Bei neuen Displays ist **Mo–So 00:00–23:59, Fahrplan, alle fünf Minuten** vorbelegt. Bestehende Einstellungen aus 0.1.0 werden in entsprechende Wochenplan-Intervalle übertragen; beispielsweise bleiben 06–08 und 12–16 Uhr minütlich erhalten.

Im Reiter **Zeitplan** ein Intervall bearbeiten oder hinzufügen:

- Einen oder mehrere Wochentage auswählen.
- Beginn und Ende setzen; Beginn inklusive, Ende exklusive. **23:59 steht für Tagesende**, einschließlich der letzten Minute. Für die Nacht zwei Intervalle über die jeweiligen Tage verteilen.
- Fahrplan, Wetter, Kalender, Text oder Seitenwechsel auswählen.
- Aktualisierung in Minuten angeben (1 bis 1440).
- „Übernehmen“ schließt den Editor; **Änderungen speichern** überträgt den gesamten Entwurf an HA. Reiterwechsel und automatische Vorschauen bewahren ungespeicherte Eingaben.

Intervalle desselben Plans dürfen sich an den gewählten Tagen nicht überschneiden. Bei Lücken gelten der unter „Außerhalb der Intervalle / manuelle Anzeige“ gewählte Standardinhalt und dessen Intervall. Bei deaktiviertem Wochenplan gilt diese Anzeige durchgehend.

### Feiertage und Ferien

Unter **Zeitplan → Feiertage und Ferien → + Kalenderregel** einen Namen und mindestens einen Kalender auswählen, beispielsweise `calendar.schulfreie_tage`. Ein optionaler Suchtext im Termintitel erlaubt getrennte Regeln für Ferien und Feiertage im selben Kalender. Ohne Suchtext zählen alle Termine.

Jede Regel erhält eigene Wochentage, Zeitintervalle, Inhalte und Aktualisierungszeiten. Ein Termin, der den lokalen Kalendertag berührt, aktiviert die Regel für diesen ganzen Tag. Mehrtägige und ganztägige Termine werden mit exklusivem Enddatum ausgewertet. Auch überlappende Termine werden berücksichtigt.

**Priorität:** erste passende Kalenderregel von oben → Wochenplan → Standardanzeige. Die Pfeile verschieben die Priorität der Kalenderregeln. Außerhalb der Intervalle einer Kalenderregel wird die nächste passende Regel bzw. der Wochenplan geprüft.

Die Ausnahme-Kalender werden alle fünf Minuten und bei einem manuellen Aktualisieren neu gelesen. Bei einem Fehler bleiben bereits bekannte Termine des heutigen Tages erhalten; ohne solche Daten gilt der Wochenplan. Die Oberfläche zeigt den Fehler. Termine des Vortags werden nicht auf den nächsten Tag übertragen.

Alle Zeiten gelten in der Zeitzone von Home Assistant. An Intervallgrenzen und um Mitternacht wird neu ausgewertet, auch wenn ein langes Aktualisierungsintervall eingestellt ist.
Das Display fragt alle 15 Sekunden eine kleine Statusantwort ab. Nur wenn eine neue Bildrevision vorliegt, lädt es das PNG und führt eine Displayaktualisierung aus. Ein Seitenwechsel oder manuelles Aktualisieren wird deshalb normalerweise innerhalb von ungefähr 15 Sekunden plus Übertragungs- und Panelzeit übernommen.

Die Bildintervalle ändern **nicht** die Aktualisierungsintervalle der Quelldaten:

- **VRN:** verwendet `display_trips` und `last_success` der vorhandenen VRN-Schulbahn-Integration. Die bestehende Schultag-/Fahrzeitenlogik und deren VRN-Abfragen bleiben maßgeblich. Der Manager startet keine zusätzlichen VRN-Abfragen. Nur Fahrten im nächsten Zwei-Stunden-Fenster und vor ihrem `visible_until` erscheinen.
- **Wetter:** aktuelle Werte aus dem HA-Zustand; tägliche Vorhersage über `weather.get_forecasts`, maximal alle 30 Minuten. Ohne unterstützte Tagesvorhersage werden weiterhin die aktuellen Werte angezeigt.
- **Kalender:** `calendar.get_events`, maximal alle fünf Minuten pro aktivierter Kalenderseite. Bei „Bild jetzt aktualisieren“ wird der Cache neu geladen.
- **Text:** wird in den Einstellungen gespeichert; es werden keine Templates oder Skripte ausgeführt.

Die Uhrzeit **Stand** bezeichnet die Bilderzeugung, **VRN-Abruf** den letzten erfolgreichen VRN-Datenabruf. **Bild vom Gerät bestätigt** bestätigt, dass die Empfängerfirmware das Bild geladen und den Zeichenbefehl ausgeführt hat. Es ist keine optische Überprüfung des Panels.

## Tasten und Automationen

- Rechte grüne Taste: nächste Seite, wechselt auf manuelle Anzeige.
- Mittlere Taste: Bild aus den vorhandenen HA-Daten neu erzeugen.
- Linke Taste: vorherige Seite, wechselt auf manuelle Anzeige.
- Keine Pieptöne; kein Deep Sleep in dieser ersten Version. Für regelmäßige minütliche Aktualisierung wird USB-Strom empfohlen. Akkulaufzeiten der Hersteller-Standardfirmware gelten für dieses Betriebsprofil nicht.

Jedes Display erhält eine `image.*`-Vorschau, eine `select.*`-Entität für die Seite, einen `button.*` zum Aktualisieren und zwei Zeitstempel-Sensoren. Die Entitätsnamen erzeugt Home Assistant aus dem Displaynamen. Eine Automation kann z. B. morgens über `select.select_option` die Option `Fahrplan` und später `Kalender` auswählen. Eine solche Auswahl pausiert den Wochenplan; mit der Option **Zeitplan** oder dem Schalter im Manager wird er wieder aktiviert.

## Verhalten bei Problemen

- Ist HA oder WLAN nicht erreichbar, bleibt das zuletzt gezeichnete E-Ink-Bild stehen; nach Rückkehr der Verbindung wird erneut abgefragt.
- Fehlgeschlagene Downloads werden erneut versucht. Ein nicht heruntergeladenes Bild wird nicht bestätigt.
- Sind Datenquellen nicht verfügbar, zeigt die betreffende Seite einen Hinweis. Andere Seiten sind weiter nutzbar.
- Lange Texte, Stationsnamen oder Terminlisten werden innerhalb der festen Displayfläche gekürzt. Drei Fahrten passen bei Standardschrift meist auf die Fahrplanseite; bei großer Schrift entsprechend weniger.
- Kalenderfehler werden zusätzlich in der Manager-Oberfläche angezeigt.
- Ein Helligkeitsregler ist nicht vorhanden: Das E1001 hat keine Hintergrundbeleuchtung.

## Entwicklung und Tests

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-test.txt
.venv/bin/pytest
.venv/bin/ruff check .
node --check custom_components/eink_display/frontend/panel.js
npm ci
npm test
npx playwright install chromium
npm run test:browser
```

Tests prüfen native Schwarzweißausgabe, volle Breite, Sichtbarkeitsfenster, Zeitgrenzen und Zeitumstellung, API-Zugriffsschutz, Revisionsabgleich, Bestätigungen, Caching, Kalenderaggregation und Datenquellenausfälle. Beispieldaten und Bilder entstehen mit `python scripts/render_examples.py`. `scripts/check_firmware.py` erzeugt eine Testkonfiguration ohne reale Zugangsdaten für `esphome config` und `esphome compile`.

Eine Architekturübersicht und das kleine Geräteprotokoll stehen in [docs/architecture.md](docs/architecture.md).

## Vorgemerkt

Noch nicht umgesetzt: [Merker für das nächste Release](docs/ROADMAP.md).

## Lizenz

MIT für den Projektcode und das unverändert eingebundene HA UI Kit (Lizenz unter `frontend/family-ui/1.18.1/`). Die mitgelieferten DejaVu-Schriften stehen unter ihrer eigenen freien Lizenz; siehe `custom_components/eink_display/fonts/LICENSE`.
