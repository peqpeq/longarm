package ee.nikita.remote;

import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.ui.L;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.os.*;
import org.json.JSONObject;

/** Waits for "Find my phone" of the computers and rings, also in silent mode. */
public class Finder extends Service {
    private static final String WAITING = "finder", RINGING = "ringing", STOP = "stop";
    private static final int NOTE = 7, ALARM_NOTE = 8;

    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile boolean running;
    private MediaPlayer sound;
    private int volumeBefore = -1, filterBefore = -1;

    public static boolean enabled(Context c) { return c.getSharedPreferences("s", 0).getBoolean("ring", false); }

    public static void enable(Context c, boolean on) {
        c.getSharedPreferences("s", 0).edit().putBoolean("ring", on).apply();
        if (on) start(c);
        else c.stopService(new Intent(c, Finder.class));
    }

    public static void start(Context c) {
        if (enabled(c) && Config.count(c) > 0) c.startForegroundService(new Intent(c, Finder.class));
    }

    /** After a restart of the phone. */
    public static final class Boot extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            if (Intent.ACTION_BOOT_COMPLETED.equals(i.getAction())) start(c);
        }
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i != null && STOP.equals(i.getAction())) {
            silence();
            return START_STICKY;
        }
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(WAITING, L.t("Waiting to be found"),
            NotificationManager.IMPORTANCE_MIN));
        manager.createNotificationChannel(new NotificationChannel(RINGING, L.t("Find device"),
            NotificationManager.IMPORTANCE_HIGH));
        startForeground(NOTE, new Notification.Builder(this, WAITING).setSmallIcon(R.drawable.ic_app_fg)
            .setContentTitle(L.t("The computer can find this phone")).build(),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
        if (!running) {
            running = true;
            for (int h = 0; h < Config.count(this); h++) listen(h);
        }
        return START_STICKY;
    }

    private void listen(int h) {
        new Thread(() -> {
            double since = 0;
            while (running) {
                try {
                    JSONObject got = Api.json(this, h, "/ring?since=" + since, null, 65000);
                    double call = got.optDouble("ring", 0), stop = got.optDouble("stop", 0);
                    if (call > since && running) main.post(() -> ring(Config.name(this, h)));
                    if (stop > since && running) main.post(this::silence);
                    since = Math.max(since, Math.max(call, stop));
                } catch (Exception e) {      // the computer is off or out of reach: try again later
                    SystemClock.sleep(15000);
                }
            }
        }).start();
    }

    private void ring(String who) {
        if (sound != null) return;
        loud();
        for (int kind : new int[]{RingtoneManager.TYPE_ALARM, RingtoneManager.TYPE_RINGTONE}) {      // one may be "none"
            MediaPlayer player = new MediaPlayer();
            try {
                player.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build());
                player.setDataSource(this, RingtoneManager.getDefaultUri(kind));
                player.setLooping(true);
                player.prepare();
                player.start();
                sound = player;
                break;
            } catch (Exception e) {      // without any sound the vibration still says where it is
                player.release();
            }
        }
        getSystemService(Vibrator.class).vibrate(VibrationEffect.createWaveform(new long[]{0, 600, 400}, 0));
        PendingIntent found = PendingIntent.getService(this, 0, new Intent(this, Finder.class).setAction(STOP),
            PendingIntent.FLAG_IMMUTABLE);
        getSystemService(NotificationManager.class).notify(ALARM_NOTE, new Notification.Builder(this, RINGING)
            .setSmallIcon(R.drawable.ic_app_fg).setContentTitle(L.t("{} is looking for the phone", who))
            .setContentText(L.t("Tap to stop")).setContentIntent(found).setDeleteIntent(found).setAutoCancel(true)
            .setCategory(Notification.CATEGORY_ALARM).build());
        main.postDelayed(this::silence, 60_000);
    }

    /** The alarm channel ignores silent mode; "Do not disturb" is lifted too, when the owner allowed that. */
    private void loud() {
        NotificationManager manager = getSystemService(NotificationManager.class);
        if (manager.isNotificationPolicyAccessGranted()
                && manager.getCurrentInterruptionFilter() != NotificationManager.INTERRUPTION_FILTER_ALL) {
            filterBefore = manager.getCurrentInterruptionFilter();
            manager.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_ALL);
        }
        AudioManager audio = getSystemService(AudioManager.class);
        try {
            volumeBefore = audio.getStreamVolume(AudioManager.STREAM_ALARM);
            audio.setStreamVolume(AudioManager.STREAM_ALARM, audio.getStreamMaxVolume(AudioManager.STREAM_ALARM), 0);
        } catch (SecurityException e) {      // "Do not disturb" without that permission
            volumeBefore = -1;
        }
    }

    private void silence() {
        main.removeCallbacksAndMessages(null);
        if (sound != null) {
            sound.release();
            sound = null;
        }
        getSystemService(Vibrator.class).cancel();
        getSystemService(NotificationManager.class).cancel(ALARM_NOTE);
        if (volumeBefore >= 0) getSystemService(AudioManager.class).setStreamVolume(AudioManager.STREAM_ALARM, volumeBefore, 0);
        if (filterBefore >= 0) getSystemService(NotificationManager.class).setInterruptionFilter(filterBefore);
        volumeBefore = filterBefore = -1;
    }

    @Override public void onDestroy() {
        running = false;
        silence();
    }
}
