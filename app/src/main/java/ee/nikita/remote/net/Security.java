package ee.nikita.remote.net;

import ee.nikita.remote.Main;

import android.app.KeyguardManager;
import android.hardware.biometrics.BiometricManager.Authenticators;
import android.hardware.biometrics.BiometricPrompt;
import android.os.CancellationSignal;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.*;
import org.json.JSONObject;

/** The fingerprint lock of the app and requests signed with a key that stays inside the phone. */
public final class Security {
    public interface Reply { public void take(JSONObject reply); }

    private static final String KEY = "pult-sign";
    private final Main app;
    private boolean prompting;
    private CancellationSignal showing;

    public Security(Main app) { this.app = app; }

    private BiometricPrompt prompt(String why, int strength) {
        return new BiometricPrompt.Builder(app).setTitle("longarm").setSubtitle(why)
            .setAllowedAuthenticators(strength | Authenticators.DEVICE_CREDENTIAL).build();
    }

    public void fingerprint(String why, Runnable ok) {
        if (!((KeyguardManager) app.getSystemService(Main.KEYGUARD_SERVICE)).isDeviceSecure()) { ok.run(); return; }
        // The system may drop a prompt without telling (seen right after connecting a computer). A prompt
        // that is really open takes the window focus, so with the focus here the old one is gone.
        if (prompting && !app.hasWindowFocus()) return;
        prompting = true;
        if (showing != null) showing.cancel();
        final CancellationSignal mine = showing = new CancellationSignal();
        prompt(why, Authenticators.BIOMETRIC_WEAK).authenticate(mine, app.getMainExecutor(),
            new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                    if (mine != showing) return;
                    prompting = false;
                    ok.run();
                }
                @Override public void onAuthenticationError(int code, CharSequence m) {
                    if (mine == showing) prompting = false;
                }
            });
    }

    /** Get a one time challenge from the computer, sign it after a fingerprint and send it to path. */
    public void signed(int h, String purpose, String why, String path, Reply done) {
        if (prompting) return;
        prompting = true;
        new Thread(() -> {
            try {
                JSONObject challenge = Api.json(app, h, "/challenge", null, 8000);
                Signature signature = signer();
                if (!challenge.getBoolean("enrolled")) Api.json(app, h, "/enroll", new JSONObject().put("key", publicKey()), 8000);
                String nonce = challenge.getString("nonce");
                String text = purpose + "|" + Config.get(app, h).id + "|" + nonce;
                app.runOnUiThread(() -> sign(h, why, signature, text, nonce, path, done));
            } catch (Exception e) {
                app.runOnUiThread(() -> { prompting = false; app.say(Api.explain(e)); });
            }
        }).start();
    }

    private void sign(int h, String why, Signature signature, String text, String nonce, String path, Reply done) {
        prompt(why, Authenticators.BIOMETRIC_STRONG).authenticate(new BiometricPrompt.CryptoObject(signature),
            new CancellationSignal(), app.getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                @Override public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                    prompting = false;
                    send(h, r.getCryptoObject().getSignature(), text, nonce, path, done);
                }
                @Override public void onAuthenticationError(int code, CharSequence m) { prompting = false; }
            });
    }

    private void send(int h, Signature ready, String text, String nonce, String path, Reply done) {
        new Thread(() -> {
            try {
                ready.update(text.getBytes("UTF-8"));
                String signature = Base64.encodeToString(ready.sign(), Base64.NO_WRAP);
                JSONObject reply = Api.json(app, h, path, new JSONObject().put("nonce", nonce).put("sig", signature), 10000);
                app.runOnUiThread(() -> done.take(reply));
            } catch (Exception e) {
                app.runOnUiThread(() -> app.say(Api.explain(e)));
            }
        }).start();
    }

    private static KeyStore keys() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        return store;
    }

    /** The private key never leaves the secure hardware and only signs right after authentication. */
    private static Signature signer() throws Exception {
        KeyStore store = keys();
        if (!store.containsAlias(KEY)) {
            KeyPairGenerator generator = KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore");
            generator.initialize(new KeyGenParameterSpec.Builder(KEY, KeyProperties.PURPOSE_SIGN)
                .setDigests(KeyProperties.DIGEST_SHA256)
                .setUserAuthenticationRequired(true)
                .setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG | KeyProperties.AUTH_DEVICE_CREDENTIAL)
                .build());
            generator.generateKeyPair();
        }
        Signature s = Signature.getInstance("SHA256withECDSA");
        s.initSign((PrivateKey) store.getKey(KEY, null));
        return s;
    }

    private static String publicKey() throws Exception {
        return Base64.encodeToString(keys().getCertificate(KEY).getPublicKey().getEncoded(), Base64.NO_WRAP);
    }
}
