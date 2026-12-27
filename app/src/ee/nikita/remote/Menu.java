package ee.nikita.remote;

import android.content.Intent;
import android.provider.Settings;

/** The settings button in the header: notifications and the list of computers. */
final class Menu {
    static void open(Main app) {
        boolean on = Notifications.enabled(app) && Notifications.granted(app);
        String[] items = new String[3 + Config.count(app)];
        items[0] = L.t("Notifications and calls to the computer: {}", on ? L.t("on") : L.t("off"));
        items[1] = L.t("Add a computer");
        items[items.length - 1] = L.t("Language: {}", L.chosenName(app));
        for (int h = 0; h < Config.count(app); h++) items[2 + h] = L.t("Remove “{}”", Config.name(app, h));
        app.ui.choose(L.t("Settings"), items, n -> {
            if (n == 0) notifications(app, !on);
            else if (n == 1) app.startActivity(new Intent(app, Setup.class));
            else if (n == items.length - 1) language(app);
            else remove(app, n - 2);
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

    private static void remove(Main app, int h) {
        app.ui.ask(L.t("Remove “{}” from the phone?", Config.name(app, h)), new String[]{L.t("Cancel"), L.t("Remove")}, 0xFF8E2F45, null, () -> {
            Config.remove(app, h);
            app.startActivity(new Intent(app, Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
        });
    }

    private Menu() { }
}
