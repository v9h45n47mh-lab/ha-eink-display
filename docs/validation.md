# Prüfprotokoll 0.7.0

Stand: 10. Dezember 2026.

| Prüfung | Ergebnis |
| --- | --- |
| Python 3.14 / Home Assistant 2026.12.1 | 173 Tests bestanden |
| JavaScript-Oberfläche, Node 24 / jsdom 31.0.1 | 11 Tests bestanden |
| Chromium, 390/1100 px, hell/dunkel | 4 Kombinationen: nur Startzeit im Editor, berechnete Bereiche nach Hinzufügen und Sortieren, Alternative, ein Kalender, Aus-Intervall, Wetter-/Fahrplaneditor mit Vorschau, Auswahl eines Wettermesswerts für den Fahrplan, Vorhersagestunden ohne Zustandsschalter, Akkuquelle und Speichern ohne Endzeiten; kein horizontaler Überlauf |
| Unverändertes HA UI Kit 1.18.1 | unverändert aus 0.3.0 übernommen |
| Python-Imports, Ruff und JavaScript-Syntax | bestanden |
| Separater HA-Start mit Custom Integration (0.5.0) | Konfigurationseintrag geladen |
| Schema-4-Bestand im echten HA-Starttest | Startzeit und Optionen übernommen, Endzeit entfernt, Migrationshinweis sichtbar; Änderung der Serveradresse über den nativen Optionsdialog speichert Schema 5 erfolgreich |
| Entity-Registrierung | Bild, Auswahl, Knopf, Akkustand und zwei Zeitstempel-Sensoren vorhanden |
| Seitenwahl über `select.select_option` | Wetter, Display aus und Rückkehr zu Fahrplan erfolgreich |
| Display aus im HA-Starttest | erzwungene Aktualisierung verändert Revision nicht; keine nächste Bildaktualisierung |
| Akku-Entität im HA-Starttest | Standardmäßig angelegt; zunächst unbekannt, dann 89 %, 88 % und 0 % per authentifizierter HTTP-Telemetrie; Display bleibt aus und Bildrevision unverändert |
| Entladen des Konfigurationseintrags | erfolgreich |
| Vier native 800×480-Vorschauen | Fahrplan mit und ohne Wettermesswert, Wetter und Wetterstation erzeugt; ausschließlich Schwarz/Weiß |
| Empfängerfirmware | unverändert aus 0.3.0; dort mit ESPHome 2026.11.2 validiert und vollständig für ESP32-S3/ESP-IDF kompiliert |

Der separate HA-Starttest einschließlich Optionen, Entities, Seitenwahl und Telemetrie stammt aus 0.5.0. Die neue Messwertfunktion wurde in 0.6.0 in den Python-Tests mit echten HA-Zuständen und kontrollierter Uhrzeit geprüft. Beim Starttest war nur die systemweite Netzadapter-Aufzählung durch eine leere Testliste ersetzt, da der isolierte Testrechner keine Betriebssystem-Netzwerkschnittstellen auslesen darf. Home-Assistant-Komponenten, Konfigurationsablauf, Entity-Plattformen und Seitenwahl liefen mit dem echten installierten Home Assistant. Die optionale Systembibliothek libturbojpeg fehlt im Testrechner; der Start und die PNG-Ausgabe der Integration funktionieren ohne sie.

Die Python-Prüfungen decken Tagesgrenzen, Zeitumstellung, lokale Intervallanker, Migration alter Einstellungen, eindeutige Startzeiten je Tag, Kalenderausnahmen, exklusive Ereignisenden, Kalenderausfälle, manuelle Auswahl und Rückkehr zum Zeitplan ab. Weitere Prüfungen betreffen Alternativen je Intervall, Sortierung ohne Änderung der Ausführung, nur einen Kalender, entfernte Seitentypen, Akkuwerte in Prozent/Volt/Millivolt, ungültige Quellen, sofortigen ersten Akkustand und kein weiteres Rendern während Display aus – auch bei Tastendruck, Akkudaten und Tageswechsel.

Wetterprüfungen umfassen Stationssensoren, gemischte Quellen, Einheitenübernahme, Nullwerte und Ausfälle, Vorhersagecache, Layoutgrenzen und isolierte Entwurfsvorschau. Gerätezugriff, Telemetrie, Wertebereiche, Revisionen und Bestätigungen bleiben geprüft. DOM-Tests prüfen Formularentwürfe, Akkuquelle, Fahrplaneditor, Kalender/Intervalle und lokale WLAN-Angaben, die nicht an HA übertragen werden.

Der lokale Browsercheck lief mit Chromium 158 aus dem npm-Paket @sparticuz/chromium, da der System-Chromium in der Testumgebung keine ausführbare Browserdatei bereitstellt. GitHub Actions verwendet den zu Playwright gehörenden Chromium-Build. Die Browser-Datenquellen sind kontrollierte Beispieldaten; das ES-Modul samt UI Kit wird tatsächlich über HTTP geladen. Die mobile Wetterseite mit Auswahlmarkierung und das native Fahrplanbild mit mittiger Messwertanzeige wurden zusätzlich visuell geprüft.

