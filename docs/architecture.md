# Architektur

Die bestehende VRN-Integration und die vorhandenen HA-Wetter-/Sensorintegrationen, Essensplaner und Spülmaschinendienst liefern Daten. E-Ink Display Manager liest diese Daten lokal, zeichnet über Pillow ein 800×480-Bild und hält PNG und Revision im Speicher. Schriften werden mit `fontmode="1"` direkt monochrom gezeichnet. Dateizugriffe und Rendering laufen im Executor, Kalenderaktionen asynchron mit Timeout.

Jeder Konfigurationseintrag repräsentiert ein Display. Die einmalig zufällig erzeugten Schlüssel liegen in den HA-Konfigurationsdaten und werden nicht als Sensorattribute veröffentlicht. Admin-Oberfläche und Firmwareexport benötigen eine authentifizierte HA-Administratorsitzung. Der Export kommt mit `Cache-Control: no-store`; WLAN-Daten bleiben bis zum lokalen Dateidownload ausschließlich im Browser.

## Geräteprotokoll

Basis: `/api/eink_display/device/<entry_id>`. Alle Anfragen brauchen `X-Eink-Key: <device_key>`.

| Methode/Pfad | Zweck |
| --- | --- |
| `GET /status` | `{revision, page}`; eventuell fälliges Bild erzeugen |
| `GET /image?revision=…` | genau das ausgehandelte PNG; 409 bei inzwischen anderer Revision |
| `POST /ack` mit `{revision}` | vom Gerät ausgeführten Zeichenbefehl bestätigen; 409 für alte Revision |
| `POST /next` / `/previous` | zwischen Hauptansicht und der Alternative des aktuellen Intervalls wechseln |
| `POST /telemetry` mit `{battery: 89}` | endlicher Zahlenwert 0–100; ersten gültigen Wert auf aktiver Anzeige sofort zeichnen |
| `POST /refresh` | aktive Anzeige aus HA-Quellen neu erzeugen; bei Display aus ohne Wirkung |

Die Revision ist ein gekürzter SHA-256-Hash des PNG. Bei unveränderten Bytes wird kein erneuter Panelrefresh ausgelöst. Die Firmware ab 0.9.0 übernimmt Bildrevision und Seite erst nach Abschluss der asynchronen Displayaktualisierung. Fehlgeschlagene Bestätigungen werden nachgeholt. HTTPS validiert Serverzertifikate; lokale HTTP-Verbindungen benötigen ein vertrauenswürdiges LAN.

Es gibt keinen Screenshotbrowser und kein HA-Langzeittoken auf dem Gerät. ESPHome ist das Firmware-Bauwerkzeug und der Hardwaretreiber; der Device Builder muss während des Betriebs nicht laufen. Die bisherigen Empfänger bleiben mit dem Geräteprotokoll kompatibel.

## Teilaktualisierung ab 0.9.0

Die Firmware hält `page` und `revision` aus derselben Statusantwort bis zum Abschluss der Aktualisierung zusammen. Der erste Bildaufbau und jeder Wechsel zwischen `fahrplan`, `wetter` und `off` fordern über `epaper_spi.full_update_next` einen schnellen Vollrefresh an. Der Treiber `Seeed-reTerminal-E1001` zählt danach selbst mit `full_update_every: 30`. Die Statusabfrage im 15-Sekunden-Takt zählt nicht mit. Das PNG wird weiterhin als vollständiges Bild übertragen. Nur die Ansteuerung des Panels ändert sich.

Bei einem Downloadfehler bleibt der letzte bestätigte Stand erhalten. Solange `epaper_spi.is_updating` aktiv ist, bleibt der Bildpuffer reserviert. Bei Treiberfehler oder einer Zeitüberschreitung am Busy-Pin verwirft der Empfänger die lokale Bildkennung und fordert das Bild beim nächsten Abruf vollständig an. Die Bestätigung an Home Assistant ist keine optische Kontrolle.

Das E1001-Modell setzt die Pins für CS, DC, Reset und Busy. GPIO14 hält die ungenutzte microSD-Karte auf dem gemeinsamen SPI-Bus abgewählt. Das binäre PNG ordnet gesetzte Bits Weiß zu und nicht gesetzte Bits Schwarz.

