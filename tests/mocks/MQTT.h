#pragma once
#include "WiFi.h"
#include <string>
#include <vector>

struct Pub {
  std::string topic;
  std::string payload;
  bool retained;
  int qos;
};

typedef void (*MQTTClientCallbackSimple)(String &topic, String &payload);

class MQTTClient {
public:
  bool isConnected = false;
  bool brokerUp = true;
  std::vector<Pub> pubs;
  std::vector<std::string> subs;
  std::string willTopic;
  std::string willPayload;
  int connectCalls = 0;
  std::string lastUser;
  MQTTClientCallbackSimple cb = nullptr;

  explicit MQTTClient(int) {}
  void begin(const char*, int, Client&) {}
  void onMessage(MQTTClientCallbackSimple c) { cb = c; }
  void setKeepAlive(int) {}
  void setTimeout(int) {}
  void setWill(const char* t, const char* p, bool, int) { willTopic = t; willPayload = p; }
  bool connect(const char*) { connectCalls++; isConnected = brokerUp; return isConnected; }
  bool connect(const char*, const char* u, const char*) { lastUser = u; return connect("x"); }
  bool connected() { return isConnected; }
  bool publish(const char* t, const char* p, bool r, int q) {
    if (!isConnected) {
      return false;
    }
    pubs.push_back({t, p, r, q});
    return true;
  }
  bool subscribe(const char* t, int) { subs.push_back(t); return true; }
  bool loop() { return true; }
  int lastError() { return -1; }
  void inject(const char* topic, const char* payload) {
    String t(topic);
    String p(payload);
    cb(t, p);
  }
};
