// =====================================================================
//  NammaNaadi prototype firmware - ESP32 DevKit (recommended build)
//  Elderly early-warning band: vitals, fall SOS, dementia wandering
//  (safe zone + GPS to guardians), dead reckoning, reliable uploads.
//
//  Why ESP32 over the Uno: 240 MHz, 520 KB RAM (2,000-reading queue in
//  memory), built-in Wi-Fi, three hardware serial ports (GPS and modem
//  without SoftwareSerial), 12-bit ADC, deep sleep for the final band.
//
//  Reliable data path
//   - Every reading gets (boot id, sequence number). The server stores a
//     reading once, however many times or paths it arrives by.
//   - A reading leaves the queue only after the server confirms it
//     ("acked_through"): no loss when Wi-Fi or the network drops.
//   - Uploads go in batches of up to 100; on "429 slow down" or an error
//     the board backs off (5 s doubling to 5 min) and keeps the queue.
//   - The same reading is also printed as an NN2 line on Serial, for the
//     BenchTwin bridge or a USB cable.
//
//  Edge = deterministic signal processing + safety thresholds only.
//  All learning runs on the NammaNaadi server.
//
//  Libraries (all available in BenchTwin and the Arduino Library Manager):
//    MPU6050_light, TinyGPSPlus, DallasTemperature, OneWire, U8g2,
//    Preferences, WiFi, HTTPClient, Wire
//  Real hardware only (SIM_BENCH 0): SparkFun MAX3010x library
// =====================================================================

// ---------------- 1. BUILD SWITCHES ----------------
#define SIM_BENCH 1          // 1 = BenchTwin (knobs emulate pulse/SpO2), 0 = real MAX30102
#define READING_SECONDS 10   // one reading every N seconds (demo 10, real band 60)
#define UPLOAD_SECONDS 60    // try an upload every N seconds (also when 50 readings wait)
#define USE_WIFI 0           // 1 = upload batches over Wi-Fi (real board). BenchTwin: Wi-Fi uploads need BenchTwin Pro
#define USE_GSM_UPLOAD 0     // 1 = upload over SIM800L when Wi-Fi is down (one reading per request)
#define BRIDGE_SERIAL 1      // 1 = print every reading as an NN2 line (BenchTwin bridge / USB)

// ---------------- 2. USER SETTINGS -----------------
#define DEVICE_NAME   "Appa"                              // shown in SMS to family
#define PAIR_PIN      "4321"                              // SMS "PAIR 4321" sets guardian 1
#define APN           "airtelgprs.com"                    // BSNL: "bsnlnet"  Vi: "www"
#define INGEST_URL    "http://192.168.1.20:8000/api/ingest"   // NammaNaadi server, batch upload (Wi-Fi)
#define CLOUD_URL     "http://192.168.1.20:8000/api/update"   // NammaNaadi server, single upload (SIM800L)
#define DEVICE_KEY    "XXXXXXXXXXXXXXXX"                  // device key from the app (Family & device)
#define WIFI_SSID     "your-wifi"
#define WIFI_PASS     "your-wifi-password"
#define DEFAULT_RADIUS_M 200                              // safe-zone radius around home
#define STEP_K        0.35f                               // Weinberg step-length constant
#define MAG_DECL_DEG  -1.5f                               // Bengaluru magnetic declination (verify at NOAA)
#define FEVER_SKIN_C  37.5f                               // wrist SKIN reads 2-4 C below core

// ---------------- 3. PINS (ESP32 DevKit V1) ---------
#define PIN_SDA     21   // I2C: GY-87, OLED, MAX30102
#define PIN_SCL     22
#define PIN_BUTTON  4    // SOS / "I am OK" button to GND
#define PIN_ONEWIRE 15   // DS18B20 data (4.7k pull-up)
#define PIN_BUZZER  25   // active buzzer
#define PIN_VIBRO   33   // NPN base (1k) for coin vibration motor
#define PIN_LED     2    // on-board LED
#define GPS_RX      16   // Serial2 RX <- GPS TX
#define GPS_TX      17   // Serial2 TX -> GPS RX (optional)
#define GSM_RX      26   // Serial1 RX <- SIM800L TXD
#define GSM_TX      27   // Serial1 TX -> SIM800L RXD (SIM800L logic is 2.8 V: 1k/2k divider recommended)
#define PIN_POT_HR  34   // SIM_BENCH only: pulse knob (input-only ADC pin)
#define PIN_POT_O2  35   // SIM_BENCH only: SpO2 knob
#define PIN_BATT    36   // real HW: battery via 100k/100k divider

