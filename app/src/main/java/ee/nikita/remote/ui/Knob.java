package ee.nikita.remote.ui;

import android.view.Gravity;
import android.widget.*;

/** A round button with a caption underneath that can show the current state. */
public final class Knob {
    public final ImageView icon;
    public final TextView name;
    private final Ui ui;

    public Knob(Ui ui, LinearLayout row, int res, String label, Runnable r) {
        this.ui = ui;
        LinearLayout c = ui.column();
        c.setGravity(Gravity.CENTER_HORIZONTAL);
        icon = ui.tile(res, Ui.TILE, label, r);
        icon.setBackground(ui.shape(Ui.TILE, 28, 0));
        c.addView(icon, ui.lp(56, 56, 0, 0, 0, 0, 6));
        name = ui.text(label, 10, Ui.MUTED);
        name.setGravity(Gravity.CENTER);
        name.setLines(2);
        c.addView(name);
        row.addView(c, ui.lp(0, -2, 1, 0, 0, 0, 0));
    }

    /** Filled with the accent colour when lit. */
    public void paint(int res, String label, boolean lit) {
        icon.setImageResource(res);
        icon.setBackground(ui.shape(lit ? Ui.ACCENT : Ui.TILE, 28, 0));
        name.setText(label);
        name.setTextColor(lit ? Ui.TEXT : Ui.MUTED);
    }

    /** Same, keeping the icon and dimming the button when off. */
    public void state(boolean on, String label) {
        icon.setBackground(ui.shape(on ? Ui.ACCENT : Ui.TILE, 28, 0));
        icon.setAlpha(on ? 1f : 0.65f);
        name.setText(label);
        name.setTextColor(on ? Ui.TEXT : Ui.MUTED);
    }
}
