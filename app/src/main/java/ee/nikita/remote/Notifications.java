package ee.nikita.remote;

import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;

import android.app.Notification;
import android.content.ComponentName;
import android.content.Context;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

/** Sends new notifications and incoming calls to the computers, when the owner switched it on. */
public class Notifications extends NotificationListenerService {
    private final ExecutorService out = Executors.newFixedThreadPool(2);
    private final Map<String, String> sent = new HashMap<>();      // key -> what was sent, to skip repeats
    private final Set<String> calls = new HashSet<>();

    public static boolean enabled(Context c) { return c.getSharedPreferences("s", 0).getBoolean("notify", false); }

    public static void enable(Context c, boolean on) { c.getSharedPreferences("s", 0).edit().putBoolean("notify", on).apply(); }

    /** Whether Android lets this app read notifications. */
    public static boolean granted(Context c) {
        String allowed = Settings.Secure.getString(c.getContentResolver(), "enabled_notification_listeners");
        return allowed != null && allowed.contains(new ComponentName(c, Notifications.class).flattenToString());
    }

    @Override public void onNotificationPosted(StatusBarNotification s) {
        if (!enabled(this) || s.getPackageName().equals(getPackageName())) return;
        Notification n = s.getNotification();
        boolean call = Notification.CATEGORY_CALL.equals(n.category);
        int noise = Notification.FLAG_ONGOING_EVENT | Notification.FLAG_FOREGROUND_SERVICE | Notification.FLAG_GROUP_SUMMARY;
        if (!call && ((n.flags & noise) != 0 || Notification.CATEGORY_PROGRESS.equals(n.category)
                || Notification.CATEGORY_TRANSPORT.equals(n.category) || Notification.CATEGORY_SERVICE.equals(n.category))) return;
        String title = line(n, Notification.EXTRA_TITLE), text = line(n, Notification.EXTRA_TEXT);
        if (title.isEmpty() && text.isEmpty()) return;
        String what = title + "\n" + (call ? "" : text);      // a call updates its timer: once is enough
        if (what.equals(sent.put(s.getKey(), what))) return;
        if (call) calls.add(s.getKey());
        try {
            send(new JSONObject().put("key", s.getKey()).put("app", appName(s.getPackageName()))
                .put("title", title).put("text", text).put("call", call));
        } catch (Exception ignored) { }
    }

    @Override public void onNotificationRemoved(StatusBarNotification s) {
        sent.remove(s.getKey());
        if (!calls.remove(s.getKey())) return;      // only a finished call closes its window on the computer
        try { send(new JSONObject().put("key", s.getKey()).put("removed", true)); }
        catch (Exception ignored) { }
    }

    private static String line(Notification n, String key) {
        CharSequence s = n.extras.getCharSequence(key);
        return s == null ? "" : s.toString();
    }

    private String appName(String name) {
        try { return getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(name, 0)).toString(); }
        catch (Exception e) { return name; }
    }

    private void send(JSONObject body) {
        for (int i = 0; i < Config.count(this); i++) {
            final int h = i;
            out.execute(() -> {
                try { Api.json(this, h, "/notify", body, 5000); }
                catch (Exception ignored) { }      // a computer that is off simply misses it
            });
        }
    }
}