## Zeitplan und Migration in 0.5.0

`weekly_schedule` und `exception_schedule` enthalten Startpunkte mit `days` (0=Montag bis 6=Sonntag), `start`, `page`, `alternative_page` und `interval` in Sekunden. `start` erlaubt 00:00 bis 23:59. Es wird kein `end` gespeichert. Je Plan und Wochentag werden die Starts chronologisch ausgewertet: Ende ist der nächste Start, zuletzt 24:00. Nur das aufgelöste aktive Intervall enthält ein berechnetes `end`. Die Oberfläche berechnet dieselben Bereiche auch für Entwürfe; bei unterschiedlichen Enden zeigt sie getrennte Tagesgruppen. Vor dem ersten Start greift der nächste Plan in der Priorität. Einträge des Vortags werden nicht fortgesetzt.

`page` erlaubt ausschließlich `fahrplan`, `wetter`, `off`; `alternative_page` erlaubt `fahrplan`, `wetter` oder leer. Gleiche Haupt-/Alternativansicht wird zur leeren Alternative normalisiert. Für `off` sind `interval=null` und `alternative_page=""` verbindlich. Doppelte Startzeiten am selben Wochentag innerhalb desselben Plans werden im Editor und serverseitig abgelehnt. Die Listenreihenfolge beeinflusst die Auflösung nicht.

`exception_calendar` ist eine einzelne Kalenderentität. Ereignisse werden für den gesamten lokalen Tag (mit exklusivem Ende) abgefragt und fünf Minuten zwischengespeichert. Jede Tagesüberschneidung aktiviert die Ausnahmeintervalle. Priorität: passendes Ausnahmeintervall, Wochenplan, Standardanzeige. Manuelle Seitenwahl deaktiviert den Plan, ohne ihn zu löschen. „Zeitplan“ aktiviert ihn erneut.

Jeder 15-Sekunden-Tick löst die aktuelle Regel auf. Wechsel der Regel erzeugen auf aktiven Seiten sofort ein Bild. Die Fälligkeit berücksichtigt Intervallgrenzen, Mitternacht und Zeitumstellung. Ein bereits weißes Display wird nicht erneut gerendert, auch nicht bei manueller Aktualisierung, Akkudaten oder Mitternacht. Zeitplan und Kalender werden weiterhin geprüft, damit das Gerät automatisch zur nächsten aktiven Anzeige zurückkehrt.

`settings_version=5` kennzeichnet das aktuelle Schema. Schema 4 und frühere Optionen ohne Versionsfeld werden beim Laden kopiert und migriert: gespeicherte Endzeiten entfallen, Startzeiten und sonstige Intervalloptionen bleiben erhalten. Dadurch werden ehemalige Lücken bis zum nächsten Start geschlossen und letzte Abschnitte bis Tagesende verlängert. Die Oberfläche fordert daher zum Prüfen und Speichern auf. Der native HA-Optionsdialog migriert bestehende Optionen ebenfalls, bevor er eine geänderte Serveradresse speichert.

Ältere Migrationen bleiben enthalten: entfernte Seiten werden `off`, die erste frühere Kalenderregel liefert einen Kalender und Ausnahmeintervalle, die bisherige Alternativauswahl liefert je Intervall die erste geeignete alternative Seite. Alte Fast-/Slow-Zeitfenster aus 0.1.0 werden als Startpunkte für jeden Taktwechsel konvertiert. Unbekannte oder nicht unterstützte Einstellungen einschließlich manueller Endzeiten in neuen Schreibanfragen werden abgelehnt.

## Inhalte und Vorschauen

