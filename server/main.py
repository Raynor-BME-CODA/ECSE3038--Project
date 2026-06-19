from datetime import datetime, timedelta
import os
import re
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pymongo import MongoClient, DESCENDING

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DATABASE_NAME = os.getenv("DATABASE_NAME", "smart_hub")

if not MONGO_URI:
    raise RuntimeError("MONGO_URI is missing. Add it to server/.env")

client = MongoClient(MONGO_URI)
db = client[DATABASE_NAME]
settings_collection = db["settings"]
sensor_collection = db["sensor_data"]
latest_collection = db["latest_reading"]

app = FastAPI(title="Simple Smart Hub API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SettingsRequest(BaseModel):
    user_temp: float = Field(..., description="Temperature threshold in Celsius")
    user_light: str = Field(..., description="Start time for light in HH:MM:SS format")
    light_duration: str = Field(..., description="Duration like 4h, 2h30m, or 45m")


class SensorDataRequest(BaseModel):
    temperature: float
    presence: bool


def validate_time_string(time_value: str) -> None:
    try:
        datetime.strptime(time_value, "%H:%M:%S")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="user_light must be in HH:MM:SS format",
        )


def parse_duration(duration: str) -> timedelta:
    """
    Converts shorthand duration strings into a timedelta.
    Accepted examples: 4h, 2h30m, 45m, 1h15m
    """
    pattern = r"^(?:(\d+)h)?(?:(\d+)m)?$"
    match = re.fullmatch(pattern, duration.strip().lower())

    if not match:
        raise HTTPException(
            status_code=400,
            detail="light_duration must look like 4h, 2h30m, or 45m",
        )

    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)

    if hours == 0 and minutes == 0:
        raise HTTPException(
            status_code=400,
            detail="light_duration must be greater than 0 minutes",
        )

    return timedelta(hours=hours, minutes=minutes)


def calculate_light_time_off(user_light: str, light_duration: str) -> str:
    validate_time_string(user_light)
    start_time = datetime.strptime(user_light, "%H:%M:%S")
    end_time = start_time + parse_duration(light_duration)
    return end_time.strftime("%H:%M:%S")


def is_time_between(current_time: str, start_time: str, end_time: str) -> bool:
    """
    Handles normal windows like 18:00:00 to 22:00:00 and overnight windows
    like 22:00:00 to 02:00:00.
    """
    current = datetime.strptime(current_time, "%H:%M:%S").time()
    start = datetime.strptime(start_time, "%H:%M:%S").time()
    end = datetime.strptime(end_time, "%H:%M:%S").time()

    if start <= end:
        return start <= current <= end

    return current >= start or current <= end


def clean_document(document: dict) -> dict:
    document.pop("_id", None)
    return document


@app.get("/")
def root():
    return {"message": "Simple Smart Hub API is running"}


@app.put("/settings")
def update_settings(settings: SettingsRequest):
    light_time_off = calculate_light_time_off(
        settings.user_light,
        settings.light_duration,
    )

    settings_doc = {
        "user_temp": settings.user_temp,
        "user_light": settings.user_light,
        "light_duration": settings.light_duration,
        "light_time_off": light_time_off,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }

    # Only one settings document should exist.
    settings_collection.delete_many({})
    settings_collection.insert_one(settings_doc)

    return {
        "user_temp": settings.user_temp,
        "user_light": settings.user_light,
        "light_time_off": light_time_off,
    }


@app.get("/settings")
def get_settings():
    settings = settings_collection.find_one({}, {"_id": 0})

    if not settings:
        raise HTTPException(status_code=404, detail="No settings found")

    return settings


@app.post("/data")
def add_sensor_data(data: SensorDataRequest):
    timestamp = datetime.now().isoformat(timespec="seconds")

    reading = {
        "temperature": data.temperature,
        "presence": data.presence,
        "datetime": timestamp,
    }

    sensor_collection.insert_one(reading.copy())

    # Keep a latest-reading document for fast /state checks.
    latest_collection.delete_many({})
    latest_collection.insert_one(reading.copy())

    return reading


@app.get("/state")
def get_state():
    settings = settings_collection.find_one({}, {"_id": 0})
    latest_reading = latest_collection.find_one({}, {"_id": 0})

    if not settings:
        raise HTTPException(status_code=404, detail="No settings found")

    if not latest_reading:
        raise HTTPException(status_code=404, detail="No sensor data found")

    temperature = latest_reading["temperature"]
    presence = latest_reading["presence"]

    fan_on = temperature > settings["user_temp"] and presence

    current_time = datetime.now().strftime("%H:%M:%S")
    light_on = (
        is_time_between(
            current_time,
            settings["user_light"],
            settings["light_time_off"],
        )
        and presence
    )

    return {
        "fan": fan_on,
        "light": light_on,
    }


@app.get("/graph")
def get_graph(size: int = Query(default=10, ge=1, le=100)):
    readings = list(
        sensor_collection.find({}, {"_id": 0})
        .sort("datetime", DESCENDING)
        .limit(size)
    )

    # Return ordered by time from oldest to newest for cleaner graphing.
    readings.reverse()
    return readings
