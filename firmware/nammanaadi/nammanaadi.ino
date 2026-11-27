// =====================================================================
//  NammaNaadi MVP firmware - Arduino Uno R3
//  Elderly early-warning wearable: vitals, fall SOS, dementia wandering
//  (geofence + GPS to guardians), offline dead reckoning, cloud upload.
//
//  Edge = deterministic signal processing + safety thresholds only.
//  All learning / baseline / anomaly detection runs in the cloud.
//
//  Libraries (all available in BenchTwin and Arduino Library Manager):
//    MPU6050_light, TinyGPSPlus, AltSoftSerial, DallasTemperature,
//    OneWire, U8g2 (U8x8 text mode), SoftwareSerial, Wire, EEPROM
//  Real hardware only (SIM_BENCH 0): SparkFun MAX3010x library
// =====================================================================

// ---------------- 1. BUILD SWITCHES ----------------
#define SIM_BENCH 1        // 1 = BenchTwin (knobs emulate pulse/SpO2)
                           // 0 = real breadboard with MAX30102
#define UPLOAD_MIN 15      // cloud upload period, minutes (demo: 1)
#define BRIDGE_SECONDS 10  // Serial NNDATA line period for the BenchTwin / USB bridge (0 = off)

// ---------------- 2. USER SETTINGS -----------------
#define DEVICE_NAME   "Appa"                 // shown in SMS to family
#define PAIR_PIN      "4321"                 // SMS "PAIR 4321" sets guardian 1
#define APN           "airtelgprs.com"       // BSNL: "bsnlnet"  Vi: "www"
#define CLOUD_URL     "http://api.thingspeak.com/update"   // or your NammaNaadi server: "http://<server>/api/update"
#define TS_WRITE_KEY  "XXXXXXXXXXXXXXXX"     // ThingSpeak Write API key, or the device key from the NammaNaadi app
#define DEFAULT_RADIUS_M 200                 // safe-zone radius around home
#define STEP_K        0.35f                  // Weinberg step-length constant
#define MAG_DECL_DEG  -1.5f                  // Bengaluru magnetic declination (verify at NOAA)
#define FEVER_SKIN_C  37.5f                  // wrist SKIN reads 2-4 C below core: tune per person; cloud uses personal baseline

// ---------------- 3. PINS --------------------------
#define PIN_BUTTON  2    // SOS / "I am OK" button to GND
#define PIN_ONEWIRE 3    // DS18B20 data (4.7k pull-up)
#define PIN_BUZZER  4    // active buzzer
#define PIN_VIBRO   5    // NPN base (1k) for coin vibration motor
#define PIN_GSM_RX  6    // Uno RX  <- SIM800L TXD
#define PIN_GSM_TX  7    // Uno TX  -> SIM800L RXD (through 10k/20k divider)
                         // GPS uses AltSoftSerial: fixed pins RX 8 <- GPS TX, TX 9
#define PIN_LED     13
#define PIN_POT_HR  A0   // SIM_BENCH only: pulse knob
#define PIN_POT_O2  A1   // SIM_BENCH only: SpO2 knob
#define PIN_BATT    A2   // real HW only: battery via 100k/100k divider

// Message strings: flash memory on a real Uno (saves RAM), plain strings in BenchTwin
#if SIM_BENCH
  #define FSTR const char*
  #define FS(s) s
#else
  #define FSTR FSTR
  #define FS(s) F(s)
#endif

#include <Wire.h>
#include <EEPROM.h>
#include <SoftwareSerial.h>
#include <AltSoftSerial.h>
#include <TinyGPSPlus.h>
#include <MPU6050_light.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <U8g2lib.h>
#if !SIM_BENCH
#include <MAX30105.h>
#include <heartRate.h>
MAX30105 ppg;
#endif

SoftwareSerial gsm(PIN_GSM_RX, PIN_GSM_TX);
AltSoftSerial  gpsSerial;
TinyGPSPlus    gps;
MPU6050        mpu(Wire);
OneWire        oneWire(PIN_ONEWIRE);
DallasTemperature tempSensor(&oneWire);
U8X8_SSD1306_128X64_NONAME_HW_I2C oled(U8X8_PIN_NONE);

