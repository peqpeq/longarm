package ee.nikita.remote.input;

import ee.nikita.remote.Main;
import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.PadLink;
import ee.nikita.remote.ui.L;

import java.util.Locale;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.json.JSONObject;

/** Mouse and keyboard of the computer. Everything goes out strictly in order through one queue. */
public final class PcInput {
    private final Main app;
    private final Runnable onRevoked;
    private final ExecutorService queue = Executors.newSingleThreadExecutor();
    private final AtomicReference<String> nextMove = new AtomicReference<>();
    private final AtomicInteger nextScroll = new AtomicInteger();
    private volatile String grant = "";      // permission the computer gave after a signature
    private PadLink link;            // set for the touchpad: its commands go over an open connection
    private String typed = "";               // what of the text field is already typed on the computer

    public PcInput(Main app, Runnable onRevoked) {
        this.app = app;
        this.onRevoked = onRevoked;
    }

    public void open(String grant) { this.grant = grant; }

    public void use(PadLink link) { this.link = link; }

    public void close() {
        if (grant.isEmpty()) return;
        final String old = grant;
        final int h = app.host;
        grant = "";
        if (link != null) link.close();
        queue.execute(() -> {
            try { Api.json(app, h, "/control-end", new JSONObject().put("grant", old), 4000); }
            catch (Exception ignored) { }
        });
    }

    public void send(String command) {
        if (link != null) link.send(command);
        else queue.execute(() -> post(command));
    }

    /** The network is slower than a finger: only the latest position is sent. */
    public void move(float x, float y) {
        String at = String.format(Locale.US, "move %.4f %.4f", x, y);
        if (nextMove.getAndSet(at) == null) queue.execute(() -> post(nextMove.getAndSet(null)));
    }

    /** Scroll steps that pile up while a request is running are sent as one. */
    public void scroll(String at, int amount) {
        if (nextScroll.getAndAdd(amount) == 0)
            queue.execute(() -> {
                int sum = nextScroll.getAndSet(0);
                if (sum != 0) post("scroll " + at + " " + sum);
            });
    }

    public void forgetTyped() { typed = ""; }

    /** Bring the computer in line with the text field: erase what differs, type what is new. */
    public void type(String now) {
        int same = 0;
        while (same < typed.length() && same < now.length() && typed.charAt(same) == now.charAt(same)) same++;
        for (int i = typed.codePointCount(same, typed.length()); i > 0; i--) send("key backspace");
        StringBuilder codes = new StringBuilder();
        int count = 0;
        for (int i = same; i < now.length(); ) {
            int c = now.codePointAt(i);
            i += Character.charCount(c);
            if (c == '\n') {
                if (count > 0) send("type " + codes);
                codes.setLength(0);
                count = 0;
                send("key enter");
                continue;
            }
            if (count > 0) codes.append('.');
            codes.append(Integer.toHexString(c));
            if (++count == 150) {
                send("type " + codes);
                codes.setLength(0);
                count = 0;
            }
        }
        if (count > 0) send("type " + codes);
        typed = now;
    }

    private void post(String command) {
        if (command == null) return;
        try {
            Api.json(app, app.host, "/video-ctl", new JSONObject().put("input", command).put("grant", grant), 4000);
        } catch (Exception e) {
            boolean closed = e.getMessage() != null && e.getMessage().startsWith(L.t("control is closed, open the lock again"));
            app.runOnUiThread(() -> {
                if (closed) onRevoked.run();
                app.say(Api.explain(e));
            });
        }
    }
}
