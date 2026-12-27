package ee.nikita.remote;

import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.net.ConnectException;
import java.net.HttpURLConnection;
import org.json.JSONArray;
import org.json.JSONObject;

/** Free text commands. The history is kept on the phone. */
final class ChatPage extends Page {
    private static final String[] SUGGESTIONS = {"Выключи мониторы", "Что на экране?", "Пауза", "Включи музыку",
        "Переключи звук", "Сверни всё", "Выключи подсветку", "Включи ночной свет", "Заблокируй комп"};

    private final LinearLayout root, messages;
    private final ScrollView scroll;
    private final EditText input;
    private TextView thinking, spent;

    ChatPage(Main app) {
        super(app);
        root = ui.column();
        LinearLayout head = ui.line();
        spent = ui.text("Напишите или скажите", 13, Ui.MUTED);
        spent.setOnClickListener(x -> usageDetails());
        head.addView(spent, ui.lp(0, -2, 1, 6, 0, 0, 0));
        TextView fresh = ui.text("Новый разговор", 13, Ui.ACCENT);
        fresh.setPadding(ui.dp(10), ui.dp(6), ui.dp(6), ui.dp(6));
        fresh.setOnClickListener(x -> reset());
        head.addView(fresh);
        root.addView(head);

        messages = ui.column();
        scroll = ui.scroll(messages);
        root.addView(scroll, ui.lp(-1, 0, 1, 0, 4, 0, 6));
        restore();

        LinearLayout chips = ui.line();
        for (String q : SUGGESTIONS) {
            TextView chip = ui.button(q, Ui.TILE, () -> dictated(q));
            chip.setPadding(ui.dp(12), ui.dp(8), ui.dp(12), ui.dp(8));
            chips.addView(chip, ui.lp(-2, -2, 0, 0, 0, 6, 0));
        }
        HorizontalScrollView strip = new HorizontalScrollView(app);
        strip.setHorizontalScrollBarEnabled(false);
        strip.addView(chips);
        root.addView(strip, ui.lp(-1, -2, 0, 0, 0, 0, 8));

        LinearLayout bar = ui.line();
        input = ui.field("Сообщение");
        input.setMaxLines(4);
        input.setRawInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        input.setImeOptions(EditorInfo.IME_ACTION_SEND);
        input.setOnEditorActionListener((v, a, e) -> { send(); return true; });
        bar.addView(input, ui.lp(0, -2, 1, 0, 0, 6, 0));
        bar.addView(ui.tile(R.drawable.ic_mic, Ui.TILE, "Голос", app::listen), ui.lp(48, 48, 0, 0, 0, 6, 0));
        bar.addView(ui.tile(R.drawable.ic_send, Ui.ACCENT, "Отправить", this::send), ui.lp(48, 48, 0, 0, 0, 0, 0));
        root.addView(bar);
    }

    @Override View view() { return root; }

    void focus() { app.showKeyboard(input, 250); }

    void dictated(String text) {
        input.setText(text);
        send();
    }

    private void send() {
        if (submit(input.getText().toString())) input.setText("");
    }

    /** False when there is nothing to send or the previous request is still running. */
    boolean submit(String text) {
        String q = text.trim();
        if (q.isEmpty() || thinking != null) return false;
        bubble(q, true);
        keep(q, true);
        final TextView wait = thinking = bubble("думаю…", false);
        final String chosen = Config.get(app, app.host).id;
        new Thread(() -> {
            JSONObject got = null;
            String error = null;
            try {
                JSONObject request = new JSONObject().put("text", q).put("host", chosen);
                got = brain("/ask", request, 130000);
            } catch (Exception e) { error = Api.explain(e); }
            final JSONObject reply = got;
            final String failed = error;
            app.runOnUiThread(() -> answer(wait, reply, failed));
        }).start();
        return true;
    }

    private void answer(TextView wait, JSONObject r, String failed) {
        String reply = r == null ? failed : r.optString("reply");
        int tokens = r == null ? 0 : r.optInt("tokens");
        wait.setText(tokens > 0 ? reply + "\n\n" + number(tokens) + " токенов" : reply);
        thinking = null;
        keep(reply, false);
        app.screen.note(reply, 8000);
        toBottom();
        if (r == null) return;
        String shot = r.optString("screen");
        if (app.page != Main.SCREEN && Config.indexOf(app, shot) >= 0) screenshot(Config.indexOf(app, shot));
        JSONArray confirm = r.optJSONArray("confirm");
        if (confirm == null) return;
        for (int i = 0; i < confirm.length(); i++) {
            JSONObject step = confirm.optJSONObject(i);
            int h = Config.indexOf(app, step.optString("target"));
            if (!app.locked && h >= 0) app.confirm(h, "/" + step.optString("action"));
        }
    }

