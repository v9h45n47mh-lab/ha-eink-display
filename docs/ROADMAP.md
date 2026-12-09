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
