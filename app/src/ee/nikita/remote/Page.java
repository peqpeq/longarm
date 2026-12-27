package ee.nikita.remote;

import android.view.View;
import org.json.JSONObject;

/** One tab of the app. */
abstract class Page {
    final Main app;
    final Ui ui;

    Page(Main app) {
        this.app = app;
        this.ui = app.ui;
    }

    abstract View view();

    void onShow() { }

    void onHostChanged() { }

    /** Fresh state of the selected computer; null when it cannot be reached or shut the phone out. */
    void onStatus(int h, JSONObject s, boolean blocked, String about) { }
}
