# Gateway (Raspberry Pi)

<!-- i18n:languages:begin -->
**Deutsch** · [English](../en/gateway.md)
<!-- i18n:languages:end -->

`gateway/rollo_mqtt_gateway.py` verbindet den Nano (USB seriell) mit dem MQTT-Broker. Es

- nimmt Befehle per MQTT an und gibt sie an den Nano weiter,
- veröffentlicht die Befehle des Handsenders (vom Nano als Zeile `RX 0x… <Kanal> 0x…` gemeldet),
- berechnet die Position der Rollos aus der Laufzeit und fährt Zielpositionen an,
- meldet die Rollos optional per Home-Assistant-Discovery an.

Die Topics stehen in [mqtt.md](mqtt.md). Alle Texte des Scripts gibt es in mehreren Sprachen, siehe `ROLLO_LANGUAGE`.

## Voraussetzungen

```bash
sudo apt install python3-serial python3-paho-mqtt
```

Oder in einer virtuellen Umgebung: `pip install -r gateway/requirements.txt`. Das Script läuft mit paho-mqtt 1.x und 2.x. Der Benutzer, unter dem es läuft, muss in der Gruppe `dialout` sein.

## Konfiguration

Alle Einstellungen kommen aus einer Konfigurationsdatei im Format `SCHLÜSSEL=WERT` (Vorlage: [`gateway/rollo-gateway.conf.example`](../../gateway/rollo-gateway.conf.example)). Der systemd-Dienst liest sie per `EnvironmentFile`. Zum manuellen Start:

```bash
python3 rollo_mqtt_gateway.py --config /etc/rollo-gateway.conf
```

Reihenfolge bei Konflikten: Kommandozeile vor Umgebungsvariable (bzw. Konfigdatei) vor Standardwert. Kommentare stehen nur in eigenen Zeilen mit `#`, nicht hinter einem Wert. Werte mit Leerzeichen setzt du in Anführungszeichen.

| Variable | Standard | Bedeutung |
|---|---|---|
| `ROLLO_SCRIPT` | – | Pfad zum Script (nur für den systemd-Dienst) |
| `ROLLO_SERIAL_PORT` | `/dev/ttyUSB0` | serielle Schnittstelle, besser ein fester Name aus `/dev/serial/by-id/` |
| `ROLLO_BAUD` | `115200` | Baudrate |
| `ROLLO_STARTUP_DELAY` | `2.5` | Wartezeit nach dem Öffnen des Ports (der Nano startet dabei neu) |
| `ROLLO_REPLY_TIMEOUT` | `4.0` | Wartezeit auf die Quittung des Nano in Sekunden |
| `MQTT_HOST` | `localhost` | Adresse des Brokers |
| `MQTT_PORT` | `1883` | Port des Brokers |
| `MQTT_USER`, `MQTT_PASSWORD` | – | Zugangsdaten (Datei mit `chmod 600` schützen) |
| `MQTT_CLIENT_ID` | `rollo-gateway` | Client-ID |
| `ROLLO_BASE_TOPIC` | `rollo` | Basis-Topic |
| `ROLLO_REMOTE_ID` | – | ID des eigenen Handsenders (7 Hex-Ziffern); Signale anderer IDs gehen nur nach `<basis>/foreign` |
| `ROLLO_LANGUAGE` | `de` | Sprache der Meldungen, Logs und Standardnamen (`de`, `en`, …; siehe [TRANSLATING.md](TRANSLATING.md)) |
| `ROLLO_CHANNELS` | `0=Alle Rollos;1=Rollo 1;2=Rollo 2` | Kanäle und Namen für Home Assistant, durch `;` getrennt; ein leerer Name (`1=`) bedeutet Standardname der Sprache |
| `ROLLO_GROUP_CHANNELS` | `1,2` | Einzelkanäle, die Kanal 0 mitbekommen und deren Position berechnet wird; leer = aus |
| `ROLLO_HA_DISCOVERY` | `true` | Home-Assistant-Discovery |
| `ROLLO_RUNTIME_UP` | `30` | Laufzeit 0 % → 100 % in Sekunden, gemeinsam (`28`) oder je Kanal (`1=28,2=31`) |
| `ROLLO_RUNTIME_DOWN` | `30` | Laufzeit 100 % → 0 % in Sekunden |
| `ROLLO_STOP_LEAD` | `0.03` | Stop-Befehl so viele Sekunden früher senden (Feinabstimmung) |
| `ROLLO_POSITION_INTERVAL` | `1.0` | Mindestabstand der Positionsmeldungen während der Fahrt in Sekunden |
| `ROLLO_POSITION_TOLERANCE` | `1.0` | Ziel gilt als erreicht bei Abweichung bis zu dieser Prozentzahl |
| `ROLLO_VERBOSE` | `false` | alle Zeilen des Nano im Journal protokollieren |

