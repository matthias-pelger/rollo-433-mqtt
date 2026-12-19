/**
 * Rollo-Steuerung per MQTT für ioBroker / Shutter control via MQTT for ioBroker
 * (Gegenstelle / counterpart: gateway/rollo_mqtt_gateway.py auf dem Raspberry Pi / on the Raspberry Pi)
 *
 * DE: Das Skript legt Datenpunkte an, sendet deren Änderungen per MQTT an das Gateway und spiegelt
 *     Position, Zustand und Handsender-Befehle in diese Datenpunkte zurück.
 *     Einrichtung und Beschreibung: docs/de/setup.md und docs/de/mqtt.md
 * EN: The script creates datapoints, sends their changes to the gateway via MQTT and mirrors position,
 *     state and handheld remote commands back into these datapoints.
 *     Setup and description: docs/en/setup.md and docs/en/mqtt.md
 *
 * Einrichtung / Setup:
 *   - MQTT-Adapter / MQTT adapter: Broker (Server-Modus / server mode: the gateway connects to ioBroker) or
 *     Client (same broker as the gateway, Subscribe-Pattern / subscribe pattern: rollo/#, <baseTopic>/#).
 *     Im Client-Modus "Nur bei Änderung speichern" AUSSCHALTEN / In client mode switch OFF "publish only on
 *     change", otherwise the same handheld remote command is not reported again.
 *   - JavaScript-Adapter: neues Skript (Typ JavaScript) anlegen, Text einfügen, CONFIG anpassen, starten /
 *     create a new script (type JavaScript), paste this text, adjust CONFIG, start it.
 *
 * Datenpunkte / Datapoints (unter / below CONFIG.root, je Kanal / per channel <k>; 0 = alle Rollos / all shutters):
 *   <k>.up / .stop / .down        Tasten / buttons (true = send command)
 *   <k>.command                   Befehl als Text / command as text: up | stop | down (open, close, hoch, runter)
 *   <k>.level                     Position in % (0 = zu / closed, 100 = auf / open). Schreiben (ack=false) = Zielposition
 *                                 anfahren / write = drive to target position; Lesen / read = berechnete Position / calculated position
 *   <k>.state                     opening | closing | stopped | open | closed
 *   <k>.moving                    true während der Fahrt / while moving
 *   <k>.lastCommand, .lastSource  letzter Befehl und Quelle / last command and source (mqtt | remote | auto)
 *   <k>.remote                    letzter Befehl vom HANDSENDER / last command from the HANDHELD REMOTE
 *   gatewayOnline                 Gateway läuft und ist mit dem Nano verbunden / gateway running and connected to the Nano
 *   error                         letzte Fehlermeldung des Gateways (JSON) / last error message of the gateway (JSON)
 *
 * Beispiele / Examples:
 *   setState('0_userdata.0.Rollo.1.level', 50);          // Rollo 1 auf 50 % / shutter 1 to 50 %
 *   setState('0_userdata.0.Rollo.0.down', true);         // beide schließen / close both
 *   setState('0_userdata.0.Rollo.2.command', 'stop');    // Rollo 2 anhalten / stop shutter 2
 *   on({ id: '0_userdata.0.Rollo.1.remote', change: 'any' }, obj => log('Handsender/remote: ' + obj.state.val));
 *   schedule({ astro: 'sunset' }, () => setState('0_userdata.0.Rollo.0.level', 0));
 *
 * Übersetzungen / Translations: i18n/*.json (Schlüssel / keys "iob.*"), siehe / see docs/TRANSLATING.md
 */

// Sprache der Log-Meldungen / language of the log messages: 'de', 'en', ... (Namen der Datenpunkte sind immer mehrsprachig / names are always multilingual)
const LANGUAGE = 'de';

const CONFIG = {
    // Instanz des MQTT-Adapters (Broker oder Client) / instance of the MQTT adapter (broker or client)
    mqttInstance: 'mqtt.0',
    // Basis-Topic wie im Gateway / base topic as in the gateway (ROLLO_BASE_TOPIC)
    baseTopic: 'rollo',
    // Kanäle und Namen / channels and names (0 = alle / all, 1 und 2 = einzelne / single). '' = Standardname je Sprache / default name per language
    channels: { 0: '', 1: '', 2: '' },
    // Wo die Datenpunkte angelegt werden / where the datapoints are created
    root: '0_userdata.0.Rollo',
    // Änderungen von "level" (z.B. Schieberegler) werden gesammelt, nur der letzte Wert wird gesendet / changes of "level" are collected, only the last value is sent
    levelDebounceMs: 700,
    // Befehle ohne "retain"-Flag senden (empfohlen) / send commands without the "retain" flag (recommended)
    retainCommands: false,
};

