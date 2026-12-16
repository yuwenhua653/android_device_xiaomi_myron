#!/usr/bin/env python3
"""Host test for the Myron HAL patch, before or after applying it."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def block(src, start, offset=0):
    pos = src.index(start, offset)
    end = src.index('{', pos) + 1
    depth = 1
    while depth:
        depth += (src[end] == '{') - (src[end] == '}')
        end += 1
    return src[pos:end]


def harness(config, common, utils):
    # Build the real reader, severity calculation, both API filters and netlink
    # path with fake sysfs, device properties, framework callbacks and AIDL data.
    begin = config.index('char product[PROPERTY_VALUE_MAX];')
    mapping = config[begin:config.index('return conf;', begin)]
    init = 'for (struct therm_sensor sens: sensorList)'
    first = block(utils, init)
    late = block(utils, init, utils.index('void ThermalUtils::eventCreateParse'))
    assert all(s.index('thermalConfig[sens.tzn] = sens;') <
               s.index('pendingBoardSkin') < s.index('estimateSeverity') for s in (first, late))
    return r'''
#include <algorithm>
#include <cassert>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>
#ifndef ENODATA
#define ENODATA 61
#endif
using std::isnan;
#define MAX_PATH 256
#define TEMPERATURE_FILE_FORMAT "%d"
#define RETRY_CT 3
#define DEFAULT_SKIN_HYSTERESIS 2
#define DEFAULT_HYSTERESIS 5
#define LOG(x) if (false) std::cerr
#define PROPERTY_VALUE_MAX 92
static std::string product_id = "myron";
namespace android { namespace base {
std::string GetProperty(const char *key, const char *) {
    assert(std::string(key) == "ro.product.vendor.device");
    return product_id;
}
}}
static int property_get(const char *key, char *out, const char *fallback) {
    return snprintf(out, PROPERTY_VALUE_MAX, "%s", android::base::GetProperty(key, fallback).c_str());
}
enum class TemperatureType {CPU, SKIN, BATTERY};
enum class ThrottlingSeverity {NONE, LIGHT, MODERATE, SEVERE, CRITICAL, EMERGENCY, SHUTDOWN};
struct Temperature {
    TemperatureType type;
    std::string name;
    float value;
    ThrottlingSeverity throttlingStatus = ThrottlingSeverity::NONE;
};
struct Thresholds {
    TemperatureType type;
    float hotThrottlingThresholds[7] = {NAN,43,44,46,55,56,90};
    float coldThrottlingThresholds[7] = {NAN,NAN,NAN,NAN,NAN,NAN,NAN};
};
struct therm_sensor {
    int tzn, mulFactor = 1000;
    std::string sensor_name;
    Temperature t;
    Thresholds thresh;
    ThrottlingSeverity lastThrottleStatus = ThrottlingSeverity::NONE;
    bool no_trip_set = true, virtual_sensor_flag = false, positiveThresh = true;
    therm_sensor() = default;
    therm_sensor(int zone, std::string name, TemperatureType type) :
        tzn(zone), sensor_name(name), t{type,name,0}, thresh{type} {}
};
struct Config {
    TemperatureType type = TemperatureType::SKIN;
    std::vector<std::string> sensor_list{"sys-therm-0"}, vs_sensor_list{"sys-therm-0"};
    std::vector<double> weight_list{0.76};
    std::string trip_sensor_list{"sys-therm-0"};
    bool no_trip_set = false, virtual_sensor_flag = true;
};
static Config mapSkin(int socID) {
    std::vector<Config> conf(1);
''' + mapping + r'''
    return conf[0];
}
static std::unordered_map<int,std::string> files;
static int readLineFromFile(const std::string& path, std::string& buf) {
    buf.clear();
    int id=std::stoi(path);
    if (!files.count(id)) return -1;
    buf=files.at(id);
    return buf.empty() ? 1 : (int)buf.size();  // fgets failed, positive ferror
}
struct ThermalCommon {
    ThrottlingSeverity left_display_throttle_severity{}, right_display_throttle_severity{};
    int virtual_sensor_read_temperature(therm_sensor&) { assert(false); return -1; }
    void initThreshold(therm_sensor&) { assert(false); }
    int read_temperature(therm_sensor&);
    int estimateSeverity(therm_sensor&);
};
''' + block(common, 'int ThermalCommon::read_temperature(') + '\n' + block(common, 'int ThermalCommon::estimateSeverity(') + '\n' + block(utils, 'static bool pendingBoardSkin(') + r'''
struct ThermalUtils {
    std::unordered_map<int, therm_sensor> thermalConfig;
    std::mutex sens_cb_mutex;
    ThermalCommon cmnInst;
    std::vector<Temperature> changes;
    void cb(const Temperature& t) { changes.push_back(t); }
    void Notify(therm_sensor&);
    int readTemperatures(std::vector<Temperature>&);
    int readTemperatures(TemperatureType, std::vector<Temperature>&);
    void sampleParse(int,int);
    void boot(const std::vector<therm_sensor>& sensorList) {
''' + first + r'''
    }
    void add(const std::vector<therm_sensor>& sensorList, const char* name) {
''' + late + r'''
    }
};
''' + '\n'.join(block(utils, s) for s in (
        'void ThermalUtils::Notify(', 'void ThermalUtils::sampleParse(',
        'int ThermalUtils::readTemperatures(std::vector',
        'int ThermalUtils::readTemperatures(TemperatureType')) + r'''
int main() {
    using T = TemperatureType;
    Config c = mapSkin(660);
    assert(c.sensor_list.front()=="mi-board-skin" && !c.virtual_sensor_flag &&
           c.no_trip_set && c.vs_sensor_list.empty() && c.trip_sensor_list.empty() &&
           c.weight_list.empty());
    assert(mapSkin(661).virtual_sensor_flag);
    therm_sensor skin{3,"mi-board-skin",T::SKIN}, cpu{1,"cpu0",T::CPU}, batt{2,"battery",T::BATTERY};
    files[1]="38000"; files[2]="29200";
    for (bool late : {false,true}) {
        files.erase(3);
        ThermalUtils h;
        h.boot({cpu,batt});
        if (late) h.add({skin},"mi-board-skin");
        else h.boot({skin});
        assert(h.thermalConfig.count(3)==1);
        std::vector<Temperature> values;
        assert(h.readTemperatures(values)==2 && values.size()==2);
        for (const auto& t:values) assert(t.type!=T::SKIN);
        assert(h.readTemperatures(T::SKIN,values)==0 && values.empty());
        assert(h.readTemperatures(T::CPU,values)==1 && values[0].value==38);
        assert(h.changes.empty());
        h.sampleParse(3,47000);
        assert(h.changes.size()==1 && h.changes[0].value==47 &&
               h.changes[0].throttlingStatus==ThrottlingSeverity::SEVERE);
        for (const char* bad: {"","bad","9999999999999","34123x"}) {
            files[3]=bad;
            assert(h.readTemperatures(values)==2 && values.size()==2);
            assert(h.readTemperatures(T::SKIN,values)==0 && values.empty());
            assert(h.changes.size()==1 && h.thermalConfig[3].t.value==47);
        }
        files[3]="31000";
        assert(h.readTemperatures(values)==3 && values.size()==3);
        assert(h.readTemperatures(T::SKIN,values)==1 && values[0].value==31);
        assert(h.changes.size()==2 && h.changes.back().throttlingStatus==ThrottlingSeverity::NONE);
        files[3]="0";
        assert(h.readTemperatures(T::SKIN,values)==1 && values[0].value==0);
        files[3]="-2000";
        assert(h.readTemperatures(T::SKIN,values)==1 && values[0].value==-2);
        files.erase(1);
        assert(h.readTemperatures(values)<0 && h.readTemperatures(T::CPU,values)<0);
        files[1]="38000";
    }
    files.erase(3);
    product_id="nezha";
    assert(mapSkin(660).virtual_sensor_flag);
    ThermalUtils other;
    other.boot({skin});
    std::vector<Temperature> values;
    assert(other.readTemperatures(values)<0 && other.readTemperatures(T::SKIN,values)<0);
    product_id="myron";
    skin.sensor_name="other-skin";
    other.boot({skin});
    assert(other.readTemperatures(values)<0 && other.readTemperatures(T::SKIN,values)<0);
    std::cout<<"PASS Myron skin boot, late registration, missing/invalid data, recovery, netlink, error isolation\n";
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('thermal', type=Path)
    p.add_argument('--zig', type=Path)
    args = p.parse_args()
    patch = Path(__file__).resolve().with_name('myron-calibrated-skin.patch')
    names = ['thermalConfig.cpp', 'thermalCommon.cpp', 'thermalUtilsNetlink.cpp']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in names:
            shutil.copyfile(args.thermal / name, root / name)
        cmd = ['git', '-c', 'core.autocrlf=false', 'apply', '--whitespace=error']
        if 'pendingBoardSkin(' in (root / names[2]).read_text():
            subprocess.run(cmd + ['--reverse', '--check', str(patch)], cwd=root, check=True)
        else:
            subprocess.run(cmd + [str(patch)], cwd=root, check=True)
        src = root / 'skin.cpp'
        src.write_text(harness(*((root / n).read_text() for n in names)))
        binary = root / ('skin.exe' if os.name == 'nt' else 'skin')
        cxx = [str(args.zig), 'c++'] if args.zig else ['c++']
        subprocess.run(cxx + ['-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-variable',
                              str(src), '-o', str(binary)], cwd=root, check=True)
        subprocess.run([str(binary)], cwd=root, check=True)


if __name__ == '__main__':
    main()
