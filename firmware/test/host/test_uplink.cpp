#include "telemetry_uplink.h"
#include "packet_fixture.h"
#include <SD.h>
#include <cstdio>
#include <vector>

uint32_t mockMillis = 1000;
time_t mockUtc = 0;
int mockPins[40], mockModes[40];
void (*mockInterrupts[40])() = {};
MockSerial Serial;
MockSPI SPI;
MockSD SD;

// Fake broker standing in for mqtt_service.cpp: accepts `ackBudget` packets, then the link dies.
static bool linkUp = false;
static int ackBudget = 0;
static std::vector<TelemetryPacket> received;

bool MqttService::isConnected() { return linkUp; }
bool MqttService::publishTelemetry(const TelemetryPacket& pkt) {
    if (ackBudget-- <= 0) { linkUp = false; return false; }
    received.push_back(pkt);
    return true;
}
static void connectBroker(int acks) { linkUp = true; ackBudget = acks; received.clear(); }

int main() {
    MqttService mqtt;
    OfflineBuffer buffer;
    TelemetryUplink uplink(mqtt, buffer);
    buffer.begin();

    connectBroker(100);
    assert(uplink.deliver(packet(1)) && received.size() == 1 && !received[0].is_backfill);
    assert(buffer.pendingBytes() == 0);
    std::puts("PASS uplink: online packets go to telemetry and never touch the card");

    linkUp = false;
    for (uint32_t seq = 2; seq <= 26; ++seq) assert(uplink.deliver(packet(seq)));
    assert(uplink.syncBacklog(10) == 0 && buffer.pendingBytes() > 0);
    connectBroker(0);
    assert(uplink.deliver(packet(27)) && received.empty()); // No PUBACK -> buffered.
    std::puts("PASS uplink: offline and unacknowledged packets are buffered");

    connectBroker(100);
    assert(uplink.syncBacklog(10) == 10 && uplink.syncBacklog(10) == 10 && uplink.syncBacklog(10) == 6);
    assert(uplink.syncBacklog(10) == 0 && buffer.pendingBytes() == 0);
    for (size_t i = 0; i < received.size(); ++i) {
        assert(received[i].is_backfill && received[i].seq_no == i + 2);
        assert(csvLine(received[i]) == csvLine(packet(i + 2)));
    }
    std::puts("PASS auto-sync: batched, ordered, complete, flagged as backfill");

    linkUp = false;
    for (uint32_t seq = 30; seq < 35; ++seq) assert(uplink.deliver(packet(seq)));
    connectBroker(2);
    assert(uplink.syncBacklog(10) == 2 && !linkUp);
    OfflineBuffer rebooted;
    rebooted.begin();
    TelemetryUplink resumed(mqtt, rebooted);
    connectBroker(100);
    assert(resumed.syncBacklog(10) == 3 && received.front().seq_no == 32);
    std::puts("PASS auto-sync: link lost mid-batch, resumes at first unacknowledged record after reboot");

    SD.inserted = false;
    linkUp = false;
    assert(!uplink.deliver(packet(40))); // Caller must keep the packet in its queue.
    std::puts("PASS uplink: no broker and no card reports failure");
}