Fahrplanoptionen: `train_entity`, `train_title`, `font_size`, `train_max_connections` (1–3), `train_show_platforms`, `train_show_messages`. Quelldaten sind `display_trips` und `last_success`; der Manager startet keine VRN-Abfragen. Die Fahrplan-Fußzeile zeigt links ausschließlich „Stand: HH:MM“ aus `last_success` (bei fehlender/ungültiger Zeit „Stand: –“), rechts den Akku. In der Mitte steht optional der unter Wetter markierte Messwert mit Beschriftung, Wert und Einheit; ohne Auswahl bleibt sie leer. Der Text wird innerhalb von 360 Pixeln um x=400 zentriert; lange Beschriftungen werden zuerst gekürzt, damit der Wert lesbar bleibt. S-Bahn-Namen werden auf ihre Linienkennung reduziert, doppelte Einträge entfernt und „Bahnhof“ in Stationsnamen als „Bhf“ ausgegeben.

`weather_fields` enthält 0–6 Objekte mit stabiler `id`, `metric`, `entity`, `label`, `decimals` und dem optionalen booleschen `train_footer`. Fehlende IDs werden beim Laden ergänzt. Maximal ein Feld darf `train_footer=true` haben. Die Markierung und Dashboardreferenzen bleiben beim Bearbeiten und Verschieben erhalten. Leere `entity` bedeutet aktuelles Wetterattribut; ein ausgewählter Sensor ist maßgeblich und wird bei Fehlern nicht ersetzt. Auf der Fahrplanseite wird ausschließlich der markierte aktuelle Messwert gelesen. Die Aktualisierung folgt dem Bildintervall; Stand und Akku bleiben unabhängig davon. Bei Display aus wird der Messwert weder gelesen noch gezeichnet.

`dashboard_tiles` bestimmt die neue Kachelansicht. Die Liste enthält höchstens sechs Einträge der Arten `weather`, `meal`, `dishwasher`, `energy`, `entity` oder `text`. Wetterkacheln referenzieren `weather_id`, andere Quellen eine HA-Entität mit optionalem Attributpfad. Konfigurationsname, Symbol aus dem lokalen Katalog, Einheit und Nachkommastellen sind konfigurierbar. Der Name erscheint nur in der Konfiguration und in Datenwarnungen. Zustände werden nur gelesen, niemals geschaltet. Einheiten werden übernommen oder beschriftet, aber nicht umgerechnet. Die Essensplanerquelle verwendet vor 13 Uhr den Eintrag des heutigen HA-Ortsdatums, ab 13 Uhr den des Folgetags aus `entries`, bei älteren Quellen aus `days`, und löst bei Bedarf `meal_id` über den Gerichtkatalog auf. Automatische Erkennung erfordert genau eine geeignete Quelle. Ein explizit gewählter, ausgefallener Sensor wird nicht ersetzt. Statuswerte für Fenster, Türen und Schlösser werden deutsch angezeigt; numerische Werte einschließlich Null und negativer Werte behalten ihre Quelleneinheit.

Das kompatible Schema bleibt Version 5. Vorhersage-, Wettertitel- und alte Layoutoptionen werden entfernt. Fehlen Dashboardkacheln, werden die ersten bis zu vier vorhandenen Wettermesswerte plus Essen und Spülmaschinendienst vorbelegt. Alle alten Wetterfelder und die Fahrplan-Fußzeilenauswahl bleiben erhalten. Der interne Seitenschlüssel `wetter` bleibt für gespeicherte Zeitpläne und Empfänger kompatibel; sichtbar heißt die Seite `Dashboard`. Wettervorhersagen werden weder abgerufen noch gezeichnet. Native Symbole entstehen lokal in `tile_icons.py`; das Raster passt sich an 1–6 Kacheln an und begrenzt mehrzeilige Werte auf die jeweilige Kachel. Alle Werte beginnen mit 28 px und werden bei zu großer Textbreite schrittweise bis 18 px verkleinert. Reicht das nicht, folgt Zeilenumbruch und gegebenenfalls Kürzung; Seitentitel und Kachelnamen werden nicht gezeichnet. `dashboard_title` wird aus alten Optionen entfernt. Datum, Stand und Akku stehen unten. Bei aktiver Essenskachel begrenzt `plan_due` das nächste Update zusätzlich auf 13 Uhr; Mitternacht bleibt eine Aktualisierungsgrenze. Andere Seiten und Display aus bleiben unverändert.