// ---------------------------------------------------------------------------------------------
// Texte / texts: werden aus i18n/*.json erzeugt / generated from i18n/*.json (tools/i18n.py)
// >>> BEGIN GENERATED TEXTS (tools/i18n.py) - do not edit by hand >>>
const TEXTS = {
    "de": {
        "iob.channel.all": "Alle Rollos",
        "iob.channel.n": "Rollo {n}",
        "iob.dp.command": "{name}: Befehl (up, stop, down)",
        "iob.dp.down": "{name}: schließen",
        "iob.dp.error": "Letzte Fehlermeldung des Gateways",
        "iob.dp.gateway_online": "Gateway online",
        "iob.dp.last_command": "{name}: letzter Befehl",
        "iob.dp.last_source": "{name}: Quelle des letzten Befehls",
        "iob.dp.level": "{name}: Position (0 = zu, 100 = auf)",
        "iob.dp.moving": "{name}: fährt",
        "iob.dp.remote": "{name}: letzter Handsender-Befehl",
        "iob.dp.state": "{name}: Zustand",
        "iob.dp.stop": "{name}: stoppen",
        "iob.dp.up": "{name}: öffnen",
        "iob.log.gateway_error": "Rollo-Gateway meldet Fehler: {error}",
        "iob.log.invalid_command": "Rollo {channel}: ungültiger Befehl \"{raw}\" (erlaubt: {allowed})",
        "iob.log.invalid_position": "Rollo {channel}: ungültige Zielposition \"{value}\" (erlaubt: 0 bis 100)",
        "iob.log.mqtt_send": "MQTT senden: {topic} = {message}",
        "iob.log.start_failed": "Rollo-MQTT-Skript: Fehler beim Start: {error}",
        "iob.log.started": "Rollo-MQTT-Skript gestartet: Kanäle {channels}, Basis-Topic \"{topic}\", Instanz {instance}",
    },
    "en": {
        "iob.channel.all": "All shutters",
        "iob.channel.n": "Shutter {n}",
        "iob.dp.command": "{name}: command (up, stop, down)",
        "iob.dp.down": "{name}: close",
        "iob.dp.error": "Last error message of the gateway",
        "iob.dp.gateway_online": "Gateway online",
        "iob.dp.last_command": "{name}: last command",
        "iob.dp.last_source": "{name}: source of the last command",
        "iob.dp.level": "{name}: position (0 = closed, 100 = open)",
        "iob.dp.moving": "{name}: moving",
        "iob.dp.remote": "{name}: last handheld remote command",
        "iob.dp.state": "{name}: state",
        "iob.dp.stop": "{name}: stop",
        "iob.dp.up": "{name}: open",
        "iob.log.gateway_error": "Shutter gateway reports an error: {error}",
        "iob.log.invalid_command": "Shutter {channel}: invalid command \"{raw}\" (allowed: {allowed})",
        "iob.log.invalid_position": "Shutter {channel}: invalid target position \"{value}\" (allowed: 0 to 100)",
        "iob.log.mqtt_send": "MQTT send: {topic} = {message}",
        "iob.log.start_failed": "Shutter MQTT script: error during start: {error}",
        "iob.log.started": "Shutter MQTT script started: channels {channels}, base topic \"{topic}\", instance {instance}",
    },
};
// <<< END GENERATED TEXTS <<<

function format(text, vars) {
    return text.replace(/\{(\w+)\}/g, (match, name) => (vars && name in vars ? String(vars[name]) : match));
}

function lookup(lang, key) {
    for (const l of [lang, 'en', 'de']) {
        if (TEXTS[l] && TEXTS[l][key] !== undefined) {
            return TEXTS[l][key];
        }
    }
    return key;
}

/** Text in einer bestimmten Sprache / text in a given language */
function tl(lang, key, vars) {
    return format(lookup(lang, key), vars);
}

/** Text in der eingestellten Sprache (LANGUAGE) / text in the configured language */
function t(key, vars) {
    return tl(LANGUAGE, key, vars);
}

/** Mehrsprachiger Name für ioBroker-Objekte { de: ..., en: ... } / multilingual object name */
function names(key, varsFor) {
    const result = {};
    for (const lang of Object.keys(TEXTS)) {
        result[lang] = tl(lang, key, typeof varsFor === 'function' ? varsFor(lang) : varsFor);
    }
    return result;
}

// ---------------------------------------------------------------------------------------------

