# Simurgh 🪶 — a voice companion on an ESP32-S3

English | [فارسی](README.fa.md)

Simurgh is a small desktop companion you can talk to. Speak near it, and it listens, thinks, changes its face and answers out loud.

It is inspired by the Simurgh, the wise mythical bird of the Persian *Shahnameh*. It is drawn in a paper-cut style and lives on a round 1.28" display.

<!-- Demo video: open this file on GitHub, click Edit, and drag simurgh_demo.mp4 onto this line. -->

## How it works

```
 🎤 INMP441 mic ──► ESP32-S3 ──► DeepSeek speech-to-text ──► words
                                                              │
 🔊 MAX98357A + speaker ◄── DeepSeek text-to-speech ◄── deepseek-flash LLM
 🖥️ GC9A01 round display ◄── mood (happy, sad, surprised, think, normal)
```

1. **Listen:** the microphone is read 32 ms at a time. When the sound gets louder than a threshold, recording starts (no button, no wake word). Half a second of quiet ends it.
2. **Hear:** the recording is saved as a WAV file in PSRAM, downsampled to 8 kHz and uploaded to DeepSeek speech-to-text.
3. **Think:** the words go to the `deepseek-flash` model, which answers in character as JSON: `{"mood":"happy","text":"..."}`.
4. **Speak:** the face changes to the mood, the reply is turned into 24 kHz audio by DeepSeek text-to-speech, and it plays while the beak moves.

The device runs on the ESP32-S3. Speech recognition, the LLM and the voice run in the cloud through DeepSeek's API.

## Hardware

| Part | Role |
| --- | --- |
| ESP32-S3 DevKitC N16R8 (16 MB flash, 8 MB PSRAM) | Brain, Wi-Fi, audio buffers |
| GC9A01 round display, 1.28", 240×240 | The Simurgh's face |
| INMP441 I2S microphone | Ears |
| MAX98357A I2S amplifier | Drives the speaker |
| Speaker, 28 mm, 4 Ω, 3 W | Voice |
| Female-to-female jumper wires | No breadboard needed |

### Wiring

| Part | Pin | ESP32-S3 |
| --- | --- | --- |
| Display | VCC / GND | 3V3 / GND |
| | SCL / SDA | GPIO 12 / GPIO 11 |
| | CS / DC / RST | GPIO 9 / GPIO 10 / GPIO 46 |
| Amplifier | VIN / GND | **5V** / GND |
| | BCLK / LRC / DIN | GPIO 18 / GPIO 8 / GPIO 17 |
| | GAIN, SD | Not connected |
| Microphone | VDD / GND | **3V3** (not 5V) / GND |
| | SCK / WS / SD | GPIO 4 / GPIO 5 / GPIO 6 |
| | L/R | GND |

Notes:
- GPIO 46 affects the boot mode at power-up. If an upload fails with `Wrong boot mode`, unplug the display's RST wire during the upload.
- Connecting the amplifier's SD pin to GND switches the amplifier off.

## Build and upload

1. **Arduino IDE** with the board package *esp32 by Espressif*.
2. **Libraries** (Library Manager): *GFX Library for Arduino* (Moon On Our Nation) and *ArduinoJson* (Benoit Blanchon, v7).
3. **Tools menu:**
   - Board: ESP32S3 Dev Module
   - Flash Size: 16MB
   - PSRAM: OPI PSRAM
   - Partition Scheme: 16M Flash (3MB APP/9.9MB FATFS)
4. **Keys:** copy `firmware/simurgh/secrets.example.h` to `secrets.h` and fill in your 2.4 GHz Wi-Fi and a [DeepSeek API key](https://platform.deepseek.com). `secrets.h` is in `.gitignore`.
5. Open `firmware/simurgh/simurgh.ino`, upload, open the Serial Monitor at 115200 baud and talk to it **in English**.

Settings at the top of the sketch:

| Setting | Default | What it does |
| --- | --- | --- |
| `THRESHOLD` | 1200 | How loud counts as speech. Raise it if room noise starts recordings. |
| `VOLUME` | 100 | Speaker volume in percent. Above 100 the sound starts to crackle. |
| `VOICE` | `stella` | DeepSeek voice: `stella` or `tide`. |

### The Simurgh drawing

The face is not an image file. It is drawn with Python and stored in the firmware as RGB565 arrays. Only the face area (104×100 px) is stored for each mood, on top of one full 240×240 picture, which roughly halves the memory needed.

```
cd tools
pip install pillow
python draw_simurgh.py      # writes simurgh_frames.h → copy it to firmware/simurgh/
```

## Latency

I measured every step and cut the wait before the Simurgh starts speaking from **10.5 s to about 5.6 s**:

| Step | Before | After | What changed |
| --- | --- | --- | --- |
| Speech to text | 2.9 s | 1.5 s | Upload at 8 kHz instead of 16 kHz (half the size) |
| LLM | 1.4 s | 1.0 s | One secure connection reused between requests |
| Make and download voice | 6.2 s | 3.1 s | Replies limited to 12 words |
| **Total wait** | **10.5 s** | **≈ 5.6 s** | |

With three separate steps, each one has to finish before the next can start. Getting close to real time would need a speech-to-speech model that streams audio in and out over one connection, such as the Gemini Live API.

## How it was built

| Phase | Work |
| --- | --- |
| 1 | Board setup: confirmed 16 MB flash and 8 MB PSRAM |
| 2 | Round display over SPI and a first blinking face |
| 3 | The paper-cut Simurgh, converted to C arrays, with 6 moods |
| 4 | Wi-Fi and text chat with an LLM that picks the mood (Gemini) |
| 5 | I2S speaker: a test tune, then spoken replies |
| 6 | I2S microphone, voice-level detection and the full voice pipeline (DeepSeek) |

Some lessons along the way:
- **Free-tier limits shape design:** the first voice model allowed only 10 replies a day, so the voice pipeline moved to DeepSeek. The trade-off is that the Simurgh speaks English only, because DeepSeek's speech services do not support Persian.
- **Crackling audio** had two causes: digital clipping when the volume was above 100%, and playing audio while it was still downloading (buffer underrun). Downloading first, then playing, fixed it.
- **Check the code against the real wiring:** the display's reset pin was on GPIO 46, not GPIO 8 as the early code said.

I built this with help from AI tools and made a point of learning every line along the way.

## Future work

- A 3D-printed enclosure (also makes the small speaker sound fuller)
- Real-time voice conversation with a speech-to-speech model
- Conversation memory
- Persian again

## License

MIT
