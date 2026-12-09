# E-Ink Display Manager

Eine lokale Home-Assistant-Integration für das **Seeed reTerminal E1001 (800 × 480)**. Fahrplan, Wetter, Kalender und freie Texte werden direkt als Schwarzweißbild erzeugt. Puppet, Chromium, Screenshots einer Dashboardansicht und eine zusätzliche Cloud werden nicht benötigt.

**Version 0.3.0 – Wetterseiten mit Stationssensoren, Display aus und neue Tastenfunktionen.** Lokale Oberfläche mit HA UI Kit 1.18.1. Geprüft mit Home Assistant 2026.12.1. Wettereditor und Zeitpläne funktionieren mit dem bisherigen Empfänger. **Für die Batterieanzeige und die neue Tastenbelegung die Empfänger-Konfiguration erneut herunterladen und in ESPHome installieren.** Die bestehenden Geräteschlüssel bleiben erhalten. Details: [Prüfprotokoll](docs/validation.md).

![Fahrplan mit Beispieldaten](docs/previews/fahrplan.png)

Weitere Vorschauen: [Wetter](docs/previews/wetter.png), [Wetterstation](docs/previews/wetterstation.png), [Kalender](docs/previews/kalender.png), [Text](docs/previews/text.png).

## Bedienung

Nach der Einrichtung erscheint **E-Ink Display Manager** in der Home-Assistant-Seitenleiste. Die **Übersicht** zeigt Vorschau, aktiven Inhalt und aktive Zeitregel. Im Reiter **Zeitplan** legst du Intervalle fest. Unter **Wetter** gestaltest du eine eigene Wetterseite; hinter dem **Zahnrad** liegen Datenquellen, Darstellung und „Display einmalig verbinden“. Die Oberfläche verwendet das lokal mitgelieferte HA UI Kit 1.18.1. Pro Display stehen folgende Inhalte bereit:

- **Fahrplan:** die vorhandene VRN-Schulbahn-Entität. Linie, Abfahrt, Ankunft, Gleise, Verspätung und Ausfall; Bahnhöfe in normaler Schrift, Linie und Abfahrt fett.
- **Wetter:** bis zu sechs frei zugeordnete `sensor.*`-Messwerte deiner Wetterstation oder Werte einer `weather.*`-Entität; optionale Tagesvorhersagen.
- **Kalender:** bis zu zehn `calendar.*`-Entitäten; gemeinsame Agenda der nächsten sieben Tage, einschließlich ganztägiger Termine.
- **Text:** einen Titel und einen frei bearbeitbaren Text.
- **Seitenwechsel:** automatischer Wechsel zwischen den konfigurierten Inhalten.
- **Display aus:** vollständig weißes Panel, ohne Titel, Uhrzeit oder Batteriestand. Das Gerät bleibt online und wechselt automatisch zum nächsten geplanten Inhalt zurück.

Weitere Einstellungen: Schriftgröße, Zeitfenster und Aktualisierungsintervalle. Die Bildvorschau nutzt die volle Displaybreite. Schriften liegen lokal bei; die Ausgabe ist ein natives 1-Bit-PNG ohne Dithering und ohne nachträgliche Vergrößerung. Das verbessert die Kontrolle über Schrift und Ränder, erhöht aber nicht die physische Auflösung des Panels.

## Wetterseite konfigurieren

1. Im Reiter **Wetter** Titel und Layout wählen: **Erster Messwert groß** oder **Gleichmäßiges Raster**.
2. Optional eine Wetter-Entität für den Wetterzustand und die Vorhersage auswählen. Für eine reine Stationsanzeige kann sie leer bleiben; dann die Vorhersagetage auf **0** setzen.
3. Unter **Messwerte und Reihenfolge** mit dem Stift Messgröße, Beschriftung, Sensor und 0–2 Nachkommastellen einstellen. Der Eintrag **Aus Wetter-Entität** verwendet das entsprechende aktuelle Attribut des Wetteranbieters.
4. Bis zu sechs Felder hinzufügen, entfernen und mit den Pfeilen anordnen. Möglich sind Temperatur, gefühlte Temperatur, Luftfeuchte, Wind, Böen, Windrichtung, Luftdruck, Regen, UV-Index, Helligkeit und eigene numerische Messwerte. Für Regen, Helligkeit und eigene Werte muss ein Sensor gewählt werden. Mehrere Felder derselben Messgröße sind möglich, z. B. Temperatur im Garten und auf der Terrasse.
5. **Vorschau erzeugen** prüft den Entwurf mit aktuellen HA-Daten. Das verändert weder die gespeicherten Einstellungen noch die gerade angezeigte Karte. Nach Änderungen die Vorschau erneut erzeugen.
6. **Änderungen speichern**, danach im Zeitplan **Wetter** wählen oder Wetter unter den alternativen Karten aktivieren.

Messwerte behalten die Einheit ihres Sensors; es wird nichts automatisch umgerechnet. Wähle zum Beispiel für „Regen heute“ den tatsächlichen Tagesregensensor deiner Station. Sensoren müssen bereits in Home Assistant vorhanden sein. Ein ausgefallener oder nichtnumerischer Sensor erscheint als **–**, mit Hinweis im Manager. Es wird nicht unbemerkt auf einen anderen Anbieter gewechselt. Vorhersagen stammen immer von der optionalen Wetter-Entität, nicht aus den Stationsmesswerten. Vorhersage und aktuelle Werte können deshalb unterschiedliche Quellen oder Einheiten haben.

![Wetterstation mit fiktiven Beispielwerten](docs/previews/wetterstation.png)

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

