#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the Myron framework bridge with the real edited method and stock hint file."""
import argparse, json, shutil, subprocess, tempfile
from pathlib import Path
CAM = 'services/core/java/com/android/server/camera/CameraServiceProxy.java'

def require(value, detail):
    if not value:
        raise ValueError(detail)

def checks(top, cfg):
    src = (top/'frameworks/base'/CAM).read_text()
    require(src.count("postMyronStreamingHint();")==2, 'unexpected event hook count')
    require('mActiveCameraUsage.clear();\n            if (!wasEmpty) {\n                postMyronStreamingHint();' in src, 'missing camera death hook')
    require('boolean isEmpty = mActiveCameraUsage.isEmpty();\n            if (wasEmpty != isEmpty) {\n                postMyronStreamingHint();' in src, 'missing active edge hook')
    require('mActiveCameraUsage.put(cameraId, newEvent)' in src and 'mActiveCameraUsage.remove(cameraId)' in src, 'different session accounting')
    require('import android.hardware.power.Mode;' in src and 'import android.os.PowerManagerInternal;' in src, 'invalid imports')
    power = top/'frameworks/base/core/java/android/os/PowerManagerInternal.java'
    require('abstract void setPowerMode(int mode, boolean enabled)' in power.read_text(), 'power mode API mismatch')
    first = src.index('    private boolean mMyronStreamingRequested;')
    method = src[first:src.index('    private void updateFeatureCombinationQuery(', first)]
    require('if (!"myron".equals(android.os.Build.DEVICE))' in method and 'power.setPowerMode(Mode.CAMERA_STREAMING_LOW, active);' in method,'scope or mode changed')
    require('synchronized (mLock) {\n                active = !mActiveCameraUsage.isEmpty();\n            }' in method,'camera state must be read inside lock')
    data=json.loads(cfg.read_text())
    scene, = [n for n in data['Nodes'] if n['Name']=='MyronThermalScene']
    require(scene['Values']==['15','19','0'] and scene['DefaultIndex']==2 and scene['ResetOnInit'], 'scene priority')
    low={r['Node']:r['Value'] for r in data['Actions'] if r.get('Node') and r['PowerHint']=='CAMERA_STREAMING_LOW' and r['Duration']==0}
    require(low.get('MyronThermalScene')=='15', 'Low streaming is not mapped to camera')
    for suf, expected in [('DdrSampleMs','33'), ('DdrAbScale','50'), ('DdrIoPercent','200'), ('Cpu0CpufreqWaltHispeedLoad','99')]:
        require([v for k,v in low.items() if k.endswith(suf)]==[expected],'incorrect observed hint node ' + suf)
    print('PASS camera source, power API, priority 15/19/0 and four observable LOW parameters')
    return method

def java_test(top,method):
    base=top/'prebuilts/jdk'
    jdks=[base/f'jdk{v}/linux-x86/bin' for v in (21, 17, 25)]
    if shutil.which('javac'):jdks.append(Path(shutil.which('javac')).parent)
    spec=next((p for p in jdks if (p/'javac').is_file() and (p/'java').is_file()),None)
    require(spec,'A full JDK is required for the camera callback regression')
    java=r'''
import java.util.*;
public class CameraEvents {
    static String TAG="test";
    static class Mode {static final int CAMERA_STREAMING_LOW=12;}
    static class android {static class os {static class Build {static String DEVICE="myron";}}}
    static class Slog {static void w(String t,String s){}static void i(String t,String s){}}
    Object mLock=new Object();
    static class LocalServices {
        static PowerManagerInternal service;
        static PowerManagerInternal getService(Class<?> cls){return service;}
    }
    final List<Boolean> calls = new ArrayList<>();
    final class PowerManagerInternal {
        void setPowerMode(int mode, boolean enabled){
            if(Thread.holdsLock(mLock) || mode!=Mode.CAMERA_STREAMING_LOW)throw new AssertionError("under lock");
            calls.add(enabled);
        }
    }
    final Queue<Runnable> queue=new ArrayDeque<>();
    final class Handler {void post(Runnable r){queue.add(r);}}
    final Handler mHandler=new Handler();
    final Set<String> mActiveCameraUsage=new HashSet<>();
''' +method+r'''
    void update(String camera,boolean active){
        synchronized(mLock){
            boolean wasEmpty=mActiveCameraUsage.isEmpty();
            if(active)mActiveCameraUsage.add(camera);else mActiveCameraUsage.remove(camera);
            if(wasEmpty!=mActiveCameraUsage.isEmpty())postMyronStreamingHint();
        }
    }
    void death(){
        synchronized(mLock){
            boolean wasEmpty=mActiveCameraUsage.isEmpty();
            mActiveCameraUsage.clear();
            if(!wasEmpty)postMyronStreamingHint();
        }
    }
    void drain(Boolean... expected){
        while(!queue.isEmpty())queue.remove().run();
        if(!calls.equals(Arrays.asList(expected)))throw new AssertionError(calls.toString());
        calls.clear();
    }
    void test(){
        LocalServices.service=new PowerManagerInternal();
        update("a",true);drain(true);
        update("a",true);update("b",true);update("a",false);drain();
        update("b",false);drain(false);
        update("a",true);update("a",false);drain();
        update("b",true);drain(true);
        death();drain(false);
        update("a",true);death();drain();
        update("b",true);drain(true);
        update("b",false);update("c",true);drain();
        death();drain(false);
        android.os.Build.DEVICE="nezha";
        update("a",true);drain();death();drain();
        android.os.Build.DEVICE="myron";
        LocalServices.service=null;
        update("b",true);drain();death();drain();
        System.out.println("PASS Myron camera callback, duplicate/overlap, close, stale events, service death, non-Myron, missing service, lock checks");
    }
    public static void main(String[] args){new CameraEvents().test();}
}
'''
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'CameraEvents.java'
        p.write_text(java)
        subprocess.run([spec/'javac','-proc:none','-d',d,p],check=True,timeout=45)
        subprocess.run([spec/'java','-cp',d,'CameraEvents'],check=True,timeout=25)

if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('top',type=Path)
    ap.add_argument('cfg',type=Path)
    ap.add_argument('--source-only',action='store_true')
    a=ap.parse_args()
    production=checks(a.top,a.cfg)
    if not a.source_only:java_test(a.top,production)
