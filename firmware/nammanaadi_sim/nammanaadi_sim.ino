/* NammaNaadi band: BenchTwin simulation sketch (ESP32 DevKit V1, 8 parts).

   Only what the PS 2 demo needs, nothing for real-hardware power or radios:
     ESP32 DevKit V1    the band's brain
     GY-87 10-DOF       fall detection, steps, compass heading (MPU-6050 + HMC5883L)
     NEO-6M GPS         location, safe zone (Alzheimer's wandering)
     2 x 10k knobs      stand in for the MAX30102 pulse + SpO2 sensor (not in BenchTwin's catalog)
     DS18B20            skin temperature
     push button        SOS (hold 2 s) / "I am OK" (press during the fall countdown)
     active buzzer      fall countdown, SOS, wandering alarm

   Every 10 s it prints one reading for the NammaNaadi app (the browser bridge reads it):
     NN2,<boot>,<seq>,pulse,spo2,skinTemp,steps,lat,lon,homeDist,status;
   status: 0 ok, 1 outside safe zone, 2 fall + no response, 3 SOS button, 4 low SpO2,
           5 abnormal resting pulse, 6 high skin temperature; +10 = position from dead reckoning.
   The server turns these into family alerts (app, SMS gateway). On the real band the full sketch
   (../nammanaadi_esp32) also sends SMS and calls through the SIM800L.

   Serial commands (type in the Serial monitor): HOME = this position is home, ZONE <metres>, STATUS
*/
#include <Wire.h>
#include <TinyGPSPlus.h>
#include <MPU6050_light.h>
#include <OneWire.h>
#include <DallasTemperature.h>

// ---------------- 1. SETTINGS ----------------------
#define READING_SECONDS  10      // one reading every N seconds (real band: 60)
#define DEFAULT_RADIUS_M 200     // safe-zone radius around home; halved 10 pm - 6 am IST
#define STEP_K           0.35f   // Weinberg step-length constant
#define MAG_DECL_DEG     -1.5f   // Bengaluru magnetic declination
#define FEVER_SKIN_C     37.5f   // wrist skin reads 2-4 C below core

// ---------------- 2. PINS (ESP32 DevKit V1) --------
#define PIN_SDA     21   // GY-87 SDA
#define PIN_SCL     22   // GY-87 SCL
#define PIN_BUTTON  4    // button to GND (internal pull-up)
#define PIN_ONEWIRE 15   // DS18B20 DQ
#define PIN_BUZZER  25   // active buzzer +
#define GPS_RX      16   // NEO-6M TX goes here (Serial2)
#define GPS_TX      17   // not wired
#define PIN_POT_HR  34   // pulse knob wiper
#define PIN_POT_O2  35   // SpO2 knob wiper

HardwareSerial& gpsSerial = Serial2;
TinyGPSPlus gps;
MPU6050 mpu(Wire);
OneWire oneWire(PIN_ONEWIRE);
DallasTemperature tempSensor(&oneWire);

// ---------------- 3. STATE --------------------------
char bootId[8];
const char ALNUM[] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
uint32_t seqNo = 0;

int   hr = 0, spo2 = 0;
float tempC = 0;
bool  hasImu = false, hasMag = false, hasTemp = false;
uint32_t stepsTotal = 0, stepsSinceReading = 0;

float homeLat = 0, homeLon = 0;
int   radiusM = DEFAULT_RADIUS_M;
float anchorLat = 0, anchorLon = 0; bool hasAnchor = false;
float pdrN = 0, pdrE = 0, pdrDist = 0;
float estLat = 0, estLon = 0, posErrM = 0, homeDistM = 0;
char  posSrc = 'N';                       // G = GPS, P = dead reckoning, N = none yet
float headingDeg = 0;
bool  outsideZone = false;
int   exitCount = 0, enterCount = 0;

enum FallState { F_IDLE, F_FREEFALL, F_IMPACT, F_STILL, F_COUNTDOWN };
FallState fall = F_IDLE;
unsigned long fallT = 0, stillStart = 0;
float gRefX = 0, gRefY = 0, gRefZ = 1;

int   pendingEvent = 0;                   // sent once in the next reading, then cleared
unsigned long lastAlertMs[4] = {0, 0, 0, 0};
unsigned long lowO2Since = 0, badHrSince = 0;
unsigned long tImu = 0, tSec = 0, tReading = 0, btnDown = 0, buzzUntil = 0;
String cmd = "";

