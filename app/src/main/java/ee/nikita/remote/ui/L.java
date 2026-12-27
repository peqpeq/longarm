package ee.nikita.remote.ui;

import ee.nikita.remote.net.Api;

import android.content.Context;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import org.json.JSONException;
import org.json.JSONObject;

/** Texts in the chosen language. The source texts are English; assets/lang/*.json translate them. */
public final class L {
    public static final String[] CODES = {"", "en", "ru", "et"};      // "" follows the system
    private static JSONObject table = new JSONObject();
    private static String language = "en";

    private L() { }

    public static void load(Context c) {
        language = chosen(c);
        if (language.isEmpty()) language = Locale.getDefault().getLanguage();
        if (!language.equals("ru") && !language.equals("et")) language = "en";
        table = new JSONObject();
        if (language.equals("en")) return;
        try (InputStream in = c.getAssets().open("lang/" + language + ".json")) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            Api.copy(in, out);
            table = new JSONObject(out.toString("UTF-8"));
        } catch (IOException | JSONException e) {
            language = "en";
        }
    }

    public static String language() { return language; }

    /** For speech recognition and the like. */
    public static String locale() { return language.equals("ru") ? "ru-RU" : language.equals("et") ? "et-EE" : "en-US"; }

    private static String chosen(Context c) { return c.getSharedPreferences("s", 0).getString("language", ""); }

    public static void choose(Context c, String code) {
        c.getSharedPreferences("s", 0).edit().putString("language", code).apply();
        load(c.getApplicationContext());
    }

    public static String name(String code) {
        return code.equals("en") ? "English" : code.equals("ru") ? "Русский" : code.equals("et") ? "Eesti" : t("System language");
    }

    public static String chosenName(Context c) { return name(chosen(c)); }

    /** The translation; every {} is replaced by the next value. */
    public static String t(String text, Object... values) {
        String found = table.optString(text, text);
        if (values.length == 0) return found;
        StringBuilder filled = new StringBuilder();
        int from = 0;
        for (Object value : values) {
            int at = found.indexOf("{}", from);
            if (at < 0) break;
            filled.append(found, from, at).append(value);
            from = at + 2;
        }
        return filled.append(found.substring(from)).toString();
    }
}