// ---------------- 4. PERSISTENT CONFIG (EEPROM) -----
struct Config {
  uint16_t magic;
  char g1[16];          // guardian 1 phone, e.g. +9198XXXXXXXX
  char g2[16];          // guardian 2 phone (optional)
  float homeLat, homeLon;
  uint16_t radiusM;
  float stepK;
};
Config cfg;
const uint16_t CFG_MAGIC = 0x4E4E;   // "NN"
const int CFG_ADDR = 0;
// Offline queue: 20-byte records in EEPROM after the config
struct Rec { uint32_t when; uint8_t hr, spo2; int16_t temp100; uint16_t steps; float lat, lon; uint16_t flags; uint16_t seq; };
const int Q_START = 64, Q_SLOTS = (1024 - 64) / sizeof(Rec);
uint8_t qHead = 0, qCount = 0;

// ---------------- 5. LIVE STATE ---------------------
uint8_t  hr = 0, spo2 = 0;
float    tempC = 0;
uint16_t stepsTotal = 0, stepsWindow = 0, bridgeSteps = 0, bridgeSeq = 0, gsmSeq = 0;
// Boot id: random at power-on. With a sequence number it makes every reading unique, so the server
// can ignore a reading that is sent twice. Serial bridge lines use <boot>S, SIM800L uploads <boot>G.
char bootId[8];
const char ALNUM[] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
bool     hasMag = false, hasImu = false, hasTemp = false;

// Position: GPS anchor + pedestrian dead reckoning (PDR) offset
float anchorLat = 0, anchorLon = 0; bool hasAnchor = false;
float pdrN = 0, pdrE = 0, pdrDist = 0;
float estLat = 0, estLon = 0, posErrM = 0, homeDistM = 0;
char  posSrc = 'N';            // G = GPS, P = dead reckoning, N = none
float headingDeg = 0;

// Alerts
enum FallState : uint8_t { F_IDLE, F_FREEFALL, F_IMPACT, F_STILL, F_COUNTDOWN };
FallState fall = F_IDLE;
unsigned long fallT = 0, stillStart = 0;
float gRefX = 0, gRefY = 0, gRefZ = 1;   // gravity direction before a fall
bool  outsideZone = false, tracking = false;
uint8_t exitCount = 0, enterCount = 0;
uint16_t statusCode = 0;                 // field8 in the cloud
unsigned long lastAlertMs[6] = {0};      // rate limit per alert type
unsigned long lowO2Since = 0, badHrSince = 0;

// Calls (non-blocking)
uint8_t callStage = 0; unsigned long callT = 0;

// Timers
unsigned long tImu = 0, tSec = 0, tUpload = 0, tTrack = 0, btnDown = 0, tFlush = 0;

// ---------------- 6. SMALL HELPERS ------------------
void beep(uint16_t ms) { digitalWrite(PIN_BUZZER, HIGH); digitalWrite(PIN_VIBRO, HIGH); delay(ms); digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW); }

float distM(float la1, float lo1, float la2, float lo2) {   // equirectangular, fine < 50 km
  float x = (lo2 - lo1) * cos(radians((la1 + la2) / 2)) * 111320.0f;
  float y = (la2 - la1) * 110540.0f;
  return sqrt(x * x + y * y);
}

bool sameNumber(const char* a, const char* b) {             // compare last 10 digits
  int la = strlen(a), lb = strlen(b);
  if (la < 10 || lb < 10) return false;
  return strcmp(a + la - 10, b + lb - 10) == 0;
}

void saveCfg() { EEPROM.put(CFG_ADDR, cfg); }

void loadCfg() {
  EEPROM.get(CFG_ADDR, cfg);
  if (cfg.magic != CFG_MAGIC) {
    memset(&cfg, 0, sizeof(cfg));
    cfg.magic = CFG_MAGIC; cfg.radiusM = DEFAULT_RADIUS_M; cfg.stepK = STEP_K;
    saveCfg();
  }
}

// ---------------- 7. GSM (SIM800L) ------------------
// Feed GPS while waiting so position never goes stale.
void pumpGps() { while (gpsSerial.available()) gps.encode(gpsSerial.read()); }

bool gsmWait(const char* token, unsigned long ms) {
  char win[24]; uint8_t n = 0; win[0] = 0;
  uint8_t tl = strlen(token);
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    pumpGps();
    while (gsm.available()) {
      char c = gsm.read();
      if (n < sizeof(win) - 1) { win[n++] = c; } else { memmove(win, win + 1, n - 1); win[n - 1] = c; }
      win[n] = 0;
      if (n >= tl && strcmp(win + n - tl, token) == 0) return true;
    }
  }
  return false;
}

bool gsmCmd(FSTR cmd, const char* expect = "OK", unsigned long ms = 2000) {
  gsm.print(cmd); gsm.print('\r');
  return gsmWait(expect, ms);
}

void mapLink() {
  gsm.print(F("https://maps.google.com/?q="));
  gsm.print(estLat, 6); gsm.print(','); gsm.print(estLon, 6);
}

