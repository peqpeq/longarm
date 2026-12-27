package ee.nikita.remote;

import ee.nikita.remote.net.Api;
import ee.nikita.remote.net.Config;
import ee.nikita.remote.net.Security;
import ee.nikita.remote.net.Tailscale;
import ee.nikita.remote.net.Wake;
import ee.nikita.remote.pages.ChatPage;
import ee.nikita.remote.pages.ExchangePage;
import ee.nikita.remote.pages.Page;
import ee.nikita.remote.pages.RemotePage;
import ee.nikita.remote.pages.ScreenPage;
import ee.nikita.remote.pages.SettingsScreen;
import ee.nikita.remote.pages.WindowsPage;
import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.app.Activity;
import android.content.*;
import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.speech.RecognizerIntent;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import org.json.JSONObject;

/** The shell: computer switcher, tabs, app lock and the state shared by the pages. */
public class Main extends Activity {
    public static final int CHAT = 0, REMOTE = 1, SCREEN = 2, WINDOWS = 3, EXCHANGE = 4;
    public static final int HEAR = 2, PICK_FILES = 1, PICK_IMAGE = 3;
    private static final String[] PAGES = {"Chat", "Remote", "Screen", "Windows", "Share"};
    private static final int[] PAGE_ICONS = {R.drawable.ic_chat, R.drawable.ic_remote, R.drawable.ic_screen,
        R.drawable.ic_grid, R.drawable.ic_swap};

    public interface Job { public void run(int h) throws Exception; }

    public Ui ui;
    public Security security;
    public ChatPage chat;
    public RemotePage remote;
    public ScreenPage screen;
    public WindowsPage windows;
    public ExchangePage exchange;

    public int host, page;
    public boolean resumed, locked = true, dragging;
    public boolean[] isLocked, monitorsOn;      // one per computer

    private Page[] pages;
    private final LinearLayout[] tabs = new LinearLayout[PAGES.length];
    private LinearLayout[] hosts;
    private TextView[] hostState, dots;
    private LinearLayout root;
    private View switcher, nav, lockView, offline;
    private long leftAt;
    private Runnable pending;
    private boolean askOnFocus;
    private final Runnable tick = this::tick;

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        ui = new Ui(this);
        security = new Security(this);
        int count = Config.count(this);
        if (count == 0) {                 // nothing connected yet
            startActivity(new Intent(this, Setup.class));
            finish();
            return;
        }
        isLocked = new boolean[count];
        monitorsOn = new boolean[count];
        java.util.Arrays.fill(monitorsOn, true);
        hosts = new LinearLayout[count];
        hostState = new TextView[count];
        dots = new TextView[count];
        if (android.os.Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false);
        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(Ui.BG);
        FrameLayout safe = new FrameLayout(this);
        frame.addView(safe);
        // insets for system bars and the keyboard are applied by hand: that also works in full screen
        getWindow().setDecorFitsSystemWindows(false);
        safe.setOnApplyWindowInsetsListener((v, insets) -> {
            android.graphics.Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
            v.setPadding(i.left, i.top, i.right, i.bottom);
            return insets;
        });
        root = ui.column();
        root.setPadding(ui.dp(12), ui.dp(8), ui.dp(12), ui.dp(8));
        safe.addView(root);

        switcher = header();
        root.addView(switcher, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        offline = offlineNotice();
        root.addView(offline, ui.lp(-1, -2, 0, 0, 0, 0, 10));

        pages = new Page[]{chat = new ChatPage(this), remote = new RemotePage(this), screen = new ScreenPage(this),
            windows = new WindowsPage(this), exchange = new ExchangePage(this)};
        FrameLayout body = new FrameLayout(this);
        for (Page p : pages) body.addView(p.view());
        root.addView(body, ui.lp(-1, 0, 1, 0, 0, 0, 0));

        nav = tabBar();
        root.addView(nav, ui.lp(-1, -2, 0, 0, 8, 0, 0));

        lockView = lockScreen();
        frame.addView(lockView);

        setContentView(frame);
        selectHost(getIntent().getIntExtra("host", 0));
        show(CHAT);
        handle(getIntent());
    }

