package ee.nikita.remote.ui;

import ee.nikita.remote.R;

import android.app.Dialog;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.fonts.Font;
import android.graphics.fonts.FontFamily;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.widget.*;

/** Colours and small view factories shared by every screen. */
public final class Ui {
    public static final int TEXT = 0xFFEDEAF5, MUTED = 0xFF8A8699, BG = 0xFF141119, TILE = 0x08EDEAF5, EDGE = 0x1FFFFFFF, OUTLINE = 0x3DEDEAF5,
        ACCENT = 0xFF7C4DFF, PICKED = 0x3D7C4DFF, PANEL = 0xE6141119, FLOATING = 0xF2141119, GOOD = 0xFF8BD5A0;

    public final Context context;

    public Ui(Context context) { this.context = context; }

    public int dp(int v) { return (int) (v * context.getResources().getDisplayMetrics().density); }

    public GradientDrawable shape(int color, int radius, int edge) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radius));
        // like the logo: idle surfaces are light outlines, active ones are solid purple
        if (edge != 0) d.setStroke(dp(1), edge);
        else if (color == TILE || color == PANEL || color == FLOATING) d.setStroke(dp(3) / 2, OUTLINE);
        return d;
    }

    /** The "longarm" lettering from the banner. */
    public ImageView wordmark() {
        ImageView i = new ImageView(context);
        i.setImageResource(R.drawable.wordmark);
        i.setContentDescription("longarm");
        return i;
    }

    private static final android.util.SparseArray<Typeface> FACES = new android.util.SparseArray<>();

    /** Space Grotesk, the typeface of the logo; Onest steps in for Cyrillic, which it does not have. */
    public <T extends TextView> T font(T view, int weight) {
        Typeface face = FACES.get(weight);
        if (face == null) {
            try {
                face = new Typeface.CustomFallbackBuilder(family(R.font.space_grotesk, weight))
                    .addCustomFallback(family(R.font.onest, weight)).build();
            } catch (java.io.IOException e) {
                face = Typeface.DEFAULT;
            }
            FACES.put(weight, face);
        }
        view.setTypeface(face);
        return view;
    }

    private FontFamily family(int resource, int weight) throws java.io.IOException {
        return new FontFamily.Builder(new Font.Builder(context.getResources(), resource)
            .setFontVariationSettings("'wght' " + weight).setWeight(weight).build()).build();
    }

    public TextView text(String s, int size, int color) {
        TextView t = new TextView(context);
        t.setText(s);
        t.setTextSize(size);
        t.setTextColor(color);
        return font(t, 400);
    }

    /** PICKED as a colour means the primary button. */
    public TextView button(String s, int color, Runnable r) {
        TextView t = text(s, 14, TEXT);
        t.setGravity(Gravity.CENTER);
        font(t, 500);
        t.setBackground(shape(color == PICKED ? ACCENT : color, 24, 0));
        t.setPadding(dp(12), dp(13), dp(12), dp(13));
        t.setOnClickListener(x -> r.run());
        return t;
    }

    public ImageView image(int res) {
        ImageView i = new ImageView(context);
        i.setImageResource(res);
        i.setScaleType(ImageView.ScaleType.CENTER);
        return i;
    }

    public ImageView tile(int res, int color, String label, Runnable r) {
        ImageView i = image(res);
        i.setBackground(shape(color, 18, 0));
        i.setContentDescription(label);
        i.setOnClickListener(x -> r.run());
        return i;
    }

    public LinearLayout column() {
        LinearLayout l = new LinearLayout(context);
        l.setOrientation(LinearLayout.VERTICAL);
        return l;
    }

    public LinearLayout line() {
        LinearLayout l = new LinearLayout(context);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }

    /** Sizes and margins in dp; -1 and -2 keep their usual meaning, 0 stays 0. */
    public LinearLayout.LayoutParams lp(int w, int h, float weight, int l, int t, int r, int b) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(w > 0 ? dp(w) : w, h > 0 ? dp(h) : h, weight);
        p.setMargins(dp(l), dp(t), dp(r), dp(b));
        return p;
    }

    /** A panel-like section: small heading, thin rule between sections. */
    public LinearLayout section(LinearLayout root, String heading) {
        LinearLayout l = column();
        l.setPadding(dp(8), 0, dp(8), 0);
        if (root.getChildCount() > 0) {
            View rule = new View(context);
            rule.setBackgroundColor(0x14FFFFFF);
            root.addView(rule, lp(-1, 1, 0, 8, 16, 8, 16));
        }
        TextView h = font(text(heading, 13, ACCENT), 700);
        l.addView(h, lp(-1, -2, 0, 0, 0, 0, 12));
        root.addView(l, lp(-1, -2, 0, 0, 0, 0, 0));
        return l;
    }

    public ScrollView scroll(View content) {
        ScrollView s = new ScrollView(context);
        s.addView(content);
        s.setVerticalScrollBarEnabled(false);
        return s;
    }

    public EditText field(String hint) {
        EditText e = font(new EditText(context), 400);
        e.setHint(hint);
        e.setTextSize(15);
        e.setTextColor(TEXT);
        e.setHintTextColor(MUTED);
        e.setBackground(shape(TILE, 18, 0));
        e.setPadding(dp(14), dp(12), dp(14), dp(12));
        return e;
    }

    /** A vertical list of choices in the app's own style. */
    public void choose(String question, String[] names, java.util.function.IntConsumer picked) {
        Dialog d = new Dialog(context);
        d.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout box = column();
        box.setBackground(shape(BG, 26, OUTLINE));
        box.setPadding(dp(20), dp(20), dp(20), dp(16));
        TextView q = font(text(question, 17, TEXT), 600);
        q.setGravity(Gravity.CENTER);
        box.addView(q, lp(-1, -2, 0, 0, 4, 0, 14));
        for (int i = 0; i < names.length; i++) {
            final int n = i;
            box.addView(button(names[i], TILE, () -> { d.dismiss(); picked.accept(n); }), lp(-1, -2, 0, 0, 6, 0, 0));
        }
        d.setContentView(scroll(box));
        d.getWindow().setBackgroundDrawable(new ColorDrawable(0));
        d.show();
        d.getWindow().setLayout(dp(320), -2);
    }

    /** A question in the app's own style. The last button is highlighted with the accent colour. */
    public void ask(String question, String[] names, int accent, Runnable... actions) {
        Dialog d = new Dialog(context);
        d.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout box = column();
        box.setBackground(shape(BG, 26, OUTLINE));
        box.setPadding(dp(20), dp(20), dp(20), dp(16));
        TextView q = font(text(question, 17, TEXT), 600);
        q.setGravity(Gravity.CENTER);
        box.addView(q, lp(-1, -2, 0, 0, 4, 0, 18));
        LinearLayout row = line();
        for (int i = 0; i < names.length; i++) {
            final Runnable r = actions[i];
            TextView b = button(names[i], i == names.length - 1 ? accent : TILE, () -> { d.dismiss(); if (r != null) r.run(); });
            row.addView(b, lp(0, -2, 1, i == 0 ? 0 : 8, 0, 0, 0));
        }
        box.addView(row);
        d.setContentView(box);
        d.getWindow().setBackgroundDrawable(new ColorDrawable(0));
        d.show();
        d.getWindow().setLayout(dp(320), -2);
    }
}
