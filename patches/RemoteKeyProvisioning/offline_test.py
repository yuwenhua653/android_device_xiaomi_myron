#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile the actual patched Worker with minimal stubs and a local fake URL handler.
No device, credentials, DNS queries, or network sockets are used. JDK 17 or newer.
"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context {}',
    'android/media/UnsupportedSchemeException.java':
        'package android.media; public class UnsupportedSchemeException extends Exception {}',
    'android/media/DeniedByServerException.java':
        'package android.media; public class DeniedByServerException extends Exception {}',
    'android/media/MediaDrm.java': r'''
package android.media;
public class MediaDrm implements AutoCloseable {
    public static int needed = 1;
    public static int responses;
    public static boolean denied;
    public MediaDrm(java.util.UUID id) throws UnsupportedSchemeException {}
    public String getPropertyString(String field) {
        if (field.equals("systemId")) return responses >= needed ? "7" : "2147483647";
        return needed == 2 ? "Sigma" : "BootCertificateChain";
    }
    public ProvisionRequest getProvisionRequest() { return new ProvisionRequest(); }
    public void provideProvisionResponse(byte[] reply) throws DeniedByServerException {
        if (denied) throw new DeniedByServerException();
        if (!java.util.Arrays.equals(reply, new byte[] {1,2,3})) throw new AssertionError();
        responses++;
    }
    public static class ProvisionRequest {
        public String getDefaultUrl() { return "mock://local.invalid/provision"; }
        public byte[] getData() { return new byte[] {65,66,67}; }
    }
    public void close() {}
}''',
    'android/os/Build.java': r'''
package android.os;
public final class Build {
    public static String DEVICE = "myron", MODEL = "mock", ID = "id", TYPE = "test";
    public static final class VERSION { public static String RELEASE = "17"; }
}''',
    'android/util/Log.java': r'''
package android.util;
public class Log {
    public static int i(String t, String s) {return 0;}
    public static int e(String t, String s) {return 0;}
    public static int e(String t, String s, Throwable e) {return 0;}
    public static int w(String t, String s, Throwable e) {return 0;}
}''',
    'androidx/annotation/NonNull.java': 'package androidx.annotation; public @interface NonNull {}',
    'androidx/work/WorkerParameters.java': 'package androidx.work; public class WorkerParameters {}',
    'androidx/work/Worker.java': r'''
package androidx.work;
public abstract class Worker {
    public Worker(android.content.Context c, WorkerParameters p) {}
    public volatile boolean stopped;
    public int attempts;
    public final int getRunAttemptCount() { return attempts; }
    public abstract Result doWork();
    public final boolean isStopped() { return stopped; }
    public void onStopped() {}
    public final void stop() { stopped = true; onStopped(); }
    public enum Result {
        SUCCESS, RETRY, FAIL;
        public static Result success() { return SUCCESS; }
        public static Result retry() { return RETRY; }
        public static Result failure() { return FAIL; }
    }
}''',
    'com/android/rkpd/flags/Flags.java': r'''
package com.android.rkpd.flags;
public class Flags { public static boolean enableWidevineMultipleRoundTrips() { return true; } }''',
    'Test.java': r'''
import android.media.MediaDrm;
import android.os.Build;
import androidx.work.Worker.Result;
import com.android.rkpdapp.provisioner.WidevineProvisioner;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

public class Test {
    static String mode;
    static volatile FakeConnection latest;
    static volatile int attempts;
    static volatile CountDownLatch start;
    static final Thread controller = Thread.currentThread();
    static void check(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
    }
    static class FakeConnection extends HttpURLConnection {
        final ByteArrayOutputStream out = new ByteArrayOutputStream();
        final CountDownLatch closed = new CountDownLatch(1);
        volatile boolean disconnectedOnController;
        FakeConnection(URL u) { super(u); }
        public boolean usingProxy() { return false; }
        public void connect() {}
        public void disconnect() {
            if (Thread.currentThread() == controller) disconnectedOnController = true;
            closed.countDown();
        }
        public OutputStream getOutputStream() throws IOException {
            attempts++;
            check(getRequestMethod().equals("POST"), "unchanged POST");
            check(getConnectTimeout() == (Build.DEVICE.equals("myron") ? 4000 : 20000), "connect");
            check(getReadTimeout() == 20000, "read");
            start.countDown();
            if (mode.equals("hang")) {
                try {
                    if (!closed.await(26, TimeUnit.SECONDS)) throw new AssertionError("no cancel");
                } catch (InterruptedException e) { throw new AssertionError(e); }
                throw new SocketTimeoutException("cancelled");
            }
            if (mode.equals("io")) throw new IOException("offline");
            return out;
        }
        public int getResponseCode() {
            check(out.toString(StandardCharsets.US_ASCII).equals("{ \"signedRequest\": \"ABC\"}"),
                    "unmodified request");
            return mode.equals("server") ? 503 : 200;
        }
        public InputStream getInputStream() {
            return new ByteArrayInputStream(mode.equals("empty") ? new byte[0] : new byte[] {1,2,3});
        }
    }
    static WidevineProvisioner begin(String m) {
        mode = m; latest = null; attempts = 0; start = new CountDownLatch(1);
        MediaDrm.needed = 1; MediaDrm.responses = 0; MediaDrm.denied = false;
        return new WidevineProvisioner(null, null);
    }
    public static void main(String[] args) throws Exception {
        URL.setURLStreamHandlerFactory(protocol -> {
            if (!protocol.equals("mock")) throw new AssertionError("real URL");
            return new URLStreamHandler() {
                protected URLConnection openConnection(URL u) {
                    return latest = new FakeConnection(u);
                }
            };
        });
        check(begin("ok").doWork() == Result.SUCCESS && MediaDrm.responses == 1, "success");
        check(latest.closed.getCount() == 0, "connection release");
        WidevineProvisioner w = begin("ok"); MediaDrm.needed = 2;
        check(w.doWork() == Result.SUCCESS && attempts == 2, "two rounds");
        w = begin("ok"); MediaDrm.needed = 0;
        check(w.doWork() == Result.SUCCESS && attempts == 0, "already provisioned");
        w = begin("ok"); MediaDrm.denied = true;
        check(w.doWork() == Result.FAIL, "denial");
        for (String m : new String[] {"server","empty","io"}) {
            check(begin(m).doWork() == Result.RETRY && MediaDrm.responses == 0, m);
        }
        w = begin("io"); w.attempts = 3;
        check(w.doWork() == Result.FAIL, "retry limit");
        Build.DEVICE = "nezha";
        check(begin("ok").doWork() == Result.SUCCESS, "other device");
        Build.DEVICE = "myron";
        w = begin("ok"); w.stop();
        check(w.doWork() != Result.SUCCESS && attempts == 0, "stopped");
        final WidevineProvisioner stopped = begin("hang");
        FutureTask<Result> run = new FutureTask<>(stopped::doWork);
        Thread worker = new Thread(run, "fake worker");
        worker.start();
        check(start.await(2,TimeUnit.SECONDS), "request start");
        stopped.stop();
        check(run.get(2,TimeUnit.SECONDS) == Result.RETRY, "cancel blocked connection");
        check(!latest.disconnectedOnController, "disconnect ran on controller");
        worker.join();
        System.out.println("PASS request flow, rejection, retry limit, two rounds, device scope, stop");
        w = begin("hang");
        long before = System.nanoTime();
        check(w.doWork() == Result.RETRY && MediaDrm.responses == 0, "deadline retry");
        long elapsed = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - before);
        check(elapsed >= 19000 && elapsed < 24000, "deadline " + elapsed);
        System.out.println("PASS blocked connection disconnected after " + elapsed + " ms");
    }
}''',
}

def main():
    source = Path(sys.argv[1]).resolve()
    if source.is_dir():
        source /= 'app/src/com/android/rkpdapp/provisioner/WidevineProvisioner.java'
    with TemporaryDirectory() as scratch:
        work = Path(scratch)
        for path, contents in STUBS.items():
            path = work / path
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(contents, encoding='utf-8')
        subprocess.run(['javac', '-source', '17', '-target', '17', '-d', str(work), str(source), *STUBS],
                       cwd=work, check=True, timeout=45)
        subprocess.run(['java', '-cp', str(work), 'Test'], cwd=work, check=True, timeout=40)

if __name__ == '__main__':
    main()
