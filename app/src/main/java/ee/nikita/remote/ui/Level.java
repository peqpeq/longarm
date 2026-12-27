package ee.nikita.remote.ui;

import ee.nikita.remote.Main;

import android.graphics.drawable.*;
import android.view.Gravity;
import android.widget.*;

/** A volume row (icon, slider, number) bound to one level on the computer. */
public final class Level implements SeekBar.OnSeekBarChangeListener {
    public final LinearLayout row;
    private final SeekBar bar;
    private final TextView value;
    private final Main app;
    private final String action;

    public Level(Main app, ImageView icon, int color, String action) {
        this.app = app;
        this.action = action;
        Ui ui = app.ui;
        bar = new SeekBar(app);
        bar.setMax(100);
        LayerDrawable d = new LayerDrawable(new Drawable[]{
            ui.shape(Ui.EDGE, 4, 0), new ClipDrawable(ui.shape(color, 4, 0), Gravity.START, ClipDrawable.HORIZONTAL)});
        d.setId(0, android.R.id.background);
        d.setId(1, android.R.id.progress);
        for (int i = 0; i < 2; i++) {
            d.setLayerHeight(i, ui.dp(5));
            d.setLayerGravity(i, Gravity.CENTER_VERTICAL);
        }
        bar.setProgressDrawable(d);
        bar.setThumb(null);
        bar.setSplitTrack(false);
        bar.setPadding(ui.dp(4), ui.dp(14), ui.dp(4), ui.dp(14));
        bar.setOnSeekBarChangeListener(this);
        value = ui.text("", 13, Ui.TEXT);
        value.setGravity(Gravity.END);
        row = ui.line();
        row.addView(icon, ui.lp(40, 40, 0, 0, 0, 6, 0));
        row.addView(bar, ui.lp(0, 40, 1, 0, 0, 0, 0));
        row.addView(value, ui.lp(34, -2, 0, 4, 0, 0, 0));
    }

    public void set(int level) { bar.setProgress(level); }

    @Override public void onProgressChanged(SeekBar b, int v, boolean user) { value.setText("" + v); }

    @Override public void onStartTrackingTouch(SeekBar b) { app.dragging = true; }

    @Override public void onStopTrackingTouch(SeekBar b) {
        app.dragging = false;
        app.setLevel(action, b.getProgress());
    }
}
