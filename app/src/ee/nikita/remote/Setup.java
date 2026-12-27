package ee.nikita.remote;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.biometrics.BiometricManager.Authenticators;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.Collections;
import org.json.JSONObject;

/** Connecting a computer: its address and the code shown by the desktop app (typed or from a longarm:// link). */
public class Setup extends Activity {
    private Ui ui;
    private EditText address, code;
    private TextView note, network;
    private TextView networkButton;

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        ui = new Ui(this);
        LinearLayout l = ui.column();
        l.setGravity(Gravity.CENTER);
        l.setPadding(ui.dp(28), ui.dp(28), ui.dp(28), ui.dp(28));
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.logo);
        l.addView(logo, ui.lp(150, 103, 0, 0, 0, 0, 16));
        l.addView(ui.wordmark(), ui.lp(-1, 48, 0, 0, 0, 0, 24));
        TextView how = ui.text("Откройте longarm на компьютере, нажмите «Добавить телефон»: отсканируйте код или введите адрес и код вручную.", 14, Ui.MUTED);
        how.setGravity(Gravity.CENTER);
        l.addView(how, ui.lp(-1, -2, 0, 0, 0, 0, 18));
        network = ui.text("", 14, Ui.TEXT);
        network.setGravity(Gravity.CENTER);
        l.addView(network, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        networkButton = ui.button("", Ui.TILE, this::openTailscale);
        l.addView(networkButton, ui.lp(-1, -2, 0, 0, 0, 0, 14));
        l.addView(ui.button("Сканировать QR-код", Ui.PICKED,
            () -> startActivityForResult(new Intent(this, Scanner.class), 1)), ui.lp(-1, -2, 0, 0, 0, 0, 18));
        address = ui.field("Адрес, например 100.101.102.103");
        address.setSingleLine(true);
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        l.addView(address, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        code = ui.field("Код из 6 цифр");
        code.setSingleLine(true);
        code.setInputType(InputType.TYPE_CLASS_NUMBER);
        l.addView(code, ui.lp(-1, -2, 0, 0, 0, 0, 16));
        l.addView(ui.button("Подключить", Ui.TILE, this::connect), ui.lp(-1, -2, 0, 0, 0, 0, 12));
        note = ui.text("", 13, Ui.MUTED);
        note.setGravity(Gravity.CENTER);
        l.addView(note);
        ScrollView page = ui.scroll(l);
        page.setFillViewport(true);
        page.setBackgroundColor(Ui.BG);
        page.setFitsSystemWindows(true);
        setContentView(page);
        fill(getIntent());
    }

    private static final String TAILSCALE = "com.tailscale.ipn";

    /** Back from the store or from Tailscale: look again. */
    @Override protected void onResume() {
        super.onResume();
        checkNetwork();
    }

    private boolean installed() {
        try { getPackageManager().getPackageInfo(TAILSCALE, 0); return true; }
        catch (PackageManager.NameNotFoundException e) { return false; }
    }

    /** True when the phone has an address in a Tailscale network, that is, Tailscale is on. */
    private static boolean connected() {
        try {
            for (NetworkInterface face : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                for (InetAddress a : Collections.list(face.getInetAddresses())) {
                    if (a instanceof Inet4Address && privateAddress(a.getHostAddress())) return true;
                }
            }
        } catch (java.net.SocketException ignored) { }
        return false;
    }

    private void checkNetwork() {
        boolean have = installed(), on = have && connected();
        network.setText(!have ? "Сначала установите Tailscale: по этой бесплатной сети телефон достаёт до компьютера. Потом войдите в тот же аккаунт, что и на компьютере."
            : on ? "● Tailscale включён" : "Tailscale установлен, но не подключён. Откройте его и включите.");
        network.setTextColor(on ? Ui.GOOD : Ui.TEXT);
        networkButton.setText(!have ? "Установить из Google Play" : "Открыть Tailscale");
        networkButton.setVisibility(on ? View.GONE : View.VISIBLE);
    }

    private void openTailscale() {
        Intent app = getPackageManager().getLaunchIntentForPackage(TAILSCALE);
        if (app != null) { startActivity(app); return; }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + TAILSCALE)));
        } catch (ActivityNotFoundException e) {      // no store app: the same page in a browser
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=" + TAILSCALE)));
        }
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        fill(i);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (result == RESULT_OK && data != null) {
            fill(data);
            note.setText("Код прочитан: проверьте адрес и нажмите «Подключить»");
        }
    }

    /** A link only fills the fields: connecting always takes a press of the button. */
    private void fill(Intent i) {
        Uri link = i.getData();
        if (link == null) return;
        String a = link.getQueryParameter("a"), c = link.getQueryParameter("c");
        if (a != null) address.setText(a);
        if (c != null) code.setText(c);
    }

    /** Computers live in a Tailscale network only: 100.64.0.0/10 or a *.ts.net name. */
    private static boolean privateAddress(String a) {
        return a.matches("100\\.(6[4-9]|[7-9]\\d|1[01]\\d|12[0-7])\\.\\d{1,3}\\.\\d{1,3}") || a.matches("[a-z0-9.-]+\\.ts\\.net");
    }

    private void connect() {
        String a = address.getText().toString().trim(), c = code.getText().toString().trim();
        if (!privateAddress(a)) { note.setText("Нужен адрес компьютера в Tailscale (начинается с 100.)"); return; }
        if (c.length() != 6) { note.setText("Код состоит из 6 цифр"); return; }
        if (Config.count(this) == 0) { redeem(a, c); return; }
        // the phone already controls computers: a new one needs the owner
        new BiometricPrompt.Builder(this).setTitle("Добавить компьютер " + a)
            .setAllowedAuthenticators(Authenticators.BIOMETRIC_WEAK | Authenticators.DEVICE_CREDENTIAL).build()
            .authenticate(new CancellationSignal(), getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) { redeem(a, c); }
            });
    }

    private void redeem(String a, String c) {
        note.setText("Подключаю…");
        new Thread(() -> {
            try {
                HttpURLConnection u = (HttpURLConnection) new URL("http://" + a + ":8765/pair").openConnection();
                u.setConnectTimeout(4000);
                u.setReadTimeout(10000);
                u.setRequestMethod("POST");
                u.setDoOutput(true);
                u.getOutputStream().write(new JSONObject().put("code", c).toString().getBytes("UTF-8"));
                JSONObject reply = new JSONObject(new String(Api.read(u), "UTF-8"));
                Config.add(this, reply.getJSONArray("computers"));
                runOnUiThread(() -> {
                    startActivity(new Intent(this, Main.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
                    finish();
                });
            } catch (Exception e) {
                runOnUiThread(() -> note.setText(Api.explain(e)));
            }
        }).start();
    }
}