Inhalte, Schriftgröße, Seiten und Zeitplan werden anschließend ausschließlich in Home Assistant geändert. Bei Änderungen der HA-Serveradresse, des Geräteschlüssels oder neuen Gerätefunktionen muss die Empfängerkonfiguration angepasst werden. Für 0.3.0 ist ein Firmwareupdate nötig, wenn die neue Tastenbelegung und Batterieanzeige genutzt werden sollen.

Die YAML-Datei enthält einen nur für dieses Display gültigen Zugriffsschlüssel, eine ESPHome-API-Verschlüsselung und ein OTA-Passwort. Nicht öffentlich hochladen. Für die HA-Bilder ist kein weitreichendes Home-Assistant-Zugriffstoken erforderlich. Die Geräteendpunkte akzeptieren ausschließlich den passenden `X-Eink-Key`-Header.

## Aktualisierungszeiten und Datenalter

Bei neuen Displays ist **Mo–So 00:00–23:59, Fahrplan, alle fünf Minuten** vorbelegt. Bestehende Einstellungen aus 0.1.0 werden in entsprechende Wochenplan-Intervalle übertragen; beispielsweise bleiben 06–08 und 12–16 Uhr minütlich erhalten.

Im Reiter **Zeitplan** ein Intervall bearbeiten oder hinzufügen:

- Einen oder mehrere Wochentage auswählen.
- Beginn und Ende setzen; Beginn inklusive, Ende exklusive. **23:59 steht für Tagesende**, einschließlich der letzten Minute. Für die Nacht zwei Intervalle über die jeweiligen Tage verteilen.
- Fahrplan, Wetter, Kalender, Text, Seitenwechsel oder **Display aus** auswählen.
- Aktualisierung in Minuten angeben (1 bis 1440). Bei **Display aus** ist das Feld deaktiviert: das Panel wird einmal geleert und anschließend bis zum nächsten Inhalt nicht erneut beschrieben.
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
- **Wetter:** aktuelle Messwerte aus den ausgewählten HA-Sensoren bzw. der Wetter-Entität; tägliche Vorhersage über `weather.get_forecasts`, maximal alle 30 Minuten. Ohne unterstützte Tagesvorhersage werden weiterhin die aktuellen Werte angezeigt.
- **Kalender:** `calendar.get_events`, maximal alle fünf Minuten pro aktivierter Kalenderseite. Bei „Bild jetzt aktualisieren“ wird der Cache neu geladen.
- **Text:** wird in den Einstellungen gespeichert; es werden keine Templates oder Skripte ausgeführt.

Die Uhrzeit **Stand** bezeichnet die Bilderzeugung, **VRN-Abruf** den letzten erfolgreichen VRN-Datenabruf. **Bild vom Gerät bestätigt** bestätigt, dass die Empfängerfirmware das Bild geladen und den Zeichenbefehl ausgeführt hat. Es ist keine optische Überprüfung des Panels.

## Tasten und Automationen

- Rechte grüne Taste (GPIO3): aktuelle Anzeige aus den HA-Daten neu erzeugen.
- Mittlere weiße Taste (GPIO4): nächste alternative Karte.
- Linke weiße Taste (GPIO5): vorherige alternative Karte.
- Unter **Zahnrad → Alternative Karten und Tasten** die gewünschten Inhalte auswählen. Die Reihenfolge entspricht der Auswahl im Formular: Fahrplan, Wetter, Kalender, Text. Die Inhalte werden im Wetterreiter bzw. unter „Inhalte und Datenquellen“ konfiguriert. Keine beliebigen Lovelace-Karten.
- Alternative Karten sind vorübergehend: Rückkehr nach konfigurierbaren 60–3600 Sekunden, standardmäßig fünf Minuten; beim Wechsel der Zeitplanregel schon früher. In der Übersicht kann **Alternative Karte beenden** gewählt werden. Der gespeicherte Wochenplan bleibt aktiv. Bei einer leeren Kartenauswahl bewirken die weißen Tasten nichts.
- Unten rechts erscheint nur der gemeldete Akkustand, z. B. **89 %**. Die neue Empfängerfirmware überträgt ihn jede Minute; angezeigt wird er mit dem nächsten erzeugten Bild. Ohne empfangenen Wert bleibt die Ecke leer. Im Modus „Display aus“ bleibt auch diese Ecke leer.
- Der Akkustand ist eine Schätzung aus der Batteriespannung anhand der [Seeed-Kennlinie](https://wiki.seeedstudio.com/reterminal_e10xx_with_esphome_advanced/), kein Ladungszähler. Laden und Last beeinflussen die Schätzung.
- Keine Pieptöne und kein Deep Sleep. Für regelmäßige minütliche Aktualisierung wird USB-Strom empfohlen. „Display aus“ bedeutet leere Anzeige, nicht vollständiges Abschalten des Geräts. Bei WLAN-/HA-Ausfall kann ein geplanter Wechsel erst nach Wiederherstellung übertragen werden.

Die vorherige Empfängerfirmware zeichnet die neuen Wetter- und Aus-Seiten bereits korrekt, meldet jedoch keinen Akkuprozentwert und behält ihre alte physische Tastenbelegung (grün: nächste Karte, Mitte: Aktualisieren). Nach Installation der neuen YAML gilt die oben beschriebene Belegung.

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

## Releaseumfang

Die Merker für Batterie und Tasten sind in 0.3.0 enthalten: [Releaseumfang](docs/ROADMAP.md).

## Lizenz

MIT für den Projektcode und das unverändert eingebundene HA UI Kit (Lizenz unter `frontend/family-ui/1.18.1/`). Die mitgelieferten DejaVu-Schriften stehen unter ihrer eigenen freien Lizenz; siehe `custom_components/eink_display/fonts/LICENSE`.
