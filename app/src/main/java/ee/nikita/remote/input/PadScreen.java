package ee.nikita.remote.input;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.PadLink;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.app.Dialog;
import android.graphics.drawable.ColorDrawable;
import android.net.wifi.WifiManager;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;

/** The phone as a touchpad and keyboard of the computer, without the picture of the screen. */
public final class PadScreen extends Dialog {
    private final Main app;
    private final Ui ui;
    private final PcInput input;
    private PadLink link;
    private WifiManager.WifiLock wifi;      // keeps the radio awake, or it hands packets over in bunches
    private EditText field;
    private boolean muted, dragging, moved;
    private float lastX, lastY, startX, startY, rolled;
    private int fingers;
    private long downAt;

    /** A fingerprint first, the same one that opens control on the live screen. */
    public static void open(Main app) {
        app.security.signed(app.host, "control", L.t("Control of the computer"), "/control", r -> {
            PadScreen pad = new PadScreen(app);
            pad.connect(r.optString("grant"));
            pad.show();
        });
    }

    private PadScreen(Main app) {
        super(app, R.style.App);
        this.app = app;
        ui = app.ui;
        input = new PcInput(app, this::dismiss);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        setContentView(build());
        getWindow().setBackgroundDrawable(new ColorDrawable(Ui.BG));
        getWindow().setLayout(-1, -1);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setOnDismissListener(d -> leave());
    }

    private void connect(String grant) {
        link = new PadLink(app, app.host, grant, this::dismiss);
        input.open(grant);
        input.use(link);
        wifi = app.getApplicationContext().getSystemService(WifiManager.class)
            .createWifiLock(WifiManager.WIFI_MODE_FULL_LOW_LATENCY, "longarm");
        wifi.acquire();
    }

    private void leave() {
        input.close();
        if (wifi != null && wifi.isHeld()) wifi.release();
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        if (focused && app.locked) dismiss();
    }

    @Override protected void onStop() {
        super.onStop();
        leave();
    }

    private View build() {
        LinearLayout all = ui.column();
        all.setFitsSystemWindows(true);
        all.setBackgroundColor(Ui.BG);
        all.setPadding(ui.dp(12), ui.dp(10), ui.dp(12), ui.dp(12));

        LinearLayout head = ui.line();
        head.addView(ui.font(ui.text(Config.name(app, app.host), 20, Ui.TEXT), 700), ui.lp(0, -2, 1, 4, 0, 0, 0));
        TextView close = ui.text("✕", 18, Ui.MUTED);
        close.setGravity(Gravity.CENTER);
        close.setContentDescription(L.t("Close"));
        close.setOnClickListener(x -> dismiss());
        head.addView(close, ui.lp(44, 44, 0, 0, 0, 0, 0));
        all.addView(head, ui.lp(-1, -2, 0, 0, 0, 0, 8));

        TextView surface = ui.text(L.t("Slide to move the pointer, tap to click.\nTwo fingers scroll, two-finger tap is a right click,\ntap and hold, then slide, to drag."),
            12, Ui.MUTED);
        surface.setGravity(Gravity.CENTER);
        surface.setBackground(ui.shape(Ui.TILE, 22, 0));
        surface.setOnTouchListener((v, e) -> { touch(v, e); return true; });
        all.addView(surface, ui.lp(-1, 0, 1, 0, 0, 0, 8));

        all.addView(keys(new String[]{L.t("Left button"), L.t("Right button")}, new String[]{"click", "right"}), ui.lp(-1, -2, 0, 0, 0, 0, 8));
        all.addView(keys(new String[]{"Esc", "Tab", "␣", "⌫", "⏎"},
            new String[]{"key esc", "key tab", "key space", "key backspace", "key enter"}), ui.lp(-1, -2, 0, 0, 0, 0, 6));
        all.addView(keys(new String[]{"←", "↑", "↓", "→"},
            new String[]{"key arrowleft", "key arrowup", "key arrowdown", "key arrowright"}), ui.lp(-1, -2, 0, 0, 0, 0, 8));

        field = ui.field(L.t("Type: it goes straight to the computer"));
        field.setSingleLine(true);
        field.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        field.setImeOptions(EditorInfo.IME_ACTION_SEND | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        field.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void afterTextChanged(Editable s) { if (!muted) input.type(s.toString()); }
        });
        field.setOnEditorActionListener((v, a, e) -> {
            input.send("key enter");
            muted = true;      // emptying the field must not erase what was typed on the computer
            field.setText("");
            muted = false;
            input.forgetTyped();
            return true;
        });
        all.addView(field);
        return all;
    }

    private View keys(String[] names, String[] commands) {
        LinearLayout row = ui.line();
        for (int i = 0; i < names.length; i++) {
            final String command = commands[i];
            row.addView(ui.button(names[i], Ui.TILE, () -> input.send(command)), ui.lp(0, -2, 1, i == 0 ? 0 : 6, 0, 0, 0));
        }
        return row;
    }

    private void touch(View v, MotionEvent e) {
        float x = e.getX(), y = e.getY();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                // a second touch right after a tap, held and moved, drags
                dragging = e.getEventTime() - downAt < 300 && !moved && fingers == 1;
                if (dragging) input.send("down");
                downAt = e.getEventTime();
                startX = lastX = x;
                startY = lastY = y;
                rolled = 0;
                moved = false;
                fingers = 1;
                break;
            case MotionEvent.ACTION_POINTER_DOWN:
                fingers = 2;
                lastY = (e.getY(0) + e.getY(1)) / 2;
                break;
            case MotionEvent.ACTION_MOVE:
                if (Math.hypot(x - startX, y - startY) > ui.dp(8)) moved = true;
                if (fingers == 2) {
                    if (e.getPointerCount() < 2) return;      // one finger lifted: the pointer must not jump
                    float middle = (e.getY(0) + e.getY(1)) / 2;
                    rolled += (lastY - middle) * 160f / app.getResources().getDisplayMetrics().densityDpi;
                    if (Math.abs(rolled) > ui.dp(1)) moved = true;
                    lastY = middle;
                    if (Math.abs(rolled) >= 3) {
                        link.send("scroll " + (int) rolled);
                        rolled -= (int) rolled;
                    }
                } else if (moved) {
                    float dx = x - lastX, dy = y - lastY;
                    float gain = Math.max(0.8f, Math.min(3f, (float) Math.hypot(dx, dy) / ui.dp(8)));
                    link.slide(dx * gain, dy * gain);
                    lastX = x;
                    lastY = y;
                }
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (dragging) input.send("up");
                else if (!moved && e.getActionMasked() == MotionEvent.ACTION_UP && e.getEventTime() - downAt < 300)
                    input.send(fingers == 2 ? "right" : "click");
                break;
        }
    }
}
