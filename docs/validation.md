# Prüfprotokoll 0.1.0

Stand: 9. Dezember 2026.

| Prüfung | Ergebnis |
| --- | --- |
| Python 3.14 / Home Assistant 2026.12.1 | 38 Tests bestanden |
| JavaScript-Oberfläche, Node 24 / jsdom 31.0.1 | 3 Tests bestanden |
| Python-Imports, Ruff und JavaScript-Syntax | bestanden |
| ESPHome 2026.11.2, generierte YAML | gültig |
| Vollständiger ESP32-S3-Firmware-Build, ESP-IDF | erfolgreich |
| Separater HA-Start mit Custom Integration | Konfigurationseintrag geladen |
| Entity-Registrierung | Bild, Auswahl, Knopf und zwei Zeitstempel-Sensoren vorhanden |
| Seitenwechsel über `select.select_option` | erfolgreich |
| Entladen des Konfigurationseintrags | erfolgreich |
| Vier native 800×480-Vorschauen | erzeugt; PNGs ausschließlich Schwarz/Weiß |

Beim Starttest war nur die systemweite Netzadapter-Aufzählung durch eine leere Testliste ersetzt, da der isolierte Testrechner keine Betriebssystem-Netzwerkschnittstellen auslesen darf. Home-Assistant-Komponenten, Konfigurationsablauf, Entity-Plattformen und Seitenwechsel liefen mit dem echten installierten Home Assistant.

Die Firmware wurde ausschließlich mit ausdrücklichen Test-Zugangsdaten kompiliert. Dieses Test-Binary wird nicht als betriebsfertige Firmware veröffentlicht; die Integration erzeugt für jedes echte Display eine eigene Konfiguration.

Noch offen: physischer E1001-Test, sichtbare Polarität/Panelqualität, WLAN in der Zielumgebung, Erstinstallation/OTA auf dem echten Gerät und End-to-End-Abgleich mit den realen Wetter- und Kalenderanbietern. Die Softwaretests verwenden dafür kontrollierte Beispielzustände und HA-Serviceantworten. Eine API-Bestätigung ist kein Beweis für korrekt gezeichnete Hardwarepixel.
