package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.text.TextUtils;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.net.ConnectException;
import java.net.HttpURLConnection;
import java.util.HashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/** Free text commands, in several conversations side by side. They are kept on the computer. */
public final class ChatPage extends Page {
    private static final String[] SUGGESTIONS = {"Turn off monitors", "What is on the screen?", "Pause", "Play music",
        "Switch audio output", "Minimize all", "Turn off the backlight", "Turn on night light", "Lock the computer"};

    private final LinearLayout root, sessions, messages;
    private final ScrollView scroll;
    private final EditText input;
    private final TextView spent;
    private final Map<String, String> waiting = new HashMap<>();      // chat -> the question being answered
    private JSONArray list = new JSONArray();
    private String current, shown = "";

    public ChatPage(Main app) {
        super(app);
        current = prefs().getString("chat-id", "");
        root = ui.column();

        sessions = ui.line();
        HorizontalScrollView tabs = new HorizontalScrollView(app);
        tabs.setHorizontalScrollBarEnabled(false);
        tabs.addView(sessions);
        root.addView(tabs);
        paintSessions();

        spent = ui.text(L.t("Type or say"), 12, Ui.MUTED);
        spent.setOnClickListener(x -> usageDetails());
        root.addView(spent, ui.lp(-1, -2, 0, 6, 6, 0, 0));

        messages = ui.column();
        scroll = ui.scroll(messages);
        root.addView(scroll, ui.lp(-1, 0, 1, 0, 4, 0, 6));

        LinearLayout chips = ui.line();
        for (String suggestion : SUGGESTIONS) {
            String q = L.t(suggestion);
            TextView chip = ui.button(q, Ui.TILE, () -> dictated(q));
            chip.setPadding(ui.dp(12), ui.dp(8), ui.dp(12), ui.dp(8));
            chips.addView(chip, ui.lp(-2, -2, 0, 0, 0, 6, 0));
        }
        HorizontalScrollView strip = new HorizontalScrollView(app);
        strip.setHorizontalScrollBarEnabled(false);
        strip.addView(chips);
        root.addView(strip, ui.lp(-1, -2, 0, 0, 0, 0, 8));

        LinearLayout bar = ui.line();
        input = ui.field(L.t("Message"));
        input.setMaxLines(4);
        input.setRawInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        input.setImeOptions(EditorInfo.IME_ACTION_SEND);
        input.setOnEditorActionListener((v, a, e) -> { send(); return true; });
        bar.addView(input, ui.lp(0, -2, 1, 0, 0, 6, 0));
        bar.addView(ui.tile(R.drawable.ic_mic, Ui.TILE, L.t("Voice"), app::listen), ui.lp(48, 48, 0, 0, 0, 6, 0));
        bar.addView(ui.tile(R.drawable.ic_send, Ui.ACCENT, L.t("Send"), this::send), ui.lp(48, 48, 0, 0, 0, 0, 0));
        root.addView(bar);
    }

    @Override public View view() { return root; }

    @Override public void onShow() { load(); }

    public void focus() { app.showKeyboard(input, 250); }

    public void dictated(String text) {
        input.setText(text);
        send();
    }

    private void send() {
        if (submit(input.getText().toString())) input.setText("");
    }

    /** False when there is nothing to send or this chat is still waiting for an answer. */
    public boolean submit(String text) {
        String q = text.trim();
        final String asked = current;
        if (q.isEmpty() || waiting.containsKey(asked)) return false;
        waiting.put(asked, q);
        bubble(q, true);
        final TextView wait = bubble(L.t("thinking…"), false);
        final String chosen = Config.get(app, app.host).id;
        new Thread(() -> {
            JSONObject got = null;
            String error = null;
            try {
                JSONObject request = new JSONObject().put("text", q).put("host", chosen).put("chat", asked);
                got = brain("/ask", request, 130000);
            } catch (Exception e) { error = Api.explain(e); }
            final JSONObject reply = got;
            final String failed = error;
            app.runOnUiThread(() -> answer(asked, wait, reply, failed));
        }).start();
        return true;
    }

