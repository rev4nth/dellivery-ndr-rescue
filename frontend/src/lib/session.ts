/**
 * Who is using this tab. The token lives in session storage: it ends with the tab and is never
 * part of the page address, a cookie or the build.
 */
const TOKEN = "ndr-ops-token";
const NAME = "ndr-ops-name";
const listeners = new Set<() => void>();
let ended = false;

const read = (key: string) =>
  typeof window === "undefined" ? "" : (sessionStorage.getItem(key) ?? "");
const announce = () => listeners.forEach((listener) => listener());

export const getOpsToken = () => read(TOKEN);
export const getOperator = () => read(NAME);
/** True after the API refused a token that used to work. */
export const sessionEnded = () => ended;

export function signIn(token: string, name: string) {
  sessionStorage.setItem(TOKEN, token);
  sessionStorage.setItem(NAME, name);
  ended = false;
  announce();
}

export function signOut(refused = false) {
  if (!getOpsToken() && !getOperator()) return;
  sessionStorage.removeItem(TOKEN);
  sessionStorage.removeItem(NAME);
  ended = refused;
  announce();
}

export function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
