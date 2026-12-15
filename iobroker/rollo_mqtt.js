/**
 * Rollo-Steuerung per MQTT für ioBroker
 * (Gegenstelle: rollo_mqtt_gateway.py auf dem Raspberry Pi, Arduino Nano + CC1101)
 *
 * Das Skript
 *   1. legt für jeden Kanal Datenpunkte an (Tasten, Befehl, Position, Zustand, Handsender ...),
 *   2. sendet Änderungen dieser Datenpunkte als MQTT-Nachrichten an das Gateway,
 *   3. spiegelt Position, Zustand und Handsender-Befehle aus MQTT in diese Datenpunkte zurück.
 *
 * Einrichtung:
 *   - Adapter "MQTT" muss laufen, entweder
 *       a) als Broker (Server-Modus): das Gateway auf dem Raspi verbindet sich mit ioBroker als Broker, oder
 *       b) als Client: er ist mit dem Broker verbunden, an dem auch das Gateway hängt, und hat bei
 *          "Subscribe-Pattern" den Eintrag  rollo/#  (bzw. <baseTopic>/#).
 *     Im Client-Modus "Nur bei Änderung speichern" (Publish only on change) AUSSCHALTEN, sonst wird
 *     derselbe Handsender-Befehl (z.B. zweimal "stop" hintereinander) nicht erneut gemeldet.
 *   - JavaScript-Adapter: Skript neu anlegen (Typ JavaScript), diesen Text einfügen, CONFIG anpassen, starten.
 *
 * Datenpunkte (unter CONFIG.root, je Kanal <k>; Kanal 0 = alle Rollos):
 *   <k>.up / .stop / .down   Tasten (true setzen = Befehl senden)
 *   <k>.command              Befehl als Text: up | stop | down | uphold | downhold (auch open, close, hoch, runter)
 *   <k>.level                Position in Prozent (0 = geschlossen, 100 = offen).
 *                            Schreiben (ack=false) = Zielposition anfahren; das Gateway rechnet nach und stoppt selbst.
 *                            Lesen = aktuelle berechnete Position (vom Gateway gemeldet).
 *   <k>.state                opening | closing | stopped | open | closed
 *   <k>.moving               true während das Rollo fährt
 *   <k>.lastCommand/.lastSource   letzter ausgeführter Befehl und Quelle (mqtt | remote | auto)
 *   <k>.remote               letzter Befehl vom HANDSENDER (aktualisiert sich bei jedem Tastendruck)
 *   gatewayOnline            true, wenn das Gateway läuft und mit dem Nano verbunden ist
 *   error                    letzte Fehlermeldung des Gateways
 *
 * Beispiele (in anderen Skripten, Blockly, Vis ...):
 *   setState('0_userdata.0.Rollo.1.level', 50);          // Rollo 1 auf 50 % fahren
 *   setState('0_userdata.0.Rollo.0.down', true);         // beide Rollos schließen
 *   setState('0_userdata.0.Rollo.2.command', 'stop');    // Rollo 2 anhalten
 *   on({ id: '0_userdata.0.Rollo.1.remote', change: 'any' }, obj => log('Handsender: ' + obj.state.val));
 *   schedule({ astro: 'sunset' }, () => setState('0_userdata.0.Rollo.0.level', 0));
 */

const CONFIG = {
    // Instanz des MQTT-Adapters (Broker oder Client)
    mqttInstance: 'mqtt.0',
    // Basis-Topic wie im Gateway (ROLLO_BASE_TOPIC)
    baseTopic: 'rollo',
    // Kanäle und Namen (0 = alle Rollos, 1 und 2 = einzelne Rollos)
    channels: { 0: 'Alle Rollos', 1: 'Rollo 1', 2: 'Rollo 2' },
    // Wo die Datenpunkte angelegt werden
    root: '0_userdata.0.Rollo',
    // Änderungen von "level" (z.B. per Schieberegler) werden gesammelt, damit nur der letzte Wert gesendet wird
    levelDebounceMs: 700,
    // Befehle ohne "retain"-Flag senden (empfohlen, damit sie nicht erneut ausgeführt werden)
    retainCommands: false,
};