    private void answer(String asked, TextView wait, JSONObject r, String failed) {
        waiting.remove(asked);
        boolean here = asked.equals(current);
        String reply = r == null ? failed : r.optString("reply");
        if (r != null && here) choose(r.optString("chat", asked));      // the first message creates the chat
        if (here) {
            int tokens = r == null ? 0 : r.optInt("tokens");
            wait.setText(withTokens(reply, tokens));
            app.screen.note(reply, 8000);
            toBottom();
        } else {
            app.say(L.t("The answer is ready in another chat"));
        }
        if (r == null) return;
        shown = "";
        load();
        if (here && !r.optString("approve").isEmpty()) askToRun(r.optString("approve"), r.optString("chat", asked), reply);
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

    /** Dangerous commands: shown first, then a fingerprint, then the computer carries the request out. */
    private void askToRun(String id, String chat, String what) {
        ui.ask(what, new String[]{L.t("Cancel"), L.t("Confirm")}, Ui.ACCENT, null,
            () -> app.security.signed(0, "danger", L.t("Confirm"), "/approve?id=" + id, ok -> run(id, chat)));
    }

    private void run(String id, String chat) {
        if (waiting.containsKey(chat)) return;
        waiting.put(chat, L.t("Confirmed"));
        final TextView wait = bubble(L.t("thinking…"), false);
        new Thread(() -> {
            JSONObject got = null;
            String error = null;
            try { got = brain("/ask", new JSONObject().put("approved", id), 130000); }
            catch (Exception e) { error = Api.explain(e); }
            final JSONObject reply = got;
            final String failed = error;
            app.runOnUiThread(() -> answer(chat, wait, reply, failed));
        }).start();
    }

    private static String withTokens(String text, int tokens) {
        return tokens > 0 ? text + "\n\n" + L.t("{} tokens", number(tokens)) : text;
    }

    // ---------- sessions ----------

    private void choose(String id) {
        current = id;
        prefs().edit().putString("chat-id", id).apply();
    }

    /** The list of chats and the messages of the current one. */
    public void load() {
        if (app.locked) return;
        new Thread(() -> {
            try {
                JSONArray chats = brain("/chats", null, 6000).getJSONArray("chats");
                app.runOnUiThread(() -> {
                    list = chats;
                    if (!current.isEmpty() && find(current) == null) { choose(""); shown = ""; }
                    if (current.isEmpty() && list.length() > 0 && !waiting.containsKey("")) {
                        choose(list.optJSONObject(list.length() - 1).optString("id"));
                    }
                    paintSessions();
                    loadMessages(current);
                });
            } catch (Exception ignored) { }      // offline: the header already says so
        }).start();
    }

    private void loadMessages(String id) {
        if (id.isEmpty()) {
            if (!waiting.containsKey("")) { messages.removeAllViews(); shown = ""; }
            return;
        }
        new Thread(() -> {
            try {
                JSONArray all = brain("/chat?id=" + id, null, 6000).getJSONArray("messages");
                app.runOnUiThread(() -> show(id, all));
            } catch (Exception ignored) { }
        }).start();
    }

    private void show(String id, JSONArray all) {
        String key = id + all + waiting.get(id);
        if (!id.equals(current) || key.equals(shown)) return;      // redrawing would drop screenshots
        shown = key;
        messages.removeAllViews();
        for (int i = 0; i < all.length(); i++) {
            JSONObject m = all.optJSONObject(i);
            bubble(withTokens(m.optString("text"), m.optInt("tokens")), m.optBoolean("me"));
        }
        if (waiting.containsKey(id)) {
            bubble(waiting.get(id), true);
            bubble(L.t("thinking…"), false);
        }
    }

    private JSONObject find(String id) {
        for (int i = 0; i < list.length(); i++) {
            if (list.optJSONObject(i).optString("id").equals(id)) return list.optJSONObject(i);
        }
        return null;
    }

    private void paintSessions() {
        sessions.removeAllViews();
        sessions.addView(chip("＋", false, this::create), ui.lp(-2, -2, 0, 0, 0, 6, 0));
        for (int i = list.length() - 1; i >= 0; i--) {
            JSONObject c = list.optJSONObject(i);
            String id = c.optString("id");
            boolean active = id.equals(current);
            TextView title = chip(c.optString("title"), active, () -> open(id));
            title.setMaxWidth(ui.dp(170));
            title.setSingleLine(true);
            title.setEllipsize(TextUtils.TruncateAt.END);
            sessions.addView(title, ui.lp(-2, -2, 0, 0, 0, active ? 2 : 6, 0));
            if (active) sessions.addView(chip("✕", false, () -> askToClose(c)), ui.lp(-2, -2, 0, 0, 0, 6, 0));
        }
    }

    private TextView chip(String text, boolean active, Runnable r) {
        TextView t = ui.button(text, Ui.TILE, r);
        t.setPadding(ui.dp(14), ui.dp(7), ui.dp(14), ui.dp(7));
        if (active) t.setBackground(ui.shape(Ui.PICKED, 24, Ui.ACCENT));
        return t;
    }

    private void open(String id) {
        if (id.equals(current)) return;
        choose(id);
        shown = "";
        messages.removeAllViews();
        paintSessions();
        loadMessages(id);
    }

    private void create() {
        new Thread(() -> {
            try {
                String id = brain("/new-chat", new JSONObject(), 6000).getString("chat");
                app.runOnUiThread(() -> { choose(id); shown = ""; messages.removeAllViews(); load(); });
            } catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }

    private void askToClose(JSONObject c) {
        ui.ask(L.t("Close the chat “{}”?", c.optString("title")), new String[]{L.t("Cancel"), L.t("Close")}, Ui.ACCENT, null,
            () -> close(c.optString("id")));
    }

    private void close(String id) {
        new Thread(() -> {
            try {
                brain("/close-chat", new JSONObject().put("chat", id), 6000);
                app.runOnUiThread(() -> { choose(""); shown = ""; messages.removeAllViews(); load(); });
            } catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }

    /** The first computer runs the chat; the next ones step in when it cannot be reached. */
    private JSONObject brain(String path, JSONObject body, int readMs) throws Exception {
        for (int h = 0; ; h++) {
            try { return Api.json(app, h, path, body, readMs); }
            catch (ConnectException e) { if (h + 1 >= Config.count(app)) throw e; }
        }
    }

    // ---------- statistics ----------

    private static String number(long n) { return String.format(java.util.Locale.forLanguageTag("ru"), "%,d", n); }

    /** Today's spending of the assistant, shown above the conversation. */
    public void showUsage(JSONObject today) {
        if (today == null) return;
        spent.setText(today.optLong("tokens") == 0 ? L.t("Type or say")
            : L.t("Today {} tokens", number(today.optLong("tokens"))));
    }

    private static String period(String name, JSONObject p) {
        return L.t("{}: {} tokens, requests {}, free commands {}", name, number(p.optLong("tokens")), p.optInt("requests"), p.optInt("quick"))
            + String.format(java.util.Locale.US, ", ≈$%.2f", p.optDouble("cost"));
    }

    /** What is left of the subscription, when the assistant has such a limit. */
    private String left() {
        StringBuilder text = new StringBuilder();
        try {
            org.json.JSONArray rows = brain("/limits", null, 30000).getJSONArray("limits");
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.getJSONObject(i);
                text.append("\n\n").append(L.t("{}: {}% left, renews {}",
                    L.t(row.getString("window").equals("week") ? "week" : "5 hours"), row.getInt("left"), row.getString("resets")));
            }
        } catch (Exception ignored) { }      // an older service on the computer
        return text.toString();
    }

    private void usageDetails() {
        new Thread(() -> {
            try {
                JSONObject u = brain("/usage", null, 8000);
                String text = period(L.t("Today"), u.getJSONObject("today")) + "\n\n" + period(L.t("This month"), u.getJSONObject("month"))
                    + "\n\n" + period(L.t("Total"), u.getJSONObject("total")) + left();
                app.runOnUiThread(() -> ui.ask(text, new String[]{L.t("Close")}, Ui.ACCENT, (Runnable) null));
            } catch (Exception e) { app.runOnUiThread(() -> app.say(Api.explain(e))); }
        }).start();
    }

    // ---------- screenshots and bubbles ----------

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
}
