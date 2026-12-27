package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.input.PcInput;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.VideoStream;
import ee.nikita.remote.ui.Gestures;
import ee.nikita.remote.ui.Knob;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Level;
import ee.nikita.remote.ui.Ui;

import android.content.SharedPreferences;
import android.os.SystemClock;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.io.IOException;
import org.json.JSONObject;

/** Live screen of the computer, with quick buttons and, in full screen, remote control. */
public final class ScreenPage extends Page {
    private static final int[] MONITOR_ORDER = {1, 2, 0};      // left, right, both
    private static final String[] MONITOR_NAMES = {"Left", "Right", "Both"};
    private static final String[] QUALITY = {"Auto", "Economy", "Normal", "Sharp"};

    private final FrameLayout stage;
    private final PcInput input;

    private FrameLayout screenBox;
    private TextureView video;
    private Gestures gestures;
    private TextView badge, overlay, qualityButton;
    private LinearLayout controls, tools, chatRow, quickPanel;
    private final TextView[] monitorChips = new TextView[3];
    private ImageView soundTile, fullTile, controlTile, micTile, handle, keysButton, padTile, escTile, backTile, enterTile;
    private EditText field;
    private Knob previous, pause, lock, monitorsKnob, outputKnob, muteKnob, next;
    private Level volume;

    private int monitor, quality, screens = 2;
    private float aspect = 2.8f;
    private boolean sound, chrome = true, full, control, live, declined, muteTyping;
    private volatile int generation;
    private final String[] viewGrants;      // permission to watch each computer
    private final Runnable hideChrome = this::hideChrome, hideNote = this::hideNote;

