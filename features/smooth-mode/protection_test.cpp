// SPDX-License-Identifier: LGPL-2.1-or-later
#include <atomic>
#include <iostream>
#include <stdexcept>
bool active=false;
struct Controls {} gSavedSettings;
template<class T> struct LLCachedControl {
    LLCachedControl(Controls&,const char*) {}
    operator bool() const { return active; }
};
namespace LLPerfStats { std::atomic<int> tunedAvatars{0}; }
struct LLDrawable { enum { REBUILD_GEOMETRY=1 }; };
struct Pipeline { int rebuilds=0;void markRebuild(void*,int) { ++rebuilds; } } gPipeline;
struct Avatar {
    enum { AV_NORMAL=0, AV_ALWAYS_RENDER=1, AV_RENDER_LIMIT_BY_COMPLEXITY=0 };
    bool own=false,buddy=false,mTooSlow=true,mTooSlowWithoutShadows=true,mTuned=true,continued=false;
    int mVisuallyMuteSetting=0;
    void* mDrawable=nullptr;
    bool isSelf() const { return own; }
    bool isBuddy() const { return buddy; }
    void update(int complexity_render_mode) {
#include "protection.inc"
        continued=true;
    }
};
void require(bool ok,const char* text) { if(!ok)throw std::runtime_error(text); }
int main() {
    active=true;
    for(int kind=0;kind<3;++kind) {
        Avatar a;a.own=kind==0;a.mVisuallyMuteSetting=kind==1?Avatar::AV_ALWAYS_RENDER:0;a.buddy=kind==2;
        LLPerfStats::tunedAvatars=1;
        a.update(1);
        require(!a.continued && !a.mTooSlow && !a.mTooSlowWithoutShadows && !a.mTuned,
                "Own avatar or render exception still loses geometry or shadows");
        require(LLPerfStats::tunedAvatars==0,"Protected avatar render counter not balanced");
        a.update(1);
        require(LLPerfStats::tunedAvatars==0,"Repeated protection made render counter negative");
    }
    Avatar ordinary;ordinary.update(0);require(ordinary.continued,"Ordinary avatars bypassed tuning");
    Avatar normalFriend;normalFriend.buddy=true;normalFriend.update(0);
    require(normalFriend.continued,"Normal friends were silently added to user's render exceptions");
    active=false;Avatar own;own.own=true;own.update(1);
    require(own.continued,"Protection changed original behavior while the mode is off");
    std::cout << "Actual render-protection branch passed: own avatar, exceptions, opted-in friends, "
                 "geometry, shadows, counter balance and original off behavior.\n";
}