const COMMANDS = new Set(['up', 'stop', 'down']);
const ALIASES = { open: 'up', close: 'down', hoch: 'up', runter: 'down' };

const channelIds = Object.keys(CONFIG.channels).map(Number);
const mqttRoot = `${CONFIG.mqttInstance}.${CONFIG.baseTopic.replace(/\//g, '.')}`;   // z.B. / e.g. mqtt.0.rollo
const levelTimers = {};

function escapeRegExp(text) {
    return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function sid(ch, name) {
    return `${CONFIG.root}.${ch}.${name}`;
}

/** Name eines Kanals in einer Sprache (konfigurierter Name oder Standardname) / name of a channel in a language */
function channelName(ch, lang) {
    if (CONFIG.channels[ch]) {
        return CONFIG.channels[ch];
    }
    return ch === 0 ? tl(lang, 'iob.channel.all') : tl(lang, 'iob.channel.n', { n: ch });
}

// ------------------------------------------------------------------------------ Datenpunkte / datapoints

async function createDatapoints() {
    for (const ch of channelIds) {
        const defs = [
            ['up', false, 'iob.dp.up', { type: 'boolean', role: 'button.open.blind', read: false, write: true, def: false }],
            ['stop', false, 'iob.dp.stop', { type: 'boolean', role: 'button.stop.blind', read: false, write: true, def: false }],
            ['down', false, 'iob.dp.down', { type: 'boolean', role: 'button.close.blind', read: false, write: true, def: false }],
            ['command', '', 'iob.dp.command', { type: 'string', role: 'text', read: true, write: true, def: '' }],
            ['level', undefined, 'iob.dp.level', { type: 'number', role: 'level.blind', unit: '%', min: 0, max: 100, read: true, write: true }],
            ['state', '', 'iob.dp.state', { type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['moving', false, 'iob.dp.moving', { type: 'boolean', role: 'indicator.working', read: true, write: false, def: false }],
            ['lastCommand', '', 'iob.dp.last_command', { type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['lastSource', '', 'iob.dp.last_source', { type: 'string', role: 'text', read: true, write: false, def: '' }],
            ['remote', '', 'iob.dp.remote', { type: 'string', role: 'text', read: true, write: false, def: '' }],
        ];
        for (const [name, initial, key, common] of defs) {
            const label = names(key, lang => ({ name: channelName(ch, lang) }));
            await createStateAsync(sid(ch, name), initial, false, Object.assign({ name: label }, common));
        }
    }
    await createStateAsync(`${CONFIG.root}.gatewayOnline`, false, false, {
        name: names('iob.dp.gateway_online'), type: 'boolean', role: 'indicator.reachable', read: true, write: false, def: false,
    });
    await createStateAsync(`${CONFIG.root}.error`, '', false, {
        name: names('iob.dp.error'), type: 'string', role: 'text', read: true, write: false, def: '',
    });
}

// ------------------------------------------------------------------------------ MQTT senden / send

function publish(topic, message) {
    sendTo(CONFIG.mqttInstance, 'sendMessage2Client', {
        topic,
        message: String(message),
        retain: CONFIG.retainCommands,
    });
    log(t('iob.log.mqtt_send', { topic, message }), 'debug');
}

function sendCommand(ch, raw) {
    const text = String(raw).trim().toLowerCase();
    const cmd = ALIASES[text] || text;
    if (!COMMANDS.has(cmd)) {
        log(t('iob.log.invalid_command', { channel: ch, raw, allowed: [...COMMANDS].join(', ') }), 'warn');
        return false;
    }
    publish(`${CONFIG.baseTopic}/${ch}/set`, cmd);
    return true;
}

function sendPosition(ch, value) {
    const pos = Number(value);
    if (!Number.isFinite(pos) || pos < 0 || pos > 100) {
        log(t('iob.log.invalid_position', { channel: ch, value }), 'warn');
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

// ------------------------------------------------------------------------------ MQTT empfangen / receive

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
        log(t('iob.log.gateway_error', { error: val }), 'warn');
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

// ------------------------------------------------------------------------------ Start / Ende / stop

onStop(callback => {
    Object.values(levelTimers).forEach(timer => clearTimeout(timer));
    callback();
}, 1000);

(async () => {
    await createDatapoints();
    subscribeCommands();
    subscribeMqtt();
    await initialSync();
    log(t('iob.log.started', { channels: channelIds.join(', '), topic: CONFIG.baseTopic, instance: CONFIG.mqttInstance }));
})().catch(err => log(t('iob.log.start_failed', { error: err }), 'error'));
