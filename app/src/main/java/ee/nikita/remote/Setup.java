package ee.nikita.remote;

import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.Tailscale;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.app.Activity;
import android.content.Intent;
import android.hardware.biometrics.BiometricManager.Authenticators;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.CancellationSignal;
import android.provider.Settings;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.net.HttpURLConnection;
import java.net.URL;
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
        TextView how = ui.text(L.t("Open longarm on a computer and press “Add a device”: scan the code or type the address and the code."), 14, Ui.MUTED);
        how.setGravity(Gravity.CENTER);
        l.addView(how, ui.lp(-1, -2, 0, 0, 0, 0, 18));
        network = ui.text("", 14, Ui.TEXT);
        network.setGravity(Gravity.CENTER);
        l.addView(network, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        networkButton = ui.button("", Ui.TILE, () -> Tailscale.open(this));
        l.addView(networkButton, ui.lp(-1, -2, 0, 0, 0, 0, 14));
        l.addView(ui.button(L.t("Scan the QR code"), Ui.PICKED,
            () -> startActivityForResult(new Intent(this, Scanner.class), 1)), ui.lp(-1, -2, 0, 0, 0, 0, 18));
        address = ui.field(L.t("Address, for example 100.101.102.103"));
        address.setSingleLine(true);
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        l.addView(address, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        code = ui.field(L.t("6-digit code"));
        code.setSingleLine(true);
        code.setInputType(InputType.TYPE_CLASS_NUMBER);
        l.addView(code, ui.lp(-1, -2, 0, 0, 0, 0, 16));
        l.addView(ui.button(L.t("Connect"), Ui.TILE, this::connect), ui.lp(-1, -2, 0, 0, 0, 0, 12));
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

    /** Back from the store or from Tailscale: look again. */
    @Override protected void onResume() {
        super.onResume();
        checkNetwork();
    }

    private void checkNetwork() {
        boolean have = Tailscale.installed(this), on = have && Tailscale.on();
        network.setText(!have ? L.t("Install Tailscale first: the phone reaches the computer over this free network. Then sign in to the same account as on the computer.")
            : on ? L.t("● Tailscale is on") : L.t("Tailscale is off. longarm does not work without it: switch it on."));
        network.setTextColor(on ? Ui.GOOD : Ui.TEXT);
        networkButton.setText(!have ? L.t("Install from Google Play") : L.t("Open Tailscale"));
        networkButton.setVisibility(on ? View.GONE : View.VISIBLE);
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        fill(i);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (result == RESULT_OK && data != null) {
            fill(data);
            note.setText(L.t("Code read: check the address and press “Connect”"));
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
    private void connect() {
        String a = address.getText().toString().trim(), c = code.getText().toString().trim();
        if (!Tailscale.address(a)) { note.setText(L.t("The computer's Tailscale address is needed (starts with 100.)")); return; }
        if (c.length() != 6) { note.setText(L.t("The code has 6 digits")); return; }
        if (Config.count(this) == 0) { redeem(a, c); return; }
        // the phone already controls computers: a new one needs the owner
        new BiometricPrompt.Builder(this).setTitle(L.t("Connect through {}", a))
            .setAllowedAuthenticators(Authenticators.BIOMETRIC_WEAK | Authenticators.DEVICE_CREDENTIAL).build()
            .authenticate(new CancellationSignal(), getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) { redeem(a, c); }
            });
    }

    private String deviceName() {
        String name = Settings.Global.getString(getContentResolver(), "device_name");
        return name != null && !name.isEmpty() ? name : Build.MODEL;
    }

    private void redeem(String a, String c) {
        note.setText(L.t("Connecting…"));
        new Thread(() -> {
            try {
                HttpURLConnection u = (HttpURLConnection) new URL("http://" + a + ":8765/pair").openConnection();
                u.setRequestProperty("X-Language", L.language());
                u.setConnectTimeout(4000);
                u.setReadTimeout(10000);
                u.setRequestMethod("POST");
                u.setDoOutput(true);
                u.getOutputStream().write(new JSONObject().put("code", c).put("kind", "phone").put("name", deviceName()).toString().getBytes("UTF-8"));
                JSONObject reply = new JSONObject(new String(Api.read(u), "UTF-8"));
                Config.connect(this, reply.getJSONArray("computers"), reply.getDouble("version"));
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
