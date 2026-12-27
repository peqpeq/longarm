package ee.nikita.remote;

import android.content.Context;
import java.io.*;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** The computers this phone controls, read from assets/computers.json (one or more). */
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

    static synchronized List<Computer> all(Context c) {
        if (computers == null) {
            try (InputStream in = c.getAssets().open("computers.json")) {
                ByteArrayOutputStream text = new ByteArrayOutputStream();
                Api.copy(in, text);
                JSONArray list = new JSONArray(text.toString("UTF-8"));
                List<Computer> read = new ArrayList<>();
                for (int i = 0; i < list.length(); i++) read.add(new Computer(list.getJSONObject(i)));
                computers = read;
            } catch (Exception e) {
                throw new IllegalStateException("assets/computers.json is missing or broken", e);
            }
        }
        return computers;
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
