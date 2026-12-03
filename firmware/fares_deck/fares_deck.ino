/*
 * Fares Deck — Arduino Nano V3 firmware
 * ======================================
 * Reads 11 push buttons (D2-D12) and 1 potentiometer (A0) and streams
 * events to the Fares Deck desktop application over USB Serial as JSON
 * Lines (one JSON object per line, 115200 baud).
 *
 * Protocol (see src/fares_deck/protocol.py — both sides speak the same):
 *   -> {"t":"hello","id":"FARES-DECK","fw":"1.1.0","buttons":11,"pot":true}
 *   -> {"t":"btn","n":1,"s":1}   press (s=1) / release (s=0)
 *   -> {"t":"pot","v":512}       potentiometer raw value 0..1023
 *   -> {"t":"pong"}              reply to {"t":"ping"}
 *   -> {"t":"hb"}                heartbeat every 2 s
 *   <- {"t":"ping"}              liveness check from the app
 *   <- {"t":"ok"}                handshake acknowledgement
 *
 * Wiring (see docs/wiring.md):
 *   Buttons: one terminal to D2..D12, other terminal to GND.
 *            INPUT_PULLUP — LOW = pressed, HIGH = released.
 *   Potentiometer: middle pin to A0, outer pins to 5V and GND.
 *   D13 is reserved for the status LED (the Nano's built-in LED):
 *   it blinks while waiting for the app handshake, stays solid ON
 *   once the app acknowledges ({"t":"ok"}), and turns OFF if no
 *   serial line is received for more than 5 s after the handshake
 *   (link dead). No wiring needed for the LED.
 *
 * Board: Arduino Nano, Processor: ATmega328P (Old Bootloader if needed).
 * No external libraries required.
 */

// ---------------------------------------------------------------- config

#define FIRMWARE_VERSION "1.1.0"
#define DEVICE_ID "FARES-DECK"
#define BAUD_RATE 115200

// Button pins, in order. Button 1 = D2, ... Button 11 = D12.
// D13 is NOT a button pin: it drives the built-in status LED.
static const uint8_t BUTTON_PINS[] = {2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12};
static const uint8_t NUM_BUTTONS = sizeof(BUTTON_PINS) / sizeof(BUTTON_PINS[0]);

#define POT_PIN A0
#define LED_PIN LED_BUILTIN  // D13, built-in LED on the Nano

#define DEBOUNCE_MS 20        // button debounce window
#define POT_DEADBAND 4        // raw ADC units; smaller changes are not sent
#define POT_SMOOTHING 4       // moving-average samples (power of two)
#define HEARTBEAT_MS 2000     // heartbeat interval
#define SERIAL_TIMEOUT_MS 5   // max time spent reading one loop iteration
#define LED_BLINK_MS 500      // status LED blink period while waiting
#define LINK_DEAD_MS 5000     // no line received for this long = link dead

// ---------------------------------------------------------------- state

static uint8_t buttonState[NUM_BUTTONS];       // debounced: HIGH/LOW
static uint8_t lastRawState[NUM_BUTTONS];      // last raw read
static unsigned long lastDebounceTime[NUM_BUTTONS];
static int potSmoothed = -1;                   // -1 = not initialised
static int lastPotSent = -1;
static unsigned long lastHeartbeat = 0;
static bool handshakeDone = false;
static unsigned long lastLineRx = 0;           // last full line received
static char lineBuffer[96];
static uint8_t lineLen = 0;

// ---------------------------------------------------------------- helpers

// Send one JSON line. Kept tiny on purpose: the protocol is hand-built so
// no JSON library is needed on the Nano.
static void sendBtn(uint8_t number, bool pressed) {
  Serial.print("{\"t\":\"btn\",\"n\":");
  Serial.print(number);
  Serial.print(",\"s\":");
  Serial.print(pressed ? 1 : 0);
  Serial.println("}");
}

static void sendPot(int value) {
  Serial.print("{\"t\":\"pot\",\"v\":");
  Serial.print(value);
  Serial.println("}");
}

static void sendHello() {
  Serial.print("{\"t\":\"hello\",\"id\":\"");
  Serial.print(DEVICE_ID);
  Serial.print("\",\"fw\":\"");
  Serial.print(FIRMWARE_VERSION);
  Serial.print("\",\"buttons\":");
  Serial.print(NUM_BUTTONS);
  Serial.println(",\"pot\":true}");
}

