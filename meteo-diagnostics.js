/* Diagnostiche isobariche ICON-2I sulla griglia compatta 925 hPa.
 * Input: righe nord→sud, colonne ovest→est, dx/dy in gradi,
 * t in °C, u (est) e v (nord) in m/s. Nessuna richiesta aggiuntiva.
 */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.MeteoDiagnostics = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const R = 6371008.8;
  const RAD = Math.PI / 180;
  const cache = new WeakMap();

  function geometry(level) {
    const {nx, ny, dx, dy, la1, la2} = level;
    if (!Number.isSafeInteger(nx) || !Number.isSafeInteger(ny) || nx < 3 || ny < 3
        || ![dx, dy, la1].every(Number.isFinite) || !(dx > 0) || !(dy > 0)
        || nx * dx > 360 + dx || ny * dy > 180 + dy) return null;
    // L'esportatore taglia la griglia ICON con [::stride] a partire da sud
    // e solo dopo la rovescia. la1 è il limite nord della griglia originale:
    // se il numero di righe è pari, può eccedere la prima riga diradata
    // di mezza cella. la2 è invece l'ultima riga effettiva del payload.
    const south = la2 == null ? la1 - (ny - 1) * dy : la2;
    const north = south + (ny - 1) * dy;
    if (!Number.isFinite(south) || la1 > 90 || north > 90 || south < -90
        || Math.abs(la1 - north) > Math.max(1e-6, dy * 0.75)) return null;
    return {nx, ny, dx, dy, north};
  }

  function field(values, size) {
    return (Array.isArray(values) || ArrayBuffer.isView(values)) && values.length === size;
  }

  function compute(key, level) {
    if (level.level != null && !/^925(?:\s*hPa)?$/i.test(String(level.level).trim())) return null;
    const g = geometry(level);
    if (!g) return null;
    const {nx, ny, dx, dy, north: northEdge} = g;
    const size = nx * ny;
    const {t, u, v} = level;
    const advection = key === "tadv925";
    if (!field(u, size) || !field(v, size) || (advection && !field(t, size))) return null;

    const out = new Float32Array(size);
    out.fill(NaN);
    const deltaLat = dy * RAD;
    const deltaLon = dx * RAD;
    const acrossLat = 2 * R * deltaLat;
    let valid = 0;
    for (let row = 1; row < ny - 1; row++) {
      const phi = (northEdge - row * dy) * RAD;
      const cos = Math.cos(phi);
      if (cos < 1e-6) continue;
      const acrossLon = 2 * R * deltaLon * cos;
      const cosNorth = Math.cos(phi + deltaLat);
      const cosSouth = Math.cos(phi - deltaLat);

      for (let col = 1; col < nx - 1; col++) {
        const i = row * nx + col;
        const uc = u[i], vc = v[i];
        if (!Number.isFinite(uc) || !Number.isFinite(vc)) continue;
        let result;
        if (advection) {
          const west = t[i - 1], east = t[i + 1], north = t[i - nx], south = t[i + nx];
          if (!Number.isFinite(t[i]) || !Number.isFinite(west) || !Number.isFinite(east)
              || !Number.isFinite(north) || !Number.isFinite(south)) continue;
          // Differenze centrate, distanze fisiche variabili con la latitudine.
          // -V·grad(T), in °C/h; positivo = avvezione calda.
          result = -3600 * (uc * (east - west) / acrossLon + vc * (north - south) / acrossLat);
        } else {
          const west = u[i - 1], east = u[i + 1], north = v[i - nx], south = v[i + nx];
          if (!Number.isFinite(west) || !Number.isFinite(east)
              || !Number.isFinite(north) || !Number.isFinite(south)) continue;
          // -div(V) sulla sfera: il flusso meridiano è pesato da cos(phi).
          // Positivo = convergenza; l'unità riportata è 10^-5 s^-1.
          result = -1e5 * ((east - west) / acrossLon
            + (north * cosNorth - south * cosSouth) / (acrossLat * cos));
        }
        if (!Number.isFinite(result) || Math.abs(result) > 3.402823466e38) continue;
        out[i] = result;
        valid++;
      }
    }
    return valid ? out : null;
  }

  // Cache per oggetto di livello: i frame scaduti vengono rilasciati dalla
  // cache esistente delle carte e la WeakMap non ne prolunga la vita.
  function grid(key, level) {
    if ((key !== "tadv925" && key !== "conv925") || !level || typeof level !== "object") return null;
    let perLevel = cache.get(level);
    if (!perLevel) {
      perLevel = new Map();
      cache.set(level, perLevel);
    }
    if (!perLevel.has(key)) perLevel.set(key, compute(key, level));
    return perLevel.get(key);
  }

  function northLatitude(level) {
    const g = level && geometry(level);
    return g ? g.north : null;
  }

  return Object.freeze({grid, northLatitude});
});