#include <Wire.h>
#include <Preferences.h>
#include <WiFi.h>
#include <HTTPClient.h>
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

HardwareSerial& gsm = Serial1;
HardwareSerial& gpsSerial = Serial2;
TinyGPSPlus    gps;
MPU6050        mpu(Wire);
OneWire        oneWire(PIN_ONEWIRE);
DallasTemperature tempSensor(&oneWire);
U8X8_SSD1306_128X64_NONAME_HW_I2C oled(U8X8_PIN_NONE);
Preferences    prefs;

// ---------------- 4. SETTINGS KEPT IN FLASH ---------
String g1 = "", g2 = "";                 // guardian phone numbers
float homeLat = 0, homeLon = 0;
int   radiusM = DEFAULT_RADIUS_M;
float stepK = STEP_K;

void loadCfg() {
  prefs.begin("nn", false);
  g1 = prefs.getString("g1", "");
  g2 = prefs.getString("g2", "");
  homeLat = prefs.getFloat("hlat", 0);
  homeLon = prefs.getFloat("hlon", 0);
  radiusM = prefs.getInt("rad", DEFAULT_RADIUS_M);
  stepK = prefs.getFloat("k", STEP_K);
}
void saveCfg() {
  prefs.putString("g1", g1); prefs.putString("g2", g2);
  prefs.putFloat("hlat", homeLat); prefs.putFloat("hlon", homeLon);
  prefs.putInt("rad", radiusM); prefs.putFloat("k", stepK);
}

// ---------------- 5. RELIABLE READING QUEUE ---------
// Ring buffer in RAM. Entries leave ONLY when the server confirms them (ackThrough).
// 2,000 readings = about 20 days at one reading per 15 min, or 5.5 h at the 10 s demo rate.
struct Reading { uint32_t seq; uint32_t ts; uint8_t hr; uint8_t spo2; int16_t temp100; uint16_t steps;
                 float lat; float lon; uint16_t dist; uint8_t status; };
const int QCAP = 2000;
Reading queueBuf[QCAP];
int qHead = 0, qCount = 0;
uint32_t qDropped = 0;
char bootId[8];
uint32_t seqNo = 0;
const char ALNUM[] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";

void queuePush(Reading r) {
  if (qCount == QCAP) {                    // only if offline for days: keep the newest, count the loss
    qHead = (qHead + 1) % QCAP; qCount--; qDropped++;
    Serial.println("[QUEUE] full: oldest reading dropped");
  }
  queueBuf[(qHead + qCount) % QCAP] = r;
  qCount++;
}
void ackThrough(uint32_t seq) {            // remove every queued reading the server confirmed
  while (qCount > 0 && queueBuf[qHead].seq <= seq) { qHead = (qHead + 1) % QCAP; qCount--; }
}

// ---------------- 6. LIVE STATE ---------------------
uint8_t  hr = 0, spo2 = 0;
float    tempC = 0;
uint32_t stepsTotal = 0, stepsSinceReading = 0;
bool     hasMag = false, hasImu = false, hasTemp = false;

float anchorLat = 0, anchorLon = 0; bool hasAnchor = false;
float pdrN = 0, pdrE = 0, pdrDist = 0;
float estLat = 0, estLon = 0, posErrM = 0, homeDistM = 0;
char  posSrc = 'N';                      // G = GPS, P = dead reckoning, N = none
float headingDeg = 0;

enum FallState { F_IDLE, F_FREEFALL, F_IMPACT, F_STILL, F_COUNTDOWN };
FallState fall = F_IDLE;
unsigned long fallT = 0, stillStart = 0;
float gRefX = 0, gRefY = 0, gRefZ = 1;
bool  outsideZone = false, tracking = false;
int   exitCount = 0, enterCount = 0;
int   statusCode = 0;
unsigned long lastAlertMs[6] = {0, 0, 0, 0, 0, 0};
unsigned long lowO2Since = 0, badHrSince = 0;
int   callStage = 0; unsigned long callT = 0;
unsigned long tImu = 0, tSec = 0, tReading = 0, tTrack = 0, btnDown = 0;
unsigned long nextUpload = 0, backoffMs = 5000;
bool  gsmReady = false;

