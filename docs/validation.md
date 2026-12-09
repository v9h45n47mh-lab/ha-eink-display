# Prüfprotokoll 0.2.0

Stand: 9. Dezember 2026.

| Prüfung | Ergebnis |
| --- | --- |
| Python 3.14 / Home Assistant 2026.12.1 | 59 Tests bestanden |
| JavaScript-Oberfläche, Node 24 / jsdom 31.0.1 | 5 Tests bestanden |
| Chromium, 390/1100 px, hell/dunkel | 4 Kombinationen: Module, Intervalldialog, Kalenderregel, Speichern und kein horizontaler Überlauf geprüft |
| Unverändertes HA UI Kit 1.18.1 | Prüfsummen des eingebundenen Releases bestätigt |
| Python-Imports, Ruff und JavaScript-Syntax | bestanden |
| ESPHome 2026.11.2, generierte YAML | unverändert gegenüber der geprüften Version 0.1.0 |
| Vollständiger ESP32-S3-Firmware-Build, ESP-IDF | in 0.1.0 erfolgreich; Empfänger in 0.2.0 unverändert |
| Separater HA-Start mit Custom Integration | Konfigurationseintrag geladen |
| Entity-Registrierung | Bild, Auswahl, Knopf und zwei Zeitstempel-Sensoren vorhanden |
| Seitenwechsel über `select.select_option` | erfolgreich |
| Entladen des Konfigurationseintrags | erfolgreich |
| Vier native 800×480-Vorschauen | erzeugt; PNGs ausschließlich Schwarz/Weiß |

Beim Starttest war nur die systemweite Netzadapter-Aufzählung durch eine leere Testliste ersetzt, da der isolierte Testrechner keine Betriebssystem-Netzwerkschnittstellen auslesen darf. Home-Assistant-Komponenten, Konfigurationsablauf, Entity-Plattformen und Seitenwechsel liefen mit dem echten installierten Home Assistant.

Die Firmware wurde ausschließlich mit ausdrücklichen Test-Zugangsdaten kompiliert. Dieses Test-Binary wird nicht als betriebsfertige Firmware veröffentlicht; die Integration erzeugt für jedes echte Display eine eigene Konfiguration.

Noch offen: physischer E1001-Test, sichtbare Polarität/Panelqualität, WLAN in der Zielumgebung, Erstinstallation/OTA auf dem echten Gerät und End-to-End-Abgleich mit den realen Wetter- und Kalenderanbietern. Die Softwaretests verwenden dafür kontrollierte Beispielzustände und HA-Serviceantworten. Eine API-Bestätigung ist kein Beweis für korrekt gezeichnete Hardwarepixel.

Die neuen Planprüfungen decken Tagesgrenzen, Mitternacht, Sommer-/Winterzeit, an der lokalen Startzeit ausgerichtete Intervalle, Migration aus 0.1.0, Überschneidungen, Kalenderpriorität, Titelfilter, exklusive Ereignisenden, Kalenderausfälle, manuelle Übersteuerung und Rückkehr zum Zeitplan ab. Die DOM-Tests prüfen zusätzlich, dass Vorschauabrufe und Reiterwechsel keine Entwürfe überschreiben und WLAN-Angaben nicht mit den Einstellungen übertragen werden.

Der Browsercheck lief mit lokalem Chromium 158 aus dem npm-Paket @sparticuz/chromium, da der reguläre Playwright-Browserdownload in der Testumgebung nicht erreichbar war. GitHub Actions verwendet den zu Playwright gehörenden Chromium-Build. Die Browser-Datenquellen sind kontrollierte Beispieldaten; das ES-Modul samt UI Kit wird tatsächlich über HTTP geladen.
