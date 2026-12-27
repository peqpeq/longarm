package ee.nikita.remote;

import android.content.Intent;
import android.provider.Settings;

/** The settings button in the header: notifications and the list of computers. */
final class Menu {
    static void open(Main app) {
        boolean on = Notifications.enabled(app) && Notifications.granted(app);
        String[] items = {
            L.t("Notifications and calls to the computer: {}", on ? L.t("on") : L.t("off")),
            L.t("Connect by code"),
            L.t("Language: {}", L.chosenName(app)),
        };
        app.ui.choose(L.t("Settings"), items, n -> {
            if (n == 0) notifications(app, !on);
            else if (n == 1) app.startActivity(new Intent(app, Setup.class));
            else language(app);
        });
    }

    private static void language(Main app) {
        String[] names = new String[L.CODES.length];
        for (int i = 0; i < names.length; i++) names[i] = L.name(L.CODES[i]);
        app.ui.choose(L.t("Language"), names, n -> {
            L.choose(app, L.CODES[n]);
            app.recreate();
        });
    }

    private static void notifications(Main app, boolean on) {
        Notifications.enable(app, on);
        if (!on) { app.say(L.t("Notifications are no longer sent")); return; }
        if (Notifications.granted(app)) { app.say(L.t("Notifications will arrive on the computer")); return; }
        app.say(L.t("Allow longarm to read notifications"));
        app.startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS));
    }
}