// ---------------- 7. HELPERS ------------------------
void beep(int ms) { digitalWrite(PIN_BUZZER, HIGH); digitalWrite(PIN_VIBRO, HIGH); delay(ms); digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW); }

float distM(float la1, float lo1, float la2, float lo2) {   // equirectangular, fine < 50 km
  float x = (lo2 - lo1) * cos(radians((la1 + la2) / 2)) * 111320.0f;
  float y = (la2 - la1) * 110540.0f;
  return sqrt(x * x + y * y);
}

String lastTen(String s) { return s.length() > 10 ? s.substring(s.length() - 10) : s; }
bool sameNumber(String a, String b) {
  if (a.length() < 10 || b.length() < 10) return false;
  String x = lastTen(a), y = lastTen(b);
  return x.indexOf(y) == 0 && x.length() == y.length();
}

uint32_t unixFromGps() {                  // GPS date/time to Unix seconds (0 = unknown)
  if (!gps.date.isValid() || !gps.time.isValid() || gps.date.year() < 2024) return 0;
  long y = gps.date.year(); long m = gps.date.month(); long d = gps.date.day();
  if (m <= 2) y -= 1;
  long era = y / 400;
  long yoe = y - era * 400;
  long mp = m > 2 ? m - 3 : m + 9;
  long doy = (153 * mp + 2) / 5 + d - 1;
  long doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  long days = era * 146097 + doe - 719468;
  return (uint32_t)(days * 86400L + gps.time.hour() * 3600L + gps.time.minute() * 60L + gps.time.second());
}

// ---------------- 8. GSM: SMS, CALLS, SMS COMMANDS --------
void pumpGps() { while (gpsSerial.available()) gps.encode(gpsSerial.read()); }

bool gsmWait(String token, unsigned long ms) {
  String win = "";
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    pumpGps();
    while (gsm.available()) {
      char c = gsm.read();
      win += c;
      if (win.length() > 40) win = win.substring(win.length() - 40);
      if (win.indexOf(token) >= 0) return true;
    }
    delay(1);
  }
  return false;
}

bool gsmCmd(String cmd, String expect, unsigned long ms) { gsm.print(cmd); gsm.print('\r'); return gsmWait(expect, ms); }

void sendSms(String num, String head) {
  if (num.length() == 0) return;
  Serial.print("[SMS] "); Serial.print(num); Serial.print(": "); Serial.println(head);
  if (!gsmReady) return;
  gsm.print("AT+CMGS=\""); gsm.print(num); gsm.print("\"\r");
  if (!gsmWait(">", 3000)) { Serial.println("[SMS] no prompt"); return; }
  gsm.print("NammaNaadi: "); gsm.print(DEVICE_NAME); gsm.print(' '); gsm.println(head);
  gsm.print("HR "); gsm.print(hr); gsm.print(" SpO2 "); gsm.print(spo2); gsm.print("% T "); gsm.print(tempC, 1); gsm.println("C");
  if (posSrc == 'N') gsm.println("Location: no fix yet");
  else {
    if (posSrc == 'P') { gsm.print("Estimated (no GPS) +/-"); gsm.print((int)posErrM); gsm.print("m "); } else gsm.print("GPS ");
    gsm.print((int)homeDistM); gsm.println("m from home");
    gsm.print("https://maps.google.com/?q="); gsm.print(estLat, 6); gsm.print(','); gsm.println(estLon, 6);
  }
  gsm.write(26);
  gsmWait("OK", 10000);
}
void smsGuardians(String head) { sendSms(g1, head); sendSms(g2, head); }

bool alertAllowed(int type, unsigned long gapMs) {
  if (lastAlertMs[type] && millis() - lastAlertMs[type] < gapMs) return false;
  lastAlertMs[type] = millis(); return true;
}

void runCalls() {                          // ring guardian 1 then 2, 25 s each
  if (!callStage) return;
  String num = callStage == 1 ? g1 : g2;
  if (callT == 0) {
    if (num.length() == 0 || !gsmReady) { callStage = callStage == 1 ? 2 : 0; return; }
    Serial.print("[CALL] "); Serial.println(num);
    gsm.print("ATD"); gsm.print(num); gsm.print(";\r"); callT = millis();
  } else if (millis() - callT > 25000) {
    gsm.print("ATH\r"); callT = 0; callStage = callStage == 1 ? 2 : 0;
  }
}

