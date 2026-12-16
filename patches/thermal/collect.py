#!/usr/bin/env python3
"""Read-only Myron thermal snapshot. No root, log clearing, app start or system writes."""
import argparse,datetime as dt,re,shutil,subprocess as sp,sys
from pathlib import Path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--serial')
    ap.add_argument('--adb')
    ap.add_argument('--seconds',type=int,default=0,help='Read-only live hint samples before the snapshot, 0 to 240 seconds')
    args=ap.parse_args()
    if not 0<=args.seconds<=240:ap.error('seconds outside 0..240')
    tool=args.adb or shutil.which('adb.exe') or shutil.which('adb')
    if not tool:sys.exit('ADB missing. Supply --adb /mnt/c/path/to/adb.exe')
    sel=['-s',args.serial] if args.serial else []
    def adb(cmd):
        p=sp.run([tool,*sel,'shell',cmd],stdout=sp.PIPE,stderr=sp.STDOUT,timeout=40+args.seconds)
        out=p.stdout.decode(errors='replace').replace('\r','').strip()
        if p.returncode:raise RuntimeError(out[:400] or 'ADB shell failed')
        return out
    if adb('getprop ro.product.vendor.device')!='myron':
        sys.exit('Select one authorized Myron with --serial')
    def service(name,binary):
        pid=adb('getprop init.svc_debug_pid.'+name)
        if pid.isdigit() and int(pid)>0:return pid
        return ' '.join(v for v in adb('pidof '+binary+' || true').split() if v.isdigit())
    trace=''
    if args.seconds:
        print('Sampling active. Preview camera and exit, then return to launcher. No apps started by this script.',flush=True)
        trace=adb(r"""d=/sys/devices/system/cpu/bus_dcvs/DDR/31091000.qcom,bwmon-ddr
i=0
while [ "$i" -lt NUM ]; do
  read up rest < /proc/uptime
  read ms < $d/sample_ms || ms=NA
  read ab < $d/ab_scale || ab=NA
  read io < $d/io_percent || io=NA
  read load < /sys/devices/system/cpu/cpu0/cpufreq/walt/hispeed_load || load=NA
  read on < /sys/class/thermal/thermal_message/screen_state || on=NA
  read board < /sys/class/thermal/thermal_message/board_sensor_temp || board=NA
  echo "$up $ms $ab $io $load $on $board"
  i=$((i+1))
  sleep 0.5
done""".replace('NUM',str(2*args.seconds)))
    daemon=service('mi_thermald','mi_thermald')
    power=service('vendor.power-hal-aidl','android.hardware.power-service.lineage-libperfmgr')
    results=['Myron snapshot (collector R14) | running mi_thermald '+daemon+' | power service '+power]
    if trace:
        rows=[v.split() for v in trace.splitlines() if len(v.split())==7]
        series=[' '.join(v[1:5]) for v in rows]
        results+=['','[Uptime, DDR sample_ms ab_scale io_percent, WALT hispeed_load, screen, board mC]',trace,
                  'Camera quartet samples '+str(series.count('33 50 200 99'))+' / '+str(len(rows)),
                  'Default quartet samples '+str(series.count('4 70 120 90'))+' / '+str(len(rows))]
    commands={
        'Build, boot and current state':'date; uname -r; getprop ro.build.date; getprop ro.boot.slot_suffix; getprop sys.boot_completed; cat /proc/uptime; getenforce; dumpsys power | grep "mWakefulness="; dumpsys battery | grep -E "powered:|temperature:|level:|status:"; true',
        'HAL live readings':r'''dumpsys thermalservice | sed -n '/Thermal Status:/p;/HAL Ready:/p;/Current temperatures from HAL:/,/Current cooling devices from HAL:/p;/mName=panel0-backlight/p'; true''',
        'Scene setup and cooling':r'''getprop init.svc.mi_thermald; getprop init.svc.vendor.power-hal-aidl; grep -c MyronThermalScene /vendor/etc/powerhint.json; for d in /sys/class/thermal/cooling_device*; do read t < "$d/type" || continue; case "$t" in brightness*|battery|wireless_charge|wls_limit) echo "$t $(cat "$d/cur_state") / $(cat "$d/max_state")";; esac; done; true''',
        'Bound devices and thermal interfaces':r'''for n in qcom,thermal-hw-trip smart_charge mca_panel mca_charger_thermal mca_qcom_sysfs basic_wireless_class mca_wireless_quick_charge mca_wireless_revchg strtategy-quick-charge platform_wireless_class; do echo "$n"; ls -1 /sys/bus/platform/drivers/$n/ 2>&1 | grep -vE "^(bind|module|uevent|unbind)$"; done; ls -1 /sys/bus/scmi_protocol/drivers/scmi-cpuss-telemetry-driver/ 2>&1; for d in /sys/class/thermal/thermal_zone*; do read t < "$d/type" || continue; case "$t" in mi-board-skin|cpu-hw-trip-*|pm8010*|pmih010x*tz|pmd802x_tz) echo "$t value=$(cat "$d/temp" 2>/dev/null) trip0=$(cat "$d/trip_point_0_temp" 2>/dev/null) mode=$(cat "$d/mode" 2>/dev/null)";; esac; done; for n in screen_state board_sensor_temp; do echo "$n=$(cat /sys/class/thermal/thermal_message/$n 2>&1)"; done; true''',
        'Camera, Power HAL and display':r"""logcat -d -b system -b main -v threadtime | grep -F 'Myron camera streaming requested=' | tail -20; logcat -d -b kernel -v threadtime | grep 'WARNING: CPU:.*drm_crtc_set_max_vblank_count' | tail -8; d=/sys/devices/system/cpu/bus_dcvs/DDR/31091000.qcom,bwmon-ddr; for n in $d/sample_ms $d/ab_scale $d/io_percent /sys/devices/system/cpu/cpu0/cpufreq/walt/hispeed_load; do echo "$n $(cat $n)"; done; true""",
        'Selected kernel messages':r'''logcat -d -b kernel -v threadtime | grep -iE "myron_scene |myron_wls |dyntj |Firmware trip |cpu-hw-trip-|thermal panel (registration failed|unavailable)|thermal-hw-trip|Verified read-only firmware trip|display_gpio_regulator@2: deferred probe|pmic-spmi 1-0[d4]|pmic_arb_wait_for_done:|Zone thres larger|Inverted zone thresholds|Failed to obtain telemetry shared memory|avc:.*(thermal|hal_power_default|vendor_sysfs_myron)" | grep -vE " adbd +:|scontext=u:r:shell:" | tail -160 | cut -c1-390; true''',
    }
    for title,cmd in commands.items():
        value='\n'.join(v for v in adb(cmd).splitlines() if not re.search(r'\badbd\s*:|adbd service requested',v))
        if title=='Selected kernel messages' and not value:
            value=adb(cmd.replace('-b kernel','-b all'))
        results.extend(['','['+title+']',value])
    log=results[-1]
    results+=['','[Requests and observed reads]']
    reads=set()
    for seq,v,pid in re.findall(r'myron_scene read seq=(\d+) value=(\d+) pid=(\d+)',log):
        if pid in daemon.split():reads.add((seq,v))
    requests=re.findall(r'myron_scene request seq=(\d+) value=(\d+) mca=(-?\d+) pid=(\d+)',log)
    for seq,v,mca,pid in requests:
        match=(pid in power.split()) if power else 'unknown'
        observed=((seq,v) in reads) if daemon else 'unknown'
        results.append(f'seq={seq} request={v} power_pid_match={match} MCA_readback={mca} mi_thermald_read_seen={observed}')
    if not requests:results.append('No request events retained. This is inconclusive.')
    for number,scenario in [('15','camera'),('19','game'),('0','normal')]:
        seen=[s for s,v,mca,pid in requests if v==number and mca==v and pid in power.split() and (s,v) in reads]
        results.append(scenario+' matching request, MCA and daemon read: '+(','.join(seen) or 'unconfirmed'))
    votes=re.findall(r'myron_wls vote super=(\d+) level=(\d+) removed=(\d+) rc=(-?\d+)(?: source_quick=(\d+))?',log)
    for mode,label in [('0','regular'),('1','super')]:
        lines=[(level,removed,rc,source or '?') for super_,level,removed,rc,source in votes if super_==mode]
        results.append('wireless '+label+' (level, removed, rc, source_quick): '+(str(lines[-6:]) if lines else 'unconfirmed'))
    switches=[(super_,level,source) for super_,level,removed,rc,source in votes if source and super_!=source and rc=='0' and removed=='0']
    results.append('wireless fallback (selector, level, source_quick): '+(str(switches[-6:]) if switches else 'not observed'))
    for idx in ['1','2','3']:
        hits=re.findall(r'dyntj cpu-hw-trip-1 check='+idx+r' [^\n]*',log)
        results.append('cluster 1 check '+idx+' '+(' | '.join(hits) if hits else 'not observed'))
    results.append('A daemon read does not confirm its internal policy. A wireless vote does not measure charging power. CPU hw-trip values are thresholds in mC.')
    out=Path('myron-r14-check-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.txt')
    out.write_text('\n'.join(results)+'\n',encoding='utf-8')
    print('\n'.join(results))
    print('Saved locally',out.resolve())

if __name__=='__main__':
    try:main()
    except (OSError,RuntimeError,sp.SubprocessError) as error:
        sys.exit('R14 collect stopped '+str(error))
