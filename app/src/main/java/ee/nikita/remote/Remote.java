package ee.nikita.remote;

import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.Tailscale;
import ee.nikita.remote.ui.L;
import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.widget.RemoteViews;
import org.json.JSONObject;

/** Home screen widget: controls one computer, switched by the chip on top. */
public class Remote extends AppWidgetProvider {
    public static final int[] BUTTONS = {R.id.w_prev, R.id.w_play, R.id.w_next, R.id.w_mute, R.id.w_mic, R.id.w_out, R.id.w_mon, R.id.w_lock};
    public static final String[] PATHS = {"/prev", "/pause", "/next", "/mute", "/mic-mute", "/output", "", "/lock"};

    public static final int[] SCALE = {R.id.s0, R.id.s1, R.id.s2, R.id.s3, R.id.s4, R.id.s5, R.id.s6, R.id.s7, R.id.s8, R.id.s9};

    public static int host(Context c) { return c.getSharedPreferences("w", 0).getInt("host", 0) % Math.max(Config.count(c), 1); }

    @Override public void onUpdate(Context c, AppWidgetManager m, int[] ids) {
        render(c, host(c), null, "…");
        run(c, () -> fetch(c, "/status"));
    }

    @Override public void onReceive(Context c, Intent i) {
        String what = i.getAction();
        if (!"cmd".equals(what) && !"swap".equals(what)) { super.onReceive(c, i); return; }
        if (what.equals("swap")) {
            c.getSharedPreferences("w", 0).edit().putInt("host", i.getIntExtra("to", 0)).apply();
            render(c, host(c), null, "…");
        }
        String path = what.equals("swap") ? "/status" : i.getStringExtra("path");
        run(c, () -> fetch(c, path));
    }

    public void run(Context c, Runnable r) {
        PendingResult pr = goAsync();
        new Thread(() -> { try { r.run(); } finally { pr.finish(); } }).start();
    }

    public static void fetch(Context c, String path) {
        if (Config.count(c) == 0) return;
        int h = host(c);
        if (path.isEmpty()) path = c.getSharedPreferences("w", 0).getBoolean("mon" + h, true) ? "/monitors-off" : "/monitors-on";
        try {
            JSONObject body = path.equals("/status") ? null : new JSONObject();
            if (path.startsWith("vol:")) {      // a segment of the volume scale
                body = new JSONObject().put("action", "volume").put("arg", path.substring(4));
                path = "/act";
            }
            render(c, h, Api.json(c, h, path, body, 6000), null);
        } catch (Exception e) {
            JSONObject blocked = Api.blockedState(e);
            render(c, h, blocked, blocked == null ? L.t("offline") : null);
        }
    }

    /** The app pushes fresh state here as well, so the widget does not lag behind. */
    public static void render(Context c, int h, JSONObject s) { render(c, h, s, s == null ? L.t("offline") : null); }

    public static void render(Context c, int h, JSONObject s, String note) {
        if (h != host(c) || h >= Config.count(c)) return;
        AppWidgetManager m = AppWidgetManager.getInstance(c);
        int[] ids = m.getAppWidgetIds(new ComponentName(c, Remote.class));
        if (ids.length == 0) return;
        boolean blocked = s != null && s.optBoolean("blocked"), online = s != null && !blocked;
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
        String name = Config.name(c, h);
        int next = (h + 1) % Config.count(c);      // the chip cycles through the computers
        v.setTextViewText(R.id.host, online ? "● " + name : name);
        if (online) {
            c.getSharedPreferences("w", 0).edit().putBoolean("mon" + h, s.optBoolean("monitors", true)).apply();
            String title = s.optString("title");
            v.setTextViewText(R.id.media, title.isEmpty() ? L.t("Nothing is playing") : title);
            boolean muted = s.optBoolean("muted"), mic = !s.optBoolean("mic_muted"), mon = s.optBoolean("monitors", true), locked = s.optBoolean("locked");
            v.setImageViewResource(R.id.w_play, s.optBoolean("playing") ? R.drawable.ic_pause : R.drawable.ic_playone);
            v.setImageViewResource(R.id.w_mute, muted ? R.drawable.ic_vol_off : R.drawable.ic_vol);
            toggle(v, R.id.w_mic, mic ? R.drawable.ic_mic : R.drawable.ic_mic_off, !mic);
            toggle(v, R.id.w_mon, mon ? R.drawable.ic_mon_on : R.drawable.ic_mon_off, !mon);
            toggle(v, R.id.w_lock, R.drawable.ic_lock, locked);
        } else {
            v.setTextViewText(R.id.media, blocked ? L.t("Access is closed on the computer") : !Tailscale.on() ? L.t("Switch Tailscale on") : "…".equals(note) ? L.t("Updating…") : L.t("Offline"));
        }
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        for (int k = 0; k < BUTTONS.length; k++)
            v.setOnClickPendingIntent(BUTTONS[k], PendingIntent.getBroadcast(c, k,
                new Intent(c, Remote.class).setAction("cmd").putExtra("path", PATHS[k]), flags));
        int filled = online ? (s.optInt("volume") + 5) / 10 : 0;
        for (int k = 0; k < SCALE.length; k++) {
            v.setInt(SCALE[k], "setBackgroundResource", k < filled ? R.drawable.seg_on : R.drawable.seg_off);
            v.setOnClickPendingIntent(SCALE[k], PendingIntent.getBroadcast(c, 20 + k,
                new Intent(c, Remote.class).setAction("cmd").putExtra("path", "vol:" + (k + 1) * 10), flags));
        }
        // unlocking needs a fingerprint, so it goes through the app
        if (online && s.optBoolean("locked")) v.setOnClickPendingIntent(R.id.w_lock, app(c, 201, h, "unlock", flags));
        v.setOnClickPendingIntent(R.id.media, app(c, 200, h, null, flags));
        v.setOnClickPendingIntent(R.id.host, PendingIntent.getBroadcast(c, 92 + next,
            new Intent(c, Remote.class).setAction("swap").putExtra("to", next), flags));
        v.setOnClickPendingIntent(R.id.refresh, PendingIntent.getBroadcast(c, 91,
            new Intent(c, Remote.class).setAction("cmd").putExtra("path", "/status"), flags));
        m.updateAppWidget(ids, v);
    }

    /** An icon button that turns purple when it is in the unusual state. */
    public static void toggle(RemoteViews v, int id, int icon, boolean lit) {
        v.setImageViewResource(id, icon);
        v.setInt(id, "setBackgroundResource", lit ? R.drawable.btn_on : android.R.color.transparent);
    }

    public static PendingIntent app(Context c, int code, int h, String extra, int flags) {
        Intent i = new Intent(c, Main.class).putExtra("host", h).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        if (extra != null) i.putExtra(extra, true);
        return PendingIntent.getActivity(c, code, i, flags);
    }
}