static void sendPong() {
  Serial.println("{\"t\":\"pong\"}");
}

static void sendHeartbeat() {
  Serial.println("{\"t\":\"hb\"}");
}

// Minimal JSON command parser: we only need to recognise {"t":"ping"} and
// {"t":"ok"}. Anything else is ignored (never crashes, never blocks).
static void handleLine(const char *line) {
  lastLineRx = millis();
  if (strstr(line, "\"ping\"") != NULL) {
    sendPong();
  } else if (strstr(line, "\"ok\"") != NULL) {
    handshakeDone = true;
  }
}

static void readSerial() {
  unsigned long start = millis();
  while (Serial.available() > 0 && millis() - start < SERIAL_TIMEOUT_MS) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0) {
        lineBuffer[lineLen] = '\0';
        handleLine(lineBuffer);
        lineLen = 0;
      }
    } else if (lineLen < sizeof(lineBuffer) - 1) {
      lineBuffer[lineLen++] = c;
    } else {
      lineLen = 0;  // line too long: drop it, keep going
    }
  }
}

// ---------------------------------------------------------------- status LED

// D13 built-in LED, driven with millis() (no blocking delays):
//   waiting for handshake -> blink at LED_BLINK_MS
//   handshake done + link alive -> solid ON
//   handshake done + no line for LINK_DEAD_MS -> OFF (link dead)
static void updateLed() {
  unsigned long now = millis();
  if (!handshakeDone) {
    digitalWrite(LED_PIN, (now / LED_BLINK_MS) % 2 == 0 ? HIGH : LOW);
  } else if (now - lastLineRx > LINK_DEAD_MS) {
    digitalWrite(LED_PIN, LOW);
  } else {
    digitalWrite(LED_PIN, HIGH);
  }
}

// ---------------------------------------------------------------- buttons

static void initButtons() {
  for (uint8_t i = 0; i < NUM_BUTTONS; i++) {
    pinMode(BUTTON_PINS[i], INPUT_PULLUP);
    uint8_t raw = digitalRead(BUTTON_PINS[i]);
    lastRawState[i] = raw;
    buttonState[i] = raw;
    lastDebounceTime[i] = 0;
  }
}

static void updateButtons() {
  unsigned long now = millis();
  for (uint8_t i = 0; i < NUM_BUTTONS; i++) {
    uint8_t raw = digitalRead(BUTTON_PINS[i]);
    if (raw != lastRawState[i]) {
      lastRawState[i] = raw;
      lastDebounceTime[i] = now;
    }
    // Accept the new state only after it has been stable for DEBOUNCE_MS.
    if (now - lastDebounceTime[i] >= DEBOUNCE_MS && raw != buttonState[i]) {
      buttonState[i] = raw;
      // INPUT_PULLUP: LOW = pressed.
      sendBtn(i + 1, raw == LOW);
    }
  }
}

// ---------------------------------------------------------------- pot

static void updatePot() {
  int raw = analogRead(POT_PIN);
  if (potSmoothed < 0) {
    potSmoothed = raw;
  } else {
    // Moving average: new = (old * (N-1) + raw) / N.
    potSmoothed = (potSmoothed * (POT_SMOOTHING - 1) + raw) / POT_SMOOTHING;
  }
  if (lastPotSent < 0 || abs(potSmoothed - lastPotSent) >= POT_DEADBAND) {
    lastPotSent = potSmoothed;
    sendPot(potSmoothed);
  }
}

// ---------------------------------------------------------------- main

void setup() {
  Serial.begin(BAUD_RATE);
  // Wait briefly for the USB serial link to come up (max 1 s, then go on
  // regardless so the board also works headless).
  unsigned long start = millis();
  while (!Serial && millis() - start < 1000) {
  }
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  initButtons();
  sendHello();
  sendPot(analogRead(POT_PIN));
  lastHeartbeat = millis();
}

void loop() {
  readSerial();
  updateButtons();
  updatePot();
  updateLed();
  if (millis() - lastHeartbeat >= HEARTBEAT_MS) {
    lastHeartbeat = millis();
    sendHeartbeat();
  }
}
