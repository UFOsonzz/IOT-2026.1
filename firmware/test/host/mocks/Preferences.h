#pragma once
#include <cstring>
#include <map>
#include <string>
#include "Arduino.h"

// In-memory NVS that outlives Preferences objects, like flash across a reboot.
struct MockNvs {
    std::map<std::string, std::string> data;
    bool available = true, writable = true;
};
extern MockNvs mockNvs;

class Preferences {
public:
    bool begin(const char* ns, bool) { ns_ = std::string(ns) + "/"; return open_ = mockNvs.available; }
    void end() { open_ = false; }
    bool isKey(const char* key) { return open_ && mockNvs.data.count(ns_ + key); }
    size_t putUInt(const char* key, uint32_t v) { return putBytes(key, &v, sizeof(v)); }
    uint32_t getUInt(const char* key, uint32_t fallback) {
        uint32_t v = fallback;
        return getBytes(key, &v, sizeof(v)) == sizeof(v) ? v : fallback;
    }
    size_t putBytes(const char* key, const void* value, size_t len) {
        if (!open_ || !mockNvs.writable) return 0;
        mockNvs.data[ns_ + key].assign(static_cast<const char*>(value), len);
        return len;
    }
    size_t getBytesLength(const char* key) { return isKey(key) ? mockNvs.data[ns_ + key].size() : 0; }
    size_t getBytes(const char* key, void* out, size_t capacity) {
        const size_t len = getBytesLength(key);
        if (len == 0 || len > capacity) return 0;
        std::memcpy(out, mockNvs.data[ns_ + key].data(), len);
        return len;
    }

private:
    std::string ns_;
    bool open_ = false;
};
