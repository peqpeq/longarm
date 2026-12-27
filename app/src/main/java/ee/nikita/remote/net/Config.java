package ee.nikita.remote.net;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** The computers this phone is connected to (none, one or more), kept in private storage. */
public final class Config {
    public static final class Computer {
        public final String id, name, url, token;

        public Computer(JSONObject o) throws org.json.JSONException {
            id = o.getString("id");
            name = o.getString("name");
            url = o.getString("url");
            token = o.getString("token");
        }
    }

    private static List<Computer> computers;

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("config", 0); }

    private static JSONArray saved(Context c) {
        try { return new JSONArray(prefs(c).getString("computers", "[]")); }
        catch (org.json.JSONException e) { return new JSONArray(); }
    }

    private static void save(Context c, JSONArray list) {
        prefs(c).edit().putString("computers", list.toString()).apply();
        computers = null;
    }

    public static synchronized List<Computer> all(Context c) {
        if (computers == null) {
            List<Computer> read = new ArrayList<>();
            JSONArray list = saved(c);
            for (int i = 0; i < list.length(); i++) {
                try { read.add(new Computer(list.getJSONObject(i))); } catch (org.json.JSONException ignored) { }
            }
            computers = read;
        }
        return computers;
    }

    /** The computers received while connecting: they are the whole network. */
    public static synchronized void connect(Context c, JSONArray received, double version) throws org.json.JSONException {
        for (int i = 0; i < received.length(); i++) new Computer(received.getJSONObject(i));      // refuse incomplete entries
        prefs(c).edit().putString("version", String.valueOf(version)).apply();
        save(c, received);
    }

    /** A newer list from one of the computers; true when something on screen has to change. */
    public static synchronized boolean update(Context c, JSONArray received, double version) throws org.json.JSONException {
        if (received.length() == 0 || version <= Double.parseDouble(prefs(c).getString("version", "0"))) return false;
        String token = get(c, 0).token;
        for (int i = 0; i < received.length(); i++) received.getJSONObject(i).put("token", token);
        String before = describe(c);
        connect(c, received, version);
        return !describe(c).equals(before);
    }

    private static String describe(Context c) {
        StringBuilder all = new StringBuilder();
        for (Computer one : all(c)) all.append(one.id).append('|').append(one.name).append('|').append(one.url).append(';');
        return all.toString();
    }

    public static int count(Context c) { return all(c).size(); }

    public static Computer get(Context c, int h) { return all(c).get(h < count(c) ? h : 0); }      // a widget may hold an old index

    public static String name(Context c, int h) { return get(c, h).name; }

    /** -1 when there is no computer with this id. */
    public static int indexOf(Context c, String id) {
        for (int i = 0; i < count(c); i++) if (get(c, i).id.equals(id)) return i;
        return -1;
    }

    private Config() { }
}
