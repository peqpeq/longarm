package ee.nikita.remote;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** The computers this phone is connected to (none, one or more), kept in private storage. */
final class Config {
    static final class Computer {
        final String id, name, url, token;

        Computer(JSONObject o) throws org.json.JSONException {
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

    static synchronized List<Computer> all(Context c) {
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

    /** Add the computers received while connecting; a known id is replaced. */
    static synchronized void add(Context c, JSONArray received) throws org.json.JSONException {
        JSONArray list = saved(c);
        next:
        for (int n = 0; n < received.length(); n++) {
            JSONObject one = received.getJSONObject(n);
            new Computer(one);      // refuse incomplete entries
            for (int i = 0; i < list.length(); i++) {
                if (list.getJSONObject(i).getString("id").equals(one.getString("id"))) {
                    list.put(i, one);
                    continue next;
                }
            }
            list.put(one);
        }
        save(c, list);
    }

    static synchronized void remove(Context c, int h) {
        JSONArray list = saved(c);
        list.remove(h);
        save(c, list);
    }

    static int count(Context c) { return all(c).size(); }

    static Computer get(Context c, int h) { return all(c).get(h); }

    static String name(Context c, int h) { return get(c, h).name; }

    /** -1 when there is no computer with this id. */
    static int indexOf(Context c, String id) {
        for (int i = 0; i < count(c); i++) if (get(c, i).id.equals(id)) return i;
        return -1;
    }

    private Config() { }
}