// ---------------------------------------------------------------------------------------------

const COMMANDS = new Set(['up', 'stop', 'down', 'uphold', 'downhold']);
const ALIASES = { open: 'up', close: 'down', hoch: 'up', runter: 'down' };

const channelIds = Object.keys(CONFIG.channels).map(Number);
const mqttRoot = `${CONFIG.mqttInstance}.${CONFIG.baseTopic.replace(/\//g, '.')}`;   // z.B. mqtt.0.rollo
const levelTimers = {};

function escapeRegExp(text) {
    return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function sid(ch, name) {
    return `${CONFIG.root}.${ch}.${name}`;
}

// ------------------------------------------------------------------------------ Datenpunkte

async function createDatapoints() {
    for (const ch of channelIds) {
        const n = CONFIG.channels[ch];
        const defs = [
            ['up', false, { name: `${n}: öffnen`, type: 'boolean', role: 'button.open.blind', read: false, write: true, def: false }],
            ['stop', false, { name: `${n}: stoppen`, type: 'boolean', role: 'button.stop.blind', read: false, write: true, def: false }],
            ['down', false, { name: `${n}: schließen`, type: 'boolean', role: 'button.close.blind', read: false, write: true, def: false }],
            ['command', '', { name: `${n}: Befehl (up, stop, down)`, type: 'string', role: 'text', read: true, write: true, def: '' }],
            [
                'level',
                undefined,
                { name: `${n}: Position (0 = zu, 100 = auf)`, type: 'number', role: 'level.blind', unit: '%', min: 0, max: 100, read: true, write: true },
            ],
            ['state', '', { name: `${n}: Zustand`, type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['moving', false, { name: `${n}: fährt`, type: 'boolean', role: 'indicator.working', read: true, write: false, def: false }],
            ['lastCommand', '', { name: `${n}: letzter Befehl`, type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['lastSource', '', { name: `${n}: Quelle des letzten Befehls`, type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['remote', '', { name: `${n}: letzter Handsender-Befehl`, type: 'string', role: 'text', read: true, write: false, def: '' }],
        ];
        for (const [name, initial, common] of defs) {
            await createStateAsync(sid(ch, name), initial, false, common);
        }
    }
    await createStateAsync(`${CONFIG.root}.gatewayOnline`, false, false, {
        name: 'Gateway online', type: 'boolean', role: 'indicator.reachable', read: true, write: false, def: false,
    });
    await createStateAsync(`${CONFIG.root}.error`, '', false, {
        name: 'Letzte Fehlermeldung des Gateways', type: 'string', role: 'text', read: true, write: false, def: '',
    });
}

// ------------------------------------------------------------------------------ MQTT senden

function publish(topic, message) {
    sendTo(CONFIG.mqttInstance, 'sendMessage2Client', {
        topic,
        message: String(message),
        retain: CONFIG.retainCommands,
    });
    log(`MQTT senden: ${topic} = ${message}`, 'debug');
}

function sendCommand(ch, raw) {
    const text = String(raw).trim().toLowerCase();
    const cmd = ALIASES[text] || text;
    if (!COMMANDS.has(cmd)) {
        log(`Rollo ${ch}: ungültiger Befehl "${raw}" (erlaubt: ${[...COMMANDS].join(', ')})`, 'warn');
        return false;
    }
    publish(`${CONFIG.baseTopic}/${ch}/set`, cmd);
    return true;
}

function sendPosition(ch, value) {
    const pos = Number(value);
    if (!Number.isFinite(pos) || pos < 0 || pos > 100) {
        log(`Rollo ${ch}: ungültige Zielposition "${value}" (erlaubt: 0 bis 100)`, 'warn');
        return false;
    }
    publish(`${CONFIG.baseTopic}/${ch}/position/set`, Math.round(pos));
    return true;
}

function subscribeCommands() {
    for (const ch of channelIds) {
        for (const [name, cmd] of [['up', 'up'], ['stop', 'stop'], ['down', 'down']]) {
            on({ id: sid(ch, name), change: 'any', ack: false }, obj => {
                if (obj.state.val) {
                    sendCommand(ch, cmd);
                }
            });
        }
        on({ id: sid(ch, 'command'), change: 'any', ack: false }, obj => {
            if (obj.state.val !== '' && sendCommand(ch, obj.state.val)) {
                setState(sid(ch, 'command'), obj.state.val, true);
            }
        });
        on({ id: sid(ch, 'level'), change: 'any', ack: false }, obj => {
            clearTimeout(levelTimers[ch]);
            levelTimers[ch] = setTimeout(() => {
                delete levelTimers[ch];
                sendPosition(ch, obj.state.val);
            }, CONFIG.levelDebounceMs);
        });
    }
}

// ------------------------------------------------------------------------------ MQTT empfangen

const TOPIC_ID_RE = new RegExp(`^${escapeRegExp(mqttRoot)}\\.(\\d+)\\.(state|position|last|remote)$`);
const STATUS_ID = `${mqttRoot}.status`;
const ERROR_ID = `${mqttRoot}.error`;

function mirror(id, state) {
    if (!state || state.val === null || state.val === undefined) {
        return;
    }
    const val = state.val;

    if (id === STATUS_ID) {
        setState(`${CONFIG.root}.gatewayOnline`, String(val).trim() === 'online', true);
        return;
    }
    if (id === ERROR_ID) {
        setState(`${CONFIG.root}.error`, String(val), true);
        log(`Rollo-Gateway meldet Fehler: ${val}`, 'warn');
        return;
    }

    const m = TOPIC_ID_RE.exec(id);
    if (!m) {
        return;
    }
    const ch = Number(m[1]);
    if (!channelIds.includes(ch)) {
        return;
    }

    switch (m[2]) {
        case 'state': {
            const text = String(val).trim();
            setState(sid(ch, 'state'), text, true);
            setState(sid(ch, 'moving'), text === 'opening' || text === 'closing', true);
            break;
        }
        case 'position': {
            const pos = Number(val);
            if (Number.isFinite(pos)) {
                setState(sid(ch, 'level'), pos, true);
            }
            break;
        }
        case 'last': {
            let info = val;
            if (typeof info === 'string') {
                try {
                    info = JSON.parse(info);
                } catch (e) {
                    info = null;
                }
            }
            if (info && typeof info === 'object') {
                setState(sid(ch, 'lastCommand'), String(info.command || ''), true);
                setState(sid(ch, 'lastSource'), String(info.source || ''), true);
            }
            break;
        }
        case 'remote':
            setState(sid(ch, 'remote'), String(val).trim(), true);
            break;
    }
}

function subscribeMqtt() {
    on({ id: TOPIC_ID_RE, change: 'any' }, obj => mirror(obj.id, obj.state));
    on({ id: [STATUS_ID, ERROR_ID], change: 'any' }, obj => mirror(obj.id, obj.state));
}

async function initialSync() {
    const ids = [STATUS_ID];
    for (const ch of channelIds) {
        for (const topic of ['state', 'position', 'last', 'remote']) {
            ids.push(`${mqttRoot}.${ch}.${topic}`);
        }
    }
    for (const id of ids) {
        if (existsState(id)) {
            mirror(id, await getStateAsync(id));
        }
    }
}

// ------------------------------------------------------------------------------ Start / Ende

onStop(callback => {
    Object.values(levelTimers).forEach(timer => clearTimeout(timer));
    callback();
}, 1000);

(async () => {
    await createDatapoints();
    subscribeCommands();
    subscribeMqtt();
    await initialSync();
    log(`Rollo-MQTT-Skript gestartet: Kanäle ${channelIds.join(', ')}, Basis-Topic "${CONFIG.baseTopic}", Instanz ${CONFIG.mqttInstance}`);
})().catch(err => log(`Rollo-MQTT-Skript: Fehler beim Start: ${err}`, 'error'));
