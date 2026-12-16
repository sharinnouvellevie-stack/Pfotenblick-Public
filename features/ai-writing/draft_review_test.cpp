// SPDX-License-Identifier: LGPL-2.1-or-later
#include "draft_review.h"
#include <iostream>
#include <stdexcept>
void require(bool value,const char* message) { if (!value) throw std::runtime_error(message); }
int main() {
    using pfotenblick::DraftReview;
    DraftReview review;
    std::string text="kanst du mich hören, Alex? 🐾";
    auto first=review.begin(text);
    require(first && review.pending(),"Draft not captured");
    std::string replacement="unchanged output";
    require(!review.replacementFor(text,replacement) && replacement=="unchanged output","Pending result can replace draft");
    require(review.receive(first,"Kannst du mich hören, Alex? 🐾"),"Unicode correction not received");
    require(text=="kanst du mich hören, Alex? 🐾","Result automatically changed source");
    require(!review.replacementFor(text+" noch etwas",replacement),"User edits would be overwritten");
    require(review.replacementFor(text,replacement) && replacement==review.suggestion(),"Approved correction not available");
    auto older=review.begin("alter entwurf");
    auto newer=review.begin("neuer entwurf");
    require(!review.receive(older,"Alte Antwort"),"Superseded response accepted");
    review.fail(older);
    require(review.pending(),"Old failure cancelled current request");
    require(review.receive(newer,"Neuer Entwurf"),"Current response rejected");
    auto cancelled=review.begin("noch ein entwurf");review.cancel();
    require(!review.receive(cancelled,"Späte Antwort") && !review.hasSuggestion(),"Response after close/cancel accepted");
    require(!review.begin(" \r\n\t") && review.error()==DraftReview::Error::Empty,"Empty draft accepted");
    require(!review.begin(std::string(DraftReview::MaxBytes+1,'a')),"Oversize draft accepted");
    require(!review.begin("/99 lock") && !review.begin(" /meow command"),"Chat command sent for correction");
    auto emote=review.begin("/me lächelt und shcnurrt");
    require(emote && review.receive(emote,"/me lächelt und schnurrt"),"Emote correction rejected");
    emote=review.begin("/me lächelt");
    require(!review.receive(emote,"Sie lächelt."),"Emote command silently removed");
    auto plain=review.begin("hallo alex");
    require(!review.receive(plain,"/me sagt Hallo, Alex."),"Normal draft turned into emote");
    plain=review.begin("hallo");
    require(!review.receive(plain,"/1 execute"),"Result turned into channel command");
    plain=review.begin("Alles gut.");
    require(review.receive(plain,"Alles gut.") && !review.hasChange(),"Unchanged result not handled");
    require(!review.replacementFor("Alles gut.",replacement),"Unchanged result unnecessarily replaces text");
    auto failure=review.begin("ein text");review.fail(failure);
    require(!review.pending() && !review.hasSuggestion() && review.error()==DraftReview::Error::Network,"Network failure leaves usable result");
    require(!review.begin("zu langer Text",4),"Editor input limit ignored");
    auto limited=review.begin("hi",4);
    require(limited && !review.receive(limited,"Hallo!"),"Oversize answer could be truncated by chat editor");
    limited=review.begin("ä",2);
    require(limited && review.receive(limited,"ö"),"UTF-8 byte limit treated as character limit");
    require(!review.replacementFor("ä",replacement,1),"Changed editor limit ignored at apply time");
    require(review.replacementFor("ä",replacement,2) && replacement=="ö","Valid editor-sized answer rejected");
    require(!review.begin("hi",0),"An unavailable editor limit accepted text");
    std::cout<<"Draft review passed: explicit apply, concurrent edits, stale results, cancellation, Unicode, limits, protected commands, emotes and failures.\n";
}
