# Architektur

Die bestehende VRN-Integration und die vorhandenen HA-Wetter-/Kalenderintegrationen liefern Daten. E-Ink Display Manager liest diese Daten lokal, zeichnet über Pillow ein 800×480-Bild und hält PNG und Revision im Speicher. Schriften werden mit `fontmode="1"` direkt monochrom gezeichnet. Dateizugriffe und Rendering laufen im Executor, Kalender- und Wetteraktionen asynchron mit Timeout.

Jeder Konfigurationseintrag repräsentiert ein Display. Die einmalig zufällig erzeugten Schlüssel liegen in den HA-Konfigurationsdaten und werden nicht als Sensorattribute veröffentlicht. Die Admin-Oberfläche und der Firmwareexport benötigen eine authentifizierte HA-Administratorsitzung. Der Firmwareexport kommt mit `Cache-Control: no-store`; WLAN-Daten bleiben bis zum lokalen Dateidownload ausschließlich im Browser.

## Geräteprotokoll

Basis: `/api/eink_display/device/<entry_id>`. Alle Anfragen brauchen `X-Eink-Key: <device_key>`.

| Methode/Pfad | Zweck |
| --- | --- |
| `GET /status` | `{revision, page}`; eventuell fälliges Bild erzeugen |
| `GET /image?revision=…` | genau das ausgehandelte PNG; 409 bei inzwischen anderer Revision |
| `POST /ack` mit `{revision}` | vom Gerät ausgeführten Zeichenbefehl bestätigen; 409 für alte Revision |
| `POST /next` / `/previous` | Seite wechseln und Auswahl speichern |
| `POST /refresh` | Bild aus den HA-Quellen neu erzeugen |

Die Revision ist ein gekürzter SHA-256-Hash des PNG. Bei unveränderten Bytes wird kein erneuter Panelrefresh ausgelöst. Die Empfängerfirmware übernimmt `loaded_revision` erst nach erfolgreichem Download und dem Displayupdate-Aufruf. Fehlgeschlagene Bestätigungen werden nachgeholt. Die Firmware validiert bei HTTPS die Serverzertifikate; lokale HTTP-Verbindungen benötigen ein vertrauenswürdiges LAN.

Es gibt keinen Screenshotbrowser, keine Abhängigkeit von Dashboard-CSS und kein Login mit einem HA-Langzeittoken auf dem Gerät. ESPHome ist das Firmware-Bauwerkzeug und der Hardwaretreiber; der Device Builder muss während des Betriebs nicht laufen.

## Grenzen der ersten Version

- E1001 in Querformat; keine Zusage für E1002/1003/1004.
- Fest gestaltete Seiten, keine frei verschiebbaren Widgets und keine Übernahme beliebiger Lovelace-Karten.
- Wetteranbieter muss für die Vorhersage `daily` unterstützen; aktuelle Werte funktionieren unabhängig davon.
- Die API-Bestätigung kann keinen defekten oder falsch invertierten Bildschirm erkennen.
- Onlinebetrieb ohne Deep Sleep; kein Versprechen einer mehrmonatigen Akkulaufzeit.
- Hardwaretest, optische Kontrolle und reales WLAN/OTA müssen beim ersten Gerät noch geprüft werden.

## Wochenplan ab 0.2.0

`weekly_schedule` enthält Intervalle mit `days` (0=Montag bis 6=Sonntag), `start`, `end`, `page` und `interval` in Sekunden. `calendar_rules` enthält geordnete Regeln mit `name`, `calendars`, optional leerem `match` (Teilstring im Termintitel) und `intervals` desselben Formats. `schedule_enabled` schaltet den Plan ein oder aus. Alle Einstellungen werden serverseitig validiert; Überschneidungen innerhalb eines Plans sind Fehler.

Alte Fast-/Slow-Zeitfenster werden beim Laden ohne vorhandenen Wochenplan konvertiert. Die bisherigen Werte bleiben zur Abwärtskompatibilität lesbar. Neue Einträge beginnen mit einem ganztägigen Intervall für alle sieben Tage. Manuelle Seitenwahl deaktiviert den Zeitplan, ohne dessen Regeln zu verändern; die Auswahl „Zeitplan“ aktiviert ihn erneut.

Jeder 15-Sekunden-Tick löst die aktuell passende Regel auf. Kalenderereignisse werden für den gesamten lokalen Tag (mit exklusivem Ende) abgefragt und fünf Minuten zwischengespeichert. Änderungen der gewählten Regel erzeugen sofort ein neues Bild, auch vor der bisherigen Fälligkeit. Die Fälligkeit berücksichtigt Intervallgrenzen, Mitternacht und Zeitzonenwechsel. Eine Bestätigung des Gerätes und das Downloadprotokoll bleiben unverändert.

Die Oberfläche importiert das fest eingebundene HA UI Kit 1.18.1. Navigation, Zahnrad, Formulare, Wochentage, Mehrfachauswahl, Schalter und Dialoge kommen direkt aus dem gemeinsamen Modul. Entwürfe werden pro Display im Browser gehalten; periodische Vorschauabrufe ersetzen keine Eingaben.
