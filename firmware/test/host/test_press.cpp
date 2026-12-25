#include "press_classifier.h"
#include <cassert>
#include <cstdio>

using gsp::PressClassifier;
using gsp::PressEvent;

static constexpr uint32_t MIN_MS = 35, SHORT_MAX_MS = 1000, LONG_MS = 5000, TICK_MS = 20;

// Holds the button for `holdMs`, samples it like the firmware ticker, and counts the events.
struct Counts { int shortPress = 0, longPress = 0; };

static Counts hold(uint32_t start, uint32_t holdMs) {
    PressClassifier button(MIN_MS, SHORT_MAX_MS, LONG_MS);
    Counts counts;
    for (uint32_t t = 0; t <= holdMs + 200; t += TICK_MS) {
        const PressEvent event = button.update(t < holdMs, start + t);
        if (event == PressEvent::SHORT) ++counts.shortPress;
        if (event == PressEvent::LONG) ++counts.longPress;
    }
    return counts;
}

static bool is(Counts c, int shortPress, int longPress) {
    return c.shortPress == shortPress && c.longPress == longPress;
}

int main() {
    assert(is(hold(100, 0), 0, 0));
    assert(is(hold(100, 20), 0, 0));     // Glitch, e.g. the USB auto-reset circuit pulling GPIO0.
    assert(is(hold(100, 100), 1, 0));
    assert(is(hold(100, 900), 1, 0));
    assert(is(hold(100, 3000), 0, 0));   // Aborted Wi-Fi reset must not cut the network.
    assert(is(hold(100, 5100), 0, 1));
    assert(is(hold(100, 20000), 0, 1));  // Fires once while held, nothing on release.
    std::puts("PASS press: glitch, short, aborted hold and long press");

    assert(is(hold(0xffffffc0UL, 100), 1, 0));
    assert(is(hold(0xffffff00UL, 5100), 0, 1));
    std::puts("PASS press: millis rollover");

    PressClassifier button(MIN_MS, SHORT_MAX_MS, LONG_MS);
    assert(button.heldMs(500) == 0);
    button.update(true, 1000);
    assert(button.heldMs(1300) == 300);
    assert(button.update(false, 1300) == PressEvent::SHORT);
    assert(button.heldMs(1400) == 0);
    button.update(true, 2000);
    assert(button.update(false, 2100) == PressEvent::SHORT);
    std::puts("PASS press: hold time and consecutive presses");
}