// body: 0 = status, otherwise alert text in flash
void sendSms(const char* num, FSTR head) {
  if (!num[0]) return;
  Serial.print(F("[SMS] ")); Serial.print(num); Serial.print(F(": ")); Serial.println(head);
  gsm.print(F("AT+CMGS=\"")); gsm.print(num); gsm.print(F("\"\r"));
  if (!gsmWait(">", 3000)) { Serial.println(F("[SMS] no prompt")); return; }
  gsm.print(F("NammaNaadi: ")); gsm.print(F(DEVICE_NAME)); gsm.print(' ');
  gsm.println(head);
  gsm.print(F("HR ")); gsm.print(hr); gsm.print(F(" SpO2 ")); gsm.print(spo2);
  gsm.print(F("% T ")); gsm.print(tempC, 1); gsm.println('C');
  if (posSrc == 'N') gsm.println(F("Location: no fix yet"));
  else {
    gsm.print(posSrc == 'G' ? F("GPS ") : F("Estimated (no GPS) +/-")); if (posSrc == 'P') { gsm.print((int)posErrM); gsm.print(F("m ")); }
    gsm.print((int)homeDistM); gsm.println(F("m from home"));
    mapLink(); gsm.println();
  }
  gsm.write(26);                       // Ctrl+Z sends
  gsmWait("OK", 10000);
}

void smsGuardians(FSTR head) { sendSms(cfg.g1, head); sendSms(cfg.g2, head); }

bool alertAllowed(uint8_t type, unsigned long gapMs) {   // rate limit
  if (lastAlertMs[type] && millis() - lastAlertMs[type] < gapMs) return false;
  lastAlertMs[type] = millis(); return true;
}

void startCalls() { callStage = 1; callT = 0; }

void runCalls() {                     // ring guardian 1 then 2, 25 s each
  if (!callStage) return;
  const char* num = callStage == 1 ? cfg.g1 : cfg.g2;
  if (callT == 0) {
    if (!num[0]) { callStage = callStage == 1 ? 2 : 0; return; }
    Serial.print(F("[CALL] ")); Serial.println(num);
    gsm.print(F("ATD")); gsm.print(num); gsm.print(F(";\r")); callT = millis();
  } else if (millis() - callT > 25000) {
    gsm.print(F("ATH\r")); callT = 0; callStage = callStage == 1 ? 2 : 0;
  }
}

void sos(FSTR why, uint16_t code) {
  statusCode = code;
  Serial.print(F("[SOS] ")); Serial.println(why);
  oled.clearLine(7); oled.drawString(0, 7, "SOS SENT");
  smsGuardians(why);
  startCalls();
  tracking = true; tTrack = millis();
}

// ---- incoming SMS commands (only from guardians) ----
char lineBuf[72]; uint8_t lineLen = 0;
char smsFrom[16]; bool expectBody = false;

void handleCommand(char* body) {
  for (char* p = body; *p; p++) *p = toupper(*p);
  bool isG1 = sameNumber(smsFrom, cfg.g1), isG2 = sameNumber(smsFrom, cfg.g2);
  if (!cfg.g1[0] && strncmp(body, "PAIR " PAIR_PIN, 9) == 0) {
    strncpy(cfg.g1, smsFrom, 15); saveCfg(); sendSms(cfg.g1, FS("paired. You are guardian 1.")); return;
  }
  if (!isG1 && !isG2) { Serial.println(F("[SMS] ignored: unknown sender")); return; }
  if (!strcmp(body, "WHERE"))            sendSms(smsFrom, FS("location:"));
  else if (!strcmp(body, "STATUS"))      sendSms(smsFrom, FS("status:"));
  else if (!strcmp(body, "HOME")) {
    if (posSrc == 'N') { sendSms(smsFrom, FS("no location yet, try outdoors")); return; }
    cfg.homeLat = estLat; cfg.homeLon = estLon; saveCfg(); sendSms(smsFrom, FS("home set here."));
  }
  else if (!strncmp(body, "ZONE ", 5))   { cfg.radiusM = constrain(atoi(body + 5), 50, 5000); saveCfg(); sendSms(smsFrom, FS("safe zone radius updated.")); }
  else if (!strcmp(body, "TRACK ON"))    { tracking = true;  tTrack = 0; }
  else if (!strcmp(body, "TRACK OFF"))   { tracking = false; }
  else if (!strcmp(body, "OK"))          { fall = F_IDLE; callStage = 0; gsm.print(F("ATH\r")); tracking = outsideZone; statusCode = 0; }
  else if (!strncmp(body, "G2 ", 3) && isG1) { strncpy(cfg.g2, body + 3, 15); cfg.g2[15] = 0; saveCfg(); sendSms(smsFrom, FS("guardian 2 saved.")); }
  else if (!strncmp(body, "K ", 2) && isG1)  { cfg.stepK = atof(body + 2); saveCfg(); }
}