// ---------------- 4. HELPERS ------------------------
float distM(float la1, float lo1, float la2, float lo2) {   // equirectangular, fine < 50 km
  float x = (lo2 - lo1) * cos(radians((la1 + la2) / 2)) * 111320.0f;
  float y = (la2 - la1) * 110540.0f;
  return sqrt(x * x + y * y);
}

bool isNightIST() {
  if (!gps.time.isValid()) return false;
  int h = ((gps.time.hour() * 60 + gps.time.minute() + 330) / 60) % 24;
  return h >= 22 || h < 6;
}

bool alertAllowed(int i, unsigned long gapMs) {             // one alert of each kind per gap
  unsigned long now = millis();
  if (lastAlertMs[i] != 0 && now - lastAlertMs[i] < gapMs) return false;
  lastAlertMs[i] = now;
  return true;
}

void buzz(unsigned long ms) { buzzUntil = millis() + ms; digitalWrite(PIN_BUZZER, HIGH); }

// ---------------- 5. READINGS -----------------------
void takeReading() {
  int status = pendingEvent ? pendingEvent : (outsideZone ? 1 : 0);
  pendingEvent = 0;
  if (posSrc == 'P') status += 10;
  Serial.print("NN2,"); Serial.print(bootId); Serial.print(','); Serial.print(++seqNo); Serial.print(',');
  Serial.print(hr); Serial.print(','); Serial.print(spo2); Serial.print(',');
  Serial.print(hasTemp ? tempC : 0.0f, 2); Serial.print(','); Serial.print(stepsSinceReading); Serial.print(',');
  if (posSrc != 'N') {
    Serial.print(estLat, 6); Serial.print(','); Serial.print(estLon, 6); Serial.print(',');
    Serial.print(homeLat != 0 || homeLon != 0 ? (int)homeDistM : 0);
  } else Serial.print(",,");
  Serial.print(','); Serial.print(status); Serial.println(';');
  stepsSinceReading = 0;
}

void raise(int code, const char* text) {    // safety event: alarm now, send a reading now
  pendingEvent = code;
  Serial.print("[ALERT] "); Serial.println(text);
  buzz(code == 2 || code == 3 ? 3000 : 800);
  takeReading();
  tReading = millis();
}

// ---------------- 6. MOTION: steps, heading, fall ---
bool magRead(int16_t& x, int16_t& y, int16_t& z) {   // HMC5883L inside the GY-87
  Wire.beginTransmission(0x1E); Wire.write(0x03);
  if (Wire.endTransmission() != 0) return false;
  Wire.requestFrom(0x1E, 6); if (Wire.available() < 6) return false;
  x = Wire.read() << 8 | Wire.read(); z = Wire.read() << 8 | Wire.read(); y = Wire.read() << 8 | Wire.read();
  return true;
}

void magInit() {                              // open the MPU-6050 bypass so the HMC5883L is reachable
  Wire.beginTransmission(0x68); Wire.write(0x6A); Wire.write(0x00); Wire.endTransmission();
  Wire.beginTransmission(0x68); Wire.write(0x37); Wire.write(0x02); Wire.endTransmission();
  Wire.beginTransmission(0x1E); Wire.write(0x00); Wire.write(0x70); Wire.endTransmission();
  Wire.beginTransmission(0x1E); Wire.write(0x01); Wire.write(0x20); Wire.endTransmission();
  Wire.beginTransmission(0x1E); Wire.write(0x02); Wire.write(0x00);
  hasMag = Wire.endTransmission() == 0;
}

void updateHeading() {
  int16_t mx, my, mz;
  if (hasMag && magRead(mx, my, mz)) {
    float roll = radians(mpu.getAngleX()), pitch = radians(mpu.getAngleY());
    float xh = mx * cos(pitch) + mz * sin(pitch);
    float yh = mx * sin(roll) * sin(pitch) + my * cos(roll) - mz * sin(roll) * cos(pitch);
    float magH = degrees(atan2(yh, xh)) + MAG_DECL_DEG;
    if (magH < 0) magH += 360;
    float d = magH - headingDeg; if (d > 180) d -= 360; if (d < -180) d += 360;
    headingDeg += 0.02f * d;
  } else headingDeg = -mpu.getAngleZ();
  while (headingDeg < 0) headingDeg += 360;
  while (headingDeg >= 360) headingDeg -= 360;
}

bool stepHigh = false; unsigned long lastStep = 0; float aMax = 1, aMin = 1;

void onStep() {
  stepsTotal++; stepsSinceReading++;
  float L = constrain(STEP_K * pow((aMax - aMin) * 9.81f, 0.25f), 0.2f, 0.9f);   // Weinberg step length
  if (hasAnchor && posSrc != 'G') { pdrN += L * cos(radians(headingDeg)); pdrE += L * sin(radians(headingDeg)); pdrDist += L; }
  aMax = 1; aMin = 1;
}

