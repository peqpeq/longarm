package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.Remote;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.appwidget.AppWidgetManager;
import android.content.*;
import android.database.Cursor;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URLEncoder;
import org.json.JSONArray;
import org.json.JSONObject;

/** Clipboard in both directions and files to the computer. */
public final class ExchangePage extends Page {
    private final View root;
    private EditText toPc, fromPc;
    private ImageView fromImage;
    private byte[] pcImage;
    private LinearLayout offered, found;
    private EditText query;
    private final java.util.Set<String> filters = new java.util.LinkedHashSet<>();
    private String grant = "";      // opened by a fingerprint for one computer, closes by itself

    public ExchangePage(Main app) {
        super(app);
        LinearLayout l = ui.column();
        buildSearch(ui.section(l, L.t("Find a file on the device")));
        buildToComputer(ui.section(l, L.t("To the computer")));
        buildFromComputer(ui.section(l, L.t("From the computer")));
        LinearLayout files = ui.section(l, L.t("Files"));
        files.addView(ui.button(L.t("Send a file or photo"), Ui.TILE, () -> pick("*/*", Main.PICK_FILES)));
        offered = ui.column();
        files.addView(offered, ui.lp(-1, -2, 0, 0, 12, 0, 0));

        AppWidgetManager widgets = AppWidgetManager.getInstance(app);
        ComponentName widget = new ComponentName(app, Remote.class);
        if (widgets.getAppWidgetIds(widget).length == 0)
            l.addView(ui.button(L.t("Add the widget to the home screen"), Ui.TILE, () -> widgets.requestPinAppWidget(widget, null, null)));
        root = ui.scroll(l);
    }

    @Override public View view() { return root; }

    @Override public void onHostChanged() {
        fromPc.setText("");
        offered.removeAllViews();
        found.removeAllViews();
        grant = "";
    }

    @Override public void onShow() { loadOffered(); }

    /** Files the computer's owner has sent to the phone ("Send to phone" on the computer). */
    private void loadOffered() {
        final int h = app.host;
        new Thread(() -> {
            try {
                JSONArray files = Api.json(app, h, "/outbox", null, 5000).getJSONArray("files");
                app.runOnUiThread(() -> { if (h == app.host) showOffered(h, files); });
            } catch (Exception ignored) { }      // switched off or unreachable: the status line says so
        }).start();
    }

    private void showOffered(int h, JSONArray files) {
        offered.removeAllViews();
        TextView heading = ui.text(L.t(files.length() == 0 ? "Nothing sent from the computer yet" : "From the computer: tap to save"),
            12, Ui.MUTED);
        offered.addView(heading, ui.lp(-1, -2, 0, 0, 0, 0, 6));
        for (int i = 0; i < files.length(); i++) {
            JSONObject file = files.optJSONObject(i);
            String size = android.text.format.Formatter.formatShortFileSize(app, file.optLong("size"));
            offered.addView(ui.button(file.optString("name") + "  ·  " + size, Ui.TILE,
                () -> download(h, file.optString("id"), file.optString("name"))), ui.lp(-1, -2, 0, 0, 0, 0, 6));
        }
    }

    /** Into Download/longarm on the phone. */
    private void download(int h, String id, String name) {
        app.say(L.t("Downloading {}…", name));
        new Thread(() -> {
            Uri target = null;
            try {
                HttpURLConnection u = Api.open(app, h, "/outbox-file?id=" + id, 120000);
                if (u.getResponseCode() != 200) Api.read(u);      // throws with the computer's reason
                ContentValues v = new ContentValues();
                v.put(MediaStore.Downloads.DISPLAY_NAME, name);
                v.put(MediaStore.Downloads.RELATIVE_PATH, "Download/longarm");
                v.put(MediaStore.Downloads.IS_PENDING, 1);
                target = app.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
                try (InputStream in = u.getInputStream(); OutputStream out = app.getContentResolver().openOutputStream(target)) {
                    Api.copy(in, out);
                }
                ContentValues ready = new ContentValues();
                ready.put(MediaStore.Downloads.IS_PENDING, 0);
                app.getContentResolver().update(target, ready, null, null);
                app.runOnUiThread(() -> app.say(L.t("{} is in Downloads/longarm", name)));
            } catch (Exception e) {
                if (target != null) app.getContentResolver().delete(target, null, null);      // half a file
                app.runOnUiThread(() -> app.say(Api.explain(e)));
            }
        }).start();
    }

    // ---------- search ----------

