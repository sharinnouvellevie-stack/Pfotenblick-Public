// SPDX-License-Identifier: LGPL-2.1-or-later
// Provider-independent draft review. This class cannot send chat messages.
#ifndef PFOTENBLICK_DRAFT_REVIEW_H
#define PFOTENBLICK_DRAFT_REVIEW_H
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>

namespace pfotenblick {
class DraftReview {
public:
    static constexpr std::size_t MaxBytes = 8192;
    enum class Error { None, Empty, TooLong, ChatCommand, ChangedCommand, Network };
private:
    enum class Kind { Plain, Emote, Command };
    std::uint64_t revision_ = 0;
    bool pending_ = false;
    std::size_t max_bytes_ = MaxBytes;
    std::string original_, suggestion_;
    Error error_ = Error::None;
    static bool space(char c) {
        return c==' ' || c=='\t' || c=='\n' || c=='\r' || c=='\f' || c=='\v';
    }
    static std::string trimmed(std::string value) {
        const auto first=value.find_first_not_of(" \t\n\r\f\v");
        if (first==std::string::npos) return {};
        const auto last=value.find_last_not_of(" \t\n\r\f\v");
        return value.substr(first,last-first+1);
    }
    static Kind kind(const std::string& text) {
        const auto value=trimmed(text);
        if (value.empty() || value.front()!='/') return Kind::Plain;
        if (value.compare(0,3,"/me")==0 && (value.size()==3 || space(value[3]))) return Kind::Emote;
        return Kind::Command;
    }
    Error validate(const std::string& text) const {
        if (trimmed(text).empty()) return Error::Empty;
        if (text.size()>max_bytes_) return Error::TooLong;
        if (kind(text)==Kind::Command) return Error::ChatCommand;
        return Error::None;
    }
public:
    std::uint64_t begin(const std::string& draft, std::size_t editor_max_bytes = MaxBytes) {
        cancel();
        max_bytes_ = editor_max_bytes < MaxBytes ? editor_max_bytes : MaxBytes;
        error_=validate(draft);
        if (error_!=Error::None) return 0;
        original_=draft;
        pending_=true;
        return revision_;
    }
    bool receive(std::uint64_t request, std::string suggestion) {
        if (!pending_ || request!=revision_) return false;
        pending_=false;
        error_=validate(suggestion);
        if (error_==Error::None && kind(suggestion)!=kind(original_)) error_=Error::ChangedCommand;
        if (error_!=Error::None) return false;
        suggestion_=std::move(suggestion);
        return true;
    }
    void fail(std::uint64_t request) {
        if (!pending_ || request!=revision_) return;
        pending_=false; suggestion_.clear(); error_=Error::Network;
    }
    void cancel() {
        ++revision_; if (!revision_) ++revision_;
        pending_=false; original_.clear(); suggestion_.clear(); error_=Error::None;
        max_bytes_=MaxBytes;
    }
    bool pending() const { return pending_; }
    bool hasSuggestion() const { return !suggestion_.empty(); }
    bool hasChange() const { return hasSuggestion() && suggestion_!=original_; }
    Error error() const { return error_; }
    const std::string& original() const { return original_; }
    const std::string& suggestion() const { return suggestion_; }
    bool replacementFor(const std::string& current_draft, std::string& result,
                        std::size_t current_editor_max_bytes = MaxBytes) const {
        if (pending_ || !hasChange() || current_draft!=original_ ||
            suggestion_.size()>current_editor_max_bytes) return false;
        result=suggestion_;
        return true;
    }
};
}
#endif
