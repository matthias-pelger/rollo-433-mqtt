# Fehlersuche

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/troubleshooting.md)
<!-- i18n:languages:end -->

## Nano und Upload

**`avrdude: stk500_getsync(): not in sync: resp=0x15`**
Meist ist das falsche Board eingestellt. Für den Nano mit ATmega328P in PlatformIO `board = nanoatmega328` (nicht `nanoatmega168`) verwenden. Klappt es nicht, `nanoatmega328new` bzw. in der Arduino IDE „ATmega328P (Old Bootloader)“ probieren. Prüfe außerdem den Treiber (CH340) und dass kein anderes Programm die Schnittstelle belegt.

**`CC1101 nicht gefunden`** (englisch: `CC1101 not found`)
Verdrahtung und 3,3-V-Versorgung prüfen: SCK D13, MISO D12, MOSI D11, CSN D10. Bei einem Pegelwandler den **OE-Pin an 3,3 V** legen. Die Leitungen SCK, MOSI und CSN müssen am Modul 3,3 V haben, MISO muss zum Nano zurückführen.

## Kein Empfang vom Handsender

1. Mit dem Sniffer und dem Befehl `m` prüfen, ob die Feldstärke beim Tastendruck ansteigt. Wenn nicht: Antenne, Abstand (0,5 bis 2 m), Batterie des Handsenders, Modulvariante (433 MHz).
2. Mit `f` und gedrückter Taste die Sendefrequenz suchen. Liegt sie weit von 433,92 MHz entfernt (z. B. bei 868 MHz), passt das Modul nicht.
3. Steigt die Feldstärke, aber der Empfänger-Sketch zeigt nichts an: Mit dem Sniffer die Pulsbreiten ansehen und mit [protocol.md](protocol.md) vergleichen.
4. Es muss die **angepasste** RC-Switch-Bibliothek eingebunden sein. Mit der Original-Version wird nichts dekodiert.
5. Pro Tastendruck sind mindestens 3 Frames nötig. Sehr kurze Tastendrücke können zu wenig sein.

## Das Rollo reagiert nicht auf Befehle

- Stimmt die ID (`REMOTE_ID_DEFAULT`)? Sie muss die ID des Handsenders sein, mit dem die Motoren gekoppelt sind. Mit `u` übernimmst du die zuletzt empfangene ID.
- Sind Kanal und Befehl richtig? Probiere `0 up` und `0 stop`.
- Antenne und Abstand prüfen. Anfangs mit 1 bis 2 m Entfernung testen. Mit `REPEATS` (Standard 5) kannst du die Wiederholungen erhöhen.
- Beim Senden zieht das Modul mehr Strom: 3,3-V-Versorgung prüfen, ggf. eigener Regler oder `TX_POWER_DBM` senken.
- Verdrahtung von GDO0 (D4) prüfen. Bei Pegelwandlern muss die Leitung bidirektional sein.

## Gateway

**`Failed to determine user credentials: No such process`**
In der Dienstdatei steht ein Benutzer, den es nicht gibt (`User=pi`). Trage mit `whoami` deinen Benutzer ein, danach `sudo systemctl daemon-reload` und Neustart.

**Dienst startet nicht oder findet das Script nicht**
`ROLLO_SCRIPT` in `/etc/rollo-gateway.conf` muss auf den Pfad des Scripts zeigen. Das Script muss für den Benutzer lesbar sein.

**`Serielle Schnittstelle … nicht verfügbar`** (englisch: `Serial port … not available`)
Der Benutzer ist nicht in der Gruppe `dialout` (der Dienst setzt sie selbst, ein manueller Start nicht), der Port heißt anders (`ls /dev/serial/by-id/`) oder ein anderes Programm belegt ihn (Seriellen Monitor schließen, beim Hochladen den Dienst stoppen).

**Der Nano startet bei jedem Zugriff neu**
Das passiert, wenn ein Programm die Schnittstelle öffnet. Das Gateway hält sie dauerhaft offen. Nach dem Öffnen wartet es `ROLLO_STARTUP_DELAY` Sekunden.

**Keine Antwort vom Nano**
Läuft der Kombi-Sketch (nicht der Sniffer)? Stimmt die Baudrate (115200)? Mit `ROLLO_VERBOSE=true` siehst du alle Zeilen des Nano im Journal.

**Keine MQTT-Verbindung**
`MQTT_HOST`, `MQTT_PORT` und die Zugangsdaten prüfen, `journalctl -u rollo-mqtt-gateway -f` ansehen. Das Gateway verbindet sich selbst neu, sobald der Broker erreichbar ist.

## MQTT und Smart Home

- Kommen keine Befehle an, passt oft das Basis-Topic nicht (`ROLLO_BASE_TOPIC` im Gateway, `baseTopic` im ioBroker-Skript). Mit `mosquitto_sub -v -t '#'` siehst du, was ankommt.
- Gespeicherte (retained) Nachrichten auf `…/set` und `…/position/set` werden ignoriert. Sende Befehle ohne Retain-Flag.
- **ioBroker:** Als Client muss der Adapter `rollo/#` abonnieren. „Nur bei Änderung speichern“ ausschalten, sonst werden wiederholte gleiche Handsender-Befehle nicht erneut gemeldet.
- `gatewayOnline` bzw. `rollo/status` zeigt, ob das Gateway läuft und den Nano erreicht.

## Position

**`Position unbekannt - einmal ganz öffnen oder schließen`** (Code `position_unknown`)
Nach dem ersten Start oder wenn nie gespeichert wurde, ist die Position unbekannt. Fahre das Rollo einmal ganz auf oder zu.

**Zielposition wird nicht genau getroffen**
Prüfe die Laufzeiten (`ROLLO_RUNTIME_UP` und `ROLLO_RUNTIME_DOWN`, beide Richtungen getrennt messen). Fährt das Rollo immer zu weit, `ROLLO_STOP_LEAD` erhöhen; stoppt es zu früh, verringern.

**Die Position weicht mit der Zeit ab**
Die Position ist eine Schätzung. Besonders nach Fahrten mit dem Handsender, während das Gateway nicht lief, weicht sie ab. Ein ganzer Lauf bis zum Anschlag gleicht sie wieder ab.