## Als Dienst einrichten

```bash
sudo cp gateway/rollo-gateway.conf.example /etc/rollo-gateway.conf
sudo chmod 600 /etc/rollo-gateway.conf
sudo nano /etc/rollo-gateway.conf
cp gateway/rollo_mqtt_gateway.py ~/rollo_mqtt_gateway.py        # Pfad = ROLLO_SCRIPT
sudo cp gateway/rollo-mqtt-gateway.service /etc/systemd/system/
sudo nano /etc/systemd/system/rollo-mqtt-gateway.service        # User= anpassen (siehe whoami)
sudo systemctl daemon-reload
sudo systemctl enable --now rollo-mqtt-gateway
journalctl -u rollo-mqtt-gateway -f
```

Nur `User=` und `SupplementaryGroups=` stehen in der Dienstdatei, denn systemd erlaubt dort keine Variablen. Nach jeder Änderung an der Konfigdatei: `sudo systemctl restart rollo-mqtt-gateway`.

Solange der Dienst läuft, belegt er die serielle Schnittstelle. Zum Hochladen einer neuen Firmware stoppst du ihn mit `sudo systemctl stop rollo-mqtt-gateway`.

## Positionsberechnung einstellen

Die Position wird aus der Zeit berechnet, die ein Rollo für die ganze Strecke braucht.

1. Miss mit der Stoppuhr, wie lange jedes Rollo von ganz zu bis ganz auf braucht (`ROLLO_RUNTIME_UP`) und von ganz auf bis ganz zu (`ROLLO_RUNTIME_DOWN`). Beide Richtungen können sich unterscheiden.
2. Trage die Zeiten je Kanal ein, z. B. `ROLLO_RUNTIME_UP=1=30,2=32`.
3. Fahre jedes Rollo einmal ganz auf oder zu. Erst dann ist die Position bekannt.
4. Teste Zielpositionen, z. B. `mosquitto_pub -t rollo/1/position/set -m 50`. Fährt das Rollo immer zu weit, erhöhe `ROLLO_STOP_LEAD`; stoppt es zu früh, verringere ihn (auch negativ möglich).

Wie das Gateway entscheidet:

- Bei einer Zielposition vergleicht es Ziel und berechnete Position und sendet `up` oder `down`. Sobald das Ziel erreicht ist, sendet es `stop`.
- Start- und Stopp-Befehl werden jeweils unmittelbar vor dem Senden zeitgestempelt. Die Verzögerung bis zur Reaktion des Motors hebt sich dadurch größtenteils auf.
- Ein ganzer Lauf bis zum Anschlag gleicht die Position wieder ab.
- Läuft das Gateway nicht, während jemand den Handsender benutzt, weicht die Position ab. Dann einmal ganz auf oder zu fahren.

## Zusammenspiel mit dem Nano

Das Gateway sendet Zeilen wie `1 up` oder `0 stop` und wartet auf `OK` (oder `ERR: …`; ältere Firmware meldet `Fehler …`). Meldungen des Handsenders kommen als `RX 0x1234567 0 0x11` (ID, Kanal, Befehl). Alle anderen Zeilen des Nano (z. B. die lesbare Ausgabe) werden ignoriert.

## Sicherheit

Das Script lauscht nicht auf einem Netzwerkport, sondern nur am MQTT-Broker. Wer Zugriff auf den Broker hat, kann die Rollos steuern: Broker mit Benutzer und Passwort absichern und nicht ungeschützt ins Internet stellen. Gespeicherte (retained) Befehle werden nie ausgeführt.