void takeReading();
void sos(String why, int code) {
  statusCode = code;
  Serial.print("[SOS] "); Serial.println(why);
  oled.clearLine(7); oled.drawString(0, 7, "SOS SENT");
  takeReading();                           // the event reaches the server at once, not at the next tick
  smsGuardians(why);
  callStage = 1; callT = 0;
  tracking = true; tTrack = millis();
}

String smsFrom = ""; bool expectBody = false; String gsmLine = "";

void handleCommand(String body) {
  body.trim(); body.toUpperCase();
  bool isG1 = sameNumber(smsFrom, g1), isG2 = sameNumber(smsFrom, g2);
  if (g1.length() == 0 && body.indexOf(String("PAIR ") + PAIR_PIN) == 0) { g1 = smsFrom; saveCfg(); sendSms(g1, "paired. You are guardian 1."); return; }
  if (!isG1 && !isG2) { Serial.println("[SMS] ignored: unknown sender"); return; }
  if (body.indexOf("WHERE") == 0) sendSms(smsFrom, "location:");
  else if (body.indexOf("STATUS") == 0) sendSms(smsFrom, "status:");
  else if (body.indexOf("HOME") == 0) {
    if (posSrc == 'N') { sendSms(smsFrom, "no location yet, try outdoors"); return; }
    homeLat = estLat; homeLon = estLon; saveCfg(); sendSms(smsFrom, "home set here.");
  }
  else if (body.indexOf("ZONE ") == 0) { radiusM = constrain(body.substring(5).toInt(), 50, 5000); saveCfg(); sendSms(smsFrom, "safe zone radius updated."); }
  else if (body.indexOf("TRACK ON") == 0) { tracking = true; tTrack = 0; }
  else if (body.indexOf("TRACK OFF") == 0) { tracking = false; }
  else if (body.indexOf("OK") == 0) { fall = F_IDLE; callStage = 0; gsm.print("ATH\r"); tracking = outsideZone; statusCode = 0; }
  else if (body.indexOf("G2 ") == 0 && isG1) { g2 = body.substring(3); g2.trim(); saveCfg(); sendSms(smsFrom, "guardian 2 saved."); }
  else if (body.indexOf("K ") == 0 && isG1) { stepK = body.substring(2).toFloat(); saveCfg(); }
}

void readGsmLines() {
  while (gsm.available()) {
    char c = gsm.read();
    if (c == '\r') continue;
    if (c != '\n') { if (gsmLine.length() < 160) gsmLine += c; continue; }
    if (gsmLine.length()) {
      if (expectBody) { expectBody = false; handleCommand(gsmLine); }
      else if (gsmLine.indexOf("+CMT:") == 0) {             // +CMT: "+9198...","",...
        int a = gsmLine.indexOf('"');
        int b = a >= 0 ? gsmLine.indexOf('"', a + 1) : -1;
        if (a >= 0 && b > a) { smsFrom = gsmLine.substring(a + 1, b); expectBody = true; }
      }
    }
    gsmLine = "";
  }
}

// ---------------- 9. READINGS: queue + Serial bridge line ----
void printBridge(Reading r) {               // NN2,<boot>,<seq>,pulse,spo2,skinTemp,steps,lat,lon,homeDist,status;
  Serial.print("NN2,"); Serial.print(bootId); Serial.print(','); Serial.print(r.seq); Serial.print(',');
  Serial.print(r.hr); Serial.print(','); Serial.print(r.spo2); Serial.print(',');
  Serial.print(r.temp100 / 100.0, 2); Serial.print(','); Serial.print(r.steps); Serial.print(',');
  if (r.lat != 0 || r.lon != 0) { Serial.print(r.lat, 6); Serial.print(','); Serial.print(r.lon, 6); Serial.print(','); Serial.print(r.dist); }
  else Serial.print(",,");
  Serial.print(','); Serial.print(r.status); Serial.println(';');
}

