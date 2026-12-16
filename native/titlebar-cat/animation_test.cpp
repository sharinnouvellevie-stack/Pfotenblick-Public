#include "animation.h"

#include <cstdlib>
#include <iostream>

using namespace pfotenblick;

void check(bool condition, const char* message) {
    if (!condition) { std::cerr << message << '\n'; std::exit(1); }
}

int main() {
    check(kRestEnd - kRestStart == 120, "The cat must rest for exactly two minutes");
    check(poseAt(11.999).phase == Phase::WalkIn, "The walk to the middle must take twelve seconds");
    check(poseAt(12).phase == Phase::LieDown, "Lie-down boundary");
    check(poseAt(13.5).phase == Phase::Rest, "Rest begins after lying down");
    check(poseAt(133.499).phase == Phase::Rest, "Rest ends too soon");
    check(poseAt(133.5).phase == Phase::Rise, "Rise boundary");
    check(poseAt(137.1).phase == Phase::WalkOut, "Walk-out boundary");
    check(poseAt(153.599).phase == Phase::WalkOut, "The walk to the right must take 16.5 seconds");
    check(poseAt(.125).frame == poseAt(1.25).frame, "Walking steps must repeat once per 1.125 seconds");
    check(poseAt(.125).frame != poseAt(.6875).frame, "Walking steps must not rush through the old half-second cycle");
    check(poseAt(.25).frame == poseAt(kRiseEnd + .25).frame, "Both walking directions must use the same relaxed gait");
    check(poseAt(kCycleEnd + .1).phase == Phase::Hidden, "Pause before next lap");
    check(poseAt(kCycleSeconds + 1).phase == Phase::WalkIn, "Animation must repeat");
    for (double time = 0; time < kCycleSeconds * 3; time += .007) {
        const auto pose = poseAt(time);
        check(pose.frame >= 0 && pose.frame < kFrames, "Sprite outside atlas");
        check(pose.opacity >= 0 && pose.opacity <= 1, "Invalid alpha");
        check(pose.progress >= 0 && pose.progress <= 1, "Invalid progress");
    }
    for (const double scale : {1.0, 1.5, 2.0}) {
        const auto scaled = [scale](int value) { return static_cast<int>(value * scale); };
        const CaptionSpace bar {scaled(-1200), 0, scaled(300), scaled(30), scaled(-890), scaled(160)};
        const auto layout = layoutFor(bar);
        check(layout.visible, "Valid caption rejected at scaled DPI or negative screen position");
        check(layout.start > bar.labelRight, "Cat covers the viewer title");
        check(layout.end + layout.width < bar.buttonsLeft, "Cat covers caption buttons");
        check(layout.middle >= layout.start && layout.middle <= layout.end, "Cat rests outside the title bar");
        check(xFor(poseAt(2), layout) < xFor(poseAt(3), layout), "Cat must walk to the right");
        check(xFor(poseAt(20), layout) == xFor(poseAt(100), layout), "Rest position drifts");
    }
    check(!layoutFor({0, 0, 250, 30, 180, 210}).visible, "Hide when title and buttons leave no room");
    check(!layoutFor({0, 0, 1500, 0, 300, 1350}).visible, "Hide when no title bar exists");
    std::cout << "Passed: twelve-second walk in, 16.5-second walk out, relaxed steps, two-minute rest, sprite bounds, positioning, DPI and narrow title bars\n";
}
