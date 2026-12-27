package ee.nikita.remote.net;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.SocketException;
import java.util.Collections;

/** The private network the computers are reached through: is it there, is it on, how to get it. */
public final class Tailscale {
    private static final String APP = "com.tailscale.ipn";

    private Tailscale() { }

    public static boolean installed(Context c) {
        try { c.getPackageManager().getPackageInfo(APP, 0); return true; }
        catch (PackageManager.NameNotFoundException e) { return false; }
    }

    public static boolean address(String a) {
        return a.matches("100\\.(6[4-9]|[7-9]\\d|1[01]\\d|12[0-7])\\.\\d{1,3}\\.\\d{1,3}") || a.matches("[a-z0-9.-]+\\.ts\\.net");
    }

    /** On when a VPN interface has a Tailscale address (mobile networks may use the same range elsewhere). */
    public static boolean on() {
        try {
            for (NetworkInterface face : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!face.getName().startsWith("tun")) continue;
                for (InetAddress a : Collections.list(face.getInetAddresses())) {
                    if (a instanceof Inet4Address && address(a.getHostAddress())) return true;
                }
            }
        } catch (SocketException ignored) { }
        return false;
    }

    /** Ask the app to connect; does nothing when it is already connected or signed out. */
    public static void connect(Context c) {
        c.sendBroadcast(new Intent(APP + ".CONNECT_VPN").setClassName(APP, APP + ".IPNReceiver")
            .addFlags(Intent.FLAG_INCLUDE_STOPPED_PACKAGES));
    }

    /** Open the app, or its page in the store when it is not installed. */
    public static void open(Context c) {
        Intent app = c.getPackageManager().getLaunchIntentForPackage(APP);
        if (app != null) { c.startActivity(app); return; }
        try {
            c.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + APP)));
        } catch (ActivityNotFoundException e) {      // no store app: the same page in a browser
            c.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=" + APP)));
        }
    }
}