Noch offen: physischer E1001-Test, sichtbare Polarität/Panelqualität, WLAN in der Zielumgebung, Erstinstallation/OTA auf dem echten Gerät und End-to-End-Abgleich mit realen Wetter- und Kalenderanbietern. Die Softwaretests verwenden kontrollierte Beispielzustände und HA-Serviceantworten. Eine API-Bestätigung ist kein Beweis für korrekt gezeichnete Hardwarepixel. Batterieschätzung, physische Tasten und automatischer Wiederbeginn müssen zusätzlich am echten Display bestätigt werden. Test-Firmware mit Dummy-Zugangsdaten wird nicht als betriebsfertige Firmware veröffentlicht.

Neu in 0.4.1 geprüft: Registrierung und Metadaten der Batterieentität, fehlender Messwert, gültige 0 %, direkte Telemetrie ohne Rückkopplung zur wählbaren Bildquelle, Benachrichtigung abonnierter Entitäten bei Display aus sowie Zurückweisung ungültiger oder nicht authentifizierter Meldungen. Im echten HA-Starttest wurden die neuen Prozentwerte zusätzlich über die HTTP-Geräteschnittstelle gesendet und die HA-Zustände kontrolliert.

Neu in 0.4.2: 108 Python-Tests erneut erfolgreich. Die tatsächlich gezeichneten Texte und das erzeugte PNG wurden zusätzlich mit abweichender VRN-Abruf- und Renderzeit geprüft: UTC-Abrufzeit korrekt als lokale Uhrzeit unter „Stand“, fehlende Abrufzeit als Strich, vollständig weiße Fußzeilenmitte trotz Datenwarnung, S2 ohne Kürzungspunkte sowie Bahnhof → Bhf bei unverändertem Hbf. Die erzeugte 800×480-Vorschau wurde visuell geprüft.

Neu in 0.5.0: Startpunkte ergeben pro Wochentag und Plan eigene Bereiche. Geprüft sind Hinzufügen, Ändern und Löschen des nächsten Starts, letzter Abschnitt bis 24:00, tatsächlicher Start um 23:59, Standardanzeige vor dem ersten Start ohne Übernahme vom Vortag sowie unabhängig berechnete Kalenderausnahmen. Schema-4-Migration entfernt manuelle Endzeiten ohne Veränderung der Originaldaten und weist auf die geänderten Bereiche hin. Doppelte Starts am selben Tag werden abgelehnt; gleiche Zeiten an getrennten Tagen oder in getrennten Plänen bleiben erlaubt. DOM-Tests prüfen die sofortige Bereichsanzeige und Ablehnung doppelter Startzeiten beim Kopieren; gespeicherte Entwürfe enthalten ausschließlich Startzeiten.

Neu in 0.6.0: 134 Python-Tests und 10 DOM-Tests erfolgreich. Die Auswahl ist optional und eindeutig; ältere Messwertkonfigurationen bleiben ohne Auswahl. Geprüft sind Sensor- und Wetterattributquellen, Quelleneinheiten, Nachkommastellen, Nullwerte, negative Werte und Ausfälle ohne Quellenwechsel oder Vorhersageabruf. Der Messwert folgt dem Fahrplan-Bildintervall; Display aus liest und zeichnet ihn nicht. Renderingtests prüfen Zentrierung, Begrenzung auf die Mitte, Kürzung langer Beschriftungen bei erhaltenem Wert sowie unveränderte VRN-Standzeit und Akkuanzeige. Die Oberfläche prüft Auswahlwechsel, Abwählen, Bearbeiten, Verschieben, Löschen, Vorschauentwurf und Speichern. Der Browsertest deckt die Auswahl und Persistenz in allen vier Größen-/Farbkombinationen ab.

Neu in 0.7.0: 173 Python-Tests und 11 DOM-Tests erfolgreich. Die Wetterseite ruft Stundenvorhersagen ab und zeigt die nächsten drei Stunden mit Symbol, Uhrzeit und Temperatur. Geprüft sind Sortierung, doppelte/ungültige/vergangene Einträge, Stundenwechsel bei wiederverwendetem Cache, Mitternacht und beide Zeitumstellungen. Alte Tagesanzahlen werden ohne Mutation der Originaldaten übernommen, ausgeschaltete Vorhersagen bleiben aus, neue Stundenwerte haben Vorrang. Ein Anbieter ohne Stundenvorhersagen ersetzt keine Stationswerte und löst keinen Tagesabruf aus. Renderingtests prüfen die entfernte Zustandszeile, ausgeblendete Tages-Tiefstwerte, die drei Symbole innerhalb ihrer Bildbereiche, Stunden-/Temperaturtexte sowie Stand und Akku. Aktualisierte native Wettervorschauen wurden visuell geprüft. Chromium prüft den Stundeneditor, Vorschau, Persistenz und Layout in 390/1100 px jeweils hell/dunkel mit den aktualisierten Vorschauen. Empfängerfirmware unverändert; kein neuer physischer Gerätetest.