void motionTick() {
  mpu.update();
  float ax = mpu.getAccX(), ay = mpu.getAccY(), az = mpu.getAccZ();
  float a = sqrt(ax * ax + ay * ay + az * az);
  unsigned long now = millis();
  if (a > aMax) aMax = a;
  if (a < aMin) aMin = a;
  if (!stepHigh && a > 1.15f && now - lastStep > 300) stepHigh = true;
  if (stepHigh && a < 1.0f) { stepHigh = false; if (now - lastStep < 2000 || lastStep == 0) onStep(); lastStep = now; }

  if (fall == F_IDLE) {
    gRefX += 0.05f * (ax - gRefX); gRefY += 0.05f * (ay - gRefY); gRefZ += 0.05f * (az - gRefZ);
    if (a < 0.5f) { fall = F_FREEFALL; fallT = now; }            // free fall
    else if (a > 3.0f) { fall = F_IMPACT; fallT = now; }         // slip: hard impact without free fall
  } else if (fall == F_FREEFALL) {
    if (a > 2.5f) { fall = F_IMPACT; fallT = now; }
    else if (now - fallT > 1000) fall = F_IDLE;
  } else if (fall == F_IMPACT) {
    if (now - fallT > 1500) { fall = F_STILL; stillStart = now; }
  } else if (fall == F_STILL) {
    if (fabs(a - 1.0f) > 0.35f) fall = F_IDLE;                   // moving again: not a fall
    else {
      float dot = (ax * gRefX + ay * gRefY + az * gRefZ) / (a * sqrt(gRefX * gRefX + gRefY * gRefY + gRefZ * gRefZ) + 0.001f);
      if ((dot < 0.707f && now - stillStart > 5000) || now - stillStart > 10000) {
        fall = F_COUNTDOWN; fallT = now;
        Serial.println("[FALL] detected: press the button within 30 s if OK");
      }
    }
  } else if (fall == F_COUNTDOWN) {
    digitalWrite(PIN_BUZZER, (now / 500) % 2 ? HIGH : LOW);        // beeping countdown
    if (now - fallT > 30000) { fall = F_IDLE; raise(2, "FALL - no response. Family alerted."); }
  }
  updateHeading();
}

// ---------------- 7. VITALS (knobs) ----------------
void vitalsTick() {                         // BenchTwin: knobs stand in for the MAX30102 (12-bit ADC)
  hr   = map(analogRead(PIN_POT_HR), 0, 4095, 40, 160);
  spo2 = map(analogRead(PIN_POT_O2), 0, 4095, 80, 100);
}

// ---------------- 8. POSITION + SAFE ZONE ---------
void positionTick() {
  bool fresh = gps.location.isValid() && gps.location.age() < 3000;
  if (fresh) {
    anchorLat = gps.location.lat(); anchorLon = gps.location.lng(); hasAnchor = true;
    pdrN = 0; pdrE = 0; pdrDist = 0; estLat = anchorLat; estLon = anchorLon; posErrM = 5; posSrc = 'G';
    if (homeLat == 0 && homeLon == 0) {
      homeLat = estLat; homeLon = estLon;
      Serial.print("[HOME] set to "); Serial.print(homeLat, 6); Serial.print(','); Serial.println(homeLon, 6);
    }
  } else if (hasAnchor) {                   // GPS lost: last fix + steps x step length x heading
    estLat = anchorLat + pdrN / 110540.0f;
    estLon = anchorLon + pdrE / (111320.0f * cos(radians(anchorLat)));
    posErrM = 5 + 0.05f * pdrDist; posSrc = 'P';
  }
  if (posSrc == 'N' || (homeLat == 0 && homeLon == 0)) return;
  homeDistM = distM(homeLat, homeLon, estLat, estLon);
  float r = isNightIST() ? radiusM / 2.0f : radiusM;
  if (!outsideZone) {
    exitCount = homeDistM > r ? exitCount + 1 : 0;
    if (exitCount >= 3) {
      outsideZone = true;
      raise(1, isNightIST() ? "LEFT HOME AT NIGHT - may be wandering." : "Left the safe zone - may be wandering.");
    }
  } else {
    enterCount = homeDistM < 0.8f * r ? enterCount + 1 : 0;
    if (enterCount >= 10) { outsideZone = false; Serial.println("[ZONE] back inside the safe zone"); }
  }
}

