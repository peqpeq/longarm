package ee.nikita.remote.net;

import ee.nikita.remote.Main;
import ee.nikita.remote.ui.L;

import java.io.*;
import java.net.*;
import java.util.ArrayDeque;
import java.util.Locale;

/**
 * One connection that stays open while the touchpad is used: a command per line.
 * A request per movement would wait for the network every time; here the pointer only lags by the way there.
 */
public final class PadLink {
    private final Main app;
    private final Runnable onRevoked;
    private final ArrayDeque<Object> waiting = new ArrayDeque<>();      // a command, or a movement as float[]
    private volatile boolean open = true;

    public PadLink(Main app, int h, String grant, Runnable onRevoked) {
        this.app = app;
        this.onRevoked = onRevoked;
        Config.Computer computer = Config.get(app, h);
        new Thread(() -> write(computer, grant)).start();
    }

    public synchronized void send(String command) {
        waiting.add(command);
        notifyAll();
    }

    /** Movements that have not left yet are added up. */
    public synchronized void slide(float dx, float dy) {
        Object last = waiting.peekLast();
        if (last instanceof float[]) {
            ((float[]) last)[0] += dx;
            ((float[]) last)[1] += dy;
        } else waiting.add(new float[]{dx, dy});
        notifyAll();
    }

    public synchronized void close() {
        open = false;
        notifyAll();
    }

    /** The next line; an empty one now and then tells the computer the phone is still here. */
    private synchronized String next() throws InterruptedException {
        if (waiting.isEmpty() && open) wait(30_000);
        Object found = waiting.poll();
        if (found instanceof float[]) {
            float[] by = (float[]) found;
            return String.format(Locale.US, "rel %.1f %.1f", by[0], by[1]);
        }
        return found == null ? "" : (String) found;
    }

    private void write(Config.Computer computer, String grant) {
        try (Socket socket = new Socket()) {
            URL url = new URL(computer.url);
            socket.setTcpNoDelay(true);
            socket.connect(new InetSocketAddress(url.getHost(), url.getPort()), 3000);
            OutputStream out = socket.getOutputStream();
            out.write(("POST /pad-stream?g=" + grant + " HTTP/1.0\r\nAuthorization: Bearer " + computer.token
                + "\r\nX-Language: " + L.language() + "\r\n\r\n").getBytes("UTF-8"));
            new Thread(() -> listen(socket)).start();
            while (open || !waiting.isEmpty()) {
                out.write((next() + "\n").getBytes("UTF-8"));
                out.flush();
            }
        } catch (Exception e) {
            if (open) lost(Api.explain(e));
        }
    }

    /** The computer only answers when it ends the connection: the lock closed, or access was taken away. */
    private void listen(Socket socket) {
        try {
            BufferedReader in = new BufferedReader(new InputStreamReader(socket.getInputStream(), "UTF-8"));
            String status = in.readLine();
            if (open && status != null && !status.contains(" 200")) lost(L.t("control is closed, open the lock again"));
        } catch (IOException ignored) { }      // closed by this side
    }

    private void lost(String why) {
        close();
        app.runOnUiThread(() -> {
            app.say(why);
            onRevoked.run();
        });
    }
}
