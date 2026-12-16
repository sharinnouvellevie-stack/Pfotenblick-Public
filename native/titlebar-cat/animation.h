#pragma once

#include <algorithm>
#include <cmath>

namespace pfotenblick {

constexpr int kFrameWidth = 180;
constexpr int kFrameHeight = 93;
constexpr int kColumns = 16;
constexpr int kFrames = 161;
constexpr double kFps = 16;
constexpr double kWalkIn = 12;
constexpr double kWalkPlaybackRate = .5;
constexpr double kLieDown = 1.5;
constexpr double kRestStart = kWalkIn + kLieDown;
constexpr double kRestSeconds = 120;
constexpr double kRestEnd = kRestStart + kRestSeconds;
constexpr double kRiseSeconds = 3.6;
constexpr double kRiseEnd = kRestEnd + kRiseSeconds;
constexpr double kWalkOut = 16.5;
constexpr double kCycleEnd = kRiseEnd + kWalkOut;
constexpr double kCycleSeconds = kCycleEnd + 1;

enum class Phase { WalkIn, LieDown, Rest, Rise, WalkOut, Hidden };

struct Pose {
    Phase phase;
    int frame;
    double progress;
    double opacity;
};

inline Pose poseAt(double seconds) {
    const double time = std::fmod(std::max(0.0, seconds), kCycleSeconds);
    const auto frameAt = [](double source) {
        return std::clamp(static_cast<int>(source * kFps), 0, kFrames - 1);
    };
    if (time < kWalkIn)
        return {Phase::WalkIn, frameAt(.125 + std::fmod(time * kWalkPlaybackRate, .5625)), time / kWalkIn,
                std::min(1.0, time / .25)};
    if (time < kRestStart)
        return {Phase::LieDown, frameAt(1.6 + (time - kWalkIn) * 1.6 / kLieDown), 1, 1};
    if (time < kRestEnd)
        return {Phase::Rest, frameAt(3.4), 1, 1};
    if (time < kRiseEnd)
        return {Phase::Rise, frameAt(5.1 + time - kRestEnd), 1, 1};
    if (time < kCycleEnd)
        return {Phase::WalkOut, frameAt(.125 + std::fmod((time - kRiseEnd) * kWalkPlaybackRate, .5625)),
                (time - kRiseEnd) / kWalkOut, std::min(1.0, (kCycleEnd - time) / .35)};
    return {Phase::Hidden, 0, 1, 0};
}

struct CaptionSpace { int left, top, right, bottom, labelRight, buttonsLeft; };
struct Layout { bool visible; int start, middle, end, top, width, height; };

inline Layout layoutFor(const CaptionSpace& bar) {
    const int height = bar.bottom - bar.top - 2;
    if (height < 12 || height > 160) return {};
    const int width = static_cast<int>(std::lround(height * double(kFrameWidth) / kFrameHeight));
    const int start = std::max(bar.left + 4, bar.labelRight + 8);
    const int end = std::min(bar.right - 4, bar.buttonsLeft - 6) - width;
    if (end - start < 12) return {};
    const int middle = std::clamp((bar.left + bar.right - width) / 2, start, end);
    return {true, start, middle, end, bar.top + 1, width, height};
}

inline int xFor(const Pose& pose, const Layout& layout) {
    const auto interpolate = [](int a, int b, double progress) {
        return static_cast<int>(std::lround(a + (b - a) * progress));
    };
    if (pose.phase == Phase::WalkIn) return interpolate(layout.start, layout.middle, pose.progress);
    if (pose.phase == Phase::WalkOut) return interpolate(layout.middle, layout.end, pose.progress);
    return layout.middle;
}

} // namespace pfotenblick