    /** Brand line and the computer switcher; both are hidden in full screen. */
    private View header() {
        LinearLayout header = ui.column();
        LinearLayout brand = ui.line();
        brand.setGravity(Gravity.CENTER);
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.logo);
        brand.addView(logo, ui.lp(30, 21, 0, 0, 0, 8, 0));
        brand.addView(ui.wordmark(), ui.lp(75, 20, 0, 0, 0, 0, 0));
        FrameLayout top = new FrameLayout(this);
        top.addView(brand, new FrameLayout.LayoutParams(-1, -2, Gravity.CENTER));
        TextView settings = ui.text("⚙", 20, Ui.MUTED);
        settings.setContentDescription(L.t("Settings"));
        settings.setPadding(ui.dp(12), 0, ui.dp(8), 0);
        settings.setOnClickListener(x -> SettingsScreen.open(this));
        top.addView(settings, new FrameLayout.LayoutParams(-2, -2, Gravity.END | Gravity.CENTER_VERTICAL));
        header.addView(top, ui.lp(-1, -2, 0, 0, 0, 0, 8));
        header.addView(hostSwitcher());
        return header;
    }

    /** Shown while Tailscale is off: nothing can be reached without it. */
    private View offlineNotice() {
        LinearLayout notice = ui.column();
        notice.setBackground(ui.shape(Ui.TILE, 20, 0xFFFF5A67));
        notice.setPadding(ui.dp(14), ui.dp(12), ui.dp(14), ui.dp(12));
        TextView why = ui.text(L.t("Tailscale is off. The computers cannot be seen without it: switch it on."), 14, Ui.TEXT);
        why.setGravity(Gravity.CENTER);
        notice.addView(why, ui.lp(-1, -2, 0, 0, 0, 0, 10));
        notice.addView(ui.button(L.t("Switch Tailscale on"), Ui.PICKED, () -> Tailscale.open(this)), ui.lp(-1, -2, 0, 0, 0, 0, 0));
        notice.setVisibility(View.GONE);
        return notice;
    }

    private View hostSwitcher() {
        LinearLayout bar = ui.line();
        bar.setPadding(ui.dp(4), 0, ui.dp(4), 0);
        for (int i = 0; i < hosts.length; i++) {
            final int n = i;
            LinearLayout card = ui.line();
            card.setPadding(ui.dp(16), ui.dp(7), ui.dp(10), ui.dp(7));
            LinearLayout names = ui.column();
            LinearLayout top = ui.line();
            top.addView(ui.font(ui.text(Config.name(this, i), 15, Ui.TEXT), 600));
            dots[i] = ui.text("●", 9, 0xFF5C5870);
            top.addView(dots[i], ui.lp(-2, -2, 0, 6, 0, 0, 0));
            names.addView(top);
            hostState[i] = ui.text("…", 11, Ui.MUTED);
            hostState[i].setSingleLine(true);
            names.addView(hostState[i]);
            card.addView(names, ui.lp(0, -2, 1, 0, 0, 0, 0));
            card.setOnClickListener(x -> selectHost(n));
            hosts[i] = card;
            // one or two computers share the width, more of them scroll sideways
            bar.addView(card, hosts.length <= 2 ? ui.lp(0, -2, 1, 0, 0, 0, 0) : ui.lp(150, -2, 0, 0, 0, 6, 0));
        }
        if (hosts.length <= 2) return bar;
        HorizontalScrollView strip = new HorizontalScrollView(this);
        strip.setHorizontalScrollBarEnabled(false);
        strip.addView(bar);
        return strip;
    }

    private View tabBar() {
        LinearLayout bar = ui.line();
        for (int i = 0; i < PAGES.length; i++) {
            final int n = i;
            LinearLayout tab = ui.column();
            tab.setGravity(Gravity.CENTER);
            tab.setPadding(0, ui.dp(7), 0, ui.dp(6));
            LinearLayout.LayoutParams pill = ui.lp(56, 30, 0, 0, 0, 0, 2);
            pill.gravity = Gravity.CENTER_HORIZONTAL;
            tab.addView(ui.image(PAGE_ICONS[i]), pill);
            TextView label = ui.text(L.t(PAGES[i]), 11, Ui.TEXT);
            label.setGravity(Gravity.CENTER);
            tab.addView(label);
            tab.setOnClickListener(x -> show(n));
            tabs[i] = tab;
            bar.addView(tab, ui.lp(0, -2, 1, 0, 0, 0, 0));
        }
        return bar;
    }

    private View lockScreen() {
        LinearLayout lock = ui.column();
        lock.setBackgroundColor(Ui.BG);
        lock.setGravity(Gravity.CENTER);
        lock.setClickable(true);
        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.logo);
        lock.addView(logo, ui.lp(220, 151, 0, 0, 0, 0, 20));
        lock.addView(ui.wordmark(), ui.lp(-1, 62, 0, 0, 0, 0, 10));
        TextView tagline = ui.text("Your PC. Within reach.", 15, Ui.TEXT);
        tagline.setGravity(Gravity.CENTER);
        lock.addView(tagline, ui.lp(-1, -2, 0, 0, 0, 0, 48));
        lock.addView(ui.button(L.t("Unlock"), Ui.PICKED, this::authenticate), ui.lp(220, -2, 0, 0, 0, 0, 0));
        return lock;
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        handle(i);
    }

    /** Requests from outside (widget, "Share"); they wait until the app is unlocked. */
    private void handle(Intent i) {
        Runnable r = null;
        if (i.hasExtra("unlock")) r = () -> { selectHost(i.getIntExtra("host", 0)); show(REMOTE); confirm(host, "/unlock"); };
        else if (i.hasExtra("chat")) r = () -> { show(CHAT); chat.focus(); };
        else if (i.hasExtra("voice")) r = () -> { show(CHAT); listen(); };
        else if (i.hasExtra("host")) r = () -> { selectHost(i.getIntExtra("host", 0)); show(REMOTE); };
        else if (Intent.ACTION_SEND.equals(i.getAction())) r = () -> share(i);
        if (r == null) return;
        if (locked) pending = r; else r.run();
    }

    /** "Share" from another app: ask which computer gets it. */
    private void share(Intent i) {
        Uri uri = i.getParcelableExtra(Intent.EXTRA_STREAM);
        String text = i.getStringExtra(Intent.EXTRA_TEXT);
        java.util.regex.Matcher link = java.util.regex.Pattern.compile("https?://\\S+").matcher(text == null ? "" : text);
        if (uri == null && link.find()) {       // a link goes straight to the big screen
            String address = link.group();
            where(L.t("Where to open?"), h -> openThere(h, address));
        } else where(L.t("Where to send?"), h -> sendShared(h, uri, text));
    }

    private void where(String question, java.util.function.IntConsumer then) {
        if (hosts.length == 1) { then.accept(0); return; }
        String[] names = new String[hosts.length];
        for (int h = 0; h < names.length; h++) names[h] = Config.name(this, h);
        ui.choose(question, names, then);
    }

    /** Videos play full screen, other links open in the browser. */
    private void openThere(int h, String address) {
        selectHost(h);
        show(REMOTE);
        boolean video = address.matches("https?://(www\\.|m\\.)?(youtube\\.com/(watch|shorts|live)|youtu\\.be/|twitch\\.tv/).*");
        go(n -> {
            JSONObject s = Api.json(this, n, "/act", new JSONObject().put("action", video ? "play" : "open_url")
                .put("arg", address), 70000);
            runOnUiThread(() -> {
                say(s.optBoolean("locked") ? L.t("Sent, but the computer is locked") : L.t("Opened on «{}»", Config.name(this, n)));
                apply(n, s);
            });
        });
    }

    public void scene(String name) {
        go(h -> {
            JSONObject s = Api.json(this, h, "/scene", new JSONObject().put("name", name), 60000);
            runOnUiThread(() -> apply(h, s));
        });
    }

    private void sendShared(int h, Uri uri, String text) {
        selectHost(h);
        show(EXCHANGE);
        exchange.receiveShared(uri, text);
    }

    public void show(int n) {
        page = n;
        for (int i = 0; i < pages.length; i++) {
            pages[i].view().setVisibility(i == n ? View.VISIBLE : View.GONE);
            ((ViewGroup) tabs[i]).getChildAt(0).setBackground(i == n ? ui.shape(Ui.PICKED, 15, 0) : null);
            tabs[i].setAlpha(i == n ? 1f : 0.55f);
        }
        screen.updateLive();
        pages[n].onShow();
    }

    public void selectHost(int h) {
        host = h >= 0 && h < hosts.length ? h : 0;
        for (int i = 0; i < hosts.length; i++) hosts[i].setBackground(i == host ? ui.shape(Ui.TILE, 24, Ui.ACCENT) : null);
        for (Page p : pages) p.onHostChanged();
        refresh();
        pages[page].onShow();
    }

    public void setFullscreen(boolean on) {
        switcher.setVisibility(on ? View.GONE : View.VISIBLE);
        offline.setVisibility(on || Tailscale.on() ? View.GONE : View.VISIBLE);
        nav.setVisibility(on ? View.GONE : View.VISIBLE);
        int side = on ? 0 : ui.dp(12), edge = on ? 0 : ui.dp(8);
        root.setPadding(side, edge, side, edge);
        setRequestedOrientation(on ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE : ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        WindowInsetsController c = getWindow().getInsetsController();
        c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        if (on) c.hide(WindowInsets.Type.systemBars()); else c.show(WindowInsets.Type.systemBars());
    }

    @Override public void onBackPressed() {
        if (screen.isFull()) screen.setFull(false); else super.onBackPressed();
    }

    // ---------- app lock ----------

    @Override protected void onStart() {
        super.onStart();
        if (leftAt > 0 && SystemClock.elapsedRealtime() - leftAt > 30_000) locked = true;
    }

    @Override protected void onStop() {
        super.onStop();
        leftAt = SystemClock.elapsedRealtime();
    }

    @Override protected void onResume() {
        super.onResume();
        Finder.start(this);
        resumed = true;
        // the computers are only visible over Tailscale: ask it to connect (no-op when already connected)
        Tailscale.connect(this);
        lockView.setVisibility(locked ? View.VISIBLE : View.GONE);
        // a fingerprint request made before the window has focus gets dropped by the system, and on some
        // phones it then blocks every later one until a reboot
        askOnFocus = locked;
        if (locked && hasWindowFocus()) askFingerprint();
        lockView.removeCallbacks(tick);
        lockView.post(tick);
        screen.updateLive();
    }

    @Override protected void onPause() {
        super.onPause();
        resumed = false;
        lockView.removeCallbacks(tick);
        screen.updateLive();
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && askOnFocus) askFingerprint();
    }

    private void askFingerprint() {
        askOnFocus = false;      // once per resume: closing the prompt gives the focus back
        authenticate();
    }

    private void authenticate() { security.fingerprint(L.t("Fingerprint or the phone's password"), this::unlockApp); }

    private void unlockApp() {
        locked = false;
        leftAt = 0;
        lockView.setVisibility(View.GONE);
        Runnable r = pending;
        pending = null;
        if (r != null) r.run();
        refresh();
        updateNetwork();
        screen.updateLive();
        chat.load();
    }

    /** Computers may have joined or left the network since last time. */
    private void updateNetwork() {
        new Thread(() -> {
            for (int h = 0; h < hosts.length; h++) {
                try {
                    JSONObject network = Api.json(this, h, "/network", null, 4000);
                    if (Config.update(this, network.getJSONArray("computers"), network.getDouble("version"))) {
                        runOnUiThread(this::recreate);
                    }
                    return;
                } catch (Exception ignored) { }      // asleep: ask the next one
            }
        }).start();
    }

    private void tick() {
        refresh();
        lockView.postDelayed(tick, 4000);
    }

    // ---------- talking to the computers ----------

    public void say(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }

    /** Run a network job for the selected computer in the background; failures become a toast. */
    public void go(Job job) {
        final int h = host;
        new Thread(() -> {
            try { job.run(h); }
            catch (Exception e) { runOnUiThread(() -> say(Api.explain(e))); }
        }).start();
    }

    public void command(String path) {
        go(h -> {
            JSONObject s = Api.json(this, h, path, new JSONObject(), 20000);
            runOnUiThread(() -> apply(h, s));
        });
    }

    public void setLevel(String action, int value) {
        go(h -> {
            JSONObject s = Api.json(this, h, "/act", new JSONObject().put("action", action).put("arg", value), 5000);
            runOnUiThread(() -> apply(h, s));
        });
    }

    public void toggleLock() {
        if (isLocked[host]) confirm(host, "/unlock"); else command("/lock");
    }

    public void toggleMonitors() { command(monitorsOn[host] ? "/monitors-off" : "/monitors-on"); }

    /** Actions that need a yes (or a fingerprint, for unlocking). */
    /** Shut computer h down later: asked first, like shutting down at once. */
    public void offTimer(int h, int minutes) {
        ui.ask(L.t("Shut down «{}» in {} min?", Config.name(this, h), minutes), new String[]{L.t("Cancel"), L.t("Shut down")},
            0xFF8E2F45, null, () -> offIn(h, minutes));
    }

    /** 0 minutes takes the timer back. */
    public void offIn(int h, int minutes) {
        new Thread(() -> {
            try {
                JSONObject s = Api.json(this, h, "/off-in", new JSONObject().put("minutes", minutes), 8000);
                runOnUiThread(() -> apply(h, s));
            } catch (Exception e) { runOnUiThread(() -> say(Api.explain(e))); }
        }).start();
    }

    public void confirm(int h, String path) {
        if (path.startsWith("/off-in:")) {
            offTimer(h, Integer.parseInt(path.substring(path.indexOf(':') + 1)));
            return;
        }
        String where = "«" + Config.name(this, h) + "»";
        if (path.equals("/unlock")) {
            security.signed(h, "unlock", L.t("Unlock {}", where), "/unlock", s -> apply(h, s));
            return;
        }
        Runnable run = () -> new Thread(() -> {
            try {
                JSONObject s = Api.json(this, h, path, new JSONObject(), 8000);
                String left = path.equals("/sleep") ? L.t("asleep") : path.equals("/poweroff") ? L.t("powered off")
                    : path.equals("/reboot") ? L.t("rebooting") : "";
                getSharedPreferences("s", 0).edit().putString("left-" + Config.get(this, h).id, left).apply();
                if (left.isEmpty()) runOnUiThread(() -> apply(h, s));
            } catch (Exception e) { runOnUiThread(() -> say(Api.explain(e))); }
        }).start();
        String what = path.equals("/sleep") ? L.t("Sleep") : path.equals("/reboot") ? L.t("Reboot") : L.t("Shut down");
        ui.ask(what + " " + where + "?", new String[]{L.t("Cancel"), what},
            path.equals("/poweroff") ? 0xFF8E2F45 : Ui.ACCENT, null, run);
    }

    /** Both computers: the online dots on top and the pages for the selected one. */
    public void refresh() {
        if (locked) return;
        offline.setVisibility(screen.isFull() || Tailscale.on() ? View.GONE : View.VISIBLE);
        for (int i = 0; i < hosts.length; i++) {
            final int h = i;
            new Thread(() -> {
                JSONObject s;
                try { s = Api.json(this, h, "/status", null, 4000); }
                catch (Exception e) { s = Api.blockedState(e); }
                final JSONObject r = s;
                runOnUiThread(() -> apply(h, r));
            }).start();
        }
    }

    public void apply(int h, JSONObject s) {
        SharedPreferences p = getSharedPreferences("s", 0);
        boolean blocked = s != null && s.optBoolean("blocked");
        boolean removed = blocked && s.optBoolean("removed");
        Remote.render(this, h, s);
        if (blocked) s = null;
        dots[h].setTextColor(s != null ? Ui.GOOD : blocked ? 0xFFFF5A67 : 0xFF5C5870);
        String about;
        if (s == null) {
            String left = p.getString("left-" + Config.get(this, h).id, "");
            about = removed ? L.t("connect again") : blocked ? L.t("access closed") : left.isEmpty() ? L.t("offline") : left;
        } else {
            if (p.contains("left-" + Config.get(this, h).id)) p.edit().remove("left-" + Config.get(this, h).id).apply();
            isLocked[h] = s.optBoolean("locked");
            monitorsOn[h] = s.optBoolean("monitors", true);
            Wake.remember(this, h, s);
            about = isLocked[h] ? L.t("locked") : !monitorsOn[h] ? L.t("screens off")
                : L.t("CPU {}% · RAM {}%", s.optInt("cpu"), s.optInt("mem"));
        }
        hostState[h].setText(about);
        if (s != null && h == 0) chat.showUsage(s.optJSONObject("usage"));
        if (h != host) return;
        for (Page page : pages) page.onStatus(h, s, blocked, about);
    }

    // ---------- voice and files ----------

    public void listen() {
        try {
            startActivityForResult(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, L.locale()), HEAR);
        } catch (ActivityNotFoundException e) {
            say(L.t("The phone has no speech recognition"));
        }
    }

    public void hideKeyboard(View from) {
        ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(from.getWindowToken(), 0);
    }

    public void showKeyboard(View field, int delay) {
        field.requestFocus();
        field.postDelayed(() -> ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(field, 0), delay);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (result != RESULT_OK || data == null) return;
        if (request == HEAR) {
            java.util.ArrayList<String> heard = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if (heard == null || heard.isEmpty()) return;
            if (page == SCREEN) screen.dictated(heard.get(0)); else chat.dictated(heard.get(0));
        } else if (request == PICK_IMAGE) {
            exchange.sendImage(data.getData());
        } else if (data.getClipData() != null) {
            for (int i = 0; i < data.getClipData().getItemCount(); i++) exchange.upload(data.getClipData().getItemAt(i).getUri());
        } else {
            exchange.upload(data.getData());
        }
    }
}
