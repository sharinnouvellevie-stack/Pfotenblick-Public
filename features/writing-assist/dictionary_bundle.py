"""Build the paired LibreOffice German dictionary from verified upstream bytes."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import urllib.request

BAD_FORMS = ("einlogen", "Einlogen", "EINLOGEN")


def retrieve(folder):
    lock = json.loads((folder / "dictionary_source.json").read_text(encoding="utf-8"))
    if lock["repository"] != "LibreOffice/dictionaries" or not re.fullmatch(r"[a-f0-9]{40}", lock["revision"]):
        raise ValueError("Unexpected dictionary source")
    cache = Path(os.environ.get("PFOTENBLICK_DICTIONARY_CACHE", folder.parents[1] / "build/dictionary-source"))
    cache.mkdir(parents=True, exist_ok=True)

    def fetch(entry):
        name = entry["file"]
        if Path(name).name != name:
            raise ValueError("Invalid dictionary source filename")
        path = cache / name

        def verified(data):
            blob = b"blob " + str(len(data)).encode() + b"\0" + data
            return (len(data) == entry["bytes"] and hashlib.sha256(data).hexdigest() == entry["sha256"]
                    and hashlib.sha1(blob).hexdigest() == entry["git_blob"])

        if path.is_file() and verified(path.read_bytes()):
            return path
        url = f"https://raw.githubusercontent.com/{lock['repository']}/{lock['revision']}/de/{name}"
        with urllib.request.urlopen(url, timeout=40) as response:
            data = response.read(entry["bytes"] + 1)
        if not verified(data):
            raise ValueError(f"Dictionary source checksum mismatch: {name}")
        temporary = path.with_name(path.name + ".part")
        try:
            temporary.write_bytes(data)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return path

    with ThreadPoolExecutor(max_workers=4) as pool:
        files = dict(zip((item["file"] for item in lock["files"]), pool.map(fetch, lock["files"])))
    return lock, files


def build(folder, overlay):
    lock, files = retrieve(folder)
    affix = files["de_DE_frami.aff"].read_bytes().decode("iso-8859-1")
    if len(re.findall(r"(?m)^SET ISO8859-1\r?$", affix)) != 1:
        raise ValueError("Unexpected upstream dictionary encoding")
    if not re.search(r"(?m)^FORBIDDENWORD d\r?$", affix):
        raise ValueError("Unexpected upstream forbidden-word flag")
    affix = re.sub(r"(?m)^SET ISO8859-1\r?$", "SET UTF-8", affix)
    original = files["de_DE_frami.dic"].read_bytes().decode("iso-8859-1").splitlines()
    declared_entries = int(original[0])
    lines = original[1:]
    # Keep the source comments and flags together. The upstream header is an
    # allocation estimate; the packaged header records the actual entry count.
    entries = [line for line in lines if line and not line.startswith("#")]
    for word in BAD_FORMS:
        lines.append(word + "/d")
    actual_entries = len(entries) + len(BAD_FORMS)
    dictionary = str(actual_entries) + "\n" + "\n".join(lines) + "\n"
    output = overlay / "app_settings/dictionaries"
    output.mkdir(parents=True, exist_ok=True)
    # Both the ordinary Deutsch entry and Pfotenblick Deutsch receive the new
    # matched pair, so selecting either bundled dictionary gives the upgrade.
    for name in ("pfotenblick_de", "de_de"):
        (output / (name + ".aff")).write_text(affix, encoding="utf-8", newline="")
        (output / (name + ".dic")).write_text(dictionary, encoding="utf-8", newline="")

    notices = overlay / "LICENSES/Pfotenblick-Deutsch"
    notices.mkdir(parents=True, exist_ok=True)
    for name, path in files.items():
        shutil.copyfile(path, notices / name)
    shutil.copyfile(folder / "dictionary_source.json", notices / "SOURCE.json")
    (notices / "MODIFICATIONS.txt").write_text(
        "Pfotenblick German dictionary modifications:\n"
        "The original LibreOffice de_DE_frami affix and dictionary sources are included here.\n"
        "Both were converted from ISO8859-1 to UTF-8 as required by the viewer's text API.\n"
        "The SET directive and dictionary entry count were updated.\n"
        "The known login typo einlogen and its title/upper-case forms were added with forbidden-word flag d.\n"
        "Second Life and Neko terms are kept in the separate SL glossary.\n"
        "The original authorship notices and both offered GPL license texts are preserved.\n",
        encoding="utf-8")
    return {"name": lock["name"], "repository": lock["repository"], "revision": lock["revision"],
            "license": lock["license"], "declared_source_entries": declared_entries,
            "source_entries": len(entries), "packaged_entries": actual_entries,
            "source_files": lock["files"], "forbidden_forms": list(BAD_FORMS)}
