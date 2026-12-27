package ee.nikita.remote.net;

import ee.nikita.remote.ui.L;

import android.content.Context;
import java.io.*;
import java.net.*;
import org.json.JSONObject;

/** Requests to the service on a computer (h is the index from Config). */
public final class Api {
    public static HttpURLConnection open(Context c, int h, String path, int readMs) throws IOException {
        Config.Computer computer = Config.get(c, h);
        HttpURLConnection u = (HttpURLConnection) new URL(computer.url + path).openConnection();
        u.setConnectTimeout(3000);
        u.setReadTimeout(readMs);
        u.setRequestProperty("Authorization", "Bearer " + computer.token);
        u.setRequestProperty("X-Language", L.language());
        return u;
    }

    public static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[1 << 16];
        for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
    }

    public static byte[] read(HttpURLConnection u) throws Exception {
        boolean ok = u.getResponseCode() == 200;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (InputStream in = ok ? u.getInputStream() : u.getErrorStream()) { copy(in, out); }
        if (!ok) throw new IOException(new JSONObject(out.toString("UTF-8")).optString("error", L.t("error")));
        return out.toByteArray();
    }

    /** GET when body is null, POST otherwise. */
    public static JSONObject json(Context c, int h, String path, JSONObject body, int readMs) throws Exception {
        HttpURLConnection u = open(c, h, path, readMs);
        if (body != null) {
            u.setRequestMethod("POST");
            u.setDoOutput(true);
            try (OutputStream o = u.getOutputStream()) { o.write(body.toString().getBytes("UTF-8")); }
        }
        return new JSONObject(new String(read(u), "UTF-8"));
    }

    public static String explain(Exception e) {
        return e instanceof ConnectException || e instanceof SocketTimeoutException
            ? L.t("No connection: check Tailscale and that the computer is on") : L.t("Error: {}", e.getMessage());
    }

    /** A status object saying "the PC shut the phone out", or null for any other failure. */
    public static JSONObject blockedState(Exception e) {
        String why = e.getMessage() == null ? "" : e.getMessage();
        boolean closed = why.contains(L.t("access is closed on this computer"));
        boolean removed = why.contains(L.t("this device is not in the network: connect it again"));
        if (!closed && !removed) return null;
        try { return new JSONObject().put("blocked", true).put("removed", removed); } catch (Exception x) { return null; }
    }

    private Api() { }
}
