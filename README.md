# E-Ink Display Manager

Eine lokale Home-Assistant-Integration für das **Seeed reTerminal E1001 (800 × 480)**. Fahrplan und Dashboard werden direkt als Schwarzweißbild erzeugt. Puppet, Chromium, Screenshots einer Dashboardansicht und eine zusätzliche Cloud werden nicht benötigt.

**Version 0.9.0 reduziert das Flackern bei häufigen Bildänderungen.** Die neue Empfängerfirmware verwendet auf derselben Seite Teilaktualisierungen. Beim Start, beim Seitenwechsel und nach jeweils 30 Bildänderungen baut das E1001 das Bild vollständig auf. Dabei kann es weiterhin kurz blinken. Für diese Funktion die [Empfängerfirmware einmal aktualisieren](#update-auf-090). Details stehen im [Prüfprotokoll](docs/validation.md).

![Fahrplan mit Beispieldaten](docs/previews/fahrplan.png)

Weitere Vorschauen: [Dashboard](docs/previews/dashboard.png), [Dashboard nur mit Wettermesswerten](docs/previews/dashboard-wetter.png).

## Bedienung

Nach der Einrichtung erscheint **E-Ink Display Manager** in der Home-Assistant-Seitenleiste. Die **Übersicht** zeigt Vorschau, aktiven Inhalt und aktive Zeitregel. Im Reiter **Zeitplan** legst du Intervalle fest. Unter **Fahrplan** und **Dashboard** gestaltest du die beiden Seiten. Im Reiter **Wetter** konfigurierst du die aktuellen Wettermesswerte; hinter dem **Zahnrad** liegen Akkuquelle, Tasten-Rückkehrzeit und „Display und Firmware“. Die Oberfläche verwendet das lokal mitgelieferte HA UI Kit 1.18.1. Pro Display stehen folgende Inhalte bereit:

- **Fahrplan:** die vorhandene VRN-Schulbahn-Entität. Linie, Abfahrt, Ankunft, Gleise, Verspätung und Ausfall; Bahnhöfe in normaler Schrift, Linie und Abfahrt fett.
- **Dashboard:** bis zu sechs Kacheln mit frei wählbarer Quelle, Beschriftung und Symbol. Wetter zeigt ausschließlich aktuelle Messwerte, ohne Vorhersage oder abgeleiteten Wetterzustand.
- **Display aus:** vollständig weißes Panel, ohne Titel, Uhrzeit oder Batteriestand. Das Gerät bleibt online und wechselt automatisch zum nächsten geplanten Inhalt zurück.

Weitere Einstellungen: Schriftgröße, Zeitfenster und Aktualisierungsintervalle. Die Bildvorschau nutzt die volle Displaybreite. Schriften liegen lokal bei; die Ausgabe ist ein natives 1-Bit-PNG ohne Dithering und ohne nachträgliche Vergrößerung. Das verbessert die Kontrolle über Schrift und Ränder, erhöht aber nicht die physische Auflösung des Panels.

## Fahrplan konfigurieren

Im Reiter **Fahrplan** die VRN-Schulbahn-Entität auswählen. Seitentitel, Schriftgröße, maximal eine bis drei Verbindungen, Gleise und Verspätungsgründe lassen sich einstellen. Die Entwurfsvorschau verwendet aktuelle HA-Daten, ohne die gespeicherte Anzeige zu verändern. Die beobachteten Verbindungen und die VRN-Datenabrufe werden weiterhin in der VRN-Schulbahn-Integration eingerichtet.

Optional unter **Wetter → Messwerte und Reihenfolge** bei einem Wert **„… im Fahrplan anzeigen“** aktivieren. Dann erscheint in der Mitte der Fahrplan-Fußzeile beispielsweise **Außen: 7,5 °C**. Es ist höchstens ein Wert auswählbar; eine neue Markierung ersetzt die bisherige. Quelle, Beschriftung, Einheit und Nachkommastellen entsprechen dem Wettermesswert. Die Auswahl bleibt beim Bearbeiten und Verschieben erhalten; Ausschalten oder Löschen des markierten Werts leert die Mitte.

![Fahrplan mit optionalem Wettermesswert und Beispieldaten](docs/previews/fahrplan-wetter.png)

## Dashboard konfigurieren

1. Im Reiter **Wetter** die vorhandenen Stationssensoren zuordnen. Optional kann eine `weather.*`-Entität aktuelle Attribute liefern. Es werden keine Vorhersagen abgerufen und keine Zustände wie „Bewölkt“ daraus angezeigt.
2. Im Reiter **Dashboard** bis zu sechs Kacheln festlegen. Namen dienen nur zur Zuordnung in der Konfiguration; auf dem Display erscheinen ausschließlich Symbole und Werte mit 28 px Ausgangsgröße, bei zu breiten Werten schrittweise kleiner bis 18 px. Datum, Stand und Akku stehen in der Fußzeile. Die Reihenfolge läuft auf dem Display von links nach rechts, dann in die nächste Zeile. Mit dem Stift bearbeiten, mit den Pfeilen verschieben oder löschen.
3. **Kachel hinzufügen** und Kachelart, Namen für die Konfiguration und Symbol wählen. In Datenquellenfelder tippen, nach Anzeigename oder Entitäts-ID filtern und einen Treffer anklicken oder mit Pfeiltasten und Enter auswählen:

| Kachelart | Quelle und Darstellung |
| --- | --- |
| Wettermesswert | Ein im Reiter Wetter konfigurierter aktueller Messwert; Symbol und Konfigurationsname können überschrieben werden. |
| Essen heute / morgen | Vor 13 Uhr das heutige Gericht, ab 13 Uhr das Gericht des nächsten Kalendertags aus dem Essensplaner. Ohne gewählte Quelle wird ein eindeutig erkannter Wochenplansensor verwendet. Bei mehreren Quellen den richtigen Sensor auswählen. Maßgeblich sind Uhrzeit und Datum in der HA-Zeitzone, unabhängig von der im Essensplaner geöffneten Woche. |
| Spülmaschinendienst | Standardmäßig `input_select.spuelmaschine_dienst`; eine andere Zuständigkeitsquelle ist wählbar. |
| PV / Energie | Beliebiger numerischer HA-Sensor, etwa PV-Leistung, Tagesertrag, Hausverbrauch, Netzbezug oder Speicherfüllstand. |
| Entitätswert / Hausstatus | Sensor, Fensterkontakt, Schloss, Tür, Cover oder anderer unterstützter HA-Zustand. Fenster zeigen etwa „Offen“/„Geschlossen“, Schlösser „Verriegelt“/„Entriegelt“. |
| Eigener Text | Fest eingetragener Wert mit frei gewähltem Symbol. |

4. Bei PV-/Energie- und Entitätskacheln optional ein Attribut (auch als Pfad wie `power.value`), eine Einheit und 0–2 Nachkommastellen wählen. Eine Einheitenangabe ändert nur den Text, sie rechnet den Wert nicht um. Die Kacheln zeigen ausschließlich Daten und führen keine Gerätebefehle aus.
5. **Vorschau erzeugen** prüft den Entwurf mit aktuellen HA-Daten, ohne die gespeicherte Anzeige zu ändern. Nach Änderungen die Vorschau erneut erzeugen. Danach **Änderungen speichern** und im Zeitplan **Dashboard** als Haupt- oder alternative Ansicht wählen.

Essen und Spülmaschinendienst sind vorbelegt. Bis zu sechs Wettermesswerte können weiterhin unter **Wetter** gepflegt werden; insgesamt passen bis zu sechs ausgewählte Kacheln auf das Dashboard. Für eine reine Wetteranzeige können die anderen Kacheln entfernt werden. Zu breite Werte werden zunächst passend verkleinert. Ab 18 px werden längere Texte umgebrochen und bei Bedarf gekürzt. Kurze Werte behalten ihre ursprüngliche Größe.

Wettermesswerte unterstützen Temperatur, gefühlte Temperatur, Luftfeuchte, Wind, Böen, Windrichtung, Luftdruck, Regen, UV-Index, Helligkeit und eigene numerische Messwerte. Für Regen, Helligkeit und eigene Werte muss ein Sensor gewählt werden. Mehrere Felder derselben Messgröße sind möglich. Sensorwerte behalten ihre Einheit; es wird nichts automatisch umgerechnet. Ein ausgefallener Sensor erscheint als **–** bzw. **Nicht verfügbar**, mit Hinweis im Manager. Ein fehlendes Gericht erscheint als **Nicht geplant**. Es wird nicht stillschweigend auf eine andere Datenquelle gewechselt.

![Dashboard mit fiktiven Beispielwerten](docs/previews/dashboard.png)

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

1. In der Seitenleistenansicht **Zahnrad → Display und Firmware** öffnen.
2. Optional WLAN-Name und Passwort eingeben. Sie werden ausschließlich im Browser in die heruntergeladene Datei eingesetzt. Alternativ die vorhandenen ESPHome-Secrets `wifi_ssid` und `wifi_password` verwenden.
3. **Empfänger-Konfiguration herunterladen** wählen.
4. Die YAML-Datei in ESPHome Device Builder importieren oder den Inhalt in eine neue Gerätekonfiguration einsetzen.
5. Einmal installieren. Beim Umstieg von einer bisherigen Firmware am einfachsten **per USB**. Für eine drahtlose Erstinstallation muss das OTA-Passwort noch zu der derzeit auf dem Display installierten Firmware passen; danach gilt das Passwort aus der neuen Datei.
6. Im Manager prüfen, ob **Display zuletzt verbunden** und anschließend **Bild vom Gerät bestätigt** erscheinen.

Inhalte, Schriftgröße, Seiten und Zeitplan werden anschließend ausschließlich in Home Assistant geändert. Bei Änderungen der HA-Serveradresse, des Geräteschlüssels oder neuen Gerätefunktionen muss die Empfängerkonfiguration angepasst werden. Die Empfängerfirmware ab 0.3.0 meldet den Akkustand und verwendet die unten beschriebene Tastenbelegung. Die Teilaktualisierung ist ab Empfängerfirmware 0.9.0 aktiv. Mit älterer Firmware kann für die Akkuanzeige ein vorhandener HA-Sensor gewählt werden; für die neue Tastenbelegung ist weiterhin ein Firmwareupdate nötig.

Die YAML-Datei enthält einen nur für dieses Display gültigen Zugriffsschlüssel, eine ESPHome-API-Verschlüsselung und ein OTA-Passwort. Nicht öffentlich hochladen. Für die HA-Bilder ist kein weitreichendes Home-Assistant-Zugriffstoken erforderlich. Die Geräteendpunkte akzeptieren ausschließlich den passenden `X-Eink-Key`-Header.

## Aktualisierungszeiten und Datenalter

Bei neuen Displays ist **Mo–So ab 00:00, Fahrplan, alle fünf Minuten** vorbelegt. Angezeigt wird **00:00–24:00**. Alte Fast-/Slow-Zeitfenster aus 0.1.0 werden in Startzeiten übertragen; beispielsweise bleiben 06–08 und 12–16 Uhr minütlich erhalten.

Im Reiter **Zeitplan** ein Intervall bearbeiten oder hinzufügen:

- Einen oder mehrere Wochentage auswählen.
- Nur die **Startzeit** setzen. Das Ende ist automatisch die nächste Startzeit am selben Wochentag im selben Plan; der letzte Abschnitt endet um **24:00**. Die Übersicht und die Vorschau im Editor zeigen den gesamten Zeitraum. Ein Start um **23:59** gilt tatsächlich erst ab dieser Minute.
- **Fahrplan**, **Dashboard** oder **Display aus** als Hauptansicht auswählen.
- Optional **Fahrplan** oder **Dashboard** als **alternative Ansicht über Tasten** wählen; sie gilt genau für dieses Intervall. Ohne Auswahl haben die weißen Tasten in diesem Intervall keine Funktion.
- Aktualisierung in Minuten angeben (1 bis 1440). Bei **Display aus** werden Aktualisierung und alternative Ansicht ausgeblendet: das Panel wird einmal geleert und anschließend bis zum nächsten aktiven Inhalt nicht erneut beschrieben. Auch die grüne Taste und neue Akkudaten erzeugen dann kein neues Bild.
- Die Pfeile verschieben Intervalle; **Nach Zeit sortieren** ordnet nach erstem Wochentag und Startzeit. Diese Sortierung ändert die Listenansicht, nicht die Ausführungszeit.
- „Übernehmen“ schließt den Editor; **Änderungen speichern** überträgt den gesamten Entwurf an HA. Reiterwechsel und automatische Vorschauen bewahren ungespeicherte Eingaben.

Eine Startzeit darf am selben Wochentag innerhalb eines Plans nur einmal vorkommen. Vor der ersten Startzeit und an Tagen ohne Eintrag gilt **Standardanzeige / manuelle Anzeige**; bei deaktiviertem Wochenplan gilt sie durchgehend. Soll eine Anzeige enden, füge zur gewünschten Zeit einen neuen Abschnitt hinzu, beispielsweise **17:00 → Display aus**. Am nächsten Tag wird dessen eigener Plan ausgewertet; der letzte Abschnitt des Vortags wird nicht übernommen.

Beispiel: Startzeiten **06:00 Fahrplan**, **08:00 Dashboard**, **17:00 Display aus** ergeben **06:00–08:00**, **08:00–17:00** und **17:00–24:00**. Hinzufügen, Ändern und Löschen einer Startzeit passt die angrenzenden Intervalle automatisch an. Bei gemeinsam ausgewählten Tagen kann das Ende je Wochentag unterschiedlich sein; die Übersicht zeigt dann die jeweiligen Tagesgruppen mit ihren Zeiträumen.

### Feiertage und Ferien

Unter **Zeitplan → Feiertage und Ferien** genau einen gemeinsamen Kalender auswählen, beispielsweise `calendar.schulfreie_tage`. Ein Termin, der den lokalen Kalendertag berührt, aktiviert die dort hinterlegten Intervalle für diesen ganzen Tag. Mehrtägige und ganztägige Termine werden mit exklusivem Enddatum ausgewertet.

Die Ausnahmeintervalle haben dieselben Optionen wie der Wochenplan: Wochentage, Startzeit, Hauptansicht, alternative Ansicht über Tasten und Aktualisierung. Die nächste Ausnahme-Startzeit am selben Tag bestimmt das Ende, zuletzt **24:00**; Startzeiten des Wochenplans ändern diese Ausnahmeintervalle nicht. **Priorität:** passendes Feiertags-/Ferienintervall → Wochenplan → Standardanzeige. Vor der ersten Ausnahme-Startzeit und an Tagen ohne Ausnahmeeintrag gilt der Wochenplan. Es gibt keine Kalenderansicht auf dem Display.

Der gemeinsame Kalender wird alle fünf Minuten gelesen, bei manueller Aktualisierung einer aktiven Anzeige auch früher. Bei einem Fehler bleiben bereits bekannte Termine des heutigen Tages erhalten; ohne solche Daten gilt der Wochenplan. Termine des Vortags werden nicht auf den nächsten Tag übertragen. Auch bei „Display aus“ bleiben diese Zeitplanprüfung und die Statusverbindung aktiv, damit die nächste Anzeige automatisch starten kann; ein neues Displaybild wird dabei nicht erzeugt.

Alle Zeiten gelten in der Zeitzone von Home Assistant. An Intervallgrenzen und um Mitternacht wird neu ausgewertet, auch wenn ein langes Aktualisierungsintervall eingestellt ist.
Das Display fragt alle 15 Sekunden eine kleine Statusantwort ab. Nur wenn eine neue Bildrevision vorliegt, lädt es das PNG und führt eine Displayaktualisierung aus. Ein Seitenwechsel oder manuelles Aktualisieren wird deshalb normalerweise innerhalb von ungefähr 15 Sekunden plus Übertragungs- und Panelzeit übernommen.

Die Bildintervalle ändern **nicht** die Aktualisierungsintervalle der Quelldaten:

- **VRN:** verwendet `display_trips` und `last_success` der vorhandenen VRN-Schulbahn-Integration. Die bestehende Schultag-/Fahrzeitenlogik und deren VRN-Abfragen bleiben maßgeblich. Der Manager startet keine zusätzlichen VRN-Abfragen. Nur Fahrten im nächsten Zwei-Stunden-Fenster und vor ihrem `visible_until` erscheinen.
- **Dashboard:** liest bei jeder Bilderzeugung nur die ausgewählten aktuellen HA-Zustände. Wettermesswerte kommen aus den konfigurierten Sensoren bzw. aktuellen Wetterattributen; es gibt keine Vorhersageabrufe. Essen wird nach dem lokalen Datum ausgewählt, ab 13 Uhr für den Folgetag, der Spülmaschinendienst aus der Zuständigkeitsentität gelesen. Die Datenquellen aktualisieren sich weiterhin in ihren eigenen Integrationen.
- **Feiertage/Ferien:** `calendar.get_events` prüft den gemeinsamen Kalender für die Zeitplanausnahmen; Termine werden nicht als eigene Seite angezeigt.

Beim Fahrplan zeigt **Stand: HH:MM** den letzten erfolgreichen VRN-Datenabruf in der HA-Zeitzone, ohne Datum. Die Mitte zeigt ausschließlich den optional markierten Wettermesswert; ohne Auswahl bleibt sie leer. Fehlt die Abrufzeit, erscheint **Stand: –**. Der zusätzliche Wettermesswert wird bei der nächsten regulären Fahrplan-Bildaktualisierung aus Home Assistant gelesen; er löst keine eigenen Anbieter- oder Vorhersageabrufe aus. Bei fehlendem Wert erscheint die Beschriftung mit **–**. **Stand** bleibt die VRN-Abrufzeit und ist kein Zeitstempel des Wettermesswerts. Beim Dashboard bezeichnet **Stand** weiterhin die Bilderzeugung. „Bahnhof“ wird in Abfahrts- und Zielnamen zu „Bhf“ abgekürzt; S-Bahn-Bezeichnungen werden kompakt ohne Zugnummernzusatz dargestellt, doppelte Linien entfernt. **Bild vom Gerät bestätigt** bestätigt, dass die Empfängerfirmware das Bild geladen hat. Ab Firmware 0.9.0 wartet das Gerät vor der Bestätigung zusätzlich auf den Abschluss der Treiberaktualisierung. Es ist keine optische Überprüfung des Panels.

## Tasten und Automationen

- Rechte grüne Taste (GPIO3): aktuelle Anzeige aus den HA-Daten neu erzeugen; bei **Display aus** ohne Wirkung.
- Mittlere und linke weiße Taste (GPIO4/GPIO5): zwischen Hauptansicht und der im **aktuellen Zeitintervall** ausgewählten alternativen Ansicht wechseln. Kein automatischer Seitenwechsel. Bei **Display aus** oder ohne alternative Ansicht ohne Wirkung.
- Die Auswahl gilt auch für Feiertags-/Ferienintervalle. Für Zeiten vor dem ersten Start, Tage ohne Eintrag oder manuelle Anzeige wird sie unter **Standardanzeige / manuelle Anzeige** eingestellt.
- Automatische Rückkehr zur Hauptansicht nach konfigurierbaren 60–3600 Sekunden, standardmäßig fünf Minuten; beim Wechsel der Zeitplanregel schon früher. Die Dauer steht unter **Zahnrad → Tasten**. In der Übersicht kann **Alternative Karte beenden** gewählt werden. Der gespeicherte Wochenplan bleibt aktiv.
- Unten rechts erscheint nur der Akkustand, z. B. **89 %**. Unter **Zahnrad → Akkuanzeige** kann ein vorhandener HA-Sensor mit `%`, `V` oder `mV` gewählt werden. Ohne ausgewählten Sensor wird die Telemetrie der Empfängerfirmware ab 0.3.0 verwendet.
- Der erste gültige Akkustand wird auf einer aktiven Seite sofort übernommen; spätere Werte folgen dem normalen Bildintervall. Ohne gültigen Wert erscheint **– %** und der Manager nennt den Grund. Ein explizit ausgewählter, ausgefallener Sensor wird nicht stillschweigend durch Telemetrie ersetzt. Bei **Display aus** bleibt auch die Ecke leer.
- Bei einer Spannungsquelle bzw. der Empfängertelemetrie ist der Akkustand eine Schätzung aus der Batteriespannung anhand der [Seeed-Kennlinie](https://wiki.seeedstudio.com/reterminal_e10xx_with_esphome_advanced/), kein Ladungszähler. Laden und Last beeinflussen die Schätzung.
- Keine Pieptöne und kein Deep Sleep. Für regelmäßige minütliche Aktualisierung wird USB-Strom empfohlen. „Display aus“ bedeutet leere Anzeige, nicht vollständiges Abschalten des Geräts. Bei WLAN-/HA-Ausfall kann ein geplanter Wechsel erst nach Wiederherstellung übertragen werden.

Die Empfängerfirmware vor 0.3.0 zeichnet Wetter- und Aus-Seiten bereits korrekt, meldet jedoch keinen Akkuprozentwert und behält ihre alte physische Tastenbelegung (grün: nächste Karte, Mitte: Aktualisieren). Nach Installation der neuen YAML gilt die oben beschriebene Belegung.

Jedes Display erhält eine `image.*`-Vorschau, eine `select.*`-Entität für die Seite, einen `button.*` zum Aktualisieren, einen **Akkustand**-Sensor und zwei Zeitstempel-Sensoren. Der Akkustand steht beim Manager-Gerät unter **Diagnose**, z. B. als `sensor.e_ink_display_akkustand`; die tatsächliche Entitäts-ID hängt vom Displaynamen ab. Er übernimmt die direkte Gerätetelemetrie unabhängig von der optionalen Bild-Akkuquelle und wird auch bei „Display aus“ aktualisiert, ohne das Panel neu zu beschreiben. Ohne empfangene Meldung ist sein Zustand **unbekannt**. Dafür ist Empfängerfirmware ab 0.3.0 erforderlich, aber keine zusätzlich eingerichtete ESPHome-Integration. Die bestehende ESPHome-Entität **Battery Level** bleibt in der Firmware enthalten. Die Entitätsnamen erzeugt Home Assistant aus dem Displaynamen. Eine Automation kann z. B. morgens über `select.select_option` die Option `Fahrplan` und später `Dashboard` oder `Display aus` auswählen. Eine solche Auswahl pausiert den Wochenplan; mit der Option **Zeitplan** oder dem Schalter im Manager wird er wieder aktiviert.

## Verhalten bei Problemen

- Ist HA oder WLAN nicht erreichbar, bleibt das zuletzt gezeichnete E-Ink-Bild stehen; nach Rückkehr der Verbindung wird erneut abgefragt.
- Fehlgeschlagene Downloads werden erneut versucht. Ein nicht heruntergeladenes Bild wird nicht bestätigt.
- Sind Datenquellen nicht verfügbar, zeigt die betreffende Seite einen Hinweis. Andere Seiten sind weiter nutzbar.
- Lange Beschriftungen oder Stationsnamen werden innerhalb der festen Displayfläche gekürzt. Drei Fahrten passen bei Standardschrift meist auf die Fahrplanseite; bei großer Schrift entsprechend weniger.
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

Tests prüfen native Schwarzweißausgabe, volle Breite, Sichtbarkeitsfenster, Zeitgrenzen und Zeitumstellung, API-Zugriffsschutz, Revisionsabgleich, Bestätigungen, Caching, Zeitplanausnahmen, Tastenansichten und Datenquellenausfälle. Beispieldaten und Bilder entstehen mit `python scripts/render_examples.py`. `scripts/check_firmware.py` erzeugt eine Testkonfiguration ohne reale Zugangsdaten für `esphome config` und `esphome compile`.

Eine Architekturübersicht und das kleine Geräteprotokoll stehen in [docs/architecture.md](docs/architecture.md).

## Releaseumfang

Die Änderungen stehen im [Releaseumfang](docs/ROADMAP.md). Weitere Ansichten sind noch nicht definiert.

### Update auf 0.9.0

1. **E-Ink Display Manager** in HACS aktualisieren und Home Assistant neu starten.
2. Im Manager das bestehende Display auswählen. Unter **Zahnrad → Display und Firmware** die **Empfänger-Konfiguration herunterladen**. Die Datei enthält die vorhandenen Geräte-, API- und OTA-Zugangsdaten dieses Eintrags. Wer keine WLAN-Secrets nutzt, trägt vor dem Download das WLAN erneut ein oder übernimmt es aus der bisherigen Datei.
3. Im ESPHome Device Builder die bisherige YAML sichern, den Inhalt beim bestehenden Gerät durch die neue YAML ersetzen und speichern. Die Konfiguration wurde mit ESPHome 2026.11.2 geprüft. Bei übereinstimmendem OTA-Passwort über WLAN installieren, andernfalls per USB.
4. Zum Prüfen auf dem Dashboard zwei unterschiedliche Messwerte oder Zeitstände abwarten. Bei einem Wechsel auf den Fahrplan ist ein kurzes Blinken normal. Das nächste geänderte Bild auf derselben Seite sollte deutlich ruhiger erscheinen.

Die ältere Firmware funktioniert weiter und verwendet ihren bisherigen Vollrefresh. Das HACS-Update allein ändert den Bildaufbau am Gerät nicht. Die Installation der neuen Firmware lässt die gespeicherten Kacheln und Zeitpläne im Manager unberührt.

Der [ESPHome-Treiber für das E1001](https://esphome.io/components/display/epaper_spi/) zählt nur tatsächliche Aktualisierungen. Zwischen zwei vollständigen Bildaufbauten liegen maximal 29 Teilaktualisierungen. Damit werden mögliche Schatten älterer Inhalte regelmäßig entfernt. Ein Seitenwechsel startet die Zählung neu. „Display aus“ wird einmal weiß gezeichnet und bleibt danach ruhig.

### Beim Umstieg von vor 0.8.0

Die bisherige Wetteransicht heißt nun **Dashboard**. Bestehende Zeitpläne und Tastenansichten bleiben zugeordnet; interne Seitenschlüssel bleiben kompatibel. Falls eigene Automationen die Auswahloption `Wetter` an `select.select_option` senden, diese auf `Dashboard` ändern.

Vorhersage-, Layout- und Seitentiteloptionen entfallen. Die Essenskachel wechselt um 13 Uhr auch bei längerem Bildintervall automatisch auf morgen; um Mitternacht gilt wieder das heutige Gericht. Bei Display aus bleibt die Anzeige leer. Alle bestehenden Stationssensoren und die optionale Fahrplan-Fußzeile bleiben erhalten. Die ersten bis zu vier Wettermesswerte werden als Kacheln übernommen, ergänzt um **Essen heute** und **Spülmaschinendienst**. Weitere vorhandene Wettermesswerte bleiben unter Wetter verfügbar und können unter Dashboard ausgewählt werden.

### Frühere Änderung in 0.6.0

Seit 0.6.0 kann ein Wettermesswert in der Fahrplan-Fußzeile erscheinen. Bestehende Wetterwerte sind zunächst nicht für den Fahrplan markiert. Unter **Wetter → Messwerte und Reihenfolge** einen Wert auswählen und **Änderungen speichern**. Die Fahrplan-Entwurfsvorschau zeigt die Auswahl bereits vor dem Speichern.

**Beim Umstieg von vor 0.5.0 zusätzlich den Zeitplan prüfen und speichern:** Bisherige Startzeiten, Wochentage, Ansichten und Aktualisierungstakte bleiben erhalten. Manuelle Endzeiten entfallen; jeder Abschnitt gilt bis zum nächsten Start am selben Tag, der letzte bis 24:00. Dadurch können bisherige Abschnitte länger gelten. Ein gewünschtes Ende wird künftig durch einen neuen Start, etwa für **Display aus**, festgelegt. Der Manager zeigt hierzu einen Migrationshinweis.

Beim Umstieg von 0.3.0 oder älter werden zudem frühere Text-, Kalender- und automatische Seitenwechsel-Intervalle zu **Display aus**. Aus mehreren bisherigen Kalenderregeln werden der erste Kalender und die Intervalle der ersten Regel übernommen; ein alter Titelfilter entfällt. Alternative Ansichten werden aus der bisherigen Auswahl je Intervall vorbelegt. Fahrplan-/Wetterquellen, Geräteschlüssel und der Akkustand-Sensor bleiben erhalten.

## Lizenz

MIT für den Projektcode und das unverändert eingebundene HA UI Kit (Lizenz unter `frontend/family-ui/1.18.1/`). Die mitgelieferten DejaVu-Schriften stehen unter ihrer eigenen freien Lizenz; siehe `custom_components/eink_display/fonts/LICENSE`.
