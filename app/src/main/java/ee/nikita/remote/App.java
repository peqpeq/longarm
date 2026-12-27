package ee.nikita.remote;

import ee.nikita.remote.ui.L;

import android.app.Application;
import android.content.res.Configuration;

/** Loads the language before any screen, widget or service needs a text. */
public class App extends Application {
    @Override public void onCreate() {
        super.onCreate();
        L.load(this);
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        L.load(this);
    }
}
