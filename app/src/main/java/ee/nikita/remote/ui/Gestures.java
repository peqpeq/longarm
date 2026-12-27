package ee.nikita.remote.ui;

import ee.nikita.remote.input.PcInput;

import android.graphics.Matrix;
import android.view.*;
import android.widget.FrameLayout;
import java.util.Locale;

/**
 * Finger gestures that drive the computer's mouse.
 * Direct mode: tap clicks, swipe scrolls, long press right clicks or drags. Touchpad mode moves a pointer.
 * Two fingers scroll or zoom.
 */
public final class Gestures {
    public boolean touchpad;

    private final Ui ui;
    private final PcInput input;
    private final FrameLayout area;
    private float startX, startY, lastX, lastY, rolled, spread, lastSpread, speed, midX, midY, tapX, tapY, fling;
    private float pointerX = 0.5f, pointerY = 0.5f;
    private boolean moved, held, dragged, pinched;
    private int twoFingers;       // 0 undecided, 1 scroll, 2 zoom
    private long movedAt, tappedAt;
    private String startPoint, tapPoint;
    private Runnable coasting;
    private final Runnable hold;

    public Gestures(Ui ui, PcInput input, FrameLayout area) {
        this.ui = ui;
        this.input = input;
        this.area = area;
        hold = () -> {
            held = true;
            area.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
        };
    }

    /** Scale and shift, kept inside the picture. */
    public static void zoom(View v, float scale) {
        float s = Math.max(1f, Math.min(5f, scale));
        v.setScaleX(s);
        v.setScaleY(s);
        float mx = v.getWidth() * (s - 1) / 2, my = v.getHeight() * (s - 1) / 2;
        v.setTranslationX(Math.max(-mx, Math.min(mx, v.getTranslationX())));
        v.setTranslationY(Math.max(-my, Math.min(my, v.getTranslationY())));
    }

    public void stop() {
        area.removeCallbacks(coasting);
        fling = 0;
    }

    /** Position inside the frame as fractions (zoom and shift applied), or null outside the picture. */
    private static String point(View v, float x, float y) {
        float[] at = {x - v.getLeft(), y - v.getTop()};
        Matrix back = new Matrix();
        if (!v.getMatrix().invert(back)) return null;
        back.mapPoints(at);
        float fx = at[0] / v.getWidth(), fy = at[1] / v.getHeight();
        if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return null;
        return format(fx, fy);
    }

    private static String format(float x, float y) { return String.format(Locale.US, "%.4f %.4f", x, y); }

    private static float[] parse(String point) {
        String[] parts = point.split(" ");
        return new float[]{Float.parseFloat(parts[0]), Float.parseFloat(parts[1])};
    }

    private String pointer() { return format(pointerX, pointerY); }

    /** Momentum after a quick swipe. */
    private void coast(String at) {
        if (Math.abs(fling) < 3) return;
        input.scroll(at, (int) fling);
        fling *= 0.82f;
        area.postDelayed(coasting = () -> coast(at), 50);
    }

    /** While zoomed in, keep the pointer in the visible part. */
    private void follow(View v) {
        float s = v.getScaleX();
        if (s <= 1.05f) return;
        v.setTranslationX((0.5f - pointerX) * v.getWidth() * s);
        v.setTranslationY((0.5f - pointerY) * v.getHeight() * s);
        zoom(v, s);
    }

