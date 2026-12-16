// Simurgh: a voice companion on an ESP32-S3.
//   Speak near the mic -> DeepSeek turns it into words -> DeepSeek answers -> the Simurgh speaks
//
// secrets.h: copy secrets.example.h to secrets.h and fill in Wi-Fi name, password, DeepSeek key
// Tools: ESP32S3 Dev Module, Flash 16MB, PSRAM: OPI PSRAM, Partition: 16M Flash (3MB APP)
// Wiring:
//   Display:    RST 46, CS 9, DC 10, SDA 11, SCL 12
//   Amplifier:  BCLK 18, LRC 8, DIN 17, VIN 5V
//   Microphone: SCK 4, WS 5, SD 6, VDD 3V3, L/R GND

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Arduino_GFX_Library.h>
#include <ESP_I2S.h>
#include "simurgh_frames.h"
#include "secrets.h"

#define VOICE     "stella"   // "stella" (female) or "tide" (male)
#define VOLUME    100        // percent (above 100 the sound gets crackly)
#define THRESHOLD 1200       // mic level that means "someone is talking"

const char *SYSTEM_PROMPT =
  "You are Simurgh, the wise and kind bird of the Shahnameh. "
  "Reply in English, in one short sentence of at most 12 words. "
  "Answer only with json like {\"mood\":\"happy\",\"text\":\"...\"} "
  "where mood is one of: normal, happy, sad, surprised, think.";

// ---------- display ----------
Arduino_DataBus *bus = new Arduino_ESP32SPI(10 /*DC*/, 9 /*CS*/, 12 /*SCK*/, 11 /*MOSI*/, GFX_NOT_DEFINED);
Arduino_GFX *gfx = new Arduino_GC9A01(bus, 46 /*RST*/, 0, true);

void showFace(const uint16_t *f) {
  gfx->draw16bitRGBBitmap(FACE_X, FACE_Y, (uint16_t *)f, FACE_W, FACE_H);
}

const uint16_t *faceFor(String mood) {
  if (mood == "happy")     return face_happy;
  if (mood == "sad")       return face_sad;
  if (mood == "surprised") return face_surprised;
  if (mood == "think")     return face_think;
  return face_normal;
}

// ---------- microphone ----------
I2SClass mic;
const int MIC_RATE = 16000;            // samples per second
const int CHUNK = 512;                 // one reading = 32 ms
const int MAX_SAMPLES = MIC_RATE * 8;  // up to 8 seconds
uint8_t *wav;                          // the recording as a WAV file (in PSRAM)
int16_t *rec;                          // the samples, right after the 44-byte header

