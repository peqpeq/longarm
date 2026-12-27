package ee.nikita.remote.pages;

import ee.nikita.remote.Main;
import ee.nikita.remote.ui.Ui;

import android.view.View;
import org.json.JSONObject;

/** One tab of the app. */
public abstract class Page {
    public final Main app;
    public final Ui ui;

    public Page(Main app) {
        this.app = app;
        this.ui = app.ui;
    }

    public abstract View view();

    public void onShow() { }

    public void onHostChanged() { }

    /** Fresh state of the selected computer; null when it cannot be reached or shut the phone out. */
    public void onStatus(int h, JSONObject s, boolean blocked, String about) { }
}