// ---------------- 9. LOCAL SAFETY THRESHOLDS ------
void safetyTick() {
  unsigned long now = millis();
  bool resting = now - lastStep > 60000UL;
  if (spo2 && spo2 < 90) { if (!lowO2Since) lowO2Since = now; } else lowO2Since = 0;
  if (lowO2Since && now - lowO2Since > 120000UL && alertAllowed(0, 1800000UL)) raise(4, "LOW OXYGEN for 2 min.");
  if (hr && resting && (hr > 120 || hr < 45)) { if (!badHrSince) badHrSince = now; } else badHrSince = 0;
  if (badHrSince && now - badHrSince > 120000UL && alertAllowed(1, 1800000UL)) raise(5, "ABNORMAL RESTING PULSE for 2 min.");
  if (hasTemp && tempC >= FEVER_SKIN_C && alertAllowed(2, 21600000UL)) raise(6, "HIGH SKIN TEMPERATURE - check for fever.");
}

// ---------------- 10. BUTTON + SERIAL COMMANDS ----
void buttonTick() {
  bool down = digitalRead(PIN_BUTTON) == LOW;
  if (down && !btnDown) btnDown = millis();
  if (!down && btnDown) {
    unsigned long held = millis() - btnDown; btnDown = 0;
    if (held > 50 && held < 2000 && fall == F_COUNTDOWN) {
      fall = F_IDLE; digitalWrite(PIN_BUZZER, LOW); Serial.println("[FALL] cancelled: wearer is OK");
    }
  }
  if (down && btnDown && millis() - btnDown > 2000) { btnDown = 0; raise(3, "SOS BUTTON PRESSED - needs help."); }
}

void printStatus() {
  Serial.print("[STATUS] boot "); Serial.print(bootId); Serial.print(" HR "); Serial.print(hr);
  Serial.print(" SpO2 "); Serial.print(spo2); Serial.print(" temp "); Serial.print(tempC, 1);
  Serial.print(" steps "); Serial.print(stepsTotal); Serial.print(" pos "); Serial.print(posSrc);
  Serial.print(" home "); Serial.print((int)homeDistM); Serial.print(" m of "); Serial.print(radiusM);
  Serial.println(outsideZone ? " OUTSIDE" : " inside");
}

void commandTick() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r') { if (cmd.length() < 32) cmd += c; continue; }
    cmd.trim(); cmd.toUpperCase();
    if (cmd == "HOME" && posSrc != 'N') { homeLat = estLat; homeLon = estLon; outsideZone = false; Serial.println("[HOME] set here"); }
    else if (cmd.startsWith("ZONE ")) { int m = cmd.substring(5).toInt(); if (m >= 50 && m <= 5000) radiusM = m; printStatus(); }
    else if (cmd == "STATUS") printStatus();
    cmd = "";
  }
}

// ---------------- 11. SETUP / LOOP ---------------
void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT);
  Serial.begin(115200);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  randomSeed(micros() ^ (analogRead(PIN_POT_HR) << 8) ^ analogRead(PIN_POT_O2));
  for (int i = 0; i < 6; i++) bootId[i] = ALNUM[random(36)];
  bootId[6] = 0;

  hasImu = mpu.begin(1, 2) == 0;            // gyro +/-500 dps, accel +/-8 g
  if (hasImu) { mpu.calcOffsets(); magInit(); }
  tempSensor.begin(); tempSensor.setWaitForConversion(false);
  hasTemp = tempSensor.getDeviceCount() > 0;
  if (hasTemp) tempSensor.requestTemperatures();

  Serial.print("NammaNaadi sim boot "); Serial.print(bootId);
  Serial.print(" IMU "); Serial.print(hasImu); Serial.print(" MAG "); Serial.print(hasMag);
  Serial.print(" TEMP "); Serial.println(hasTemp);
  buzz(100);
}

void loop() {
  unsigned long now = millis();
  while (gpsSerial.available()) gps.encode(gpsSerial.read());
  commandTick();
  buttonTick();
  vitalsTick();
  if (hasImu && now - tImu >= 20) { tImu = now; motionTick(); }          // 50 Hz motion
  if (fall != F_COUNTDOWN && buzzUntil && now > buzzUntil) { buzzUntil = 0; digitalWrite(PIN_BUZZER, LOW); }

  if (now - tSec >= 1000) {                                                // 1 Hz
    tSec = now;
    if (hasTemp) {
      float t = tempSensor.getTempCByIndex(0);
      if (t > -100) tempC = t;                                             // -127 = sensor not answering
      tempSensor.requestTemperatures();
    }
    positionTick();
    safetyTick();
  }
  if (now - tReading >= (unsigned long)READING_SECONDS * 1000UL) { tReading = now; takeReading(); }
}