void takeReading() {
  Reading r;
  r.seq = ++seqNo;
  r.ts = unixFromGps();
  r.hr = hr; r.spo2 = spo2;
  r.temp100 = hasTemp ? (int16_t)(tempC * 100) : 0;
  r.steps = stepsSinceReading > 65000 ? 65000 : stepsSinceReading;
  stepsSinceReading = 0;
  if (posSrc != 'N') { r.lat = estLat; r.lon = estLon; r.dist = homeDistM > 65000 ? 65000 : (uint16_t)homeDistM; }
  else { r.lat = 0; r.lon = 0; r.dist = 0; }
  r.status = statusCode + (posSrc == 'P' ? 10 : 0);
  if (BRIDGE_SERIAL) printBridge(r);
  if (USE_WIFI || USE_GSM_UPLOAD) queuePush(r);
}

// ---------------- 10. UPLOADS: Wi-Fi batches, SIM800L fallback -----
String num2(float v, int d) { char b[16]; dtostrf(v, 1, d, b); return String(b); }

String batchJson(int n) {
  String s = "{\"boot\":\"";
  s += bootId; s += "\",\"transport\":\"wifi\",\"readings\":[";
  for (int i = 0; i < n; i++) {
    Reading r = queueBuf[(qHead + i) % QCAP];
    if (i) s += ",";
    s += "{\"seq\":"; s += String(r.seq);
    if (r.ts) { s += ",\"ts\":"; s += String(r.ts); }
    if (r.hr) { s += ",\"hr\":"; s += String(r.hr); }
    if (r.spo2) { s += ",\"spo2\":"; s += String(r.spo2); }
    if (r.temp100) { s += ",\"temp\":"; s += num2(r.temp100 / 100.0, 2); }
    s += ",\"steps\":"; s += String(r.steps);
    if (r.lat != 0 || r.lon != 0) { s += ",\"lat\":"; s += num2(r.lat, 6); s += ",\"lon\":"; s += num2(r.lon, 6); s += ",\"dist\":"; s += String(r.dist); }
    s += ",\"status\":"; s += String(r.status); s += "}";
  }
  s += "]}";
  return s;
}

long jsonInt(String body, String key) {      // tiny reader for "key":123 in the server reply (-1 = missing/null)
  int i = body.indexOf(String("\"") + key + "\":");
  if (i < 0) return -1;
  String rest = body.substring(i + key.length() + 3);
  rest.trim();
  if (rest.indexOf("null") == 0) return -1;
  return rest.toInt();
}

void scheduleRetry(unsigned long ms) {
  nextUpload = millis() + ms;
  Serial.print("[UPLOAD] retry in "); Serial.print(ms / 1000); Serial.println(" s, queue kept");
}

bool uploadWifi() {
  if (!USE_WIFI || WiFi.status() != WL_CONNECTED || qCount == 0) return false;
  int n = qCount < 100 ? qCount : 100;
  HTTPClient http;
  http.begin(INGEST_URL);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code = http.POST(batchJson(n));
  String body = code > 0 ? http.getString() : "";
  http.end();
  if (code == 200) {
    long acked = jsonInt(body, "acked_through");
    if (acked >= 0) ackThrough((uint32_t)acked);
    Serial.print("[UPLOAD] wifi ok, new "); Serial.print(jsonInt(body, "accepted"));
    Serial.print(" dup "); Serial.print(jsonInt(body, "duplicates")); Serial.print(" queue "); Serial.println(qCount);
    backoffMs = 5000;
    nextUpload = millis() + (qCount ? 1000 : (unsigned long)UPLOAD_SECONDS * 1000UL);   // drain a backlog fast
  } else if (code == 429) {
    scheduleRetry(10000);
  } else {
    backoffMs = backoffMs * 2 > 300000UL ? 300000UL : backoffMs * 2;
    scheduleRetry(backoffMs);
  }
  return true;
}

