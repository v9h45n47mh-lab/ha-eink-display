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
| `POST /next` / `/previous` | Vorübergehend vorherige/nächste konfigurierte alternative Karte zeigen |
| `POST /telemetry` mit `{battery: 89}` | endlicher Zahlenwert 0–100; übernimmt Prozentwert für das nächste Bild |
| `POST /refresh` | Bild aus den HA-Quellen neu erzeugen |

Die Revision ist ein gekürzter SHA-256-Hash des PNG. Bei unveränderten Bytes wird kein erneuter Panelrefresh ausgelöst. Die Empfängerfirmware übernimmt `loaded_revision` erst nach erfolgreichem Download und dem Displayupdate-Aufruf. Fehlgeschlagene Bestätigungen werden nachgeholt. Die Firmware validiert bei HTTPS die Serverzertifikate; lokale HTTP-Verbindungen benötigen ein vertrauenswürdiges LAN.

Es gibt keinen Screenshotbrowser, keine Abhängigkeit von Dashboard-CSS und kein Login mit einem HA-Langzeittoken auf dem Gerät. ESPHome ist das Firmware-Bauwerkzeug und der Hardwaretreiber; der Device Builder muss während des Betriebs nicht laufen.

## Grenzen

- E1001 in Querformat; keine Zusage für E1002/1003/1004.
- Konfigurierbare Wetterfelder in zwei festen Layouts; keine frei verschiebbaren Widgets und keine Übernahme beliebiger Lovelace-Karten.
- Wetteranbieter muss für die Vorhersage `daily` unterstützen; aktuelle Werte funktionieren unabhängig davon.
- Die API-Bestätigung kann keinen defekten oder falsch invertierten Bildschirm erkennen.
- Onlinebetrieb ohne Deep Sleep; kein Versprechen einer mehrmonatigen Akkulaufzeit.
- Hardwaretest, optische Kontrolle und reales WLAN/OTA müssen beim ersten Gerät noch geprüft werden.

## Wochenplan ab 0.2.0

`weekly_schedule` enthält Intervalle mit `days` (0=Montag bis 6=Sonntag), `start`, `end`, `page` und `interval` in Sekunden. `calendar_rules` enthält geordnete Regeln mit `name`, `calendars`, optional leerem `match` (Teilstring im Termintitel) und `intervals` desselben Formats. `schedule_enabled` schaltet den Plan ein oder aus. Alle Einstellungen werden serverseitig validiert; Überschneidungen innerhalb eines Plans sind Fehler.

Alte Fast-/Slow-Zeitfenster werden beim Laden ohne vorhandenen Wochenplan konvertiert. Die bisherigen Werte bleiben zur Abwärtskompatibilität lesbar. Neue Einträge beginnen mit einem ganztägigen Intervall für alle sieben Tage. Manuelle Seitenwahl deaktiviert den Zeitplan, ohne dessen Regeln zu verändern; die Auswahl „Zeitplan“ aktiviert ihn erneut.

Jeder 15-Sekunden-Tick löst die aktuell passende Regel auf. Kalenderereignisse werden für den gesamten lokalen Tag (mit exklusivem Ende) abgefragt und fünf Minuten zwischengespeichert. Änderungen der gewählten Regel erzeugen sofort ein neues Bild, auch vor der bisherigen Fälligkeit. Die Fälligkeit berücksichtigt Intervallgrenzen, Mitternacht und Zeitzonenwechsel. Eine Bestätigung des Gerätes und das Downloadprotokoll bleiben unverändert.

Die Oberfläche importiert das fest eingebundene HA UI Kit 1.18.1. Navigation, Zahnrad, Formulare, Wochentage, Mehrfachauswahl, Schalter und Dialoge kommen direkt aus dem gemeinsamen Modul. Entwürfe werden pro Display im Browser gehalten; periodische Vorschauabrufe ersetzen keine Eingaben.

## Wetter, Ruhezeiten und Tasten ab 0.3.0

`weather_fields` enthält 1–6 Objekte mit `metric`, `entity`, `label`, `decimals`. Leere `entity` bedeutet das aktuelle Wetterattribut; ein ausgewählter Sensor ist maßgeblich und wird bei Fehlern nicht ersetzt. Wetterzustand/Vorhersage kommen aus `weather_entity`. `weather_title`, `weather_layout` (`hero`/`grid`), `weather_forecast_days` (0–3) und `weather_show_condition` bestimmen das Layout. Sensorwerte behalten ihre Einheit. Schema und Grenzen werden serverseitig validiert. `weather.py` liest nur Zustände und benötigt keinen zusätzlichen Anbieter.

`POST /api/eink_display/manage/<entry_id>/weather_preview` validiert den gesamten Entwurf und rendert in einem getrennten Runtime-Objekt. Nur Administratoren dürfen es nutzen. Einstellungen, Revisionshash, Cache und Gerätebild der gespeicherten Runtime bleiben unverändert. Die Antwort enthält PNG in Base64 und Datenwarnungen.

`off` wird vor Header/Fußzeile als vollständig weißes PNG gerendert. Sein Hash bleibt unabhängig von Uhrzeit und Batterie konstant. Es gibt keinen periodischen Panelrefresh; Fälligkeit ist die nächste Plangrenze. Kalenderregeln werden weiterhin ausgewertet und das Gerät bleibt mit dem 15-Sekunden-Statusabruf erreichbar.

`alternative_pages` wählt aus Fahrplan/Wetter/Kalender/Text; `alternative_duration` begrenzt auf 60–3600 Sekunden. Ein Tastendruck setzt nur eine flüchtige Übersteuerung. Zeitablauf, neue Planregel, Konfigurationsänderung, Neustart oder `POST manage/<entry_id>/resume` beendet sie. Die explizite Seitenwahl über HA-select bleibt bewusst eine dauerhafte manuelle Auswahl.

Neue Firmware: GPIO3 grün aktualisiert, GPIO4 weiß nächste, GPIO5 weiß vorherige Karte. Ein ADC-Copy-Sensor berechnet den Akkuprozentwert über Seeeds stückweise lineare Kennlinie. `/telemetry` verlangt den bestehenden Geräteschlüssel, akzeptiert keine nichtnumerischen/ungültigen Werte und erzwingt keinen zusätzlichen Bildrefresh. Bekannte Akkudaten erscheinen ausschließlich im nächsten regulären Frame; alte Firmware bleibt ohne Telemetrie verwendbar. Schlüssel werden beim Firmwareexport nicht erneuert.
