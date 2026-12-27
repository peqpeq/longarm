package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.graphics.BitmapFactory;
import android.text.TextUtils;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;

/** Open windows of the computer: tap to focus, cross to close. */
public final class WindowsPage extends Page {
    private static final int COLUMNS = 3;

    private final View root;
    private final LinearLayout list;

    public WindowsPage(Main app) {
        super(app);
        LinearLayout l = ui.column();
        LinearLayout section = ui.section(l, L.t("Running"));
        list = ui.column();
        section.addView(list);
        TextView hint = ui.text(L.t("A tap opens the window on the computer, the cross closes it."), 12, Ui.MUTED);
        hint.setGravity(Gravity.CENTER);
        l.addView(hint, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        l.addView(ui.button(L.t("Refresh"), Ui.TILE, this::load));
        root = ui.scroll(l);
    }

    @Override public View view() { return root; }

    @Override public void onShow() { load(); }

    @Override public void onHostChanged() { list.removeAllViews(); }

    private void load() {
        if (app.locked) return;
        app.go(h -> {
            JSONArray windows = Api.json(app, h, "/windows", null, 12000).getJSONArray("windows");
            app.runOnUiThread(() -> { if (h == app.host) draw(windows); });
        });
    }

    private void draw(JSONArray windows) {
        list.removeAllViews();
        if (windows.length() == 0) list.addView(ui.text(L.t("No open windows"), 14, Ui.MUTED));
        LinearLayout row = null;
        for (int i = 0; i < windows.length(); i++) {
            if (i % COLUMNS == 0) {
                row = ui.line();
                row.setGravity(Gravity.TOP);
                list.addView(row, ui.lp(-1, -2, 0, 0, 0, 0, 8));
            }
            row.addView(cell(windows.optJSONObject(i)), ui.lp(0, -2, 1, i % COLUMNS == 0 ? 0 : 8, 0, 0, 0));
        }
        for (int i = windows.length(); row != null && i % COLUMNS != 0; i++)
            row.addView(new View(app), ui.lp(0, 1, 1, 8, 0, 0, 0));
    }

    private View cell(JSONObject window) {
        FrameLayout cell = new FrameLayout(app);
        LinearLayout c = ui.column();
        c.setGravity(Gravity.CENTER_HORIZONTAL);
        c.setPadding(ui.dp(6), ui.dp(14), ui.dp(6), ui.dp(8));
        ImageView icon = new ImageView(app);
        byte[] png = Base64.decode(window.optString("icon"), Base64.DEFAULT);
        if (png.length > 0) icon.setImageBitmap(BitmapFactory.decodeByteArray(png, 0, png.length));
        else icon.setImageResource(R.drawable.ic_grid);
        c.addView(icon, ui.lp(44, 44, 0, 0, 0, 0, 6));
        TextView name = ui.text(window.optString("title"), 11, Ui.TEXT);
        name.setLines(2);
        name.setEllipsize(TextUtils.TruncateAt.END);
        name.setGravity(Gravity.CENTER);
        c.addView(name);
        cell.addView(c);
        TextView close = ui.text("✕", 13, 0xFFFF8A94);
        close.setGravity(Gravity.CENTER);
        close.setOnClickListener(x -> { cell.setVisibility(View.INVISIBLE); send(window, "close"); });
        cell.addView(close, new FrameLayout.LayoutParams(ui.dp(34), ui.dp(34), Gravity.END | Gravity.TOP));
        cell.setOnClickListener(x -> send(window, "focus"));
        return cell;
    }

    private void send(JSONObject window, String op) {
        app.go(h -> {
            Api.json(app, h, "/window", new JSONObject().put("id", window.optString("id")).put("op", op), 8000);
            if (op.equals("close")) {
                Thread.sleep(800);
                app.runOnUiThread(this::load);
            }
        });
    }
}
