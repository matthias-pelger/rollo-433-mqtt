// Minimale Nachbildung des ioBroker-JavaScript-Adapters zum Testen von rollo_mqtt.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

function makeEnv(sourceTransform) {
    const states = new Map();      // id -> {val, ack}
    const subs = [];               // {pattern, cb}
    const sent = [];               // sendTo-Aufrufe
    const logs = [];
    const created = [];
    let stopHandler = null;

    function matches(pattern, id, state, oldState) {
        const p = pattern;
        const idp = p.id;
        let idOk;
        if (idp instanceof RegExp) idOk = idp.test(id);
        else if (Array.isArray(idp)) idOk = idp.includes(id);
        else idOk = idp === id;
        if (!idOk) return false;
        if (p.ack !== undefined && p.ack !== state.ack) return false;
        if (!p.change || p.change === 'any') return true;
        return state.val !== (oldState && oldState.val);
    }

    const api = {
        log: (msg, sev = 'info') => logs.push({ msg: String(msg), sev }),
        createStateAsync: async (id, initial, force, common) => {
            created.push({ id, common });
            if (!states.has(id)) states.set(id, { val: initial === undefined ? null : initial, ack: true });
        },
        existsState: id => states.has(id),
        getStateAsync: async id => states.get(id),
        setState: (id, val, ack = false) => {
            const old = states.get(id);
            const st = { val, ack: !!ack };
            states.set(id, st);
            for (const s of subs) if (matches(s.pattern, id, st, old)) s.cb({ id, state: st, oldState: old });
        },
        on: (pattern, cb) => subs.push({ pattern, cb }),
        sendTo: (adapter, command, message) => sent.push({ adapter, command, message }),
        onStop: cb => { stopHandler = cb; },
        setTimeout, clearTimeout, Number, String, Math, JSON, Object, Array, Set, RegExp, console,
    };
    return { api, states, sent, logs, created, stop: () => stopHandler && stopHandler(() => {}) };
}

async function load(transform, preload) {
    let code = fs.readFileSync(path.join(__dirname, '..', 'rollo_mqtt.js'), 'utf8');
    if (transform) code = transform(code);
    const env = makeEnv();
    if (preload) preload(env);
    vm.runInNewContext(code, env.api);
    await new Promise(r => setTimeout(r, 50));
    return env;
}
module.exports = { load };
