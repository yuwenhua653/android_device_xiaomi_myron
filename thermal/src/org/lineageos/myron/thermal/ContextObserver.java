/*
 * SPDX-License-Identifier: Apache-2.0
 * Scene categories adapted from lolipuru/device_xiaomi_myron-extra, ab1a11d4.
 */
package org.lineageos.myron.thermal;

import android.app.ActivityTaskManager;
import android.app.Application;
import android.app.KeyguardManager;
import android.app.TaskStackListener;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ApplicationInfo;
import android.media.AudioManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.PowerManager;
import android.os.Process;
import android.os.RemoteException;
import android.os.SystemProperties;
import android.os.UserHandle;
import android.util.Log;

/** Supplemental context only. The kernel always gives streaming and GAME priority. */
public final class ContextObserver extends Application {
    private static final String TAG = "MyronThermalContext";
    private static final String PROPERTY = "sys.myron.thermal.context";
    private static final long REFRESH_MS = 40_000; // Kernel lease is 90 seconds.
    private Handler worker;
    private AudioManager audio;
    private KeyguardManager keyguard;
    private PowerManager power;
    private int previous = -1;
    private boolean hasTasks, hasAudio, hasScreen, stopped;
    private volatile boolean watchTasks;

    private final Runnable change = () -> {
        if (watchTasks) evaluate(false);
    };
    private final Runnable refresh = () -> evaluate(true);
    private final AudioManager.OnModeChangedListener modeListener = mode -> evaluate(false);

    private final TaskStackListener tasks = new TaskStackListener() {
        @Override public synchronized void onTaskStackChanged() {
            // Coalesce bursts without postponing an update indefinitely.
            if (watchTasks && !worker.hasCallbacks(change)) worker.postDelayed(change, 250);
        }
    };

    private final BroadcastReceiver screen = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            evaluate(false);
        }
    };

    @Override public void onCreate() {
        super.onCreate();
        if (!"myron".equals(Build.DEVICE) || UserHandle.myUserId() != UserHandle.USER_SYSTEM) {
            return;
        }
        HandlerThread thread = new HandlerThread(TAG, Process.THREAD_PRIORITY_BACKGROUND);
        thread.start();
        worker = new Handler(thread.getLooper());
        worker.post(this::register);
    }

    private void register() {
        try {
            audio = getSystemService(AudioManager.class);
            keyguard = getSystemService(KeyguardManager.class);
            power = getSystemService(PowerManager.class);
            if (audio == null || power == null || keyguard == null) {
                throw new IllegalStateException("System services unavailable");
            }
            ActivityTaskManager.getService().registerTaskStackListener(tasks);
            hasTasks = true;
            audio.addOnModeChangedListener(worker::post, modeListener);
            hasAudio = true;
            IntentFilter filter = new IntentFilter(Intent.ACTION_SCREEN_ON);
            filter.addAction(Intent.ACTION_SCREEN_OFF);
            filter.addAction(Intent.ACTION_USER_PRESENT);
            registerReceiver(screen, filter, null, worker, Context.RECEIVER_NOT_EXPORTED);
            hasScreen = true;
        } catch (RemoteException | RuntimeException e) {
            stop(e, true);
            return;
        }
        evaluate(true);
    }

    private void stop(Exception cause, boolean clear) {
        stopped = true;
        watchTasks = false;
        worker.removeCallbacksAndMessages(null);
        Log.w(TAG, "Context disabled, Power HAL remains active (" +
                cause.getClass().getSimpleName() + ")");
        // Clear a previous lease after a query or registration failure. Never
        // retry a denied property write. The kernel expires any orphaned lease.
        if (clear && previous != 0) {
            try {
                SystemProperties.set(PROPERTY, "0");
            } catch (RuntimeException ignored) { }
        }
        if (hasScreen) {
            try {
                unregisterReceiver(screen);
            } catch (RuntimeException ignored) { }
        }
        if (hasAudio) {
            try {
                audio.removeOnModeChangedListener(modeListener);
            } catch (RuntimeException ignored) { }
        }
        if (hasTasks) {
            try {
                ActivityTaskManager.getService().unregisterTaskStackListener(tasks);
            } catch (RemoteException | RuntimeException ignored) { }
        }
        worker.getLooper().quitSafely();
    }

    private int context() throws RemoteException {
        switch (audio.getMode()) {
            case AudioManager.MODE_IN_CALL:
            case AudioManager.MODE_CALL_SCREENING:
            case AudioManager.MODE_CALL_REDIRECT:
                watchTasks = false;
                return 5;
            case AudioManager.MODE_IN_COMMUNICATION:
            case AudioManager.MODE_COMMUNICATION_REDIRECT:
                watchTasks = false;
                return 14;
            default:
                break;
        }
        // A task behind the lock screen is not a foreground map or video.
        watchTasks = power.isInteractive() && !keyguard.isKeyguardLocked();
        if (!watchTasks) return 0;
        ActivityTaskManager.RootTaskInfo root = ActivityTaskManager.getService()
                .getFocusedRootTaskInfo();
        if (root == null || root.userId != UserHandle.USER_SYSTEM || root.topActivityInfo == null
                || root.topActivityInfo.applicationInfo == null) return 0;
        int category = root.topActivityInfo.applicationInfo.category;
        if (category == ApplicationInfo.CATEGORY_MAPS) return 10;
        if (category == ApplicationInfo.CATEGORY_VIDEO) return 11;
        return 0;
    }

    private void evaluate(boolean renew) {
        if (stopped) return;
        final int next;
        try {
            next = context();
        } catch (RemoteException | RuntimeException e) {
            stop(e, true);
            return;
        }
        if (next == previous && !renew) return;
        worker.removeCallbacks(refresh);
        try {
            SystemProperties.set(PROPERTY, Integer.toString(next));
            previous = next;
        } catch (RuntimeException e) {
            stop(e, false);
            return;
        }
        // Handler delays do not wake a suspended phone. A dead observer loses its lease.
        if (next != 0) worker.postDelayed(refresh, REFRESH_MS);
    }
}
