package ee.nikita.remote.pages;

import ee.nikita.remote.Finder;
import ee.nikita.remote.Main;
import ee.nikita.remote.Notifications;
import ee.nikita.remote.R;
import ee.nikita.remote.Setup;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.app.Dialog;
import android.content.Intent;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.provider.Settings;
import android.view.*;
import android.widget.*;

/** The settings of the phone as a screen of its own: notifications, computers, language. */
public final class SettingsScreen extends Dialog {
    private final Main app;
    private final Ui ui;
    private final ScrollView page;

    public static void open(Main app) { new SettingsScreen(app).show(); }

    private SettingsScreen(Main app) {
        super(app, R.style.App);
        this.app = app;
        ui = app.ui;
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        page = ui.scroll(new View(app));
        page.setFitsSystemWindows(true);
        page.setBackgroundColor(Ui.BG);
        setContentView(page);
        getWindow().setBackgroundDrawable(new ColorDrawable(Ui.BG));
        getWindow().setLayout(-1, -1);
        paint();
    }

    /** Back from the system settings: the permission may have changed. A locked app shows nothing. */
    @Override public void onWindowFocusChanged(boolean focused) {
        if (!focused) return;
        if (app.locked) dismiss();
        else paint();
    }

    private void paint() {
        LinearLayout all = ui.column();
        all.setPadding(ui.dp(16), ui.dp(14), ui.dp(16), ui.dp(24));

        LinearLayout head = ui.line();
        head.addView(ui.font(ui.text(L.t("Settings"), 24, Ui.TEXT), 700), ui.lp(0, -2, 1, 4, 0, 0, 0));
        TextView close = ui.text("✕", 18, Ui.MUTED);
        close.setGravity(Gravity.CENTER);
        close.setContentDescription(L.t("Close"));
        close.setOnClickListener(x -> dismiss());
        head.addView(close, ui.lp(44, 44, 0, 0, 0, 0, 0));
        all.addView(head, ui.lp(-1, -2, 0, 0, 0, 0, 8));

        boolean on = Notifications.enabled(app) && Notifications.granted(app);
        LinearLayout notify = card(all, L.t("Notifications"));
        notify.addView(toggle(L.t("Notifications and calls on the computer"),
            L.t("Messages and incoming calls of the phone pop up on the screen of the computer."), on, () -> notifications(!on)));

        LinearLayout find = card(all, L.t("Find device"));
        find.addView(toggle(L.t("Ring when the computer asks"),
            L.t("The phone rings loudly even in silent mode. It keeps a connection to the computer and shows a quiet notification."),
            Finder.enabled(app), () -> {
                boolean next = !Finder.enabled(app);
                if (next && android.os.Build.VERSION.SDK_INT >= 33)
                    app.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 0);
                Finder.enable(app, next);
                if (next && !app.getSystemService(android.app.NotificationManager.class).isNotificationPolicyAccessGranted()) {
                    app.say(L.t("Allow longarm to lift “Do not disturb” while it rings"));
                    app.startActivity(new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS));
                }
                paint();
            }));
        if (Finder.enabled(app) && !app.getSystemService(android.app.NotificationManager.class).isNotificationPolicyAccessGranted()) {
            find.addView(ui.button(L.t("Allow ringing during “Do not disturb”"), Ui.TILE,
                () -> app.startActivity(new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS))),
                ui.lp(-1, -2, 0, 0, 12, 0, 0));
        }

        LinearLayout computers = card(all, L.t("Computers"));
        for (int i = 0; i < Config.count(app); i++) {
            Config.Computer one = Config.get(app, i);
            computers.addView(ui.text(one.name, 15, Ui.TEXT));
            computers.addView(ui.text(one.url.replaceFirst("^https?://", ""), 12, Ui.MUTED), ui.lp(-1, -2, 0, 0, 0, 0, 12));
        }
        computers.addView(ui.button(L.t("Connect by code"), Ui.PICKED, () -> {
            dismiss();
            app.startActivity(new Intent(app, Setup.class));
        }), ui.lp(-1, -2, 0, 0, 4, 0, 0));

        LinearLayout language = card(all, L.t("Language"));
        String chosen = app.getSharedPreferences("s", 0).getString("language", "");
        LinearLayout row = null;
        for (int i = 0; i < L.CODES.length; i++) {
            final String code = L.CODES[i];
            if (i % 2 == 0) language.addView(row = ui.line(), ui.lp(-1, -2, 0, 0, i == 0 ? 0 : 8, 0, 0));
            TextView pill = ui.button(L.name(code), code.equals(chosen) ? Ui.ACCENT : Ui.TILE, () -> {
                L.choose(app, code);
                dismiss();
                app.recreate();
            });
            row.addView(pill, ui.lp(0, -2, 1, i % 2 == 0 ? 0 : 8, 0, 0, 0));
        }

        int y = page.getScrollY();
        page.removeAllViews();
        page.addView(all);
        page.post(() -> page.scrollTo(0, y));
    }

    /** A rounded block with a small heading above it. */
    private LinearLayout card(LinearLayout all, String heading) {
        all.addView(ui.font(ui.text(heading, 13, Ui.MUTED), 600), ui.lp(-1, -2, 0, 6, 14, 0, 8));
        LinearLayout card = ui.column();
        GradientDrawable back = new GradientDrawable();
        back.setColor(0xFF1A1721);
        back.setCornerRadius(ui.dp(20));
        card.setBackground(back);
        card.setPadding(ui.dp(16), ui.dp(16), ui.dp(16), ui.dp(16));
        all.addView(card);
        return card;
    }

    /** A title and its explanation, with an on/off switch on the right. */
    private View toggle(String title, String hint, boolean on, Runnable flip) {
        LinearLayout line = ui.line();
        LinearLayout words = ui.column();
        words.addView(ui.text(title, 15, Ui.TEXT));
        words.addView(ui.text(hint, 12, Ui.MUTED), ui.lp(-1, -2, 0, 0, 4, 0, 0));
        line.addView(words, ui.lp(0, -2, 1, 0, 0, 14, 0));
        FrameLayout track = new FrameLayout(app);
        track.setBackground(ui.shape(on ? Ui.ACCENT : 0xFF2A2633, 14, 0));
        View thumb = new View(app);
        thumb.setBackground(ui.shape(on ? Ui.TEXT : Ui.MUTED, 10, 0));
        FrameLayout.LayoutParams place = new FrameLayout.LayoutParams(ui.dp(20), ui.dp(20),
            Gravity.CENTER_VERTICAL | (on ? Gravity.END : Gravity.START));
        place.setMargins(ui.dp(4), 0, ui.dp(4), 0);
        track.addView(thumb, place);
        line.addView(track, ui.lp(50, 28, 0, 0, 0, 0, 0));
        line.setContentDescription(title);
        line.setOnClickListener(x -> flip.run());
        return line;
    }

    private void notifications(boolean on) {
        Notifications.enable(app, on);
        if (on && !Notifications.granted(app)) {
            app.say(L.t("Allow longarm to read notifications"));
            app.startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS));
        }
        paint();
    }
}