bool uploadGsm() {                          // one reading per request; same (boot, seq), so retries never duplicate
  if (!USE_GSM_UPLOAD || !gsmReady || qCount == 0) return false;
  Reading r = queueBuf[qHead];
  gsmCmd("AT+SAPBR=3,1,\"Contype\",\"GPRS\"", "OK", 2000);
  gsmCmd(String("AT+SAPBR=3,1,\"APN\",\"") + APN + "\"", "OK", 2000);
  gsmCmd("AT+SAPBR=1,1", "OK", 10000);
  gsmCmd("AT+HTTPTERM", "OK", 1000);
  if (!gsmCmd("AT+HTTPINIT", "OK", 2000)) { scheduleRetry(backoffMs); return true; }
  gsmCmd("AT+HTTPPARA=\"CID\",1", "OK", 2000);
  String url = String(CLOUD_URL) + "?api_key=" + DEVICE_KEY + "&via=gsm&boot=" + bootId + "&seq=" + String(r.seq);
  if (r.hr) url += "&field1=" + String(r.hr);
  if (r.spo2) url += "&field2=" + String(r.spo2);
  if (r.temp100) url += "&field3=" + num2(r.temp100 / 100.0, 2);
  url += "&field4=" + String(r.steps);
  if (r.lat != 0 || r.lon != 0) url += "&field5=" + num2(r.lat, 6) + "&field6=" + num2(r.lon, 6) + "&field7=" + String(r.dist);
  url += "&field8=" + String(r.status);
  if (r.ts) url += "&created_at=" + String(r.ts);
  gsmCmd(String("AT+HTTPPARA=\"URL\",\"") + url + "\"", "OK", 2000);
  bool ok = gsmCmd("AT+HTTPACTION=0", ",200,", 20000);
  gsmCmd("AT+HTTPTERM", "OK", 1000);
  if (ok) { ackThrough(r.seq); backoffMs = 5000; nextUpload = millis() + (qCount ? 2000 : (unsigned long)UPLOAD_SECONDS * 1000UL); }
  else { backoffMs = backoffMs * 2 > 300000UL ? 300000UL : backoffMs * 2; scheduleRetry(backoffMs); }
  return true;
}

void uploadTick() {
  if (millis() < nextUpload && qCount < 50) return;
  if (millis() < nextUpload && backoffMs > 5000) return;   // still backing off after an error
  if (!uploadWifi()) uploadGsm();
  if (qCount == 0) nextUpload = millis() + (unsigned long)UPLOAD_SECONDS * 1000UL;
}

// ---------------- 11. MOTION: steps, heading, fall ----------
bool magRead(int16_t& x, int16_t& y, int16_t& z) {   // HMC5883L inside GY-87
  Wire.beginTransmission(0x1E); Wire.write(0x03);
  if (Wire.endTransmission() != 0) return false;
  Wire.requestFrom(0x1E, 6); if (Wire.available() < 6) return false;
  x = Wire.read() << 8 | Wire.read(); z = Wire.read() << 8 | Wire.read(); y = Wire.read() << 8 | Wire.read();
  return true;
}

void magInit() {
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
  float L = stepK * pow((aMax - aMin) * 9.81f, 0.25f);      // Weinberg model
  L = constrain(L, 0.2f, 0.9f);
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
    if (a < 0.5f) { fall = F_FREEFALL; fallT = now; }
    else if (a > 3.0f) { fall = F_IMPACT; fallT = now; }
  } else if (fall == F_FREEFALL) {
    if (a > 2.5f) { fall = F_IMPACT; fallT = now; }
    else if (now - fallT > 1000) fall = F_IDLE;
  } else if (fall == F_IMPACT) {
    if (now - fallT > 1500) { fall = F_STILL; stillStart = now; }
  } else if (fall == F_STILL) {
    if (fabs(a - 1.0f) > 0.35f) fall = F_IDLE;
    else {
      float dot = (ax * gRefX + ay * gRefY + az * gRefZ) / (a * sqrt(gRefX * gRefX + gRefY * gRefY + gRefZ * gRefZ) + 0.001f);
      bool tilted = dot < 0.707f;
      if ((tilted && now - stillStart > 5000) || now - stillStart > 10000) {
        fall = F_COUNTDOWN; fallT = now;
        Serial.println("[FALL] detected, 30 s to cancel");
        oled.clearLine(7); oled.drawString(0, 7, "FALL? press=OK");
      }
    }
  } else if (fall == F_COUNTDOWN) {
    bool on = (now / 500) % 2;
    digitalWrite(PIN_BUZZER, on ? HIGH : LOW); digitalWrite(PIN_VIBRO, on ? HIGH : LOW);
    if (now - fallT > 30000) {
      digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW);
      fall = F_IDLE; sos("FALL DETECTED - no response. Please call / go now.", 2);
    }
  }
  updateHeading();
}