void readGsmLines() {
  while (gsm.available()) {
    char c = gsm.read();
    if (c == '\r') continue;
    if (c != '\n' && lineLen < sizeof(lineBuf) - 1) { lineBuf[lineLen++] = c; continue; }
    lineBuf[lineLen] = 0;
    if (lineLen) {
      if (expectBody) { expectBody = false; handleCommand(lineBuf); }
      else if (!strncmp(lineBuf, "+CMT:", 5)) {          // +CMT: "+9198...","",...
        char* a = strchr(lineBuf, '"'); char* b = a ? strchr(a + 1, '"') : 0;
        if (a && b && b - a - 1 < 16) { memcpy(smsFrom, a + 1, b - a - 1); smsFrom[b - a - 1] = 0; expectBody = true; }
      }
    }
    lineLen = 0;
  }
}

// ---------------- 8. CLOUD UPLOAD (ThingSpeak over GPRS) ----
uint32_t packTime() {   // minutes since 2026-01-01 UTC style packing; 0 = unknown
  if (!gps.date.isValid() || gps.date.year() < 2026) return 0;
  return ((((uint32_t)(gps.date.year() - 2026) * 13 + gps.date.month()) * 32 + gps.date.day()) * 24 + gps.time.hour()) * 60 + gps.time.minute();
}

void printTime(uint32_t t) {   // ThingSpeak created_at=YYYY-MM-DDTHH:MM:00Z
  uint8_t mi = t % 60; t /= 60; uint8_t hh = t % 24; t /= 24; uint8_t dd = t % 32; t /= 32; uint8_t mo = t % 13; t /= 13;
  gsm.print(F("&created_at=")); gsm.print(2026 + t); gsm.print('-');
  if (mo < 10) gsm.print('0'); gsm.print(mo); gsm.print('-'); if (dd < 10) gsm.print('0'); gsm.print(dd);
  gsm.print('T'); if (hh < 10) gsm.print('0'); gsm.print(hh); gsm.print(':'); if (mi < 10) gsm.print('0'); gsm.print(mi); gsm.print(F(":00Z"));
}

bool httpSend(const Rec& r) {
  gsmCmd(FS("AT+HTTPTERM"), "OK", 1000);
  if (!gsmCmd(FS("AT+HTTPINIT"))) return false;
  gsmCmd(FS("AT+HTTPPARA=\"CID\",1"));
  gsm.print(F("AT+HTTPPARA=\"URL\",\"" CLOUD_URL "?api_key=" TS_WRITE_KEY));
  gsm.print(F("&field1=")); gsm.print(r.hr);
  gsm.print(F("&field2=")); gsm.print(r.spo2);
  gsm.print(F("&field3=")); gsm.print(r.temp100 / 100.0f, 2);
  gsm.print(F("&field4=")); gsm.print(r.steps);
  if (r.lat != 0) { gsm.print(F("&field5=")); gsm.print(r.lat, 6); gsm.print(F("&field6=")); gsm.print(r.lon, 6); }
  gsm.print(F("&field7=")); gsm.print((int)homeDistM);
  gsm.print(F("&field8=")); gsm.print(r.flags);
  if (r.when) printTime(r.when);
  gsm.print(F("&via=gsm&boot=")); gsm.print(bootId); gsm.print('G'); gsm.print(F("&seq=")); gsm.print(r.seq);
  gsm.print(F("\"\r"));
  gsmWait("OK", 2000);
  bool ok = gsmCmd(F("AT+HTTPACTION=0"), ",200,", 20000);
  gsmCmd(FS("AT+HTTPTERM"), "OK", 1000);
  return ok;
}

void queuePush(const Rec& r) {
  uint8_t slot = (qHead + qCount) % Q_SLOTS;
  EEPROM.put(Q_START + slot * sizeof(Rec), r);
  if (qCount < Q_SLOTS) qCount++;
  else { qHead = (qHead + 1) % Q_SLOTS; Serial.println(F("[QUEUE] full: oldest reading dropped (Uno EEPROM holds 48; the ESP32 build holds 2,000)")); }
}