`POST /api/eink_display/manage/<entry_id>/dashboard_preview` (auch unter dem kompatiblen Alias `/weather_preview`) und `/train_preview` validieren den Entwurf und rendern in einer getrennten Runtime. Nur Administratoren dürfen sie nutzen. Einstellungen, Revisionshash, Cache und Gerätebild der gespeicherten Runtime bleiben unverändert. Die Antwort enthält PNG in Base64 und Datenwarnungen.

Die Oberfläche importiert das fest eingebundene HA UI Kit 1.18.1. Navigation, Zahnrad, Formulare, Wochentage, Schalter und Dialoge kommen aus dem gemeinsamen Modul. Entwürfe werden pro Display im Browser gehalten; periodische Vorschauabrufe ersetzen keine Eingaben. Die Tabs sind Übersicht, Zeitplan, Fahrplan, Wetter und Dashboard; Einrichtung und Akkuquelle stehen in den Einstellungen.

## Tasten und Akku

`alternative_duration` begrenzt die vorübergehende Tastenansicht auf 60–3600 Sekunden. Zeitablauf, neue Planregel, Konfigurationsänderung, Neustart oder `POST manage/<entry_id>/resume` beendet sie. Die alternative Ansicht übernimmt den Aktualisierungstakt des aktiven Intervalls. Bei `off` oder leerer Alternative bleiben die weißen Tasten wirkungslos. Eine explizite Seitenwahl über HA-select ist eine dauerhafte manuelle Auswahl.

Firmware: GPIO3 grün aktualisiert, GPIO4/GPIO5 weiß wechseln. Ein ADC-Copy-Sensor berechnet den Akkuwert über Seeeds stückweise lineare Kennlinie. `/telemetry` benötigt den Geräteschlüssel und einen endlichen Wert 0–100. `battery_entity` wählt alternativ einen HA-Sensor mit `%`, `V` oder `mV`; eine explizite Quelle hat Vorrang, auch wenn sie gerade ausgefallen ist. Der erste gültige Akkuwert zeichnet sofort, spätere Werte folgen dem normalen Takt. Ohne Wert steht `– %` rechts unten und ein Hinweis im Manager. `off` bleibt vollständig weiß. Schlüssel werden beim Firmwareexport nicht erneuert.

## Akku-Entität ab 0.4.1

Die Sensorplattform registriert zusätzlich `Akkustand` mit Geräteklasse `battery`, Einheit `%`, Zustandsklasse `measurement` und stabiler ID `<entry_id>_battery`. Sie liest ausschließlich `runtime.battery`, nicht die optionale Quelle für das Displaybild. Damit entsteht auch dann keine Rückkopplung, wenn dieser Sensor als Bildquelle gewählt wird. Ohne Gerätetelemetrie ist der Zustand unbekannt. Jede authentifizierte, gültige Telemetriemeldung sendet ein Entity-Update – auch wenn das Bild gecacht ist oder die Anzeige ausgeschaltet bleibt. Der Bildtakt und das Ruheverhalten ändern sich nicht.

## Grenzen

- E1001 im Querformat; keine Zusage für E1002/1003/1004.
- Natives Fahrplanlayout und Dashboardraster; keine beliebigen Lovelace-Karten, Kalender- oder automatische Rotationsansicht.
- Dashboardwerte werden aus vorhandenen HA-Zuständen gelesen; zusätzliche Anbieteranbindungen werden nicht eingerichtet.
- Die API-Bestätigung kann keinen defekten oder falsch invertierten Bildschirm erkennen.
- Onlinebetrieb ohne Deep Sleep; kein Versprechen einer mehrmonatigen Akkulaufzeit.
- Hardwaretest, optische Kontrolle und reales WLAN/OTA müssen am Zielgerät geprüft werden.

Datenquellen verwenden die unveränderte UI-Kit-Combobox mit Filter nach Name/Entitäts-ID und Tastaturauswahl. Nur gewählte Treffer ändern die Quelle. Suchtext wird nicht als Entität gespeichert; eine unbestätigte Suche blockiert Übernehmen, Speichern und Entwurfsvorschau. Abgebrochene Dialoge beeinflussen gespeicherte Quellen nicht.
