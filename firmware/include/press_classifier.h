#pragma once

#include <stdint.h>

namespace gsp {

enum class PressEvent : uint8_t { NONE, SHORT, LONG };

// Splits one button into a short press (on release) and a long press (while still held).
// Holds between the two are ignored, so an aborted long press does nothing.
class PressClassifier {
public:
    PressClassifier(uint32_t minMs, uint32_t shortMaxMs, uint32_t longMs)
        : minMs_(minMs), shortMaxMs_(shortMaxMs), longMs_(longMs) {}

    PressEvent update(bool down, uint32_t now) {
        if (down && !down_) {
            down_ = true;
            longFired_ = false;
            pressedAt_ = now;
            return PressEvent::NONE;
        }
        const uint32_t held = heldMs(now);
        if (down) {
            if (longFired_ || held < longMs_) return PressEvent::NONE;
            longFired_ = true;
            return PressEvent::LONG;
        }
        const bool wasDown = down_;
        down_ = false;
        return (wasDown && held >= minMs_ && held <= shortMaxMs_) ? PressEvent::SHORT : PressEvent::NONE;
    }

    uint32_t heldMs(uint32_t now) const { return down_ ? now - pressedAt_ : 0; }

private:
    const uint32_t minMs_;
    const uint32_t shortMaxMs_;
    const uint32_t longMs_;
    bool down_ = false;
    bool longFired_ = false;
    uint32_t pressedAt_ = 0;
};

} // namespace gsp