void uploadNow() {
  Rec r = { packTime(), hr, spo2, (int16_t)(tempC * 100), stepsWindow,
            posSrc == 'N' ? 0 : estLat, posSrc == 'N' ? 0 : estLon,
            (uint16_t)(statusCode + (posSrc == 'P' ? 10 : 0)), ++gsmSeq };
  stepsWindow = 0;
  gsmCmd(FS("AT+SAPBR=3,1,\"Contype\",\"GPRS\""));
  gsm.print(F("AT+SAPBR=3,1,\"APN\",\"" APN "\"\r")); gsmWait("OK", 2000);
  gsmCmd(FS("AT+SAPBR=1,1"), "OK", 10000);          // errors if already open: harmless
  if (!httpSend(r)) { queuePush(r); Serial.print(F("[CLOUD] offline, queued ")); Serial.println(qCount); return; }
  Serial.println(F("[CLOUD] sent"));
  if (qCount) tFlush = millis() + 16000;            // ThingSpeak free tier: 1 update / 15 s
}

void flushTick() {                                  // send one queued record at a time, never blocks long
  if (!qCount || !tFlush || (long)(millis() - tFlush) < 0) return;
  Rec old; EEPROM.get(Q_START + qHead * sizeof(Rec), old);
  if (httpSend(old)) { qHead = (qHead + 1) % Q_SLOTS; qCount--; tFlush = qCount ? millis() + 16000 : 0; }
  else tFlush = 0;                                  // still offline: retry after next upload
}

// ---------------- 9. MOTION: steps, heading, fall ----------
bool magRead(int16_t& x, int16_t& y, int16_t& z) {   // HMC5883L inside GY-87
  Wire.beginTransmission(0x1E); Wire.write(0x03);
  if (Wire.endTransmission() != 0) return false;
  Wire.requestFrom(0x1E, 6); if (Wire.available() < 6) return false;
  x = Wire.read() << 8 | Wire.read(); z = Wire.read() << 8 | Wire.read(); y = Wire.read() << 8 | Wire.read();
  return true;
}

void magInit() {
  Wire.beginTransmission(0x68); Wire.write(0x6A); Wire.write(0x00); Wire.endTransmission(); // I2C master off
  Wire.beginTransmission(0x68); Wire.write(0x37); Wire.write(0x02); Wire.endTransmission(); // bypass on
  Wire.beginTransmission(0x1E); Wire.write(0x00); Wire.write(0x70); Wire.endTransmission(); // 8 avg, 15 Hz
  Wire.beginTransmission(0x1E); Wire.write(0x01); Wire.write(0x20); Wire.endTransmission(); // +/-1.3 Ga
  Wire.beginTransmission(0x1E); Wire.write(0x02); Wire.write(0x00);
  hasMag = Wire.endTransmission() == 0;                                                     // continuous
}

void updateHeading() {
  float yawGyro = -mpu.getAngleZ();                          // fallback: gyro-only
  int16_t mx, my, mz;
  if (hasMag && magRead(mx, my, mz)) {
    float roll = radians(mpu.getAngleX()), pitch = radians(mpu.getAngleY());
    float xh = mx * cos(pitch) + mz * sin(pitch);
    float yh = mx * sin(roll) * sin(pitch) + my * cos(roll) - mz * sin(roll) * cos(pitch);
    float magH = degrees(atan2(yh, xh)) + MAG_DECL_DEG;
    if (magH < 0) magH += 360;
    // complementary filter: gyro for smoothness, magnetometer for no drift
    float d = magH - headingDeg; if (d > 180) d -= 360; if (d < -180) d += 360;
    headingDeg += 0.02f * d;
  } else headingDeg = yawGyro;
  while (headingDeg < 0) headingDeg += 360; while (headingDeg >= 360) headingDeg -= 360;
}

// step detector state
bool stepHigh = false; unsigned long lastStep = 0; float aMax = 1, aMin = 1;

void onStep() {
  stepsTotal++; stepsWindow++; bridgeSteps++;
  float L = cfg.stepK * pow((aMax - aMin) * 9.81f, 0.25f);   // Weinberg model
  L = constrain(L, 0.2f, 0.9f);
  if (hasAnchor && posSrc != 'G') {                          // dead reckoning only when GPS is lost
    pdrN += L * cos(radians(headingDeg)); pdrE += L * sin(radians(headingDeg)); pdrDist += L;
  }
  aMax = aMin = 1;
}

