package ee.nikita.remote;

import android.content.Intent;
import android.provider.Settings;

/** The settings button in the header: notifications and the list of computers. */
final class Menu {
    static void open(Main app) {
        boolean on = Notifications.enabled(app) && Notifications.granted(app);
        String[] items = new String[2 + Config.count(app)];
        items[0] = "Уведомления и звонки на компьютер: " + (on ? "вкл" : "выкл");
        items[1] = "Добавить компьютер";
        for (int h = 0; h < Config.count(app); h++) items[2 + h] = "Убрать «" + Config.name(app, h) + "»";
        app.ui.choose("Настройки", items, n -> {
            if (n == 0) notifications(app, !on);
            else if (n == 1) app.startActivity(new Intent(app, Setup.class));
            else remove(app, n - 2);
        });
    }

    private static void notifications(Main app, boolean on) {
        Notifications.enable(app, on);
        if (!on) { app.say("Уведомления больше не отправляются"); return; }
        if (Notifications.granted(app)) { app.say("Уведомления будут приходить на компьютер"); return; }
        app.say("Разрешите longarm доступ к уведомлениям");
        app.startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS));
    }

    private static void remove(Main app, int h) {
        app.ui.ask("Убрать «" + Config.name(app, h) + "» из телефона?", new String[]{"Отмена", "Убрать"}, 0xFF8E2F45, null, () -> {
            Config.remove(app, h);
            app.startActivity(new Intent(app, Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
        });
    }

    private Menu() { }
}
