// The controls EmulatorJS gives the N64 (4.2.3's defaults: data/src/emulator.js, defaultControllers[0] and its n64
// buttons), in words for the play view's card. `id` is EmulatorJS's button number: tests/play.js reads the emulator's
// own table and checks each key here is its.
export const CONTROLS = [
  { what: "Move", button: "the stick", keys: [[19, "T"], [17, "F"], [18, "G"], [16, "H"]], note: "up, left, down, right" },
  { what: "Act, talk, roll", button: "A", keys: [[0, "X"]] },
  { what: "Sword", button: "B", keys: [[1, "S"]] },
  { what: "Items", button: "C", keys: [[23, "I"], [21, "J"], [22, "K"], [20, "L"]], note: "up, left, down, right" },
  { what: "Look at, aim", button: "Z", keys: [[12, "Tab"]] },
  { what: "Shield", button: "R", keys: [[11, "E"]] },
  { what: "L", button: "L", keys: [[10, "Q"]] },
  { what: "Pause menu", button: "Start", keys: [[3, "Enter"]] },
  { what: "D-pad", button: "the D-pad", keys: [[4, "↑"], [6, "←"], [5, "↓"], [7, "→"]] },
];

// EmulatorJS's own name of each key above (its defaultControllers[0][id].value)
export const KEY_VALUES = { 0: "x", 1: "s", 3: "enter", 4: "up arrow", 5: "down arrow", 6: "left arrow",
                            7: "right arrow", 10: "q", 11: "e", 12: "tab", 16: "h", 17: "f", 18: "g", 19: "t",
                            20: "l", 21: "j", 22: "k", 23: "i" };
