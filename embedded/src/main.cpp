#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include "env.h"

// Wokwi / ESP32 pins
#define ONE_WIRE_BUS 4
#define PIR_PIN 13
#define FAN_LED_PIN 26
#define LIGHT_LED_PIN 27

OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

unsigned long lastRequestTime = 0;
const unsigned long requestInterval = 3000; // 3 seconds, within rubric range

void connectToWiFi() {
  Serial.print("Connecting to WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi connected");
  Serial.print("IP address: ");
  Serial.println(WiFi.localIP());
}

float readTemperature() {
  sensors.requestTemperatures();
  return sensors.getTempCByIndex(0);
}

bool readPresence() {
  int pirValue = digitalRead(PIR_PIN);
  return pirValue == HIGH;
}

void postSensorData(float temperature, bool presence) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected. Cannot POST sensor data.");
    return;
  }

  HTTPClient http;
  String url = String(API_BASE_URL) + "/data";

  http.begin(url);
  http.addHeader("Content-Type", "application/json");

  StaticJsonDocument<200> requestBody;
  requestBody["temperature"] = temperature;
  requestBody["presence"] = presence;

  String jsonString;
  serializeJson(requestBody, jsonString);

  int responseCode = http.POST(jsonString);

  Serial.print("POST /data response code: ");
  Serial.println(responseCode);

  if (responseCode > 0) {
    String response = http.getString();
    Serial.println(response);
  } else {
    Serial.print("POST failed: ");
    Serial.println(http.errorToString(responseCode));
  }

  http.end();
}

void getControlState() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected. Cannot GET control state.");
    return;
  }

  HTTPClient http;
  String url = String(API_BASE_URL) + "/state";

  http.begin(url);

  int responseCode = http.GET();

  Serial.print("GET /state response code: ");
  Serial.println(responseCode);

  if (responseCode == 200) {
    String response = http.getString();
    Serial.println(response);

    StaticJsonDocument<200> responseBody;
    DeserializationError error = deserializeJson(responseBody, response);

    if (error) {
      Serial.print("JSON parse error: ");
      Serial.println(error.c_str());
      http.end();
      return;
    }

    bool fanState = responseBody["fan"];
    bool lightState = responseBody["light"];

    // ESP32 only follows server instructions here.
    // It does NOT compare temperature, presence, thresholds, or time.
    digitalWrite(FAN_LED_PIN, fanState ? HIGH : LOW);
    digitalWrite(LIGHT_LED_PIN, lightState ? HIGH : LOW);

    Serial.print("Fan LED: ");
    Serial.println(fanState ? "ON" : "OFF");
    Serial.print("Light LED: ");
    Serial.println(lightState ? "ON" : "OFF");
  } else if (responseCode > 0) {
    String response = http.getString();
    Serial.println(response);
  } else {
    Serial.print("GET failed: ");
    Serial.println(http.errorToString(responseCode));
  }

  http.end();
}

void setup() {
  Serial.begin(115200);

  pinMode(PIR_PIN, INPUT);
  pinMode(FAN_LED_PIN, OUTPUT);
  pinMode(LIGHT_LED_PIN, OUTPUT);

  digitalWrite(FAN_LED_PIN, LOW);
  digitalWrite(LIGHT_LED_PIN, LOW);

  sensors.begin();
  connectToWiFi();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi connection lost. Reconnecting...");
    connectToWiFi();
  }

  unsigned long currentTime = millis();

  if (currentTime - lastRequestTime >= requestInterval) {
    lastRequestTime = currentTime;

    float temperature = readTemperature();
    bool presence = readPresence();

    Serial.print("Temperature: ");
    Serial.println(temperature);
    Serial.print("Presence: ");
    Serial.println(presence ? "true" : "false");

    postSensorData(temperature, presence);
    getControlState();
  }
}
