// Compile the actual patched methods against a small interface harness.
#include "session_policy.h"
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using U32 = unsigned int;
struct LLSD { std::string url, target, window_class = "web_content"; bool trusted=false, clean=false, valid=true;
    std::string& operator[](const std::string&) {return target;}
};
struct Params;
template<class T> struct Field {
    Params* owner; T value{};
    Field(Params* p, T v = {}) : owner(p), value(v) {}
    operator T() const { return value; }
    const T& operator()() const { return value; }
    Params& operator()(T next) { value=std::move(next);return *owner; }
};
struct Params {
    Field<std::string> url{this},target{this},id{this},window_class{this,"web_content"};
    Field<bool> dev_mode{this},trusted_content{this},clean_browser{this};
    bool valid=true;
    Params() = default;
    explicit Params(const LLSD& k) { url.value=k.url;target.value=k.target;window_class.value=k.window_class;
        trusted_content.value=k.trusted;clean_browser.value=k.clean;valid=k.valid; }
    bool validateBlock() const { return valid; }
    LLSD key() const { return {url(),target(),window_class(),trusted_content(),clean_browser(),valid}; }
};
struct Controls {
    std::map<std::string,bool> values;
    bool getBOOL(const std::string& k) { return values[k]; }
    void setBOOL(const std::string& k,bool v) {values[k]=v;}
} gSavedSettings;
struct Media {
    bool trusted=false;void setTrustedContent(bool v) {trusted=v;}
    int textureID=123;int getTextureID() {return textureID;}
};
struct LLFloaterWebContent {
    using Params = ::Params;
    Media browser;Media* mWebBrowser=&browser;
    LLSD mKey;std::string mCurrentURL,mUUID="one-window";
    std::string instanceName="web_content";
    const std::string& getInstanceName() {return instanceName;}
    int navigations=0,destructions=0;bool visible=true;
    void open_media(const Params& p) {++navigations;mCurrentURL=p.url();}
    void closeFloater() {++destructions;}
    void setVisible(bool v) {visible=v;}
    void destroy() {++destructions;}
    template<class T> T* findChild(const std::string& name) {return name=="webbrowser"?static_cast<T*>(mWebBrowser):nullptr;}
    void onOpen(const LLSD& key);
    void onClose(bool quitting);
};
using LLFloater=LLFloaterWebContent;
using LLMediaCtrl=Media;
struct LLFloaterReg {
    static inline std::vector<std::pair<std::string,LLSD>> shown;
    static inline LLFloater* found=nullptr;
    static LLFloater* findInstance(const std::string& type,const LLSD& key) {
        return type==pfotenblick::ChatGPTTarget&&key.target==pfotenblick::ChatGPTTarget?found:nullptr;
    }
    static void showInstance(const std::string& c,const Params& p) {shown.emplace_back(c,p.key());}
};
struct LLFloaterMarketplace {static bool isMarketplaceURL(const std::string& u) {return u=="https://marketplace.secondlife.com/";}};
struct LLWeb {static void loadURLInternal(const std::string&,const std::string&,const std::string&,bool);};
struct LLViewerMedia {
    int closed=0;
    static LLViewerMedia* getInstance() {static LLViewerMedia instance;return &instance;}
    void proxyWindowClosed(const std::string&) {++closed;}
};
#include "session_web.inc"
#include "session_open.inc"
#include "session_close.inc"
struct LLPluginClassMediaOwner {virtual ~LLPluginClassMediaOwner()=default;};
struct LLViewerMediaImpl : LLPluginClassMediaOwner {int textureID=123;int getMediaTextureID() const {return textureID;}};
#include "session_owner.inc"