    /** The first computer runs the chat; the next ones step in when it cannot be reached. */
    private JSONObject brain(String path, JSONObject body, int readMs) throws Exception {
        for (int h = 0; ; h++) {
            try { return Api.json(app, h, path, body, readMs); }
            catch (ConnectException e) { if (h + 1 >= Config.count(app)) throw e; }
        }
    }

    private static String number(long n) { return String.format(java.util.Locale.forLanguageTag("ru"), "%,d", n); }

    /** Today's spending of the assistant, shown above the conversation. */
    void showUsage(JSONObject today) {
        if (today == null) return;
        spent.setText(today.optLong("tokens") == 0 ? "Напишите или скажите"
            : "Сегодня " + number(today.optLong("tokens")) + " токенов");
    }

    private static String period(String name, JSONObject p) {
        return name + ": " + number(p.optLong("tokens")) + " токенов, запросов " + p.optInt("requests")
            + String.format(java.util.Locale.US, ", ≈$%.2f", p.optDouble("cost"));
    }

    private void usageDetails() {
        new Thread(() -> {
            try {
                JSONObject u = brain("/usage", null, 8000);
                String text = period("Сегодня", u.getJSONObject("today")) + "\n\n" + period("За месяц", u.getJSONObject("month"))
                    + "\n\n" + period("Всего", u.getJSONObject("total"));
                app.runOnUiThread(() -> ui.ask(text, new String[]{"Закрыть"}, Ui.ACCENT, (Runnable) null));
            } catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }

    private void screenshot(int h) {
        new Thread(() -> {
            try {
                String grant = app.screen.viewGrant(h);
                if (grant.isEmpty()) { askToView(h); return; }
                HttpURLConnection call = Api.open(app, h, "/screen?m=0&g=" + grant, 30000);
                if (call.getResponseCode() == 403) { app.screen.dropViewGrant(h); askToView(h); return; }
                byte[] jpg = Api.read(call);
                Bitmap picture = BitmapFactory.decodeByteArray(jpg, 0, jpg.length);
                app.runOnUiThread(() -> showPicture(h, picture));
            } catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }

    private void askToView(int h) {
        app.runOnUiThread(() -> app.screen.allowView(h, () -> screenshot(h)));
    }

    private void showPicture(int h, Bitmap picture) {
        ImageView v = new ImageView(app);
        v.setImageBitmap(picture);
        v.setAdjustViewBounds(true);
        v.setOnClickListener(x -> { app.selectHost(h); app.show(Main.SCREEN); });
        messages.addView(v, ui.lp(-1, -2, 0, 0, 4, 0, 4));
        v.post(this::toBottom);
    }

    private void toBottom() { scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN)); }

    private TextView bubble(String s, boolean me) {
        TextView t = ui.text(s, 15, Ui.TEXT);
        t.setBackground(ui.shape(me ? Ui.PICKED : Ui.TILE, 18, 0));
        t.setPadding(ui.dp(14), ui.dp(10), ui.dp(14), ui.dp(10));
        t.setTextIsSelectable(true);
        LinearLayout.LayoutParams p = ui.lp(-2, -2, 0, me ? 56 : 0, 4, me ? 0 : 56, 4);
        p.gravity = me ? Gravity.END : Gravity.START;
        messages.addView(t, p);
        toBottom();
        return t;
    }

    private SharedPreferences prefs() { return app.getSharedPreferences("s", 0); }

    private void restore() {
        try {
            JSONArray old = new JSONArray(prefs().getString("chat", "[]"));
            for (int i = 0; i < old.length(); i++) bubble(old.getJSONObject(i).getString("t"), old.getJSONObject(i).getBoolean("me"));
        } catch (Exception ignored) { }
    }

    private void keep(String s, boolean me) {
        try {
            JSONArray all = new JSONArray(prefs().getString("chat", "[]"));
            all.put(new JSONObject().put("t", s).put("me", me));
            while (all.length() > 40) all.remove(0);
            prefs().edit().putString("chat", all.toString()).apply();
        } catch (Exception ignored) { }
    }

    private void reset() {
        messages.removeAllViews();
        thinking = null;
        prefs().edit().remove("chat").apply();
        new Thread(() -> {
            try { brain("/new-chat", new JSONObject(), 5000); }
            catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }
}
