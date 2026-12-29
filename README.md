# PolyVoice — Django multilingual video meeting starter

A premium SaaS-style Django application for multilingual meetings. Initial language choices: English (`en`), Hindi (`hi`) and Bhojpuri (`bho`). Uses Django templates/JavaScript, SQLite and Django Channels. No Django REST Framework.

## Included
- Registration, login, logout and workspace dashboard.
- Create meeting rooms and share invite links.
- Per-user listening language and translated-voice preference.
- ZEGO Express Web SDK integration scaffold (room login, local publish, remote stream playback).
- Django Channels WebSocket room events and ZEGO ASR callback endpoint.
- Demo caption flow for testing the UI without paid cloud credentials.
- Server-side token endpoint designed to use ZEGO token04 generator in production.

## Run on Windows
1. Install Python 3.10+ (Python 3.11/3.12 recommended).
2. Extract this ZIP and open a terminal in the `PolyVoice` folder.
3. Run `run_windows.bat`, or manually:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

4. Open http://127.0.0.1:8000/ and register.
5. Create a meeting. The demo button tests the transcript panel and browser speech synthesis where available.

## ZEGO setup and production Token04

1. Create/open your project in the [ZEGO Console](https://console.zegocloud.com/).
2. Open **Project Management → Project Information** and copy the numeric AppID, Web SDK Server URL, and ServerSecret.
3. Open the project-root `.env` file and fill these three values:

```env
ZEGO_APP_ID=your_numeric_app_id
ZEGO_SERVER=wss://your_server_url_from_zego_console
ZEGO_SERVER_SECRET=your_current_32_character_server_secret
ZEGO_TOKEN_MODE=production
```

4. Install dependencies and restart Django:

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The Django settings load `.env` automatically. The token endpoint generates a 1-hour Token04 identity token on the server and returns the generated token to the authenticated browser. It uses the logged-in Django user's database ID as the ZEGO user ID. The ServerSecret is never sent to JavaScript.

This starter generates a basic identity Token04. Room-ID and stream-publishing privilege enforcement require the corresponding ZEGO-side feature activation and a privilege payload; they are not claimed to be enabled here. See the [ZEGO Token authentication guide](https://www.zegocloud.com/docs/video-call/token?language=javascript&platform=web) and the [official Python Token04 source](https://github.com/ZEGOCLOUD/zego_server_assistant/tree/master/token/python/token04).

**Security:** If a ServerSecret has been pasted into a chat, ticket, source file, or public repository, rotate it in ZEGO Console before using production. Never commit `.env` or expose the secret in frontend code.

Troubleshooting:
- `ZEGO is not fully configured`: AppID, Server URL, or ServerSecret is blank.
- `Server Secret must be exactly 32 bytes`: copy the current 32-character ServerSecret from ZEGO Console without quotes or spaces.
- `ZEGO_TOKEN_MODE must be production`: set the value in `.env` and restart Django.

## Translation and Bhojpuri support — important

The included callback and room signaling plumbing are integration points, not a claim that live translation is already activated. ZEGO Cloud Realtime ASR must be enabled for your ZEGO project and the selected ASR/translation vendors/models must be enabled and configured. ZEGO's published language list includes Hindi and English; Bhojpuri is not explicitly listed as a dedicated ASR language in the documentation reviewed for this starter. Treat Bhojpuri speech recognition as an experimental/unsupported path until your chosen ASR vendor confirms it. You may be able to use Hindi/dialect recognition or a separate speech provider, but accuracy must be tested with native speakers.

The `zego_callback` endpoint accepts ZEGO callback payloads and broadcasts events to room WebSockets. Before production, implement ZEGO callback signature verification, parse the exact callback schema enabled for your project, and add a provider adapter that maps source transcript + target language to translated text. For true per-listener output, generate a translation for each listener's language preference, then generate TTS audio and play it locally while muting the original remote audio. The current starter saves that preference and demonstrates local demo speech; it does not yet perform cloud ASR/translation/TTS or per-listener audio replacement automatically.

### Suggested production pipeline
1. ZEGO RTC carries original camera/microphone streams.
2. ZEGO Cloud Realtime ASR recognizes each speaker stream.
3. Backend receives the recognized segment and identifies the speaker/room.
4. Translation adapter produces one translation per distinct listener target language (English/Hindi/Bhojpuri).
5. TTS adapter creates audio for each target language.
6. Deliver audio URLs/stream chunks through authenticated WebSocket events; each browser plays only its selected target audio and mutes the original remote audio.
7. Add jitter buffering, interruption handling, speaker attribution, echo cancellation and consent controls.

Note: ZEGO documentation describes room-level and stream-level translation configurations. Validate how many target-language tasks/streams your plan supports and the billing/concurrency impact before designing production fan-out.

## Security / production checklist
- Replace the development SECRET_KEY and set DEBUG=0.
- Restrict ALLOWED_HOSTS and use HTTPS.
- Use Redis channel layer (not in-memory) for multi-worker deployments.
- Verify ZEGO webhook signatures and authenticate WebSocket membership.
- Add meeting invite authorization, rate limits and retention controls.
- Use the official ZEGO token generator and rotate secrets.
- Add a real TTS provider and language-specific voice selection.

## Project layout

```text
PolyVoice/
  accounts/       registration and login
  meetings/       meeting model, dashboard, preferences, ZEGO token endpoint
  translation/    WebSocket consumer and ZEGO callback receiver
  polyvoice/      Django settings, ASGI/WSGI, URLs
  templates/      premium SaaS pages
  static/         CSS and JavaScript
```
