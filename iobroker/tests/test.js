const { load } = require('./harness');
let fail = 0;
const check = (name, cond, extra = '') => { console.log(cond ? 'OK    ' : 'FEHLER', name, extra); if (!cond) fail++; };
const wait = ms => new Promise(r => setTimeout(r, ms));
const R = '0_userdata.0.Rollo';

(async () => {
    // ---- Vorbelegung: MQTT-Adapter hat schon Werte (Initial-Sync) ----
    const env = await load(null, e => {
        e.states.set('mqtt.0.rollo.1.position', { val: '62', ack: true });
        e.states.set('mqtt.0.rollo.1.state', { val: 'stopped', ack: true });
        e.states.set('mqtt.0.rollo.0.last', { val: '{"command":"down","source":"remote","time":"x"}', ack: true });
        e.states.set('mqtt.0.rollo.status', { val: 'online', ack: true });
        e.states.set('mqtt.0.rollo.9.position', { val: '10', ack: true });   // Kanal nicht konfiguriert
    });
    const { api, states, sent, logs, created } = env;
    const s = id => states.get(id) && states.get(id).val;

    const ids = created.map(c => c.id);
    check('Datenpunkte fuer Kanal 0, 1, 2 angelegt (3 x 10) + gatewayOnline + error', ids.length === 32 && ['up', 'stop', 'down', 'command', 'level', 'state', 'moving', 'lastCommand', 'lastSource', 'remote'].every(n => [0, 1, 2].every(c => ids.includes(`${R}.${c}.${n}`))) && ids.includes(`${R}.gatewayOnline`) && ids.includes(`${R}.error`), `n=${ids.length}`);
    check('Rollen: level.blind / button.open.blind / button.stop.blind / button.close.blind', created.find(c => c.id === `${R}.1.level`).common.role === 'level.blind' && created.find(c => c.id === `${R}.1.up`).common.role === 'button.open.blind' && created.find(c => c.id === `${R}.1.stop`).common.role === 'button.stop.blind' && created.find(c => c.id === `${R}.1.down`).common.role === 'button.close.blind');
    check('level: Position 0..100 Prozent, beschreibbar', (c => c.min === 0 && c.max === 100 && c.unit === '%' && c.write === true)(created.find(c => c.id === `${R}.1.level`).common));
    check('Initial-Sync: Position 62, Zustand stopped, letzter Befehl, Gateway online', s(`${R}.1.level`) === 62 && s(`${R}.1.state`) === 'stopped' && s(`${R}.0.lastCommand`) === 'down' && s(`${R}.0.lastSource`) === 'remote' && s(`${R}.gatewayOnline`) === true);
    check('Initial-Sync ignoriert nicht konfigurierte Kanaele', states.get(`${R}.9.level`) === undefined);

    // ---- Befehle senden ----
    api.setState(`${R}.1.up`, true, false);
    check('Taste up -> MQTT rollo/1/set = up', JSON.stringify(sent.at(-1)) === JSON.stringify({ adapter: 'mqtt.0', command: 'sendMessage2Client', message: { topic: 'rollo/1/set', message: 'up', retain: false } }), JSON.stringify(sent.at(-1)));
    api.setState(`${R}.2.stop`, true, false);
    api.setState(`${R}.0.down`, true, false);
    check('Tasten stop (Kanal 2) und down (Kanal 0)', sent.at(-2).message.topic === 'rollo/2/set' && sent.at(-2).message.message === 'stop' && sent.at(-1).message.topic === 'rollo/0/set' && sent.at(-1).message.message === 'down');
    const n = sent.length;
    api.setState(`${R}.1.down`, false, false);
    check('Taste auf false gesetzt sendet nichts', sent.length === n);
    api.setState(`${R}.2.command`, 'OPEN', false);
    check('command "OPEN" -> up, wird bestaetigt (ack)', sent.at(-1).message.topic === 'rollo/2/set' && sent.at(-1).message.message === 'up' && states.get(`${R}.2.command`).ack === true);
    api.setState(`${R}.2.command`, 'runter', false);
    check('command "runter" -> down', sent.at(-1).message.message === 'down');
    api.setState(`${R}.2.command`, 'down', false);
    check('command "down" erlaubt', sent.at(-1).message.message === 'down');
    const n2 = sent.length;
    api.setState(`${R}.2.command`, 'quatsch', false);
    check('ungueltiger Befehl: nichts gesendet, Warnung geloggt', sent.length === n2 && logs.some(l => l.sev === 'warn' && l.msg.includes('quatsch')));

    // ---- Zielposition mit Entprellung ----
    const n3 = sent.length;
    api.setState(`${R}.1.level`, 30, false); await wait(200);
    api.setState(`${R}.1.level`, 35, false); await wait(200);
    api.setState(`${R}.1.level`, 40.4, false);
    check('Entprellung: vor Ablauf nichts gesendet', sent.length === n3);
    await wait(900);
    check('Entprellung: nur der letzte Wert (40) wird gesendet', sent.length === n3 + 1 && sent.at(-1).message.topic === 'rollo/1/position/set' && sent.at(-1).message.message === '40' && sent.at(-1).message.retain === false, JSON.stringify(sent.slice(n3)));
    const n4 = sent.length;
    api.setState(`${R}.1.level`, 150, false); api.setState(`${R}.2.level`, -5, false); api.setState(`${R}.0.level`, 'abc', false); await wait(900);
    check('ungueltige Zielpositionen (150, -5, abc) werden nicht gesendet', sent.length === n4 && logs.filter(l => l.sev === 'warn' && l.msg.includes('Zielposition')).length === 3);
    api.setState(`${R}.0.level`, 0, false); await wait(900);
    check('Zielposition 0 (ganz zu) wird gesendet', sent.at(-1).message.topic === 'rollo/0/position/set' && sent.at(-1).message.message === '0');
    api.setState(`${R}.2.level`, 100, false); await wait(900);
    check('Zielposition 100 wird gesendet', sent.at(-1).message.topic === 'rollo/2/position/set' && sent.at(-1).message.message === '100');

    // ---- Rueckmeldungen vom Gateway ----
    const n5 = sent.length;
    api.setState('mqtt.0.rollo.1.position', '55', true);
    check('Position 55 aus MQTT -> level 55 (ack), loest KEINEN neuen Sendebefehl aus', s(`${R}.1.level`) === 55 && states.get(`${R}.1.level`).ack === true);
    await wait(900);
    check('... auch nicht nach der Entprellzeit', sent.length === n5);
    api.setState('mqtt.0.rollo.1.state', 'opening', true);
    check('state opening -> moving true', s(`${R}.1.state`) === 'opening' && s(`${R}.1.moving`) === true);
    api.setState('mqtt.0.rollo.1.state', 'open', true);
    check('state open -> moving false', s(`${R}.1.state`) === 'open' && s(`${R}.1.moving`) === false);
    api.setState('mqtt.0.rollo.2.last', '{"command":"stop","source":"auto","time":"t"}', true);
    check('last (JSON) -> lastCommand/lastSource', s(`${R}.2.lastCommand`) === 'stop' && s(`${R}.2.lastSource`) === 'auto');
    api.setState('mqtt.0.rollo.2.last', 'kein json', true);
    check('last mit kaputtem JSON stuerzt nicht ab', s(`${R}.2.lastCommand`) === 'stop');
    api.setState('mqtt.0.rollo.0.remote', 'up', true);
    let cnt = 0; const origSet = api.setState;
    api.setState('mqtt.0.rollo.0.remote', 'up', true);
    check('Handsender-Befehl -> remote; gleicher Befehl erneut wird weiter gespiegelt', s(`${R}.0.remote`) === 'up');
    api.setState('mqtt.0.rollo.status', 'offline', true);
    check('status offline -> gatewayOnline false', s(`${R}.gatewayOnline`) === false);
    api.setState('mqtt.0.rollo.error', '{"channel":1,"error":"Position unbekannt"}', true);
    check('error -> Datenpunkt + Warnung im Log', s(`${R}.error`).includes('Position unbekannt') && logs.some(l => l.sev === 'warn' && l.msg.includes('Position unbekannt')));
    api.setState('mqtt.0.rollo.7.position', '10', true);
    check('Nachricht fuer nicht konfigurierten Kanal 7 wird ignoriert', states.get(`${R}.7.level`) === undefined);

    env.stop();

    // ---- anderes Basis-Topic mit Schraegstrich und andere Instanz ----
    const env2 = await load(c => c.replace("baseTopic: 'rollo'", "baseTopic: 'haus/rollo'").replace("mqttInstance: 'mqtt.0'", "mqttInstance: 'mqtt.1'").replace("channels: { 0: '', 1: '', 2: '' }", "channels: { 1: 'Wohnzimmer' }"));
    env2.api.setState('0_userdata.0.Rollo.1.up', true, false);
    check('Basis-Topic haus/rollo, Instanz mqtt.1: Topic und Adapter', env2.sent.at(-1).adapter === 'mqtt.1' && env2.sent.at(-1).message.topic === 'haus/rollo/1/set');
    env2.api.setState('mqtt.1.haus.rollo.1.position', '33', true);
    check('Rueckmeldung aus mqtt.1.haus.rollo.1.position', env2.states.get('0_userdata.0.Rollo.1.level').val === 33);
    check('nur konfigurierte Kanaele angelegt (1 x 10 + 2)', env2.created.length === 12);

    // ---- Mehrsprachigkeit ----
    const nameOf = (e, id) => e.created.find(c => c.id === id).common.name;
    const nm1 = nameOf(env, `${R}.1.up`);
    check('Datenpunktnamen sind mehrsprachig (de + en)', nm1.de === 'Rollo 1: öffnen' && nm1.en === 'Shutter 1: open', JSON.stringify(nm1));
    check('Name Kanal 0 und Gateway-Datenpunkte mehrsprachig', nameOf(env, `${R}.0.level`).en === 'All shutters: position (0 = closed, 100 = open)' && nameOf(env, `${R}.gatewayOnline`).de === 'Gateway online' && nameOf(env, `${R}.error`).en === 'Last error message of the gateway');
    const nm2 = nameOf(env2, '0_userdata.0.Rollo.1.up');
    check('eigener Kanalname gilt in allen Sprachen', nm2.de === 'Wohnzimmer: öffnen' && nm2.en === 'Wohnzimmer: open', JSON.stringify(nm2));
    check('Sprache de (Standard): Startmeldung deutsch', env.logs.some(l => l.msg.includes('Rollo-MQTT-Skript gestartet') && l.sev === 'info'));

    const envEn = await load(c => c.replace("const LANGUAGE = 'de';", "const LANGUAGE = 'en';"));
    envEn.api.setState(`${R}.1.command`, 'quatsch', false);
    envEn.api.setState(`${R}.1.level`, 150, false); await wait(900);
    check('Sprache en: Startmeldung englisch', envEn.logs.some(l => l.msg.includes('Shutter MQTT script started')));
    check('Sprache en: Warnungen englisch', envEn.logs.some(l => l.sev === 'warn' && l.msg.includes('invalid command "quatsch"')) && envEn.logs.some(l => l.sev === 'warn' && l.msg.includes('invalid target position "150"')));
    envEn.api.setState('mqtt.0.rollo.error', '{"code":"position_unknown"}', true);
    check('Sprache en: Gateway-Fehler englisch gemeldet', envEn.logs.some(l => l.msg.startsWith('Shutter gateway reports an error')));
    check('Sprache en: Standardnamen der Kanaele', nameOf(envEn, `${R}.2.up`).en === 'Shutter 2: open' && nameOf(envEn, `${R}.2.up`).de === 'Rollo 2: öffnen');

    const envXx = await load(c => c.replace("const LANGUAGE = 'de';", "const LANGUAGE = 'xx';"));
    envXx.api.setState(`${R}.1.command`, 'quatsch', false);
    check('unbekannte Sprache: Rueckfall auf Englisch', envXx.logs.some(l => l.sev === 'warn' && l.msg.includes('invalid command')));

    console.log('Fehler gesamt:', fail);
    process.exit(fail ? 1 : 0);
})();