constexpr int LLPLUGIN_MESSAGE_CLASS_MEDIA=1;
struct LLPluginMessage {
    std::map<std::string,std::string> strings;
    std::map<std::string,bool> flags;
    std::map<std::string,U32> numbers;
    LLPluginMessage(int,const char*) {}
    void setValue(const std::string& n,const std::string& v) {strings[n]=v;}
    void setValueBoolean(const std::string& n,bool v) {flags[n]=v;}
    void setValueU32(const std::string& n,U32 v) {numbers[n]=v;}
    bool getValueBoolean(const std::string& n) const {auto i=flags.find(n);return i!=flags.end()&&i->second;}
};
struct LLPluginClassMedia {
    LLPluginMessage sent{0,""};U32 mCefRemoteDebuggingPort=0;
    U32 assignCefDebuggingPort() {return 0;}
    void sendMessage(const LLPluginMessage& m) {sent=m;}
    void setUserDataPath(const std::string&,const std::string&,const std::string&,bool=false);
};
#include "session_send.inc"
int process_id=123;
int pfGetpidStub() {return process_id;}
#define getpid pfGetpidStub
#define _getpid pfGetpidStub
std::string receiveProfile(const std::string& user_data_path_cache,const LLPluginMessage& message_in) {
    std::string path_separator="/",mRootCachePath;
#include "session_receive.inc"
    return mRootCachePath;
}
struct Directory {
    bool exists=true,removeWorks=true;int removals=0;
    std::string getUserName() {return "avatar";}
    std::string getExpandedFilename(int,const std::string& n) {return "/local/user/settings/"+n;}
    void deleteDirAndContents(const std::string&) {++removals;if(removeWorks)exists=false;}
} directory;
Directory* gDirUtilp=&directory;
struct LLFile {static bool isdir(const std::string&) {return directory.exists;}};
constexpr int LL_PATH_USER_SETTINGS=1;
std::ostringstream log_output;
#define LL_INFOS(category) log_output
#define LL_WARNS(category) log_output
#define LL_ENDL '\n'
LLPluginClassMedia* startProfile(bool pfotenblick_remember_chatgpt) {
    auto* media_source=new LLPluginClassMedia;
    std::string user_data_path_cache="/cache/",user_data_path_cef_log="/log/cef.log";
#include "session_profile.inc"
    return media_source;
}
void require(bool ok,const char* why) {if(!ok)throw std::runtime_error(why);}
int main() {
    using namespace pfotenblick;
    LLWeb::loadURLInternal(ChatGPTURL,"","",false);
    LLWeb::loadURLInternal(ChatGPTURL,ChatGPTTarget,"",false);
    require(LLFloaterReg::shown.size()==2,"ChatGPT click did not open a window");
    for(const auto& shown:LLFloaterReg::shown)
        require(shown.first==ChatGPTTarget&&shown.second.target==ChatGPTTarget&&!shown.second.trusted&&!shown.second.clean,
                "Menu/navigation do not share an untrusted, isolated window");
    LLWeb::loadURLInternal("https://example.com/","ordinary","",false);
    require(LLFloaterReg::shown.back().first=="web_content"&&LLFloaterReg::shown.back().second.target=="ordinary",
            "Ordinary browser routing changed");
    LLWeb::loadURLInternal("https://marketplace.secondlife.com/","","",false);
    require(LLFloaterReg::shown.back().first=="marketplace","Marketplace routing changed");
    LLFloaterWebContent chat;chat.instanceName=ChatGPTTarget;chat.mKey=LLFloaterReg::shown.front().second;
    chat.onOpen(chat.mKey);require(chat.navigations==1&&!chat.browser.trusted,"Initial ChatGPT load changed trust");
    chat.mCurrentURL="https://chatgpt.com/c/keep-conversation";
    chat.onClose(false);chat.onOpen(chat.mKey);
    require(!chat.visible&&chat.destructions==0&&chat.navigations==1&&chat.mCurrentURL.find("keep-conversation")!=std::string::npos,
            "Close/reopen destroyed the profile owner or reloaded a conversation");
    gSavedSettings.setBOOL(ChatGPTClearProfile,true);chat.onOpen(chat.mKey);
    require(chat.navigations==2,"Explicit cookie clear did not refresh the ChatGPT page");
    chat.onClose(true);require(chat.destructions==1,"ChatGPT browser survives viewer shutdown");
    LLFloaterWebContent forged;forged.instanceName=ChatGPTTarget;
    LLSD forgedKey{"https://example.com/","wrong","web_content",true,true,true};
    forged.onOpen(forgedKey);
    require(!forged.browser.trusted&&forged.mCurrentURL==ChatGPTURL,
            "Forged open parameters changed the saved browser's origin or trust");
    LLFloaterWebContent ordinary;ordinary.onClose(false);require(ordinary.destructions==1,"Ordinary browser close changed");
    LLViewerMediaImpl nativeOwner,otherOwner;otherOwner.textureID=456;LLFloaterReg::found=&chat;
    require(isPfotenblickChatGPTMedia(&nativeOwner,ChatGPTTarget),"Native ChatGPT media owner not recognized");
    require(!isPfotenblickChatGPTMedia(&otherOwner,ChatGPTTarget),"Spoofed window target inherited the saved profile");
    require(!isPfotenblickChatGPTMedia(nullptr,ChatGPTTarget),"Null media owner inherited the saved profile");
    require(!isPfotenblickChatGPTMedia(&nativeOwner,"ordinary"),"Ordinary browser is treated as ChatGPT");
    LLFloaterReg::found=nullptr;
    require(!isPfotenblickChatGPTMedia(&nativeOwner,ChatGPTTarget),"Missing native window inherited the saved profile");
    require(rememberChatGPT(ChatGPTTarget,"media_plugin_cef",false,false),"Primary ChatGPT profile not remembered");
    require(!rememberChatGPT(ChatGPTTarget,"media_plugin_cef",false,true),"Second viewer shares a locked profile");
    require(!rememberChatGPT(ChatGPTTarget,"media_plugin_cef",true,false),"Clean browsers use the persistent profile");
    require(!rememberChatGPT("media_in_world","media_plugin_cef",false,false),"World media inherited AI login");
    require(!rememberChatGPT(ChatGPTTarget,"media_plugin_libvlc",false,false),"Non-CEF plugin uses browser profile");
    LLPluginClassMedia sender;sender.setUserDataPath("/user/Gr\xc3\xbc\xc3\x9f\x65/ChatGPT","avatar","/log/cef.log",true);
    auto first=receiveProfile(sender.sent.strings.at("cache_path"),sender.sent);process_id=987;
    require(first==receiveProfile(sender.sent.strings.at("cache_path"),sender.sent),"Restart uses a different ChatGPT profile");
    require(first==sender.sent.strings.at("cache_path"),"Saved profile is nested in an ephemeral cef_cache directory");
    sender.setUserDataPath("/cache/","avatar","/log/cef.log");
    require(receiveProfile("/cache/",sender.sent)=="/cache/cef_cache/987","Normal browser lost per-process isolation");
    require(browserProfilePath("C:\\cache\\",false,"\\",7)=="C:\\cache\\cef_cache\\7","Windows temporary path changed");
    gSavedSettings.setBOOL(ChatGPTClearProfile,false);directory.exists=false;
    auto* saved=startProfile(true);require(saved&&saved->sent.getValueBoolean("pfotenblick_chatgpt_profile"),"Persistent request lost in transport");delete saved;
    directory.exists=true;directory.removeWorks=true;gSavedSettings.setBOOL(ChatGPTClearProfile,true);
    saved=startProfile(true);
    require(saved&&directory.removals==1&&!directory.exists&&!gSavedSettings.getBOOL(ChatGPTClearProfile),
            "Explicit cookie clear did not remove the saved profile before use");delete saved;
    directory.exists=true;directory.removeWorks=false;gSavedSettings.setBOOL(ChatGPTClearProfile,true);
    require(startProfile(true)==nullptr&&gSavedSettings.getBOOL(ChatGPTClearProfile),
            "Failed reset reused a previously logged-in profile or lost the retry flag");
    const auto attempts=directory.removals;
    saved=startProfile(false);
    require(saved&&!saved->sent.getValueBoolean("pfotenblick_chatgpt_profile")&&directory.removals==attempts&&
            gSavedSettings.getBOOL(ChatGPTClearProfile),"Temporary browser consumed the primary profile's reset");delete saved;
    std::cout << "Actual ChatGPT routing, lifecycle and profile protocol passed; persistent/temporary isolation, no reload on reopen, explicit cookie refresh and primary-instance policy verified.\n";
}
