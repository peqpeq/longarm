package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.R;
import ee.nikita.remote.input.PadScreen;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.Wake;
import ee.nikita.remote.ui.Knob;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Level;
import ee.nikita.remote.ui.Ui;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import org.json.JSONObject;

/** Player, volume and power buttons. */
public final class RemotePage extends Page {
    private final View root;
    private TextView track, artist, outputButton;
    private ImageView cover, play, outputIcon, micIcon;
    private Level output, mic, music;
    private Knob monitors, lock, night, rgb, away;
    private String artUrl = "";
    private boolean asleep;

    public RemotePage(Main app) {
        super(app);
        LinearLayout l = ui.column();
        buildPlayer(ui.section(l, L.t("Now playing")));
        buildScenes(ui.section(l, L.t("Scenes")));
        buildSound(ui.section(l, L.t("Sound")));
        LinearLayout computer = ui.section(l, L.t("Computer"));
        computer.addView(ui.button(L.t("Touchpad and keyboard"), Ui.PICKED, () -> PadScreen.open(app)), ui.lp(-1, -2, 0, 0, 0, 0, 12));
        buildComputer(computer);
        buildTimer(ui.section(l, L.t("Shut down later")));
        root = ui.scroll(l);
    }

    @Override public View view() { return root; }

    @Override public void onShow() { app.refresh(); }

    @Override public void onHostChanged() { track.setText("…"); }

    private void buildPlayer(LinearLayout player) {
        LinearLayout head = ui.line();
        cover = new ImageView(app);
        cover.setScaleType(ImageView.ScaleType.CENTER_CROP);
        cover.setBackground(ui.shape(Ui.TILE, 16, 0));
        cover.setClipToOutline(true);
        head.addView(cover, ui.lp(68, 68, 0, 0, 0, 14, 0));
        LinearLayout names = ui.column();
        track = ui.font(ui.text("…", 17, Ui.TEXT), 700);
        track.setSingleLine(true);
        track.setEllipsize(TextUtils.TruncateAt.END);
        artist = ui.text("", 12, Ui.MUTED);
        artist.setSingleLine(true);
        artist.setEllipsize(TextUtils.TruncateAt.END);
        names.addView(track);
        names.addView(artist);
        head.addView(names, ui.lp(0, -2, 1, 0, 0, 0, 0));
        player.addView(head, ui.lp(-1, -2, 0, 0, 0, 0, 10));

        LinearLayout buttons = ui.line();
        buttons.setGravity(Gravity.CENTER);
        int[] icons = {R.drawable.ic_rew, R.drawable.ic_prev, R.drawable.ic_playone, R.drawable.ic_next, R.drawable.ic_ffw, R.drawable.ic_stop};
        String[] paths = {"/back", "/prev", "/pause", "/next", "/fwd", "/stop"};
        for (int i = 0; i < icons.length; i++) {
            final String path = paths[i];
            boolean main = path.equals("/pause");
            ImageView b = ui.tile(icons[i], Ui.TILE, path, () -> app.command(path));
            b.setBackground(main ? ui.shape(Ui.ACCENT, 30, 0) : null);
            if (main) play = b;
            buttons.addView(b, ui.lp(main ? 60 : 44, main ? 60 : 44, 0, 3, 0, 3, 0));
        }
        player.addView(buttons);
        music = new Level(app, ui.image(R.drawable.ic_spk), Ui.ACCENT, "music_volume");
        music.row.setVisibility(View.GONE);
        player.addView(music.row, ui.lp(-1, -2, 0, 0, 8, 0, 0));
    }

    private void buildScenes(LinearLayout scenes) {
        LinearLayout row = ui.line();
        String[] names = {"movie", "game", "night"}, captions = {"Cinema", "Game", "Sleeping"};
        for (int i = 0; i < names.length; i++) {
            final String name = names[i];
            row.addView(ui.button(L.t(captions[i]), Ui.TILE, () -> app.scene(name)), ui.lp(0, -2, 1, i == 0 ? 0 : 8, 0, 0, 0));
        }
        scenes.addView(row);
    }