void motionTick() {
  mpu.update();
  float ax = mpu.getAccX(), ay = mpu.getAccY(), az = mpu.getAccZ();
  float a = sqrt(ax * ax + ay * ay + az * az);               // in g
  unsigned long now = millis();

  // --- steps ---
  aMax = max(aMax, a); aMin = min(aMin, a);
  if (!stepHigh && a > 1.15f && now - lastStep > 300) { stepHigh = true; }
  if (stepHigh && a < 1.0f) { stepHigh = false; if (now - lastStep < 2000 || lastStep == 0) onStep(); lastStep = now; }

  // --- fall finite state machine ---
  switch (fall) {
    case F_IDLE:
      gRefX += 0.05f * (ax - gRefX); gRefY += 0.05f * (ay - gRefY); gRefZ += 0.05f * (az - gRefZ);
      if (a < 0.5f) { fall = F_FREEFALL; fallT = now; }
      else if (a > 3.0f) { fall = F_IMPACT; fallT = now; }           // slip falls without free fall
      break;
    case F_FREEFALL:
      if (a > 2.5f) { fall = F_IMPACT; fallT = now; }
      else if (now - fallT > 1000) fall = F_IDLE;
      break;
    case F_IMPACT:
      if (now - fallT > 1500) { fall = F_STILL; stillStart = now; }
      break;
    case F_STILL: {
      if (fabs(a - 1.0f) > 0.35f) { fall = F_IDLE; break; }            // moving again: got up
      float dot = (ax * gRefX + ay * gRefY + az * gRefZ) / (a * sqrt(gRefX * gRefX + gRefY * gRefY + gRefZ * gRefZ) + 0.001f);
      bool tilted = dot < 0.707f;                                      // posture changed > 45 deg
      if ((tilted && now - stillStart > 5000) || now - stillStart > 10000) {
        fall = F_COUNTDOWN; fallT = now;
        Serial.println(F("[FALL] detected, 30 s to cancel"));
        oled.clearLine(7); oled.drawString(0, 7, "FALL? press=OK");
      }
      break;
    }
    case F_COUNTDOWN:
      if ((now / 500) % 2) { digitalWrite(PIN_BUZZER, HIGH); digitalWrite(PIN_VIBRO, HIGH); }
      else { digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW); }
      if (now - fallT > 30000) {
        digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW);
        fall = F_IDLE; sos(FS("FALL DETECTED - no response. Please call / go now."), 2);
      }
      break;
  }
  updateHeading();
}

// ---------------- 10. VITALS ------------------------
#if !SIM_BENCH
float dcR = 0, dcIR = 0, acR = 0, acIR = 0; unsigned long lastBeat = 0; float hrAvg = 0;
void vitalsTick() {
  uint32_t ir = ppg.getIR(), red = ppg.getRed();
  if (ir < 50000) { hr = 0; spo2 = 0; return; }                 // no wrist contact
  if (checkForBeat(ir)) {
    unsigned long d = millis() - lastBeat; lastBeat = millis();
    if (d > 300 && d < 1500) { hrAvg = hrAvg ? 0.8f * hrAvg + 0.2f * (60000.0f / d) : 60000.0f / d; hr = hrAvg; }
  }
  dcR += 0.02f * (red - dcR); dcIR += 0.02f * (ir - dcIR);
  acR += 0.02f * (fabs(red - dcR) - acR); acIR += 0.02f * (fabs(ir - dcIR) - acIR);
  if (dcR > 0 && acIR > 0) {
    float R = (acR / dcR) / (acIR / dcIR);
    spo2 = constrain(110.0f - 25.0f * R, 70, 100);              // empirical, calibrate vs clinical oximeter
  }
}
#else
void vitalsTick() {                                            // BenchTwin: knobs stand in for the PPG sensor
  hr   = map(analogRead(PIN_POT_HR), 0, 1023, 40, 160);
  spo2 = map(analogRead(PIN_POT_O2), 0, 1023, 80, 100);
}
#endif

// ---------------- 11. POSITION + GEOFENCE ---------------
bool isNightIST() {
  if (!gps.time.isValid()) return false;
  int h = (gps.time.hour() * 60 + gps.time.minute() + 330) / 60 % 24;   // UTC + 5:30
  return h >= 22 || h < 6;
}

