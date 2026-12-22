#include "crypto_signer.h"
#include <Arduino.h>
#include <Preferences.h>
#include <mbedtls/ctr_drbg.h>
#include <mbedtls/ecp.h>
#include <mbedtls/entropy.h>
#include <mbedtls/error.h>
#include <mbedtls/pk.h>
#include <mbedtls/platform_util.h>
#include <mbedtls/sha256.h>
#include <stdio.h>
#include <string.h>

namespace crypto {
namespace {

constexpr char   NVS_NAMESPACE[]     = "gsp_ecdsa";
constexpr char   NVS_KEY_PRIVATE[]   = "priv_der";
constexpr char   RNG_LABEL[]         = "gsp-edge-node";
constexpr char   UNSIGNED_MARKER[]   = "UNSIGNED";
constexpr size_t PRIVATE_DER_MAX     = 160;
constexpr size_t SHA256_SIZE         = 32;
constexpr size_t CURVE_BITS          = 256;
constexpr size_t SIGNATURE_DER_MAX   = 72;

static_assert(sizeof(TelemetryPacket::ecdsa_sig) >= SIGNATURE_DER_MAX * 2 + 1,
              "ecdsa_sig must hold a hex-encoded DER signature");

mbedtls_pk_context       g_key;
mbedtls_entropy_context  g_entropy;
mbedtls_ctr_drbg_context g_rng;
bool g_contextsReady = false;
bool g_keyReady = false;

// Private key bytes are wiped from RAM on every exit path.
struct KeyBuffer {
    uint8_t bytes[PRIVATE_DER_MAX] = {};
    ~KeyBuffer() { mbedtls_platform_zeroize(bytes, sizeof(bytes)); }
};

bool succeeded(int ret, const char* step) {
    if (ret == 0) return true;
    char reason[96];
    mbedtls_strerror(ret, reason, sizeof(reason));
    Serial.printf("[ECDSA ERROR] %s: -0x%04x %s\n", step, static_cast<unsigned>(-ret), reason);
    return false;
}

void toHex(const uint8_t* bytes, size_t count, char* out) {
    constexpr char digits[] = "0123456789abcdef";
    for (size_t i = 0; i < count; ++i) {
        out[i * 2]     = digits[bytes[i] >> 4];
        out[i * 2 + 1] = digits[bytes[i] & 0x0f];
    }
    out[count * 2] = '\0';
}

bool initContexts() {
    if (g_contextsReady) return true;
    mbedtls_pk_init(&g_key);
    mbedtls_entropy_init(&g_entropy);
    mbedtls_ctr_drbg_init(&g_rng);
    g_contextsReady = succeeded(
        mbedtls_ctr_drbg_seed(&g_rng, mbedtls_entropy_func, &g_entropy,
                              reinterpret_cast<const unsigned char*>(RNG_LABEL), strlen(RNG_LABEL)),
        "RNG seed");
    return g_contextsReady;
}

bool parsePrivateKey(const uint8_t* der, size_t len) {
    mbedtls_pk_free(&g_key);
    mbedtls_pk_init(&g_key);
    if (!succeeded(mbedtls_pk_parse_key(&g_key, der, len, nullptr, 0, mbedtls_ctr_drbg_random, &g_rng),
                   "Load private key")) {
        return false;
    }
    if (!mbedtls_pk_can_do(&g_key, MBEDTLS_PK_ECDSA) || mbedtls_pk_get_bitlen(&g_key) != CURVE_BITS) {
        Serial.println(F("[ECDSA ERROR] Stored key is not a P-256 key"));
        return false;
    }
    return true;
}

// The key is used only after it has been read back from flash; otherwise the device would
// change identity on every reboot.
bool generateAndStoreKey(Preferences& prefs) {
    Serial.println(F("[ECDSA] First boot: generating secp256r1 key pair"));
    mbedtls_pk_free(&g_key);
    mbedtls_pk_init(&g_key);
    if (!succeeded(mbedtls_pk_setup(&g_key, mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY)), "Key setup")
        || !succeeded(mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1, mbedtls_pk_ec(g_key),
                                          mbedtls_ctr_drbg_random, &g_rng), "Generate key")) {
        return false;
    }

