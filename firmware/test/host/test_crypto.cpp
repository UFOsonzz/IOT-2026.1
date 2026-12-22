// Links against real mbedTLS 3.x. With a file argument, also writes signed vectors that the
// backend test-suite verifies (backend/tests/fixtures/firmware_vectors.json).
#include "crypto_signer.h"
#include "packet_fixture.h"
#include <Arduino.h>
#include <Preferences.h>
#include <cstdio>
#include <fstream>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>
#include <vector>

uint32_t mockMillis = 1000;
time_t mockUtc = 0;
int mockPins[40], mockModes[40];
void (*mockInterrupts[40])() = {};
MockSerial Serial;
MockNvs mockNvs;

static const char* NVS_KEY = "gsp_ecdsa/priv_der";

static std::string publicKey() {
    char pem[crypto::PUBLIC_KEY_PEM_SIZE];
    assert(crypto::exportPublicKeyPem(pem, sizeof(pem)));
    return pem;
}

static bool verify(const std::string& pem, const std::string& message, const std::string& hexSig) {
    std::vector<uint8_t> sig;
    for (size_t i = 0; i < hexSig.size(); i += 2) sig.push_back(std::stoi(hexSig.substr(i, 2), nullptr, 16));
    uint8_t digest[32];
    mbedtls_sha256(reinterpret_cast<const uint8_t*>(message.data()), message.size(), digest, 0);
    mbedtls_pk_context pk;
    mbedtls_pk_init(&pk);
    assert(mbedtls_pk_parse_public_key(&pk, reinterpret_cast<const uint8_t*>(pem.c_str()), pem.size() + 1) == 0);
    const int ret = mbedtls_pk_verify(&pk, MBEDTLS_MD_SHA256, digest, sizeof(digest), sig.data(), sig.size());
    mbedtls_pk_free(&pk);
    return ret == 0;
}

static void writeVectors(const char* path) {
    std::ofstream out(path);
    std::string pem = publicKey();
    for (size_t pos = 0; (pos = pem.find('\n', pos)) != std::string::npos; pos += 2) pem.replace(pos, 1, "\\n");
    out << "{\n  \"public_key_pem\": \"" << pem << "\",\n  \"packets\": [\n";
    const float temps[] = {4.25f, 9.5f, -0.004f, -20.1f};
    for (size_t i = 0; i < 4; ++i) {
        TelemetryPacket p = packet(1042 + i, roundf(temps[i] * 100.0f) / 100.0f + 0.0f);
        assert(crypto::signTelemetryPacket(p));
        char line[640];
        std::snprintf(line, sizeof(line),
            "    {\"device_id\": \"%s\", \"seq_no\": %u, \"ts_rtc\": %u, \"temp_c\": %.2f, \"hum_pct\": %.2f, "
            "\"bat_v\": %.2f, \"alert_code\": %u, \"sha256_hash\": \"%s\", \"ecdsa_sig\": \"%s\"}%s\n",
            p.device_id, p.seq_no, p.ts_rtc, p.temp_c, p.hum_pct, p.bat_v, p.alert_code,
            p.sha256_hash, p.ecdsa_sig, i < 3 ? "," : "");
        out << line;
    }
    out << "  ]\n}\n";
}

int main(int argc, char** argv) {
    TelemetryPacket p = packet(1042);
    assert(!crypto::signTelemetryPacket(p) && std::string(p.ecdsa_sig) == "UNSIGNED");
    assert(std::strlen(p.sha256_hash) == 64);

    assert(crypto::begin());
    const std::string pem = publicKey();
    const std::string canonical = "GSP-TRUCK-01|1042|1761537220|4.25|62.50|0";
    for (uint32_t i = 0; i < 200; ++i) { // DER length varies with leading zeros.
        TelemetryPacket q = packet(i);
        assert(crypto::signTelemetryPacket(q) && std::strlen(q.ecdsa_sig) <= 144);
    }
    assert(crypto::signTelemetryPacket(p) && verify(pem, canonical, p.ecdsa_sig));
    assert(!verify(pem, "GSP-TRUCK-01|1042|1761537220|4.26|62.50|0", p.ecdsa_sig));
    std::puts("PASS ECDSA: signs canonical string, altered value fails, DER fits field");

    const std::string storedKey = mockNvs.data[NVS_KEY];
    assert(crypto::begin() && publicKey() == pem && mockNvs.data[NVS_KEY] == storedKey);
    assert(Serial.output.find("PRIVATE") == std::string::npos);
    std::puts("PASS ECDSA: key pair survives reboot, private key never printed");

    if (argc > 1) writeVectors(argv[1]);

    mockNvs.data[NVS_KEY][20] ^= 0x55;
    mockNvs.data[NVS_KEY].resize(30);
    const std::string damaged = mockNvs.data[NVS_KEY];
    assert(!crypto::begin() && mockNvs.data[NVS_KEY] == damaged);
    assert(!crypto::signTelemetryPacket(p) && std::string(p.ecdsa_sig) == "UNSIGNED");
    std::puts("PASS ECDSA: damaged key is reported, not silently replaced");

    mockNvs.data.clear();
    mockNvs.writable = false;
    assert(!crypto::begin());
    mockNvs.writable = true;
    assert(crypto::begin() && publicKey() != pem);
    std::puts("PASS ECDSA: unstored key is never used, new device gets a new key");
}
