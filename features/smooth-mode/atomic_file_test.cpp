// SPDX-License-Identifier: LGPL-2.1-or-later
#include "atomic_file.h"
#include <chrono>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
namespace fs=std::filesystem;
void require(bool ok,const char* message) {if(!ok)throw std::runtime_error(message);}
std::string read(const fs::path& p) {std::ifstream s(p);return {std::istreambuf_iterator<char>(s),{}};}
int main() {
    auto root=fs::temp_directory_path()/fs::path(u8"Pfotenblick Grüße with spaces");
    root/=std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
    fs::create_directories(root);
    auto p=root/"settings.xml";
    std::ofstream(p)<<"original";
    auto valid=[](const auto& path){return read(path)=="complete";};
    auto writer=[](const auto& path){std::ofstream s(path);s<<"complete";s.close();return !s.fail();};
    require(pfotenblick::atomicSmoothFile(p,writer,valid) && read(p)=="complete","Existing file not atomically replaced");
    require(!pfotenblick::atomicSmoothFile(p,[](const auto& path){std::ofstream(path)<<"truncated";return false;},valid),
            "Failed write was accepted");
    require(read(p)=="complete","Failed write destroyed original file");
    require(!pfotenblick::atomicSmoothFile(p,writer,[](const auto&){return false;}),"Invalid backup accepted");
    require(read(p)=="complete","Invalid backup replaced original preferences");
    auto directory=root/"directory";fs::create_directory(directory);std::ofstream(directory/"keep")<<"keep";
    require(!pfotenblick::atomicSmoothFile(directory,writer,valid),"Directory replacement unexpectedly succeeded");
    require(fs::is_regular_file(directory/"keep"),"Failed rename removed unrelated data");
    auto tmp=p;tmp+=".pfotenblick-smooth-tmp";require(!fs::exists(tmp),"Incomplete temporary backup left behind");
    fs::remove_all(root);
    std::cout<<"Atomic backup file checks passed: Unicode paths, replacement, failed and invalid writes, rename errors.\n";
}
