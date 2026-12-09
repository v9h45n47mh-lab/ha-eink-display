# Prüfprotokoll 0.4.2

Stand: 9. Dezember 2026.

| Prüfung | Ergebnis |
| --- | --- |
| Python 3.14 / Home Assistant 2026.12.1 | 108 Tests bestanden |
| JavaScript-Oberfläche, Node 24 / jsdom 31.0.1 | 7 Tests bestanden |
| Chromium, 390/1100 px, hell/dunkel | 4 Kombinationen: Zeitplan mit Alternative, Sortierung, ein Kalender, Aus-Intervall, Wetter-/Fahrplaneditor mit Vorschau, Akkuquelle und Speichern; kein horizontaler Überlauf |
| Unverändertes HA UI Kit 1.18.1 | unverändert aus 0.3.0 übernommen |
| Python-Imports, Ruff und JavaScript-Syntax | bestanden |
| Separater HA-Start mit Custom Integration | Konfigurationseintrag geladen |
| Entity-Registrierung | Bild, Auswahl, Knopf, Akkustand und zwei Zeitstempel-Sensoren vorhanden |
| Seitenwahl über `select.select_option` | Wetter, Display aus und Rückkehr zu Fahrplan erfolgreich |
| Display aus im HA-Starttest | erzwungene Aktualisierung verändert Revision nicht; keine nächste Bildaktualisierung |
| Akku-Entität im HA-Starttest | Standardmäßig angelegt; zunächst unbekannt, dann 89 %, 88 % und 0 % per authentifizierter HTTP-Telemetrie; Display bleibt aus und Bildrevision unverändert |
| Entladen des Konfigurationseintrags | erfolgreich |
| Drei native 800×480-Vorschauen | Fahrplan, Wetter und Wetterstation erzeugt; ausschließlich Schwarz/Weiß |
| Empfängerfirmware | unverändert aus 0.3.0; dort mit ESPHome 2026.11.2 validiert und vollständig für ESP32-S3/ESP-IDF kompiliert |

Beim Starttest war nur die systemweite Netzadapter-Aufzählung durch eine leere Testliste ersetzt, da der isolierte Testrechner keine Betriebssystem-Netzwerkschnittstellen auslesen darf. Home-Assistant-Komponenten, Konfigurationsablauf, Entity-Plattformen und Seitenwahl liefen mit dem echten installierten Home Assistant. Die optionale Systembibliothek libturbojpeg fehlt im Testrechner; der Start und die PNG-Ausgabe der Integration funktionieren ohne sie.

Die Python-Prüfungen decken Tagesgrenzen, Zeitumstellung, lokale Intervallanker, Migration alter Einstellungen, Überschneidungen, Kalenderausnahmen, exklusive Ereignisenden, Kalenderausfälle, manuelle Auswahl und Rückkehr zum Zeitplan ab. Neu sind Alternativen je Intervall, Sortierung ohne Änderung der Ausführung, nur ein Kalender, entfernte Seitentypen, Akkuwerte in Prozent/Volt/Millivolt, ungültige Quellen, sofortiger erster Akkustand und kein weiteres Rendern während Display aus – auch bei Tastendruck, Akkudaten und Tageswechsel.

Wetterprüfungen umfassen Stationssensoren, gemischte Quellen, Einheitenübernahme, Nullwerte und Ausfälle, Vorhersagecache, Layoutgrenzen und isolierte Entwurfsvorschau. Gerätezugriff, Telemetrie, Wertebereiche, Revisionen und Bestätigungen bleiben geprüft. DOM-Tests prüfen Formularentwürfe, Akkuquelle, Fahrplaneditor, Kalender/Intervalle und lokale WLAN-Angaben, die nicht an HA übertragen werden.

Der lokale Browsercheck lief mit Chromium 158 aus dem npm-Paket @sparticuz/chromium, da der reguläre Playwright-Download in der Testumgebung nicht erreichbar war. GitHub Actions verwendet den zu Playwright gehörenden Chromium-Build. Die Browser-Datenquellen sind kontrollierte Beispieldaten; das ES-Modul samt UI Kit wird tatsächlich über HTTP geladen. Screenshots von mobilem Zeitplan und breitem Fahrplaneditor wurden zusätzlich geprüft.

Noch offen: physischer E1001-Test, sichtbare Polarität/Panelqualität, WLAN in der Zielumgebung, Erstinstallation/OTA auf dem echten Gerät und End-to-End-Abgleich mit realen Wetter- und Kalenderanbietern. Die Softwaretests verwenden kontrollierte Beispielzustände und HA-Serviceantworten. Eine API-Bestätigung ist kein Beweis für korrekt gezeichnete Hardwarepixel. Batterieschätzung, physische Tasten und automatischer Wiederbeginn müssen zusätzlich am echten Display bestätigt werden. Test-Firmware mit Dummy-Zugangsdaten wird nicht als betriebsfertige Firmware veröffentlicht.

Neu in 0.4.1 geprüft: Registrierung und Metadaten der Batterieentität, fehlender Messwert, gültige 0 %, direkte Telemetrie ohne Rückkopplung zur wählbaren Bildquelle, Benachrichtigung abonnierter Entitäten bei Display aus sowie Zurückweisung ungültiger oder nicht authentifizierter Meldungen. Im echten HA-Starttest wurden die neuen Prozentwerte zusätzlich über die HTTP-Geräteschnittstelle gesendet und die HA-Zustände kontrolliert.

Neu in 0.4.2: 108 Python-Tests erneut erfolgreich. Die tatsächlich gezeichneten Texte und das erzeugte PNG wurden zusätzlich mit abweichender VRN-Abruf- und Renderzeit geprüft: UTC-Abrufzeit korrekt als lokale Uhrzeit unter „Stand“, fehlende Abrufzeit als Strich, vollständig weiße Fußzeilenmitte trotz Datenwarnung, S2 ohne Kürzungspunkte sowie Bahnhof → Bhf bei unverändertem Hbf. Die erzeugte 800×480-Vorschau wurde visuell geprüft.
