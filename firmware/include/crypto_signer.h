#pragma once

#include <stddef.h>
#include "app_types.h"

// SHA-256 + ECDSA secp256r1 packet signing. The private key is generated on the chip, lives in
// NVS and is never printed or sent. NVS is not encrypted: without ESP32 flash encryption, someone
// holding the board can still dump it over USB. Must be used from a single task context (Core 0) after begin().
namespace crypto {

constexpr size_t PUBLIC_KEY_PEM_SIZE = 256;

// Loads the device key, generating it on first boot. Call after WiFi has started: the hardware
// RNG only delivers true entropy while the radio is on.
bool begin();

// Fills sha256_hash and ecdsa_sig (DER, lowercase hex). On failure the signature is set to
// "UNSIGNED" so the backend still records the measurement, flagged as unverified.
bool signTelemetryPacket(TelemetryPacket& pkt);

bool exportPublicKeyPem(char* out, size_t capacity);

} // namespace crypto
