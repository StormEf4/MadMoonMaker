// The controls of a game played in the browser, in words for the play view's card and the player's page. `ids` are
// EmulatorJS's button numbers; the keys are the maker's own (../../../emulator/host.js, KEYS: tests/play.js checks they're
// these), or as the player changed them in the emulator's own bar, which the host page says in a "keys" message.
export const CONTROLS = [
  { what: "Move", button: "stick", ids: [19, 17, 18, 16] },
  { what: "Act, talk, roll", button: "A", ids: [0] },
  { what: "Sword", button: "B", ids: [1] },
  { what: "Shield", button: "R", ids: [11] },
  { what: "Look at, lock on", button: "Z", ids: [12], note: "hold it" },
  { what: "Items", button: "C", ids: [21, 22, 20] },
  { what: "Look around", button: "C up", ids: [23] },
  { what: "Pause menu", button: "Start", ids: [3] },
  { what: "Small map", button: "L", ids: [10] },
  { what: "Faster", button: "", ids: [27], note: "hold it" },
];

// EmulatorJS's own name of each button's key
export const KEY_VALUES = { 0: "space", 1: "j", 3: "enter", 10: "m", 11: "k", 12: "l", 16: "d", 17: "a", 18: "s",
                            19: "w", 20: "right arrow", 21: "left arrow", 22: "down arrow", 23: "up arrow", 27: "f" };

const LABELS = { "up arrow": "↑", "down arrow": "↓", "left arrow": "←", "right arrow": "→", "semi-colon": ";",
                 "equal sign": "=", comma: ",", dash: "-", period: ".", "forward slash": "/", "grave accent": "`",
                 "open bracket": "[", "back slash": "\\", "close braket": "]", "single quote": "'", "": "none" };

// A key as it's written on a keyboard ("j": "J", "up arrow": "↑")
export const keyLabel = (name) => LABELS[name] ?? (name.length === 1 ? name.toUpperCase() : name[0].toUpperCase() +
  name.slice(1));

// A control's keys, [button number, label] each: as `keys` (the host page's) has them, or the maker's own
export const keysOf = (control, keys) => control.ids.map((id) => [id, keyLabel((keys && keys[id]) ?? KEY_VALUES[id])]);