    public void touch(View v, MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: down(v, e); break;
            case MotionEvent.ACTION_POINTER_DOWN: secondFinger(e); break;
            case MotionEvent.ACTION_MOVE:
                if (pinched) twoFingerMove(v, e); else oneFingerMove(v, e);
                break;
            case MotionEvent.ACTION_UP: up(v, e); break;
            case MotionEvent.ACTION_CANCEL:
                area.removeCallbacks(hold);
                if (dragged) input.send("up " + (touchpad ? pointer() : startPoint));
                break;
        }
    }

    private void down(View v, MotionEvent e) {
        area.removeCallbacks(coasting);
        startX = lastX = e.getX();
        startY = lastY = e.getY();
        rolled = speed = fling = 0;
        moved = held = dragged = pinched = false;
        twoFingers = 0;
        movedAt = e.getEventTime();
        startPoint = touchpad ? pointer() : point(v, startX, startY);
        area.postDelayed(hold, 450);
    }

    private void secondFinger(MotionEvent e) {
        pinched = true;
        area.removeCallbacks(hold);
        midX = lastX = (e.getX(0) + e.getX(1)) / 2;
        midY = lastY = (e.getY(0) + e.getY(1)) / 2;
        spread = lastSpread = (float) Math.hypot(e.getX(0) - e.getX(1), e.getY(0) - e.getY(1));
    }

    /** How many scroll units on the computer one pixel of finger movement is worth. */
    private float wheel() { return 160f / ui.context.getResources().getDisplayMetrics().densityDpi; }

    private void twoFingerMove(View v, MotionEvent e) {
        if (e.getPointerCount() < 2) return;
        float mx = (e.getX(0) + e.getX(1)) / 2, my = (e.getY(0) + e.getY(1)) / 2;
        float apart = (float) Math.hypot(e.getX(0) - e.getX(1), e.getY(0) - e.getY(1));
        // decided once per gesture: fingers moving apart zoom, moving together scroll
        if (twoFingers == 0) {
            if (Math.abs(apart - spread) > ui.dp(28)) twoFingers = 2;
            else if (Math.hypot(mx - midX, my - midY) > ui.dp(16)) twoFingers = v.getScaleX() > 1.05f ? 2 : 1;
        }
        if (twoFingers == 1) {
            rolled += (lastY - my) * wheel();
            String at = touchpad ? pointer() : point(v, mx, my);
            if (at != null) flushScroll(at);
        } else if (twoFingers == 2) {
            zoom(v, v.getScaleX() * apart / Math.max(1, lastSpread));
            v.setTranslationX(v.getTranslationX() + mx - lastX);
            v.setTranslationY(v.getTranslationY() + my - lastY);
            zoom(v, v.getScaleX());
        }
        lastSpread = apart;
        lastX = mx;
        lastY = my;
    }

    private void flushScroll(String at) {
        if (Math.abs(rolled) < 3) return;
        input.scroll(at, (int) rolled);
        rolled -= (int) rolled;
    }

    private void oneFingerMove(View v, MotionEvent e) {
        float x = e.getX(), y = e.getY();
        if (!moved && Math.hypot(x - startX, y - startY) < ui.dp(8)) return;
        if (!moved) {
            moved = true;
            area.removeCallbacks(hold);
        }
        if (startPoint == null) return;
        float dx = x - lastX, dy = y - lastY;
        long dt = Math.max(1, e.getEventTime() - movedAt);
        movedAt = e.getEventTime();
        lastX = x;
        lastY = y;
        if (touchpad) {
            if (held && !dragged) {
                dragged = true;
                input.send("down " + pointer());
            }
            // slow movement is pixel precise, a fast one crosses the whole screen
            float gain = Math.max(0.45f, Math.min(2.6f, (float) Math.hypot(dx, dy) / dt * 1.1f));
            pointerX = Math.max(0, Math.min(1, pointerX + dx * gain / (v.getWidth() * v.getScaleX())));
            pointerY = Math.max(0, Math.min(1, pointerY + dy * gain / (v.getHeight() * v.getScaleY())));
            follow(v);
            input.move(pointerX, pointerY);
        } else if (held) {
            if (!dragged) {
                dragged = true;
                input.send("down " + startPoint);
            }
            String now = point(v, x, y);
            if (now != null) input.move(parse(now)[0], parse(now)[1]);
        } else {
            rolled += -dy * wheel();
            speed = -dy * wheel() / dt;
            flushScroll(startPoint);
        }
    }

    private void up(View v, MotionEvent e) {
        area.removeCallbacks(hold);
        if (pinched || startPoint == null) return;
        float x = e.getX(), y = e.getY();
        String end = touchpad ? pointer() : point(v, x, y);
        if (dragged) {
            input.send("up " + (end != null ? end : startPoint));
        } else if (!moved) {
            tap(e, x, y);
        } else if (!touchpad && e.getEventTime() - movedAt < 80) {
            fling = Math.max(-90, Math.min(90, speed * 60));
            coast(startPoint);
        }
    }

    private void tap(MotionEvent e, float x, float y) {
        if (!touchpad) {
            pointerX = parse(startPoint)[0];
            pointerY = parse(startPoint)[1];
        }
        // a second tap close by and soon after hits exactly the same spot, so it becomes a double click
        boolean again = !held && tapPoint != null && e.getEventTime() - tappedAt < 400
            && Math.hypot(x - tapX, y - tapY) < ui.dp(36);
        input.send((held ? "right " : "click ") + (again ? tapPoint : startPoint));
        tapPoint = again || held ? null : startPoint;
        tappedAt = e.getEventTime();
        tapX = x;
        tapY = y;
        area.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        ripple(x, y);
    }

    /** A circle where the finger landed: the touch is accepted before the computer answers. */
    private void ripple(float x, float y) {
        View dot = new View(ui.context);
        dot.setBackground(ui.shape(0x887C4DFF, 24, 0xFFFFFFFF));
        FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(ui.dp(44), ui.dp(44));
        p.leftMargin = (int) x - ui.dp(22);
        p.topMargin = (int) y - ui.dp(22);
        area.addView(dot, p);
        dot.animate().alpha(0).scaleX(0.3f).scaleY(0.3f).setDuration(450).withEndAction(() -> area.removeView(dot));
    }
}