// ---------------- 12. VITALS ------------------------
#if !SIM_BENCH
float dcR = 0, dcIR = 0, acR = 0, acIR = 0; unsigned long lastBeat = 0; float hrAvg = 0;
void vitalsTick() {
  uint32_t ir = ppg.getIR(), red = ppg.getRed();
  if (ir < 50000) { hr = 0; spo2 = 0; return; }
  if (checkForBeat(ir)) {
    unsigned long d = millis() - lastBeat; lastBeat = millis();
    if (d > 300 && d < 1500) { hrAvg = hrAvg ? 0.8f * hrAvg + 0.2f * (60000.0f / d) : 60000.0f / d; hr = hrAvg; }
  }
  dcR += 0.02f * (red - dcR); dcIR += 0.02f * (ir - dcIR);
  acR += 0.02f * (fabs(red - dcR) - acR); acIR += 0.02f * (fabs(ir - dcIR) - acIR);
  if (dcR > 0 && acIR > 0) spo2 = constrain(110.0f - 25.0f * ((acR / dcR) / (acIR / dcIR)), 70, 100);
}
#else
void vitalsTick() {                         // BenchTwin: knobs stand in for the PPG sensor (12-bit ADC)
  hr   = map(analogRead(PIN_POT_HR), 0, 4095, 40, 160);
  spo2 = map(analogRead(PIN_POT_O2), 0, 4095, 80, 100);
}
#endif

// ---------------- 13. POSITION + SAFE ZONE ---------------
bool isNightIST() {
  if (!gps.time.isValid()) return false;
  int h = ((gps.time.hour() * 60 + gps.time.minute() + 330) / 60) % 24;
  return h >= 22 || h < 6;
}

void positionTick() {
  bool fresh = gps.location.isValid() && gps.location.age() < 3000 && gps.hdop.isValid() && gps.hdop.hdop() < 5.0;
  if (fresh) {
    anchorLat = gps.location.lat(); anchorLon = gps.location.lng(); hasAnchor = true;
    pdrN = 0; pdrE = 0; pdrDist = 0; estLat = anchorLat; estLon = anchorLon; posErrM = 5; posSrc = 'G';
    if (homeLat == 0 && homeLon == 0) { homeLat = estLat; homeLon = estLon; saveCfg(); }
  } else if (hasAnchor) {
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
      outsideZone = true; tracking = true; tTrack = millis(); statusCode = 1; takeReading();
      smsGuardians(isNightIST() ? "LEFT HOME AT NIGHT - may be wandering." : "left the safe zone - may be wandering.");
    }
  } else {
    enterCount = homeDistM < 0.8f * r ? enterCount + 1 : 0;
    if (enterCount >= 10) { outsideZone = false; tracking = false; statusCode = 0; smsGuardians("is back inside the safe zone."); }
  }
}

// ---------------- 14. LOCAL SAFETY THRESHOLDS -----------
void safetyTick() {
  unsigned long now = millis();
  bool resting = now - lastStep > 60000UL;
  if (spo2 && spo2 < 90) { if (!lowO2Since) lowO2Since = now; } else lowO2Since = 0;
  if (lowO2Since && now - lowO2Since > 120000UL && alertAllowed(0, 1800000UL)) { statusCode = 4; takeReading(); smsGuardians("LOW OXYGEN for 2 min."); }
  if (hr && resting && (hr > 120 || hr < 45)) { if (!badHrSince) badHrSince = now; } else badHrSince = 0;
  if (badHrSince && now - badHrSince > 120000UL && alertAllowed(1, 1800000UL)) { statusCode = 5; takeReading(); smsGuardians("ABNORMAL RESTING PULSE for 2 min."); }
  if (hasTemp && tempC >= FEVER_SKIN_C && alertAllowed(2, 21600000UL)) { statusCode = 6; takeReading(); smsGuardians("HIGH SKIN TEMPERATURE - check for fever."); }
}

// ---------------- 15. BUTTON + DISPLAY ------------------
void buttonTick() {
  bool down = digitalRead(PIN_BUTTON) == LOW;
  if (down && !btnDown) btnDown = millis();
  if (!down && btnDown) {
    unsigned long held = millis() - btnDown; btnDown = 0;
    if (held > 50 && held < 2000 && fall == F_COUNTDOWN) {
      fall = F_IDLE; digitalWrite(PIN_BUZZER, LOW); digitalWrite(PIN_VIBRO, LOW);
      oled.clearLine(7); oled.drawString(0, 7, "OK - cancelled"); Serial.println("[FALL] cancelled");
    }
  }
  if (down && btnDown && millis() - btnDown > 2000) { btnDown = 0; beep(300); sos("SOS BUTTON PRESSED - needs help.", 3); }
}

