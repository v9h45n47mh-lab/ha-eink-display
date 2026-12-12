# In Version 0.9.0 umgesetzt

- Das E1001 verwendet mit der neuen ESPHome-Konfiguration Teilaktualisierungen und alle 30 Bildänderungen einen schnellen Vollrefresh.
- Der Start und ein Wechsel zwischen Fahrplan, Dashboard und ausgeschaltetem Display lösen einen vollständigen Bildaufbau aus.
- Die Bestätigung an Home Assistant erfolgt nach Abschluss der Treiberaktualisierung. Die Firmware steht unter **Einstellungen → Display und Firmware** bereit.

# In Version 0.8.2 umgesetzt

- Kachelwerte starten mit 28 px. Zu breite Texte werden pro Kachel automatisch kleiner, bis 18 px; kurze Werte bleiben unverändert.
- Sehr lange Texte werden anschließend umgebrochen und bei Platzmangel gekürzt.

# In Version 0.8.1 umgesetzt

- Auto-Symbol zusätzlich im Kacheleditor wählbar.

- Keine Dashboardüberschrift und keine Kachelbeschriftungen: nur Symbol und Wert, alle Kachelwerte fest 28 px. Datum wandert in die Fußzeile.
- Essenskachel vor 13 Uhr für heute, ab 13 Uhr für morgen; automatische Aktualisierung an der Zeitgrenze auch bei langen Intervallen.
- Datenquellen direkt im Auswahlfeld nach Name oder Entitäts-ID suchen und filtern; auch per Tastatur auswählbar. Gilt für Dashboard, Wetter, Fahrplan, Kalender und Akkuquelle.

# In Version 0.8.0 umgesetzt

- Dashboard ersetzt die Wetteransicht; keine Wettervorhersage oder aktuelle Zustandszeile.
- Bis zu sechs Kacheln mit lokal gezeichnetem Symbol und Wert darunter, adaptives Raster und Textumbruch.
- Eigener Dashboardreiter für Kachelauswahl, Beschriftung, Symbol, Quellen, Reihenfolge und Vorschau; Wetterreiter bleibt für aktuelle Messwerte.
- Heutiges Essen aus dem Essensplaner und Spülmaschinendienst vorbelegt.
- PV-/Energiewerte, Sensorattribute, Fenster-/Tür-/Schlosszustände und eigener Text wählbar.
- Bestehende Stationsquellen, Fahrplan-Fußzeile, Zeitpläne und Geräteprotokoll bleiben kompatibel; keine neue Firmware nötig.

# In Version 0.7.0 umgesetzt

- Wettervorschau unten für die nächsten drei Stunden: je Spalte Wettersymbol, lokale Uhrzeit und Temperatur.
- Stundendaten über die konfigurierte Wetter-Entität; Sortierung und Filterung bei jeder Bilderzeugung, auch bei gecachten Daten.
- Der aktuelle Wetterzustand wie „Bewölkt“ oberhalb der Stationsmesswerte und der zugehörige Schalter entfallen.
- Vorhersagestunden von 0 bis 3 einstellbar. Vorhandene Tagesanzahlen werden automatisch übernommen; 0 bleibt aus.
- Ohne Stundendaten ausdrücklicher Hinweis im Vorhersagebereich; Stationsmesswerte bleiben sichtbar, keine Tagesdaten als Ersatz.
- Symbole lokal als Schwarzweißgrafik gezeichnet; Empfängerfirmware ab 0.3.0 bleibt kompatibel.

# In Version 0.6.0 umgesetzt

- Optional genau ein Wettermesswert in der Mitte der Fahrplan-Fußzeile, mit Beschriftung, Wert und Einheit.
- Auswahl direkt unter Wetter → Messwerte und Reihenfolge; eine neue Markierung ersetzt die bisherige. Keine Auswahl lässt die Mitte leer.
- Bearbeiten und Verschieben behält die Auswahl; Löschen des Messwerts entfernt sie.
- Wetterstation-Sensoren und Wetterattribute verwenden dieselbe Quelle, Einheit und Nachkommastellen wie auf der Wetterseite. Kein Wechsel der Quelle bei Ausfall.
- Aktualisierung im Fahrplan-Bildtakt ohne zusätzliche Wetteranbieter-/Vorhersageabrufe; fehlender Wert als „–“. Stand bleibt VRN-Abrufzeit, Akku rechts; Display aus bleibt weiß.
- Bestehende Konfigurationen bleiben ohne Markierung, Empfängerfirmware ab 0.3.0 bleibt kompatibel.