    private void buildSound(LinearLayout sound) {
        outputIcon = ui.tile(R.drawable.ic_vol, Ui.TILE, L.t("Sound"), () -> app.command("/mute"));
        micIcon = ui.tile(R.drawable.ic_mic, Ui.TILE, L.t("Microphone"), () -> app.command("/mic-mute"));
        output = new Level(app, outputIcon, Ui.ACCENT, "volume");
        mic = new Level(app, micIcon, Ui.ACCENT, "mic_volume");
        sound.addView(output.row, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        sound.addView(mic.row);
        outputButton = ui.button(L.t("Audio output"), Ui.TILE, () -> app.command("/output"));
        outputButton.setSingleLine(true);
        sound.addView(outputButton, ui.lp(-1, -2, 0, 0, 10, 0, 0));
    }

    private void buildComputer(LinearLayout pc) {
        LinearLayout toggles = ui.line(), power = ui.line();
        monitors = new Knob(ui, toggles, R.drawable.ic_mon_on, L.t("Monitors"), app::toggleMonitors);
        lock = new Knob(ui, toggles, R.drawable.ic_lock, L.t("Lock"), app::toggleLock);
        night = new Knob(ui, toggles, R.drawable.ic_night, L.t("Night light"), () -> app.command("/night"));
        rgb = new Knob(ui, toggles, R.drawable.ic_rgb, L.t("Backlight"), () -> app.command("/rgb"));
        away = new Knob(ui, power, R.drawable.ic_mon_off, L.t("Leaving"), this::leaveOrReturn);
        new Knob(ui, power, R.drawable.ic_reboot, L.t("Reboot"), () -> app.confirm(app.host, "/reboot"));
        new Knob(ui, power, R.drawable.ic_power, L.t("Shut down"), () -> app.confirm(app.host, "/poweroff"));
        power.addView(new View(app), ui.lp(0, 1, 1, 0, 0, 0, 0));
        pc.addView(toggles, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        pc.addView(power);
    }

    private LinearLayout times, running;
    private TextView countdown;

    /** Buttons to start the timer; while it runs, when it ends and the way to take it back. */
    private void buildTimer(LinearLayout timer) {
        times = ui.line();
        int[] minutes = {15, 30, 60, 120};
        String[] names = {L.t("{} min", 15), L.t("{} min", 30), L.t("{} h", 1), L.t("{} h", 2)};
        for (int i = 0; i < minutes.length; i++) {
            final int m = minutes[i];
            times.addView(ui.button(names[i], Ui.TILE, () -> app.offTimer(app.host, m)), ui.lp(0, -2, 1, i == 0 ? 0 : 8, 0, 0, 0));
        }
        timer.addView(times);
        running = ui.line();
        running.setBackground(ui.shape(Ui.PICKED, 20, Ui.ACCENT));
        running.setPadding(ui.dp(16), ui.dp(8), ui.dp(8), ui.dp(8));
        countdown = ui.font(ui.text("", 15, Ui.TEXT), 600);
        running.addView(countdown, ui.lp(0, -2, 1, 0, 0, 8, 0));
        running.addView(ui.button(L.t("Cancel"), Ui.ACCENT, () -> app.offIn(app.host, 0)));
        running.setVisibility(View.GONE);
        timer.addView(running);
    }

    private void showTimer(int seconds) {
        running.setVisibility(seconds > 0 ? View.VISIBLE : View.GONE);
        times.setVisibility(seconds > 0 ? View.GONE : View.VISIBLE);
        if (seconds <= 0) return;
        String at = java.time.LocalTime.now().plusSeconds(seconds).format(java.time.format.DateTimeFormatter.ofPattern("HH:mm"));
        countdown.setText(L.t("Shuts down at {} · in {} min", at, (seconds + 59) / 60));
    }

    /** One button, three meanings: "away" (lock, screens off, stay online), "back" and "wake" when unreachable. */
    private void leaveOrReturn() {
        if (asleep) Wake.send(app, app.host);
        else if (app.isLocked[app.host]) app.confirm(app.host, "/unlock");
        else app.command("/away");
    }

    @Override public void onStatus(int h, JSONObject s, boolean blocked, String about) {
        for (Knob k : new Knob[]{monitors, lock, night, rgb}) k.icon.setEnabled(s != null);
        asleep = s == null && !blocked;
        showTimer(s == null ? 0 : s.optInt("off_in"));
        boolean gone = s != null && s.optBoolean("locked");
        away.paint(asleep ? R.drawable.ic_wake : gone ? R.drawable.ic_lock : R.drawable.ic_mon_off,
            asleep ? L.t("Wake") : gone ? L.t("I'm back") : L.t("Leaving"), asleep || gone);
        if (s == null) {
            track.setText(about.equals(L.t("offline")) ? L.t("Offline") : Config.name(app, h) + " " + about);
            artist.setText("");
            monitors.state(false, L.t("Monitors"));
            lock.state(false, L.t("Lock"));
            night.state(false, L.t("Night light"));
            rgb.state(false, L.t("Backlight"));
            return;
        }
        boolean on = app.monitorsOn[h], shut = app.isLocked[h];
        monitors.state(on, on ? L.t("Monitors on") : L.t("Monitors off"));
        lock.state(shut, shut ? L.t("Locked") : L.t("Unlocked"));
        night.state(s.optBoolean("night"), s.optBoolean("night") ? L.t("Night light on") : L.t("Night light off"));
        rgb.state(s.optBoolean("rgb"), s.optBoolean("rgb") ? L.t("Backlight on") : L.t("Backlight off"));
        String name = s.optString("track");
        track.setText(name.isEmpty() ? L.t("Nothing is playing") : name);
        artist.setText(s.optString("artist"));
        play.setImageResource(s.optBoolean("playing") ? R.drawable.ic_pause : R.drawable.ic_playone);
        outputButton.setText(L.t("Output:  {}", s.optString("output")));
        music.row.setVisibility(s.isNull("music_volume") ? View.GONE : View.VISIBLE);
        loadCover(h, s.optString("art"));
        if (app.dragging) return;
        output.set(s.optInt("volume"));
        mic.set(s.optInt("mic"));
        music.set(s.optInt("music_volume"));
        outputIcon.setImageResource(s.optBoolean("muted") ? R.drawable.ic_vol_off : R.drawable.ic_vol);
        micIcon.setImageResource(s.optBoolean("mic_muted") ? R.drawable.ic_mic_off : R.drawable.ic_mic);
    }

    private void loadCover(int h, String url) {
        if (url.equals(artUrl)) return;
        artUrl = url;
        cover.setImageDrawable(null);
        if (url.isEmpty()) return;
        new Thread(() -> {
            try {
                byte[] data = Api.read(Api.open(app, h, "/art", 12000));
                Bitmap picture = BitmapFactory.decodeByteArray(data, 0, data.length);
                app.runOnUiThread(() -> { if (url.equals(artUrl)) cover.setImageBitmap(picture); });
            } catch (Exception ignored) { }
        }).start();
    }
}
