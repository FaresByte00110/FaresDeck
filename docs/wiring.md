# Wiring Guide — Fares Deck

![Wiring diagram](wiring.svg)

## Parts

| Part | Notes |
|---|---|
| Arduino Nano V3 (ATmega328P) | Any Nano V3 clone works |
| 5× push buttons | Momentary, normally open (2 terminals used) |
| 1× potentiometer | 10kΩ linear (B10K) recommended; 1kΩ–100kΩ works |
| USB cable | Mini-USB for the Nano |
| Breadboard + jumper wires | Recommended for prototyping |

No external resistors are needed for the buttons (the firmware uses the
Arduino's internal pull-up resistors).

## Pin assignment

| Component | Arduino pin |
|---|---|
| Button 1 | D2 |
| Button 2 | D3 |
| Button 3 | D4 |
| Button 4 | D5 |
| Button 5 | D6 |
| Potentiometer middle pin | A0 |
| Potentiometer side pin 1 | 5V |
| Potentiometer side pin 2 | GND |

## Button wiring

1. Connect one terminal of the button to its digital pin (D2–D6).
2. Connect the other terminal to **GND**.
3. The firmware configures every button pin as `INPUT_PULLUP`:
   - **LOW (0V) = pressed**
   - **HIGH (5V) = released**
4. No external resistor is required — the internal pull-up holds the pin
   HIGH while the button is released.

### Identifying button terminals

Most small tactile push buttons have 4 legs but only 2 independent
terminals: the legs are connected in pairs. To find the two terminals:

- Use a multimeter in continuity mode: the two legs that beep only while
  the button is pressed are one terminal pair — actually, press the button
  and find two legs that connect only when pressed; those are the two
  terminals to use (one to the pin, one to GND).
- Or: on a 4-leg tactile button, the legs on opposite sides of the button
  are usually the pair; legs on the same side are internally connected.
- If the button behaves inverted (pressed reads as released), you have
  wired two legs of the same terminal — move one wire to the opposite leg.

## Potentiometer wiring

- **Middle terminal → A0** (the wiper; its voltage varies with the knob).
- **One outer terminal → 5V**.
- **Other outer terminal → GND**.
- Which outer terminal goes to 5V vs GND only sets the direction:
  if turning clockwise decreases the value, swap the two outer wires —
  or use the **Invert direction** setting in the app instead of rewiring.

## Common GND

All GND connections share one rail: the 5 buttons, the potentiometer, and
the Arduino's GND pin. On a breadboard, use the blue (negative) rail for
GND and connect the Arduino GND pin to it once. A floating GND (a button
whose GND wire is loose) reads as random presses — if you see phantom
presses, check GND first.

## Safety

- Never connect 5V directly to GND (short circuit).
- Never apply more than 5V to any Arduino pin.
- The potentiometer's outer pins must go to 5V and GND only — never to a
  digital pin.
- Unplug USB before rewiring.

## Component testing (before launching the app)

1. **Buttons:** upload the firmware, open the Arduino IDE Serial Monitor
   at 115200 baud. You should see the hello line, then one
   `{"t":"btn","n":1,"s":1}` when you press Button 1 and
   `{"t":"btn","n":1,"s":0}` when you release it. Repeat for buttons 2–5.
2. **Potentiometer:** turning the knob should print
   `{"t":"pot","v":...}` lines with values sweeping 0–1023. If the value
   stays at 0 or 1023 at both ends, an outer pin is unconnected; if it
   jumps randomly, the middle pin (A0) is loose.
3. **No messages at all:** check the USB cable (some cables are
   power-only), the board selection (Arduino Nano, ATmega328P), and the
   baud rate (115200).

## Future expansion

- **More buttons:** add pins to `BUTTON_PINS[]` in the firmware
  (`firmware/fares_deck/fares_deck.ino`) and increase `NUM_BUTTONS`.
  The app reads the button count from the hello message and shows the
  extra buttons automatically — no app change needed. Free digital pins
  on the Nano: D7–D13 (avoid D0/D1, the serial lines).
- **More potentiometers:** add an analog pin (A1–A7) and a second
  `{"t":"pot"}` channel. This needs a small protocol addition
  (a `"ch"` field) — see `docs/build.md` for the protocol notes.
- **Other inputs:** rotary encoders and joysticks fit the same event
  model (button events + analog values).