void drawScreen() {
  char b[17];
  snprintf(b, sizeof(b), "NammaNaadi   %c", posSrc); oled.drawString(0, 0, b);
  snprintf(b, sizeof(b), "HR %3d", hr); oled.draw2x2String(0, 2, b);
  snprintf(b, sizeof(b), "SpO2 %3d%% ", spo2); oled.drawString(0, 4, b);
  char tb[8]; dtostrf(tempC, 4, 1, tb); snprintf(b, sizeof(b), "Temp      %s", tb); oled.drawString(0, 5, b);
  snprintf(b, sizeof(b), "Q %4d  %s", qCount, (USE_WIFI && WiFi.status() == WL_CONNECTED) ? "WiFi" : "    "); oled.drawString(0, 6, b);
  if (fall != F_COUNTDOWN && !callStage) {
    if (posSrc == 'N') oled.drawString(0, 7, "Waiting for GPS ");
    else { snprintf(b, sizeof(b), "Home %4dm %s", (int)homeDistM, outsideZone ? "OUT" : "ok "); oled.drawString(0, 7, b); }
  }
}

// ---------------- 16. SETUP / LOOP ----------------------
void setup() {
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT); pinMode(PIN_VIBRO, OUTPUT); pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
  gsm.begin(9600, SERIAL_8N1, GSM_RX, GSM_TX);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
  Wire.begin(PIN_SDA, PIN_SCL);
  loadCfg();
  randomSeed(micros() ^ (analogRead(PIN_BATT) << 8) ^ analogRead(PIN_POT_HR));
  for (int i = 0; i < 6; i++) bootId[i] = ALNUM[random(36)];
  bootId[6] = 0;

  oled.begin(); oled.setPowerSave(0); oled.setFont(u8x8_font_chroma48medium8_r);
  oled.drawString(0, 0, "NammaNaadi");
  oled.drawString(0, 2, "Starting...");

  hasImu = mpu.begin(1, 2) == 0;            // gyro +/-500 dps, accel +/-8 g
  if (hasImu) { oled.drawString(0, 3, "Hold still..."); mpu.calcOffsets(); magInit(); }
  tempSensor.begin(); tempSensor.setWaitForConversion(false);
  hasTemp = tempSensor.getDeviceCount() > 0;
  if (hasTemp) tempSensor.requestTemperatures();
#if !SIM_BENCH
  if (ppg.begin(Wire, I2C_SPEED_FAST)) ppg.setup(0x1F, 4, 2, 400, 411, 4096);
#endif
  if (USE_WIFI) { WiFi.mode(WIFI_STA); WiFi.begin(WIFI_SSID, WIFI_PASS); }

  gsmReady = gsmCmd("AT", "OK", 2000);
  if (gsmReady) { gsmCmd("ATE0", "OK", 2000); gsmCmd("AT+CMGF=1", "OK", 2000); gsmCmd("AT+CNMI=2,2,0,0,0", "OK", 2000); }

  Serial.print("NammaNaadi ESP32 boot "); Serial.print(bootId);
  Serial.print(" IMU "); Serial.print(hasImu); Serial.print(" MAG "); Serial.print(hasMag);
  Serial.print(" TEMP "); Serial.print(hasTemp); Serial.print(" GSM "); Serial.print(gsmReady);
  Serial.print(" guardian1 "); Serial.println(g1.length() ? g1 : "(none: SMS PAIR <pin>)");
  oled.clear(); beep(100);
  nextUpload = millis() + 5000;
}

void loop() {
  unsigned long now = millis();
  pumpGps();
  readGsmLines();
  buttonTick();
  runCalls();
  vitalsTick();
  if (hasImu && now - tImu >= 20) { tImu = now; motionTick(); }          // 50 Hz motion

  if (now - tSec >= 1000) {                                                // 1 Hz housekeeping
    tSec = now;
    if (hasTemp) { tempC = tempSensor.getTempCByIndex(0); tempSensor.requestTemperatures(); }
    positionTick();
    safetyTick();
    drawScreen();
    digitalWrite(PIN_LED, !digitalRead(PIN_LED));
  }
  if (now - tReading >= (unsigned long)READING_SECONDS * 1000UL) { tReading = now; takeReading(); }
  if (tracking && (tTrack == 0 || now - tTrack > 120000UL)) { tTrack = now; sendSms(g1, "live location:"); }
  uploadTick();
}