void positionTick() {
  bool fresh = gps.location.isValid() && gps.location.age() < 3000 && gps.hdop.isValid() && gps.hdop.hdop() < 5.0;
  if (fresh) {
    anchorLat = gps.location.lat(); anchorLon = gps.location.lng(); hasAnchor = true;
    pdrN = pdrE = pdrDist = 0; estLat = anchorLat; estLon = anchorLon; posErrM = 5; posSrc = 'G';
    if (cfg.homeLat == 0 && cfg.homeLon == 0) { cfg.homeLat = estLat; cfg.homeLon = estLon; saveCfg(); }  // first fix = home
  } else if (hasAnchor) {
    estLat = anchorLat + pdrN / 110540.0f;
    estLon = anchorLon + pdrE / (111320.0f * cos(radians(anchorLat)));
    posErrM = 5 + 0.05f * pdrDist; posSrc = 'P';
  }
  if (posSrc == 'N' || (cfg.homeLat == 0 && cfg.homeLon == 0)) return;

  homeDistM = distM(cfg.homeLat, cfg.homeLon, estLat, estLon);
  float r = isNightIST() ? cfg.radiusM / 2.0f : cfg.radiusM;   // stricter at night (sundowning)
  if (!outsideZone) {
    exitCount = homeDistM > r ? exitCount + 1 : 0;
    if (exitCount >= 3) {
      outsideZone = true; tracking = true; tTrack = millis(); statusCode = 1;
      smsGuardians(isNightIST() ? FS("LEFT HOME AT NIGHT - may be wandering.") : FS("left the safe zone - may be wandering."));
    }
  } else {
    enterCount = homeDistM < 0.8f * r ? enterCount + 1 : 0;
    if (enterCount >= 10) { outsideZone = false; tracking = false; statusCode = 0; smsGuardians(FS("is back inside the safe zone.")); }
  }
}

// ---------------- 12. LOCAL SAFETY THRESHOLDS -----------
void safetyTick() {                                    // deterministic rules, not AI
  unsigned long now = millis();
  bool resting = now - lastStep > 60000UL;
  if (spo2 && spo2 < 90) { if (!lowO2Since) lowO2Since = now; } else lowO2Since = 0;
  if (lowO2Since && now - lowO2Since > 120000UL && alertAllowed(0, 1800000UL)) { statusCode = 4; smsGuardians(FS("LOW OXYGEN for 2 min.")); }
  if (hr && resting && (hr > 120 || hr < 45)) { if (!badHrSince) badHrSince = now; } else badHrSince = 0;
  if (badHrSince && now - badHrSince > 120000UL && alertAllowed(1, 1800000UL)) { statusCode = 5; smsGuardians(FS("ABNORMAL RESTING PULSE for 2 min.")); }
  if (hasTemp && tempC >= FEVER_SKIN_C && alertAllowed(2, 21600000UL)) { statusCode = 6; smsGuardians(FS("HIGH SKIN TEMPERATURE - check for fever.")); }
}

// ---------------- 13. BUTTON ----------------------------
void buttonTick() {
  bool down = digitalRead(PIN_BUTTON) == LOW;
  if (down && !btnDown) btnDown = millis();
  if (!down && btnDown) {
    unsigned long held = millis() - btnDown; btnDown = 0;
    if (held > 50 && held < 2000 && fall == F_COUNTDOWN) {            // short press = "I am OK"
      fall = F_IDLE; digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW);
      oled.clearLine(7); oled.drawString(0, 7, "OK - cancelled"); Serial.println(F("[FALL] cancelled"));
    }
  }
  if (down && btnDown && millis() - btnDown > 2000) {                // hold 2 s = SOS
    btnDown = 0; beep(300); sos(FS("SOS BUTTON PRESSED - needs help."), 3);
  }
}

// ---------------- 14. DISPLAY ---------------------------
void drawScreen() {
  char b[17];
  snprintf(b, sizeof(b), "NammaNaadi   %c", posSrc); oled.drawString(0, 0, b);
  snprintf(b, sizeof(b), "HR %3u", hr);              oled.draw2x2String(0, 2, b);
  snprintf(b, sizeof(b), "SpO2 %3u%% ", spo2);         oled.drawString(0, 4, b);
  char tb[8]; dtostrf(tempC, 4, 1, tb); snprintf(b, sizeof(b), "Temp      %s", tb); oled.drawString(0, 5, b);
  snprintf(b, sizeof(b), "Steps %-6u", stepsTotal);  oled.drawString(0, 6, b);
  if (fall != F_COUNTDOWN && !callStage) {
    if (posSrc == 'N') oled.drawString(0, 7, "Waiting for GPS ");
    else { snprintf(b, sizeof(b), "Home %4dm %s", (int)homeDistM, outsideZone ? "OUT" : "ok "); oled.drawString(0, 7, b); }
  }
}

