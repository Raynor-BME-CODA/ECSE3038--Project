# ECSE3038 Project - Simple Smart Hub

This project implements an IoT platform using:

- ESP32 simulated in Wokwi
- FastAPI backend
- MongoDB Atlas database
- Provided dashboard: https://simple-smart-hub-client.netlify.app/

## Project Structure

```text
ECSE3038_Project
├── server
│   ├── main.py
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
│
├── embedded
│   ├── src
│   │   └── main.cpp
│   ├── include
│   │   └── env.h.example
│   ├── platformio.ini
│   ├── diagram.json
│   └── .gitignore
```

## Important Design Rule

All decision logic is inside the FastAPI server.

The ESP32 does not decide whether the fan or light should turn on. It only:

1. Reads temperature and PIR presence.
2. POSTs sensor data to `/data`.
3. GETs instructions from `/state`.
4. Turns LEDs on or off based on the server response.

## Backend Setup

Go into the server folder:

```bash
cd server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
cd server
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env` from `.env.example`:

```env
MONGO_URI=mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@YOUR_CLUSTER.mongodb.net/?retryWrites=true&w=majority
DATABASE_NAME=smart_hub
```

Run locally:

```bash
uvicorn main:app --reload
```

Local API:

```text
http://127.0.0.1:8000
```

Swagger docs:

```text
http://127.0.0.1:8000/docs
```

## Test API First

### PUT /settings

```json
{
  "user_temp": 28,
  "user_light": "18:00:00",
  "light_duration": "4h"
}
```

### POST /data

```json
{
  "temperature": 29.3,
  "presence": true
}
```

### GET /state

Expected response:

```json
{
  "fan": true,
  "light": false
}
```

### GET /graph?size=10

Returns recent readings.

## Wokwi / VS Code Setup

1. Open the `embedded` folder in VS Code.
2. Make sure PlatformIO is installed.
3. Rename:

```text
include/env.h.example
```

to:

```text
include/env.h
```

4. Add your deployed backend URL:

```cpp
const char* API_BASE_URL = "https://your-api-name.onrender.com";
```

Do not add a slash at the end of the URL.

## Wokwi WiFi

Use:

```cpp
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASSWORD = "";
```

## Pins

| Device | ESP32 Pin |
|---|---|
| DS18B20 Data | GPIO 4 |
| PIR OUT | GPIO 13 |
| Fan LED | GPIO 26 |
| Light LED | GPIO 27 |

## Deploy Backend

Render is a simple option.

Build command:

```bash
pip install -r requirements.txt
```

Start command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Environment variables on Render:

```env
MONGO_URI=your_mongodb_connection_string
DATABASE_NAME=smart_hub
```

## Dashboard

Use the deployed API URL with the provided dashboard:

```text
https://simple-smart-hub-client.netlify.app/
```

## Viva Notes

Be ready to explain:

- The server is the source of truth.
- The ESP32 does not compare temperature or time.
- MongoDB stores settings and sensor history.
- `/state` checks latest sensor data and current settings.
- `env.h` stores WiFi/API info and is ignored by Git.
- `.env` stores MongoDB URI and is ignored by Git.
