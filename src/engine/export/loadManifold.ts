// Loads the Manifold WASM once and keeps it, for the two steps that use it (the resolve, the second opinion).
import Module, { type ManifoldToplevel } from 'manifold-3d';

let wasmUrl: string | undefined;
let loading: Promise<ManifoldToplevel> | undefined;

/**
 * Says where manifold.wasm is served from. Call before the first loadManifold.
 * Trap: Node finds the file beside the package and needs no call. A bundled browser build does not: the
 * loader would ask for manifold.wasm beside the worker's chunk, where Vite never puts it. The export worker
 * passes the URL Vite gives the asset (`manifold-3d/manifold.wasm?url`).
 */
export function setManifoldWasmUrl(url: string): void {
  wasmUrl = url;
}

/** Side effect: loads and sets up the WASM on the first call. Trap: its objects are not garbage-collected; `delete()` each. */
export function loadManifold(): Promise<ManifoldToplevel> {
  const url = wasmUrl;
  loading ??= Module(url ? { locateFile: () => url } : undefined).then((wasm) => {
    wasm.setup();
    return wasm;
  });
  return loading;
}
