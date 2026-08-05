#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>
#include "secrets.h"

constexpr uint8_t CALL_BUTTON = 25;
constexpr uint8_t COUNT_INPUT = 26;
constexpr uint8_t GREEN_LIGHT = 27;
constexpr uint8_t YELLOW_LIGHT = 32;
constexpr uint8_t RED_LIGHT = 33;
WiFiClient network;
PubSubClient mqtt(network);

void publishEvent(const char* kind) {
  StaticJsonDocument<96> event;
  event["station"] = STATION_ID;
  event["event"] = kind;
  event["millis"] = millis();
  char payload[96];
  serializeJson(event, payload);
  mqtt.publish("andonlite/events", payload, false);
}

void setup() {
  pinMode(CALL_BUTTON, INPUT_PULLUP);
  pinMode(COUNT_INPUT, INPUT_PULLUP);
  pinMode(GREEN_LIGHT, OUTPUT);
  pinMode(YELLOW_LIGHT, OUTPUT);
  pinMode(RED_LIGHT, OUTPUT);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) delay(250);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
}

void loop() {
  static bool previousCall = HIGH, previousCount = HIGH;
  if (!mqtt.connected()) {
    mqtt.connect(STATION_ID);
  }
  mqtt.loop();
  bool call = digitalRead(CALL_BUTTON), count = digitalRead(COUNT_INPUT);
  if (previousCall == HIGH && call == LOW) publishEvent("call");
  if (previousCount == HIGH && count == LOW) publishEvent("good");
  previousCall = call;
  previousCount = count;
  delay(20);
}

