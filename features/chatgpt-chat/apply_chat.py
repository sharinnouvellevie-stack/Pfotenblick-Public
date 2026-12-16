"""Bind the ChatGPT navigation button after the real navigation panel exists."""
from pathlib import Path
from prepare_chat import stage

BEGIN = "    // Pfotenblick native ChatGPT navigation binding"
END = "    // End Pfotenblick native ChatGPT navigation binding"
ANCHOR = '    mView = LLUI::getInstance()->getRootView()->getChild<LLView>("navigation_bar");'
BINDING = '''    // Pfotenblick native ChatGPT navigation binding
    if (LLButton* chat = mView->findChild<LLButton>("pfotenblick_chatgpt"))
    {
        chat->setCommitCallback([](LLUICtrl*, const LLSD&) {
            LLWeb::loadURLInternal("https://chatgpt.com/", "pfotenblick_chatgpt");
        });
        LL_INFOS("Navigation") << "Pfotenblick: native ChatGPT navigation ready" << LL_ENDL;
    }
    // End Pfotenblick native ChatGPT navigation binding'''


def apply(source):
    target = source / "indra/newview"
    path = target / "llnavigationbar.cpp"
    text = path.read_text(encoding="utf-8")
    if BINDING not in text:
        if BEGIN in text or text.count(ANCHOR) != 1:
            raise ValueError("Unexpected ChatGPT navigation integration anchor")
        text = text.replace(ANCHOR, ANCHOR + "\n\n" + BINDING)
        path.write_text(text, encoding="utf-8")
    stage(target, target, require_runtime=False)
    print("ChatGPT navigation integrated: direct native click binding; fixed internal URL and window target.")