    private void buildSearch(LinearLayout section) {
        LinearLayout bar = ui.line();      // one pill: the text and the round button inside it
        bar.setBackground(ui.shape(0xFF1A1721, 28, 0x407C4DFF));
        bar.setPadding(ui.dp(6), ui.dp(5), ui.dp(5), ui.dp(5));
        query = ui.field(L.t("Part of the name"));
        query.setBackground(null);
        query.setSingleLine(true);
        query.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH);
        query.setOnEditorActionListener((v, a, e) -> { search(); return true; });
        bar.addView(query, ui.lp(0, -2, 1, 0, 0, 6, 0));
        ImageView go = ui.tile(R.drawable.ic_search, Ui.ACCENT, L.t("Find"), this::search);
        go.setBackground(ui.shape(Ui.ACCENT, 23, 0));
        bar.addView(go, ui.lp(46, 46, 0, 0, 0, 0, 0));
        section.addView(bar);

        LinearLayout chips = ui.line();
        String[][] kinds = {{"photo", "Photos"}, {"video", "Videos"}, {"document", "Documents"}, {"today", "Today"}};
        for (String[] kind : kinds) {
            TextView chip = ui.text(L.t(kind[1]), 12, Ui.MUTED);
            chip.setGravity(Gravity.CENTER);
            chip.setPadding(0, ui.dp(8), 0, ui.dp(8));
            chip.setBackground(ui.shape(Ui.TILE, 16, 0));
            chip.setOnClickListener(x -> {
                boolean on = !filters.remove(kind[0]) && filters.add(kind[0]);
                chip.setTextColor(on ? Ui.TEXT : Ui.MUTED);
                chip.setBackground(on ? ui.shape(Ui.PICKED, 16, Ui.ACCENT) : ui.shape(Ui.TILE, 16, 0));
                search();
            });
            chips.addView(chip, ui.lp(0, -2, 1, chips.getChildCount() == 0 ? 0 : 6, 0, 0, 0));
        }
        section.addView(chips, ui.lp(-1, -2, 0, 0, 8, 0, 0));
        found = ui.column();
        section.addView(found, ui.lp(-1, -2, 0, 0, 10, 0, 0));
    }

    /** A coloured square with the ending of the file. */
    private TextView badge(String name) {
        String ending = name.substring(name.lastIndexOf('.') + 1).toLowerCase(java.util.Locale.ROOT);
        if (name.lastIndexOf('.') < 0 || ending.length() > 4) ending = "file";
        int color = "jpg jpeg png webp heic gif".contains(ending) ? 0xFF5CD68A
            : "mp4 mkv webm mov avi".contains(ending) ? 0xFFFFB86B
            : "mp3 flac ogg m4a wav opus".contains(ending) ? 0xFF6BC5FF
            : ending.equals("pdf") ? 0xFFFF6B7A : 0xFFB39DFF;
        TextView badge = ui.font(ui.text(ending.toUpperCase(java.util.Locale.ROOT), 10, color), 700);
        badge.setGravity(Gravity.CENTER);
        badge.setBackground(ui.shape((color & 0xFFFFFF) | 0x26000000, 12, 0));
        return badge;
    }

    private void search() {
        String q = (query.getText().toString().trim() + " " + String.join(" ", filters)).trim();
        if (q.isEmpty()) { found.removeAllViews(); return; }
        app.hideKeyboard(query);
        final int h = app.host;
        if (grant.isEmpty()) {
            app.security.signed(h, "files", L.t("Find files on the computer"), "/files-access", r -> {
                if (h != app.host) return;
                grant = r.optString("grant");
                list(h, q);
            });
        } else list(h, q);
    }

    private void list(int h, String q) {
        final String open = grant;
        new Thread(() -> {
            try {
                String path = "/find?g=" + open + "&q=" + URLEncoder.encode(q, "UTF-8");
                JSONArray files = Api.json(app, h, path, null, 25000).getJSONArray("files");
                app.runOnUiThread(() -> { if (h == app.host) showFound(h, files); });
            } catch (Exception e) {      // most often the grant ran out: the next press asks again
                app.runOnUiThread(() -> { grant = ""; app.say(Api.explain(e)); });
            }
        }).start();
    }

    private void showFound(int h, JSONArray files) {
        found.removeAllViews();
        if (files.length() == 0) found.addView(ui.text(L.t("No such file found"), 12, Ui.MUTED));
        for (int i = 0; i < files.length(); i++) {
            JSONObject file = files.optJSONObject(i);
            String name = file.optString("name");
            String about = file.optString("folder") + "  ·  "
                + android.text.format.Formatter.formatShortFileSize(app, file.optLong("size"));
            LinearLayout line = ui.line();
            line.setBackground(ui.shape(0xFF1A1721, 18, 0x14FFFFFF));
            line.setPadding(ui.dp(10), ui.dp(10), ui.dp(12), ui.dp(10));
            line.addView(badge(name), ui.lp(42, 42, 0, 0, 0, 12, 0));
            LinearLayout words = ui.column();
            TextView title = ui.font(ui.text(name, 14, Ui.TEXT), 500);
            title.setSingleLine(true);
            title.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
            words.addView(title);
            TextView place = ui.text(about, 12, Ui.MUTED);
            place.setSingleLine(true);
            place.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
            words.addView(place, ui.lp(-1, -2, 0, 0, 2, 0, 0));
            line.addView(words, ui.lp(0, -2, 1, 0, 0, 8, 0));
            line.addView(ui.text("›", 20, Ui.MUTED));
            line.setOnClickListener(x -> ui.ask(name, new String[]{L.t("Open on computer"), L.t("To the phone")}, Ui.ACCENT,
                () -> act(h, file.optString("id"), name, "open"), () -> act(h, file.optString("id"), name, "send")));
            found.addView(line, ui.lp(-1, -2, 0, 0, 0, 0, 6));
        }
    }

    private void act(int h, String id, String name, String what) {
        final String open = grant;
        new Thread(() -> {
            try {
                JSONObject request = new JSONObject().put("id", id).put("do", what).put("g", open);
                JSONObject reply = Api.json(app, h, "/found", request, 10000);
                app.runOnUiThread(() -> {
                    if (what.equals("send")) { download(h, reply.optString("file"), name); loadOffered(); }
                    else app.say(L.t("Opened on the computer"));
                });
            } catch (Exception e) {
                app.runOnUiThread(() -> { grant = ""; app.say(Api.explain(e)); });
            }
        }).start();
    }

    private ClipboardManager clipboard() { return (ClipboardManager) app.getSystemService(Main.CLIPBOARD_SERVICE); }

    private void pick(String type, int request) {
        app.startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(type).putExtra(Intent.EXTRA_ALLOW_MULTIPLE, request == Main.PICK_FILES), request);
    }

    private EditText area(String hint) {
        EditText e = ui.field(hint);
        e.setMinLines(3);
        e.setMaxLines(6);
        e.setGravity(Gravity.TOP);
        return e;
    }

    private void buildToComputer(LinearLayout to) {
        toPc = area(L.t("Text or link"));
        to.addView(toPc, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        LinearLayout row = ui.line();
        row.addView(ui.button(L.t("Paste"), Ui.TILE, this::paste), ui.lp(0, -2, 1, 0, 0, 6, 0));
        row.addView(ui.button(L.t("Send to clipboard"), Ui.PICKED, () -> {
            String s = toPc.getText().toString();
            if (s.isEmpty()) app.say(L.t("The field is empty")); else sendText(s);
        }), ui.lp(0, -2, 2, 0, 0, 0, 0));
        to.addView(row);
        to.addView(ui.button(L.t("Send a picture to clipboard"), Ui.TILE, () -> pick("image/*", Main.PICK_IMAGE)),
            ui.lp(-1, -2, 0, 0, 8, 0, 0));
    }

    private void buildFromComputer(LinearLayout from) {
        fromPc = area(L.t("The computer's clipboard will appear here"));
        from.addView(fromPc, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        fromImage = new ImageView(app);
        fromImage.setAdjustViewBounds(true);
        fromImage.setMaxHeight(ui.dp(220));
        fromImage.setVisibility(View.GONE);
        from.addView(fromImage, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        LinearLayout row = ui.line();
        row.addView(ui.button(L.t("Get"), Ui.PICKED, () -> app.go(h -> {
            JSONObject got = Api.json(app, h, "/clip", null, 30000);
            app.runOnUiThread(() -> { if (h == app.host) received(got); });
        })), ui.lp(0, -2, 2, 0, 0, 6, 0));
        row.addView(ui.button(L.t("Copy"), Ui.TILE, this::copyToPhone), ui.lp(0, -2, 1, 0, 0, 0, 0));
        from.addView(row);
    }

    private void paste() {
        ClipData data = clipboard().getPrimaryClip();
        if (data == null || data.getItemCount() == 0) { app.say(L.t("The phone's clipboard is empty")); return; }
        Uri uri = data.getItemAt(0).getUri();
        String type = uri == null ? null : app.getContentResolver().getType(uri);
        if (type != null && type.startsWith("image/")) sendImage(uri);
        else toPc.setText(data.getItemAt(0).coerceToText(app));
    }

    private void copyToPhone() {
        if (pcImage != null) { saveImage(); return; }
        clipboard().setPrimaryClip(ClipData.newPlainText("pc", fromPc.getText()));
        app.say(L.t("Copied to the phone"));
    }

    /** Something came through "Share": a file is uploaded, text goes to the clipboard. */
    public void receiveShared(Uri uri, String text) {
        if (uri != null) upload(uri);
        else if (text != null) {
            toPc.setText(text);
            sendText(text);
        }
    }

    private void sendText(String s) {
        app.go(h -> {
            Api.json(app, h, "/clip", new JSONObject().put("text", s), 5000);
            app.runOnUiThread(() -> app.say(L.t("The text is in the computer's clipboard")));
        });
    }

    private void received(JSONObject got) {
        pcImage = got.has("image") ? Base64.decode(got.optString("image"), Base64.DEFAULT) : null;
        fromImage.setVisibility(pcImage != null ? View.VISIBLE : View.GONE);
        fromPc.setVisibility(pcImage != null ? View.GONE : View.VISIBLE);
        if (pcImage != null) fromImage.setImageBitmap(BitmapFactory.decodeByteArray(pcImage, 0, pcImage.length));
        else {
            fromPc.setText(got.optString("text"));
            if (got.optString("text").isEmpty()) app.say(L.t("The computer's clipboard is empty"));
        }
    }

    /** A picture from the computer goes to the gallery (Pictures/longarm) and to the phone clipboard. */
    private void saveImage() {
        try {
            ContentValues v = new ContentValues();
            boolean jpeg = pcImage.length > 2 && (pcImage[0] & 255) == 0xFF;
            v.put(MediaStore.Images.Media.DISPLAY_NAME, "pc-" + System.currentTimeMillis() + (jpeg ? ".jpg" : ".png"));
            v.put(MediaStore.Images.Media.MIME_TYPE, jpeg ? "image/jpeg" : "image/png");
            v.put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/longarm");
            Uri uri = app.getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
            try (OutputStream o = app.getContentResolver().openOutputStream(uri)) { o.write(pcImage); }
            clipboard().setPrimaryClip(ClipData.newUri(app.getContentResolver(), "pc", uri));
            app.say(L.t("The picture is in the clipboard and the gallery"));
        } catch (Exception e) { app.say(Api.explain(e)); }
    }

    public void sendImage(Uri uri) {
        app.say(L.t("Sending the picture…"));
        app.go(h -> {
            ByteArrayOutputStream all = new ByteArrayOutputStream();
            try (InputStream in = app.getContentResolver().openInputStream(uri)) {
                byte[] buffer = new byte[1 << 16];
                for (int n; (n = in.read(buffer)) > 0; ) {
                    all.write(buffer, 0, n);
                    if (all.size() > 25 << 20) throw new IOException(L.t("the picture is too large"));
                }
            }
            String image = Base64.encodeToString(all.toByteArray(), Base64.NO_WRAP);
            Api.json(app, h, "/clip", new JSONObject().put("image", image), 60000);
            app.runOnUiThread(() -> app.say(L.t("The picture is in the computer's clipboard")));
        });
    }

    public void upload(Uri uri) {
        app.say(L.t("Sending…"));
        app.go(h -> {
            String name = "file";
            long size = -1;
            try (Cursor c = app.getContentResolver().query(uri, null, null, null, null)) {
                if (c != null && c.moveToFirst()) {
                    name = c.getString(c.getColumnIndexOrThrow(OpenableColumns.DISPLAY_NAME));
                    int column = c.getColumnIndex(OpenableColumns.SIZE);
                    if (column >= 0 && !c.isNull(column)) size = c.getLong(column);
                }
            }
            if (size < 0) throw new IOException(L.t("could not tell the size of the file"));
            HttpURLConnection u = Api.open(app, h, "/upload?name=" + URLEncoder.encode(name, "UTF-8"), 120000);
            u.setRequestMethod("POST");
            u.setDoOutput(true);
            u.setFixedLengthStreamingMode(size);
            try (InputStream in = app.getContentResolver().openInputStream(uri); OutputStream out = u.getOutputStream()) {
                Api.copy(in, out);
            }
            Api.read(u);
            final String done = name;
            app.runOnUiThread(() -> app.say(L.t("{} is in Downloads/phone", done)));
        });
    }
}