# In Version 0.5.0 umgesetzt

- Zeitintervall-Editor mit ausschließlich Startzeit; Ende automatisch aus dem nächsten Start am selben Wochentag, zuletzt bis 24:00.
- Vollständige Zeiträume in der Liste und als Vorschau im Editor; unterschiedliche Endzeiten gemeinsamer Wochentage werden getrennt angezeigt.
- Hinzufügen, Bearbeiten und Löschen berechnet die Bereiche neu. Sortieren verändert weiterhin nur die Reihenfolge der Liste.
- Wochenplan und Feiertags-/Ferienplan werden getrennt berechnet; doppelte Starts am selben Tag innerhalb eines Plans werden abgelehnt.
- Vor dem ersten Wochenplan-Start gilt die Standardanzeige, vor dem ersten Ausnahme-Start der Wochenplan.
- Bestehende Startzeiten und Intervalloptionen bleiben erhalten; alte Endzeiten entfallen. Migrationshinweis zum Prüfen und Speichern der neu berechneten Zeiträume.
- Empfängerfirmware ab 0.3.0 bleibt kompatibel; kein erneutes Flashen nötig.

# In Version 0.4.2 angepasst

- Fahrplan: „Stand: HH:MM“ zeigt den letzten VRN-Abruf; kein Datum und keine zusätzliche Angabe in der Fußzeilenmitte. Ohne Abrufzeit „Stand: –“.
- S-Bahn-Linien kompakt als z. B. „S2“, ohne Zugnummernzusatz und ohne doppelte Linien. Unterschiedliche Linien bleiben erhalten; lange Kombinationen werden kleiner gesetzt.
- „Bahnhof“ in Abfahrts-/Zielnamen wird „Bhf“. „Hbf“ bleibt unverändert.
- Akku bleibt rechts unten; Datenwarnungen zum Fahrplan bleiben in der Manager-Oberfläche.

# In Version 0.4.1 korrigiert

- Akkustand als eigene, standardmäßig aktivierte HA-Entität beim Manager-Gerät; Geräteklasse Batterie, Einheit Prozent.
- Jede empfangene Akkumeldung aktualisiert die Entität unabhängig vom Bildintervall und auch bei Display aus. Ohne Meldung bleibt der Wert unbekannt; 0 % ist ein gültiger Messwert.
- Firmware ab 0.3.0 genügt; keine separate ESPHome-Integration für diesen Sensor nötig. Die optionale Akkuquelle für das Bild verändert den direkten Telemetrie-Sensor nicht.

# In Version 0.4.0 umgesetzt

- Alternative Ansicht direkt je Wochenplan- oder Feiertags-/Ferienintervall auswählbar; weiße Tasten wechseln zwischen Haupt- und Alternativansicht.
- Wochenplan und Ausnahmeintervalle per Pfeil verschieben oder chronologisch sortieren.
- Eigener Fahrplanreiter mit Quelle, Titel, Schriftgröße, Anzahl Verbindungen, Gleisen, Verspätungsgründen und Entwurfsvorschau.
- Genau ein gemeinsamer Kalender für Feiertage und Ferien mit eigenen Intervallen.
- Display aus: einmal vollständig leeren; keine weiteren Bilder bei Uhrzeit-/Akkuänderungen, Aktualisierungstaste oder Mitternacht. Zeitplanprüfung bleibt für den automatischen Wiederbeginn aktiv.
- Akkuquelle wählbar: HA-Prozent-/Spannungssensor oder Empfängertelemetrie. Erster Wert sofort; fehlender Wert als `– %` mit Erklärung im Manager.
- Text-, Kalender- und automatische Seitenwechselansicht entfernt; Migration mit Hinweis auf Zeitplanprüfung.
- Wettereditor mit Stationssensoren aus 0.3.0 bleibt erhalten. Empfängerfirmware aus 0.3.0 unverändert.

## Nächste Schritte

Weitere Ansichten werden vom Nutzer noch definiert. Keine zusätzlichen Seitentypen sind für diese Version vorweggenommen.
