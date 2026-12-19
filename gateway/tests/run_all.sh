#!/bin/sh
# Fuehrt alle Gateway-Tests aus (benoetigt: mosquitto, python3-paho-mqtt, python3-serial)
cd "$(dirname "$0")" || exit 1
status=0
for t in test_events_groups.py test_position.py test_config.py test_language.py; do
    echo "=== $t ==="
    python3 "$t" || status=1
done
NANO_DELAY=0.4 python3 test_position.py > /dev/null || { echo "test_position.py mit NANO_DELAY=0.4 fehlgeschlagen"; status=1; }
exit $status