    public ScreenPage(Main app) {
        super(app);
        viewGrants = new String[Config.count(app)];
        java.util.Arrays.fill(viewGrants, "");
        quality = prefs().getInt("quality", -1);
        monitor = prefs().getInt("monitor", 1);
        input = new PcInput(app, () -> setControl(false));
        stage = new FrameLayout(app);
        buildVideo();
        buildControls();
        buildInputRow();
        buildOverlays();
        stage.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            if (r - l != or - ol || b - t != ob - ot) v.post(this::arrange);
        });
        paintMonitors();
        mark(null);
    }

    @Override public View view() { return stage; }

    @Override public void onHostChanged() { restart(); }

    public boolean isFull() { return full; }

    private SharedPreferences prefs() { return app.getSharedPreferences("s", 0); }

    // ---------- layout ----------

    private void buildVideo() {
        screenBox = new FrameLayout(app);
        screenBox.setBackground(ui.shape(0xFF000000, 18, 0));
        screenBox.setClipToOutline(true);
        video = new TextureView(app);
        screenBox.addView(video, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        screenBox.addOnLayoutChangeListener((v, a, b, c, d, e, f, g, h) -> v.post(this::fit));
        gestures = new Gestures(ui, input, screenBox);
        listenToTouches();
        badge = ui.text("", 12, Ui.TEXT);
        badge.setBackground(ui.shape(Ui.PANEL, 10, 0));
        badge.setPadding(ui.dp(10), ui.dp(5), ui.dp(10), ui.dp(5));
        FrameLayout.LayoutParams corner = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.START);
        corner.setMargins(ui.dp(8), 0, 0, ui.dp(8));
        screenBox.addView(badge, corner);
        stage.addView(screenBox, new FrameLayout.LayoutParams(-1, ui.dp(200), Gravity.TOP));
    }

    private void buildControls() {
        controls = ui.column();
        LinearLayout monitors = ui.line();
        monitors.setBackground(ui.shape(Ui.PANEL, 16, 0));
        monitors.setPadding(ui.dp(4), ui.dp(4), ui.dp(4), ui.dp(4));
        for (int i = 0; i < 3; i++) {
            final int n = MONITOR_ORDER[i];
            monitorChips[n] = ui.text(L.t(MONITOR_NAMES[i]), 14, Ui.TEXT);
            monitorChips[n].setGravity(Gravity.CENTER);
            monitorChips[n].setPadding(ui.dp(8), ui.dp(11), ui.dp(8), ui.dp(11));
            monitorChips[n].setOnClickListener(x -> pickMonitor(n));
            monitors.addView(monitorChips[n], ui.lp(0, -2, 1, 0, 0, 0, 0));
        }
        tools = ui.line();
        soundTile = ui.tile(R.drawable.ic_vol_off, Ui.PANEL, L.t("Computer sound"), this::toggleSound);
        qualityButton = ui.button(L.t(QUALITY[quality + 1]), Ui.PANEL, this::nextQuality);
        controlTile = ui.tile(R.drawable.ic_lock, Ui.PANEL, L.t("Control the computer"), this::toggleControl);
        controlTile.setVisibility(View.GONE);
        fullTile = ui.tile(R.drawable.ic_full, Ui.PANEL, L.t("Full screen"), () -> setFull(!full));
        tools.addView(soundTile, ui.lp(52, 48, 0, 0, 0, 8, 0));
        tools.addView(qualityButton, ui.lp(0, 48, 1, 0, 0, 8, 0));
        tools.addView(controlTile, ui.lp(52, 48, 0, 0, 0, 8, 0));
        tools.addView(fullTile, ui.lp(52, 48, 0, 0, 0, 0, 0));
        controls.addView(monitors);
        controls.addView(tools);
        buildQuickPanel();
        controls.addView(quickPanel);
        stage.addView(controls);
    }

    private void buildQuickPanel() {
        quickPanel = ui.column();
        LinearLayout section = ui.section(quickPanel, L.t("At hand"));
        LinearLayout player = ui.line(), pc = ui.line();
        previous = new Knob(ui, player, R.drawable.ic_prev, L.t("Back"), () -> app.command("/prev"));
        pause = new Knob(ui, player, R.drawable.ic_playone, L.t("Pause"), () -> app.command("/pause"));
        next = new Knob(ui, player, R.drawable.ic_next, L.t("Next"), () -> app.command("/next"));
        lock = new Knob(ui, pc, R.drawable.ic_lock, L.t("Lock"), app::toggleLock);
        monitorsKnob = new Knob(ui, pc, R.drawable.ic_mon_on, L.t("Monitors"), app::toggleMonitors);
        outputKnob = new Knob(ui, pc, R.drawable.ic_output, L.t("Audio output"), () -> app.command("/output"));
        muteKnob = new Knob(ui, pc, R.drawable.ic_vol, L.t("Sound"), () -> app.command("/mute"));
        volume = new Level(app, ui.image(R.drawable.ic_vol), Ui.ACCENT, "volume");
        section.addView(volume.row, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        section.addView(player, ui.lp(-1, -2, 0, 0, 0, 0, 6));
        section.addView(pc);
    }

    private void buildInputRow() {
        chatRow = ui.line();
        field = ui.field(L.t("What should I do?"));
        field.setSingleLine(true);
        field.setImeOptions(EditorInfo.IME_ACTION_SEND | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        field.setOnEditorActionListener((v, a, e) -> { submit(); return true; });
        field.setBackground(ui.shape(Ui.FLOATING, 18, 0));
        field.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void afterTextChanged(android.text.Editable s) {
                if (control && !muteTyping) input.type(s.toString());
            }
        });
        chatRow.addView(field, ui.lp(0, -2, 1, 0, 0, 6, 0));
        micTile = ui.tile(R.drawable.ic_mic, Ui.PANEL, L.t("Voice"), app::listen);
        chatRow.addView(micTile, ui.lp(48, 46, 0, 0, 0, 6, 0));
        escTile = ui.tile(R.drawable.ic_close, Ui.PANEL, "Esc", () -> input.send("key esc"));
        backTile = ui.tile(R.drawable.ic_bksp, Ui.PANEL, L.t("Erase"), () -> input.send("key backspace"));
        enterTile = ui.tile(R.drawable.ic_enter, Ui.PANEL, L.t("Enter"), () -> input.send("key enter"));
        gestures.touchpad = prefs().getBoolean("pad2", false);
        padTile = ui.tile(gestures.touchpad ? R.drawable.ic_pad : R.drawable.ic_tap, Ui.PANEL, L.t("Touchpad or direct touch"),
            this::toggleTouchpad);
        for (ImageView key : new ImageView[]{padTile, escTile, backTile, enterTile}) {
            key.setVisibility(View.GONE);
            chatRow.addView(key, ui.lp(48, 46, 0, 0, 0, 6, 0));
        }
        chatRow.addView(ui.tile(R.drawable.ic_send, Ui.ACCENT, L.t("Send"), this::submit), ui.lp(48, 46, 0, 0, 0, 0, 0));
        stage.addView(chatRow, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));
    }

    private void buildOverlays() {
        // while controlling, touches go to the computer, so the buttons are reopened with this handle
        handle = ui.tile(R.drawable.ic_menu, Ui.PANEL, L.t("Buttons"), () -> setChrome(true));
        handle.setVisibility(View.GONE);
        stage.addView(handle, new FrameLayout.LayoutParams(ui.dp(56), ui.dp(30), Gravity.TOP | Gravity.CENTER_HORIZONTAL));

        keysButton = ui.tile(R.drawable.ic_keyboard, 0xD97C4DFF, L.t("Keyboard"), this::openKeyboard);
        keysButton.setVisibility(View.GONE);
        FrameLayout.LayoutParams corner = new FrameLayout.LayoutParams(ui.dp(52), ui.dp(52), Gravity.BOTTOM | Gravity.END);
        corner.setMargins(0, 0, ui.dp(16), ui.dp(16));
        stage.addView(keysButton, corner);

        overlay = ui.text("", 14, Ui.TEXT);
        overlay.setBackground(ui.shape(Ui.FLOATING, 18, 0));
        overlay.setPadding(ui.dp(14), ui.dp(10), ui.dp(14), ui.dp(10));
        overlay.setVisibility(View.GONE);
        overlay.setOnClickListener(x -> hideNote());
        FrameLayout.LayoutParams bottom = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        bottom.setMargins(ui.dp(12), 0, ui.dp(12), ui.dp(62));
        stage.addView(overlay, bottom);
    }

    /** Portrait: video on top, buttons below. Full screen: everything floats over the video. */
    private void arrange() {
        int width = stage.getWidth();
        if (width == 0) return;
        int tall = (int) (width / contentAspect());
        quickPanel.setVisibility(full ? View.GONE : View.VISIBLE);
        screenBox.setLayoutParams(new FrameLayout.LayoutParams(-1, full ? -1 : tall, Gravity.TOP));
        screenBox.setBackground(ui.shape(0xFF000000, full ? 0 : 18, 0));
        controls.setOrientation(full ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        controls.getChildAt(0).setLayoutParams(full ? ui.lp(250, -2, 0, 0, 0, 8, 0) : ui.lp(-1, -2, 0, 0, 0, 0, 10));
        tools.setLayoutParams(full ? ui.lp(250, -2, 0, 0, 0, 0, 0) : ui.lp(-1, -2, 0, 0, 0, 0, 10));
        quickPanel.setLayoutParams(ui.lp(-1, -2, 0, 0, 0, 0, 0));
        FrameLayout.LayoutParams above = new FrameLayout.LayoutParams(full ? -2 : -1, -2,
            Gravity.TOP | (full ? Gravity.CENTER_HORIZONTAL : Gravity.START));
        above.topMargin = full ? ui.dp(10) : tall + ui.dp(10);
        controls.setLayoutParams(above);
        FrameLayout.LayoutParams below = new FrameLayout.LayoutParams(full ? ui.dp(560) : -1, -2,
            Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
        below.bottomMargin = full ? ui.dp(10) : 0;
        chatRow.setLayoutParams(below);
        fit();
    }

    private float contentAspect() { return monitor == 0 && screens > 1 ? aspect : 16f / 9; }

    /** The frame is always 16:9; grow it until the picture itself fits and the black bars fall outside. */
    private void fit() {
        int w = screenBox.getWidth(), h = screenBox.getHeight();
        if (w <= 0 || h <= 0) return;
        int width = (int) Math.min(w, h * contentAspect()), height = width * 9 / 16;
        FrameLayout.LayoutParams p = (FrameLayout.LayoutParams) video.getLayoutParams();
        if (p.width == width && p.height == height) return;
        p.width = width;
        p.height = height;
        video.setLayoutParams(p);
    }

    public void setFull(boolean on) {
        full = on;
        controlTile.setVisibility(on ? View.VISIBLE : View.GONE);
        setControl(false);
        app.setFullscreen(on);
        fullTile.setImageResource(on ? R.drawable.ic_close : R.drawable.ic_full);
        setChrome(true);
        stage.post(this::arrange);
    }

    /** In full screen the buttons appear on tap and hide by themselves. */
    private void setChrome(boolean on) {
        chrome = on;
        controls.setVisibility(on ? View.VISIBLE : View.GONE);
        chatRow.setVisibility(on ? View.VISIBLE : View.GONE);
        badge.setVisibility(on ? View.VISIBLE : View.GONE);
        handle.setVisibility(!on && control ? View.VISIBLE : View.GONE);
        keysButton.setVisibility(!on && control ? View.VISIBLE : View.GONE);
        stage.removeCallbacks(hideChrome);
        if (on && full) stage.postDelayed(hideChrome, 5000);
    }

    private void hideChrome() {
        if (!full) return;
        if (field.hasFocus() && (keyboardShown() || field.length() > 0)) stage.postDelayed(hideChrome, 3000);
        else {
            field.clearFocus();
            setChrome(false);
        }
    }

    private boolean keyboardShown() {
        WindowInsets i = stage.getRootWindowInsets();
        return i != null && i.isVisible(WindowInsets.Type.ime());
    }

    /** Keyboard over the stream: nothing covers the top, only the input row stays. */
    private void openKeyboard() {
        setChrome(true);
        controls.setVisibility(View.GONE);
        badge.setVisibility(View.GONE);
        app.showKeyboard(field, 120);
    }

    /** Pinch zooms, one finger pans, double tap zooms in, single tap toggles the buttons. */
    private void listenToTouches() {
        ScaleGestureDetector pinch = new ScaleGestureDetector(app, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            @Override public boolean onScale(ScaleGestureDetector d) {
                Gestures.zoom(video, video.getScaleX() * d.getScaleFactor());
                return true;
            }
        });
        GestureDetector taps = new GestureDetector(app, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(MotionEvent e) { return true; }
            @Override public boolean onSingleTapConfirmed(MotionEvent e) {
                if (viewGrants[app.host].isEmpty()) {
                    declined = false;
                    updateLive();
                } else if (full) setChrome(!chrome);
                return true;
            }
            @Override public boolean onDoubleTap(MotionEvent e) {
                Gestures.zoom(video, video.getScaleX() > 1.05f ? 1f : 2.5f);
                return true;
            }
            @Override public boolean onScroll(MotionEvent a, MotionEvent b, float dx, float dy) {
                if (pinch.isInProgress() || b.getPointerCount() > 1) return false;
                video.setTranslationX(video.getTranslationX() - dx);
                video.setTranslationY(video.getTranslationY() - dy);
                Gestures.zoom(video, video.getScaleX());
                return true;
            }
        });
        screenBox.setOnTouchListener((v, e) -> {
            if (control) gestures.touch(video, e);
            else {
                pinch.onTouchEvent(e);
                taps.onTouchEvent(e);
            }
            return true;
        });
    }

    // ---------- buttons ----------

    private void paintMonitors() {
        for (int n = 0; n < 3; n++) monitorChips[n].setBackground(n == monitor ? ui.shape(Ui.PICKED, 12, Ui.ACCENT) : null);
    }

    private void pickMonitor(int n) {
        setChrome(true);
        prefs().edit().putInt("monitor", n).apply();
        monitor = n;
        paintMonitors();
        video.setScaleX(1);
        video.setScaleY(1);
        video.setTranslationX(0);
        video.setTranslationY(0);
        mark(null);
        arrange();
        if (live) tune("view", n);
    }

    /** Change something in the running stream. */
    private void tune(String key, int value) {
        app.go(h -> Api.json(app, h, "/video-ctl", new JSONObject().put(key, value), 5000));
    }

    private void toggleSound() {
        sound = !sound;
        soundTile.setImageResource(sound ? R.drawable.ic_vol : R.drawable.ic_vol_off);
        soundTile.setBackground(ui.shape(sound ? Ui.ACCENT : Ui.PANEL, 24, 0));
        tune("sound", sound ? 1 : 0);
        setChrome(true);
    }

    private void nextQuality() {
        quality = quality == 2 ? -1 : quality + 1;
        prefs().edit().putInt("quality", quality).apply();
        qualityButton.setText(L.t(QUALITY[quality + 1]));
        restart();
        setChrome(true);
    }

    private void toggleControl() {
        if (control) setControl(false);
        else app.security.signed(app.host, "control", L.t("Control of the computer"), "/control", r -> {
            input.open(r.optString("grant"));
            setControl(true);
        });
    }

    /** Remote control exists only in full screen. */
    private void setControl(boolean on) {
        control = on && full;
        if (!control) {
            gestures.stop();
            input.close();
        }
        controlTile.setImageResource(control ? R.drawable.ic_mouse : R.drawable.ic_lock);
        controlTile.setBackground(ui.shape(control ? Ui.ACCENT : Ui.PANEL, 24, 0));
        micTile.setVisibility(control ? View.GONE : View.VISIBLE);
        for (View key : new View[]{padTile, escTile, backTile, enterTile}) key.setVisibility(control ? View.VISIBLE : View.GONE);
        field.setHint(control ? L.t("Type: it goes straight to the computer") : L.t("What should I do?"));
        field.setInputType(android.text.InputType.TYPE_CLASS_TEXT | (control ? android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS : 0));
        clearField();
        if (full) setChrome(true);
        if (control) app.say(gestures.touchpad ? L.t("Touchpad: a finger moves the pointer, a tap clicks under it, two fingers scroll")
            : L.t("Tap clicks (twice opens), swipe scrolls, hold is a right click"));
    }

    private void toggleTouchpad() {
        gestures.touchpad = !gestures.touchpad;
        prefs().edit().putBoolean("pad2", gestures.touchpad).apply();
        padTile.setImageResource(gestures.touchpad ? R.drawable.ic_pad : R.drawable.ic_tap);
        app.say(gestures.touchpad ? L.t("Touchpad: slide to move the pointer, tap to click under it")
            : L.t("Direct touch: clicks where you tap"));
        setChrome(true);
    }

    /** Empty the field without erasing what was already typed on the computer. */
    private void clearField() {
        muteTyping = true;
        field.setText("");
        muteTyping = false;
        input.forgetTyped();
    }

    /** The send button: Enter while controlling, a chat request otherwise. */
    private void submit() {
        if (control) {
            input.send("key enter");
            clearField();
            return;
        }
        if (!app.chat.submit(field.getText().toString())) return;
        field.setText("");
        app.hideKeyboard(field);
        note(L.t("thinking…"), 0);
    }

    public void dictated(String text) {
        field.setText(text);
        submit();
    }

    /** A chat answer on top of the stream, where the chat itself is not visible. */
    public void note(String s, int hideAfter) {
        if (app.page != Main.SCREEN) return;
        overlay.setText(s);
        overlay.setVisibility(View.VISIBLE);
        overlay.removeCallbacks(hideNote);
        if (hideAfter > 0) overlay.postDelayed(hideNote, hideAfter);
    }

    private void hideNote() { overlay.setVisibility(View.GONE); }

    /** The label over the frame: what is being shown. */
    private void mark(String problem) {
        String which = monitor == 0 ? L.t("both monitors") : monitor == 1 ? L.t("left monitor") : L.t("right monitor");
        String where = Config.name(app, app.host) + " · " + which;
        badge.setText(problem != null ? where + " · " + problem : "● " + where + (app.isLocked[app.host] ? " · " + L.t("locked") : ""));
        badge.setTextColor(problem != null ? Ui.MUTED : Ui.GOOD);
    }

    @Override public void onStatus(int h, JSONObject s, boolean blocked, String about) {
        if (s != null) {
            screens = s.optInt("screens", 2);
            aspect = (float) s.optDouble("aspect", 2.8);
            if (badge.getText().toString().startsWith("●")) mark(null);
        }
        for (Knob k : new Knob[]{previous, pause, next, lock, monitorsKnob, outputKnob, muteKnob})
            k.icon.setAlpha(s == null ? 0.35f : 1f);
        if (s == null) return;
        boolean playing = s.optBoolean("playing"), locked = s.optBoolean("locked"),
            on = s.optBoolean("monitors", true), muted = s.optBoolean("muted");
        pause.paint(playing ? R.drawable.ic_pause : R.drawable.ic_playone, playing ? L.t("Playing") : L.t("Pause"), playing);
        previous.paint(R.drawable.ic_prev, L.t("Back"), false);
        lock.paint(R.drawable.ic_lock, locked ? L.t("Locked") : L.t("Unlocked"), locked);
        monitorsKnob.paint(on ? R.drawable.ic_mon_on : R.drawable.ic_mon_off, on ? L.t("Screens on") : L.t("Screens off"), on);
        outputKnob.paint(R.drawable.ic_output, s.optString("output", L.t("Output")), false);
        muteKnob.paint(muted ? R.drawable.ic_vol_off : R.drawable.ic_vol, muted ? L.t("Sound off") : L.t("Sound on"), !muted);
        if (!app.dragging) volume.set(s.optInt("volume"));
    }

    // ---------- the stream ----------

    public String viewGrant(int h) { return viewGrants[h]; }

    public void dropViewGrant(int h) { viewGrants[h] = ""; }

    /** Ask for a fingerprint to watch computer h. */
    public void allowView(int h, Runnable then) {
        app.security.signed(h, "view", L.t("Show the computer's screen"), "/view", r -> {
            viewGrants[h] = r.optString("grant");
            declined = false;
            then.run();
        });
    }

    /** The stream runs exactly while this tab is visible. */
    public void updateLive() {
        boolean want = app.page == Main.SCREEN && app.resumed && !app.locked;
        if (app.page != Main.SCREEN) declined = false;
        if (want && viewGrants[app.host].isEmpty()) {
            want = false;
            mark(L.t("tap and put your finger on the sensor"));
            if (!declined) {      // do not ask again and again after the user cancelled
                declined = true;
                allowView(app.host, this::updateLive);
            }
        }
        if (want == live) return;
        live = want;
        final int mine = ++generation;
        if (!want) {
            app.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            return;
        }
        app.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        final int h = app.host, m = monitor;
        new Thread(() -> watch(h, m, mine)).start();
    }

    /** Another computer or quality: start the stream over. */
    private void restart() {
        if (!live) return;
        live = false;
        generation++;
        updateLive();
    }

    private void watch(int h, int m, int mine) {
        VideoStream.Viewer viewer = new VideoStream.Viewer() {
            @Override public boolean wanted() { return mine == generation; }
            @Override public boolean sound() { return sound; }
            @Override public void firstFrame() { app.runOnUiThread(() -> { if (mine == generation) mark(null); }); }
        };
        while (mine == generation) {
            try {
                new VideoStream(app, video, viewer).play(h, "m=" + m + "&q=" + quality + "&g=" + viewGrants[h]);
            } catch (Exception e) {
                String message = e.getMessage() == null ? "" : e.getMessage();
                if (message.startsWith(L.t("viewing is closed: a fingerprint is needed"))) {
                    app.runOnUiThread(() -> {
                        viewGrants[h] = "";
                        declined = false;
                        generation++;
                        live = false;
                        updateLive();
                    });
                    return;
                }
                String why = e instanceof IOException && message.startsWith(L.t("stream:")) ? message : L.t("no connection");
                app.runOnUiThread(() -> { if (mine == generation) mark(why); });
                SystemClock.sleep(3000);
            }
        }
    }
}