// ---------------- 15. SETUP / LOOP ----------------------
void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT); pinMode(PIN_VIBRO, OUTPUT); pinMode(PIN_LED, OUTPUT);
  Serial.begin(9600);
  gsm.begin(9600);
  gpsSerial.begin(9600);
  Wire.begin();
  loadCfg();
  randomSeed(analogRead(A3) ^ micros());
  for (uint8_t i = 0; i < 6; i++) bootId[i] = ALNUM[random(36)];
  bootId[6] = 0;

  oled.begin(); oled.setPowerSave(0); oled.setFont(u8x8_font_chroma48medium8_r);
  oled.drawString(0, 0, "NammaNaadi");
  oled.drawString(0, 2, "Starting...");

  hasImu = mpu.begin(1, 2) == 0;       // gyro +/-500 dps, accel +/-8 g (falls exceed 2 g)
  if (hasImu) { oled.drawString(0, 3, "Hold still..."); mpu.calcOffsets(); magInit(); }
  tempSensor.begin(); tempSensor.setWaitForConversion(false);
  hasTemp = tempSensor.getDeviceCount() > 0;
  if (hasTemp) tempSensor.requestTemperatures();
#if !SIM_BENCH
  if (ppg.begin(Wire, I2C_SPEED_FAST)) { ppg.setup(0x1F, 4, 2, 400, 411, 4096); }
#endif

  // SIM800L: text-mode SMS, push incoming SMS straight to serial
  gsmCmd(FS("AT"), "OK", 2000); gsmCmd(FS("ATE0")); gsmCmd(FS("AT+CMGF=1")); gsmCmd(FS("AT+CNMI=2,2,0,0,0"));

  Serial.print(F("IMU ")); Serial.print(hasImu); Serial.print(F(" MAG ")); Serial.print(hasMag);
  Serial.print(F(" TEMP ")); Serial.print(hasTemp); Serial.print(F(" guardian1 ")); Serial.println(cfg.g1[0] ? cfg.g1 : "(none: SMS PAIR <pin>)");
  oled.clear(); beep(100);
}

// One machine-readable line per reading on the Serial port. The NammaNaadi bridge reads it from the
// BenchTwin Serial monitor (or a USB cable) and uploads it, because the simulated SIM800L has no internet.
// NN2,<boot>S,seq,pulse,spo2,skinTemp,steps,lat,lon,homeDist,status;
void bridgeLine() {
  Serial.print(F("NN2,")); Serial.print(bootId); Serial.print(F("S,")); Serial.print(++bridgeSeq); Serial.print(',');
  Serial.print(hr); Serial.print(','); Serial.print(spo2); Serial.print(',');
  Serial.print(tempC, 2); Serial.print(','); Serial.print(bridgeSteps); Serial.print(',');
  if (posSrc != 'N') { Serial.print(estLat, 6); Serial.print(','); Serial.print(estLon, 6); Serial.print(','); Serial.print((int)homeDistM); }
  else Serial.print(F(",,"));
  Serial.print(','); Serial.print(statusCode + (posSrc == 'P' ? 10 : 0)); Serial.println(';');
  bridgeSteps = 0;
}

void loop() {
  unsigned long now = millis();
  pumpGps();
  readGsmLines();
  buttonTick();
  runCalls();
  vitalsTick();
  if (hasImu && now - tImu >= 20) { tImu = now; motionTick(); }        // 50 Hz motion

  if (now - tSec >= 1000) {                                              // 1 Hz housekeeping
    tSec = now;
    if (hasTemp) { tempC = tempSensor.getTempCByIndex(0); tempSensor.requestTemperatures(); }
    positionTick();
    safetyTick();
    drawScreen();
    digitalWrite(PIN_LED, !digitalRead(PIN_LED));
    static uint8_t bridgeTick = 0; static uint16_t bridgeStatus = 0;
    if (BRIDGE_SECONDS && (++bridgeTick >= BRIDGE_SECONDS || statusCode != bridgeStatus)) {   // events go out at once
      bridgeTick = 0; bridgeStatus = statusCode; bridgeLine();
    }
    Serial.print(F("HR ")); Serial.print(hr); Serial.print(F(" SpO2 ")); Serial.print(spo2);
    Serial.print(F(" T ")); Serial.print(tempC, 1); Serial.print(F(" steps ")); Serial.print(stepsTotal);
    Serial.print(F(" hdg ")); Serial.print((int)headingDeg); Serial.print(F(" pos ")); Serial.print(posSrc);
    Serial.print(' '); Serial.print(estLat, 6); Serial.print(','); Serial.print(estLon, 6);
    Serial.print(F(" home ")); Serial.print((int)homeDistM); Serial.println('m');
  }
  if (tracking && (tTrack == 0 || now - tTrack > 120000UL)) {           // live location every 2 min
    tTrack = now; sendSms(cfg.g1, FS("live location:"));
  }
  if (now - tUpload >= (unsigned long)UPLOAD_MIN * 60000UL) { tUpload = now; uploadNow(); }
  flushTick();
}
