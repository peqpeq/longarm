package ee.nikita.remote.net;

import ee.nikita.remote.Main;
import ee.nikita.remote.ui.L;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import java.io.IOException;
import java.net.*;
import org.json.JSONObject;

/** Wake-on-LAN: straight from the phone's Wi-Fi and through the other computer if it is on. */
public final class Wake {
    public static void send(Main app, int h) {
        new Thread(() -> {
            boolean sent = broadcast(app, h);
            for (int other = 0; other < Config.count(app); other++) {
                if (other == h) continue;
                try {
                    Api.json(app, other, "/wake", new JSONObject().put("host", Config.get(app, h).id), 5000);
                    sent = true;
                } catch (Exception ignored) { }
            }
            final boolean done = sent;
            app.runOnUiThread(() -> app.say(done ? L.t("Signal sent, wait half a minute")
                : L.t("It did not work: switch on Wi-Fi at home, the signal does not travel over mobile data")));
        }).start();
    }

    /** Remember the network card a computer reports, so it can be woken once it stops answering. */
    public static void remember(Context c, int h, JSONObject status) {
        JSONObject wake = status.optJSONObject("wake");
        if (wake != null) c.getSharedPreferences("s", 0).edit().putString("wake-" + Config.get(c, h).id, wake.toString()).apply();
    }

    private static boolean broadcast(Context c, int h) {
        final String mac, subnet;
        try {
            JSONObject wake = new JSONObject(c.getSharedPreferences("s", 0).getString("wake-" + Config.get(c, h).id, ""));
            mac = wake.getString("mac");
            subnet = wake.getString("broadcast");
        } catch (Exception never) {
            return false;        // this computer has never been seen
        }
        ConnectivityManager manager = c.getSystemService(ConnectivityManager.class);
        for (Network network : manager.getAllNetworks()) {
            NetworkCapabilities can = manager.getNetworkCapabilities(network);
            if (can == null || !can.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
                    || can.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) continue;
            try (DatagramSocket socket = new DatagramSocket()) {
                try { network.bindSocket(socket); } catch (IOException ignored) { }
                byte[] packet = magicPacket(mac);
                socket.setBroadcast(true);
                boolean sent = false;
                for (String to : new String[]{subnet, "255.255.255.255"})
                    try {
                        socket.send(new DatagramPacket(packet, packet.length, InetAddress.getByName(to), 9));
                        sent = true;
                    } catch (IOException ignored) { }
                return sent;
            } catch (IOException ignored) { }
        }
        return false;
    }

    private static byte[] magicPacket(String address) {
        String[] mac = address.split(":");
        byte[] packet = new byte[6 + 16 * 6];
        for (int i = 0; i < packet.length; i++) packet[i] = i < 6 ? (byte) 0xFF : (byte) Integer.parseInt(mac[i % 6], 16);
        return packet;
    }
}
