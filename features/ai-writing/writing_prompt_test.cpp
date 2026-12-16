// SPDX-License-Identifier: LGPL-2.1-or-later
#include "writing_prompt.h"
#include <iostream>
#include <stdexcept>

void require(bool condition,const char* message) {
    if (!condition) throw std::runtime_error(message);
}
int main() {
    using namespace pfotenblick;
    const std::string draft="kanst du mich hoeren, Alex? 🐾\n\"Hallo\" \\";
    const auto correction=writingPrompt(WritingTask::Correct,draft);
    require(correction.find("Rechtschreibung, Grammatik und Zeichensetzung")!=std::string::npos,"Correction task missing");
    require(correction.find("Alex? 🐾\\n\\\"Hallo\\\" \\\\")!=std::string::npos,"Draft was changed or lost its data boundary");
    require(writingPrompt(WritingTask::Rephrase,draft).find("in derselben Sprache")!=std::string::npos,"Rephrasing changes language");
    for (auto item : {std::pair<WritingTask,const char*>{WritingTask::German,"ins Deutsche"},
                     {WritingTask::English,"ins Englische"},{WritingTask::French,"ins Franzoesische"}}) {
        const auto request=writingPrompt(item.first,draft);
        require(request.find(item.second)!=std::string::npos,"Wrong translation target");
        require(request.find(quotedDraft(draft))!=std::string::npos,"Translation lost original draft");
    }
    require(quotedDraft(std::string("a\x01\tb",4))=="\"a\\u0001\\tb\"","Control characters escaped incorrectly");
    require(writingPrompt(WritingTask::Correct,"/me laechelt").find("\"/me laechelt\"")!=std::string::npos,"Action prefix lost");
    for (const auto& invalid : {std::string{},std::string("/99 lock"),std::string(DraftReview::MaxBytes+1,'x')}) {
        bool rejected=false;
        try { writingPrompt(WritingTask::Correct,invalid); } catch(const std::invalid_argument&) { rejected=true; }
        require(rejected,"Invalid draft became an AI request");
    }
    bool rejected=false;
    try { writingPrompt(static_cast<WritingTask>(99),draft); } catch(const std::invalid_argument&) { rejected=true; }
    require(rejected,"Unknown operation became an AI request");
    std::cout<<"Writing requests passed: correction, rephrasing, DE/EN/FR, Unicode, quoted drafts and rejected commands/limits.\n";
}
