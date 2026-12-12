// Key-path parsing for semantic get/set operations.
// Supports "a.b.c", "a.b[0].c", "a/0/b" and arrays like ["a","b",0,"c"].

function parseKeyPath(keyPath) {
    if (Array.isArray(keyPath)) {
        return keyPath.map((p) => (typeof p === 'number' ? p : String(p)));
    }
    if (typeof keyPath !== 'string' || keyPath === '') {
        return [];
    }
    const parts = [];
    for (const seg of keyPath.split('/').join('.').split('.')) {
        if (seg === '') continue;
        const m = seg.match(/^([^\[\]]*)((\[\d+\])*)$/);
        if (!m) {
            parts.push(seg);
            continue;
        }
        if (m[1] !== '') parts.push(m[1]);
        if (m[2]) {
            for (const idx of m[2].match(/\d+/g) ?? []) {
                parts.push(Number(idx));
            }
        }
    }
    return parts;
}

module.exports = { parseKeyPath };