    KeyBuffer der;
    const int len = mbedtls_pk_write_key_der(&g_key, der.bytes, sizeof(der.bytes));
    if (len <= 0) return succeeded(len, "Encode key");

    // mbedTLS writes DER at the end of the buffer.
    const uint8_t* start = der.bytes + sizeof(der.bytes) - len;
    KeyBuffer stored;
    if (prefs.putBytes(NVS_KEY_PRIVATE, start, len) != static_cast<size_t>(len)
        || prefs.getBytes(NVS_KEY_PRIVATE, stored.bytes, sizeof(stored.bytes)) != static_cast<size_t>(len)
        || memcmp(start, stored.bytes, len) != 0) {
        Serial.println(F("[ECDSA ERROR] Could not store private key in NVS"));
        return false;
    }
    return true;
}

// A damaged key is reported, never silently replaced: a new identity needs operator approval.
bool loadOrCreateKey() {
    Preferences prefs;
    if (!prefs.begin(NVS_NAMESPACE, false)) {
        Serial.println(F("[ECDSA ERROR] NVS unavailable"));
        return false;
    }
    bool ok;
    if (prefs.isKey(NVS_KEY_PRIVATE)) {
        KeyBuffer der;
        const size_t len = prefs.getBytes(NVS_KEY_PRIVATE, der.bytes, sizeof(der.bytes));
        ok = parsePrivateKey(der.bytes, len);
    } else {
        ok = generateAndStoreKey(prefs);
    }
    prefs.end();
    return ok;
}

} // namespace

bool begin() {
    g_keyReady = initContexts() && loadOrCreateKey();
    Serial.println(g_keyReady ? F("[ECDSA] secp256r1 key ready") : F("[ECDSA ERROR] Packets will be UNSIGNED"));
    return g_keyReady;
}

bool exportPublicKeyPem(char* out, size_t capacity) {
    return g_keyReady
        && succeeded(mbedtls_pk_write_pubkey_pem(&g_key, reinterpret_cast<unsigned char*>(out), capacity),
                     "Export public key");
}

bool signTelemetryPacket(TelemetryPacket& pkt) {
    char canonicalStr[160];
    snprintf(canonicalStr, sizeof(canonicalStr), "%s|%lu|%lu|%.2f|%.2f|%u",
             pkt.device_id,
             static_cast<unsigned long>(pkt.seq_no),
             static_cast<unsigned long>(pkt.ts_rtc),
             pkt.temp_c,
             pkt.hum_pct,
             pkt.alert_code);
    Serial.printf("[Core 0] Canonical: %s\n", canonicalStr);

    snprintf(pkt.ecdsa_sig, sizeof(pkt.ecdsa_sig), "%s", UNSIGNED_MARKER);

    uint8_t digest[SHA256_SIZE];
    if (!succeeded(mbedtls_sha256(reinterpret_cast<const unsigned char*>(canonicalStr),
                                  strlen(canonicalStr), digest, 0), "SHA-256")) {
        return false;
    }
    toHex(digest, sizeof(digest), pkt.sha256_hash);
    if (!g_keyReady) return false;

    uint8_t signature[MBEDTLS_PK_SIGNATURE_MAX_SIZE];
    size_t len = 0;
    if (!succeeded(mbedtls_pk_sign(&g_key, MBEDTLS_MD_SHA256, digest, sizeof(digest),
                                   signature, sizeof(signature), &len,
                                   mbedtls_ctr_drbg_random, &g_rng), "Sign packet")
        || len > SIGNATURE_DER_MAX) {
        return false;
    }
    toHex(signature, len, pkt.ecdsa_sig);
    return true;
}

} // namespace crypto