void startMic() {
  mic.setPins(4 /*SCK*/, 5 /*WS*/, -1, 6 /*SD*/);
  mic.begin(I2S_MODE_STD, MIC_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
}

// Reads 32 ms of sound into 'out'. Returns how loud it was.
long readChunk(int16_t *out) {
  int32_t raw[CHUNK];
  mic.readBytes((char *)raw, sizeof(raw));
  long sum = 0, level = 0;
  for (int i = 0; i < CHUNK; i++) {
    out[i] = constrain(raw[i] >> 14, -32768, 32767);
    sum += out[i];
  }
  long middle = sum / CHUNK;
  for (int i = 0; i < CHUNK; i++) level += abs(out[i] - middle);
  return level / CHUNK;
}

// Records until 0.5 s of quiet. Returns the number of samples.
int record() {
  int n = 0, quiet = 0;
  while (n + CHUNK <= MAX_SAMPLES && quiet < 15) {   // 15 chunks x 32 ms = 0.5 s of quiet
    long level = readChunk(rec + n);
    n += CHUNK;
    quiet = (level < THRESHOLD) ? quiet + 1 : 0;
  }
  return n;
}

// The 44-byte header that turns raw samples into a .wav file.
void writeWavHeader(int samples, uint32_t rate) {
  uint32_t h[11] = {
    0x46464952, 36 + samples * 2u,     // "RIFF", file size - 8
    0x45564157, 0x20746d66, 16,        // "WAVE", "fmt ", format size
    0x00010001,                        // PCM, 1 channel
    rate, rate * 2,                    // samples/s, bytes/s
    0x00100002,                        // 2 bytes per sample, 16 bits
    0x61746164, samples * 2u           // "data", data size
  };
  memcpy(wav, h, 44);
}

// ---------- speaker ----------
I2SClass speaker;

// ---------- DeepSeek ----------
// One secure connection, kept open and reused: opening a new one costs about a second.
WiFiClientSecure client;

// Sends a request to DeepSeek and returns the reply ("" on error).
String postDeepSeek(const char *url, String type, uint8_t *body, size_t len) {
  HTTPClient http;
  http.setReuse(true);                 // keep the connection open for the next request
  http.begin(client, url);
  http.setTimeout(30000);
  http.addHeader("Content-Type", type);
  http.addHeader("Authorization", String("Bearer ") + DEEPSEEK_API_KEY);
  int code = http.POST(body, len);
  String resp = http.getString();
  http.end();
  if (code != 200) {
    Serial.printf("DeepSeek error %d: %s\n", code, resp.substring(0, 200).c_str());
    return "";
  }
  return resp;
}

// 1) Ears: recording -> words
String hear(int samples) {
  // halve the size (16000 -> 8000 samples per second) so the upload is twice as fast:
  // each new sample is the average of two old ones. Speech is still clear at 8000.
  samples /= 2;
  for (int i = 0; i < samples; i++) rec[i] = (rec[2 * i] + rec[2 * i + 1]) / 2;
  writeWavHeader(samples, 8000);
  size_t wavLen = 44 + samples * 2;

  // a file upload: header text + the file + end text
  String head = "--XyZ\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.wav\"\r\n"
                "Content-Type: audio/wav\r\n\r\n";
  String tail = "\r\n--XyZ--\r\n";
  size_t len = head.length() + wavLen + tail.length();
  uint8_t *body = (uint8_t *)ps_malloc(len);
  memcpy(body, head.c_str(), head.length());
  memcpy(body + head.length(), wav, wavLen);
  memcpy(body + head.length() + wavLen, tail.c_str(), tail.length());

  String resp = postDeepSeek("https://api.deepseek.com/v1/tools/asr",
                             "multipart/form-data; boundary=XyZ", body, len);
  free(body);
  JsonDocument doc;
  deserializeJson(doc, resp);
  return doc["text"] | "";
}

// 2) Brain: words -> {"mood":"...","text":"..."}
String think(String words) {
  JsonDocument req;
  req["model"] = "deepseek-flash";
  req["messages"][0]["role"] = "system";
  req["messages"][0]["content"] = SYSTEM_PROMPT;
  req["messages"][1]["role"] = "user";
  req["messages"][1]["content"] = words;
  req["response_format"]["type"] = "json_object";
  String body;
  serializeJson(req, body);

  String resp = postDeepSeek("https://api.deepseek.com/chat/completions",
                             "application/json", (uint8_t *)body.c_str(), body.length());
  JsonDocument doc;
  deserializeJson(doc, resp);
  return doc["choices"][0]["message"]["content"] | "";
}

// 3) Voice: text -> sound. First download all of it, then play it smoothly.
void speak(String text, const uint16_t *f) {
  JsonDocument req;
  req["text"] = text;
  req["voice_id"] = VOICE;
  req["format"] = "pcm";               // 16-bit samples, 24000 per second
  String body;
  serializeJson(req, body);

  HTTPClient http;
  http.useHTTP10(true);                // plain stream, easy to read
  http.begin(client, "https://api.deepseek.com/v1/tools/tts");
  http.setTimeout(30000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", String("Bearer ") + DEEPSEEK_API_KEY);
  if (http.POST(body) != 200) {
    Serial.println("DeepSeek voice error: " + http.getString().substring(0, 200));
    http.end();
    return;
  }

  // download everything into PSRAM (up to 20 seconds of sound)
  const size_t MAX = 48000 * 20;
  uint8_t *sound = (uint8_t *)ps_malloc(MAX);
  WiFiClient *stream = http.getStreamPtr();
  size_t len = 0;
  while ((stream->connected() || stream->available()) && len < MAX) {
    int n = stream->read(sound + len, MAX - len);   // whatever has arrived so far
    if (n > 0) len += n;
    else delay(5);
  }
  http.end();
  Serial.printf("(voice: %.1f seconds)\n", len / 48000.0);

  // louder
  int16_t *s = (int16_t *)sound;
  for (size_t i = 0; i < len / 2; i++) s[i] = constrain((int32_t)s[i] * VOLUME / 100, -32768, 32767);

  // play 0.1 s at a time, moving the beak
  for (size_t pos = 0; pos < len; pos += 4800) {
    showFace((pos / 4800) % 2 ? f : face_talk);
    speaker.write(sound + pos, min((size_t)4800, len - pos));
  }
  showFace(f);
  free(sound);

  static int16_t silence[2400] = {0};  // end with silence (no crackle)
  speaker.write((uint8_t *)silence, sizeof(silence));
}

// ---------- setup and loop ----------
void setup() {
  Serial.begin(115200);
  gfx->begin();
  gfx->draw16bitRGBBitmap(0, 0, (uint16_t *)simurgh_full, 240, 240);
  showFace(face_think);

  speaker.setPins(18 /*BCLK*/, 8 /*LRC*/, 17 /*DIN*/);
  speaker.begin(I2S_MODE_STD, 24000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
  startMic();
  wav = (uint8_t *)ps_malloc(44 + MAX_SAMPLES * 2);
  rec = (int16_t *)(wav + 44);

  client.setInsecure();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  WiFi.setSleep(false);
  while (WiFi.status() != WL_CONNECTED) delay(500);
  Serial.println("Connected! Talk to the Simurgh (in English).");
  showFace(face_happy);
}

void loop() {
  int16_t chunk[CHUNK];
  if (readChunk(chunk) < THRESHOLD) return;          // nobody is talking

  // listen
  showFace(face_surprised);
  int samples = record();
  if (samples < MIC_RATE) {                          // less than 1 second: just a noise
    showFace(face_normal);
    return;
  }

  // hear and think
  showFace(face_think);
  unsigned long t = millis();
  String words = hear(samples);
  Serial.printf("(hear %lu ms) ", millis() - t);
  Serial.println("You: " + words);
  if (words.length() < 2) {
    showFace(face_normal);
    return;
  }
  t = millis();
  String answer = think(words);
  Serial.printf("(think %lu ms) ", millis() - t);
  JsonDocument reply;
  deserializeJson(reply, answer);
  String mood = reply["mood"] | "normal";
  String text = reply["text"] | "";
  Serial.println("Simurgh [" + mood + "]: " + text);
  if (text == "") {
    showFace(face_sad);
    return;
  }

  // speak (mic off meanwhile, so it doesn't add crackle or hear itself)
  mic.end();
  t = millis();
  speak(text, faceFor(mood));
  Serial.printf("(voice %lu ms, including playback)\n", millis() - t);
  startMic();
}
