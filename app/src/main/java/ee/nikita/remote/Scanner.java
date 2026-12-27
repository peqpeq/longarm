package ee.nikita.remote;

import ee.nikita.remote.ui.L;
import ee.nikita.remote.ui.Ui;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.ImageFormat;
import android.graphics.SurfaceTexture;
import android.hardware.camera2.*;
import android.hardware.camera2.params.OutputConfiguration;
import android.hardware.camera2.params.SessionConfiguration;
import android.media.Image;
import android.media.ImageReader;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.view.*;
import android.widget.*;
import com.google.zxing.BinaryBitmap;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;
import java.nio.ByteBuffer;
import java.util.Arrays;

/** The camera looking for the QR code of the desktop app. Returns its longarm:// link. */
public class Scanner extends Activity {
    private static final int WIDTH = 1280, HEIGHT = 720;      // every camera offers this size

    private Ui ui;
    private TextureView preview;
    private HandlerThread thread;
    private Handler handler;
    private CameraDevice camera;
    private ImageReader frames;
    private final QRCodeReader reader = new QRCodeReader();
    private volatile boolean found;

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        ui = new Ui(this);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Ui.BG);
        preview = new TextureView(this);
        // the sensor is landscape, the screen portrait: keep 9:16
        int width = getResources().getDisplayMetrics().widthPixels;
        root.addView(preview, new FrameLayout.LayoutParams(width, width * WIDTH / HEIGHT, Gravity.CENTER));
        View frame = new View(this);
        frame.setBackground(ui.shape(0, 24, Ui.ACCENT));
        root.addView(frame, new FrameLayout.LayoutParams(width * 3 / 4, width * 3 / 4, Gravity.CENTER));
        TextView hint = ui.text(L.t("Point at the code in “Add a device” on the computer"), 15, Ui.TEXT);
        hint.setGravity(Gravity.CENTER);
        hint.setBackground(ui.shape(Ui.PANEL, 18, 0));
        hint.setPadding(ui.dp(16), ui.dp(12), ui.dp(16), ui.dp(12));
        FrameLayout.LayoutParams bottom = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM);
        bottom.setMargins(ui.dp(20), 0, ui.dp(20), ui.dp(48));
        root.addView(hint, bottom);
        setContentView(root);
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, 1);
        }
    }

    @Override public void onRequestPermissionsResult(int request, String[] names, int[] results) {
        if (results.length > 0 && results[0] != PackageManager.PERMISSION_GRANTED) {
            Toast.makeText(this, L.t("The code cannot be read without the camera: type the address and code"), Toast.LENGTH_LONG).show();
            finish();
        }       // when granted, onResume starts the camera
    }

    @Override protected void onResume() {
        super.onResume();
        thread = new HandlerThread("scanner");
        thread.start();
        handler = new Handler(thread.getLooper());
        if (preview.isAvailable()) open();
        preview.setSurfaceTextureListener(new TextureView.SurfaceTextureListener() {
            @Override public void onSurfaceTextureAvailable(SurfaceTexture s, int w, int h) { open(); }
            @Override public void onSurfaceTextureSizeChanged(SurfaceTexture s, int w, int h) { }
            @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture s) { return true; }
            @Override public void onSurfaceTextureUpdated(SurfaceTexture s) { }
        });
    }

    @Override protected void onPause() {
        super.onPause();
        if (camera != null) camera.close();
        camera = null;
        thread.quitSafely();
        if (frames != null) frames.close();
        frames = null;
    }

    private void open() {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return;
        try {
            CameraManager manager = getSystemService(CameraManager.class);
            String back = null;
            for (String id : manager.getCameraIdList()) {
                Integer facing = manager.getCameraCharacteristics(id).get(CameraCharacteristics.LENS_FACING);
                if (facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) { back = id; break; }
            }
            if (back == null) throw new IllegalStateException(L.t("there is no rear camera"));
            frames = ImageReader.newInstance(WIDTH, HEIGHT, ImageFormat.YUV_420_888, 2);
            frames.setOnImageAvailableListener(this::look, handler);
            manager.openCamera(back, new CameraDevice.StateCallback() {
                @Override public void onOpened(CameraDevice device) { camera = device; start(); }
                @Override public void onDisconnected(CameraDevice device) { device.close(); }
                @Override public void onError(CameraDevice device, int error) { device.close(); fail(L.t("error {}", error)); }
            }, handler);
        } catch (Exception e) { fail(e.getMessage()); }
    }

    private void start() {
        try {
            SurfaceTexture texture = preview.getSurfaceTexture();
            texture.setDefaultBufferSize(WIDTH, HEIGHT);
            Surface screen = new Surface(texture), picture = frames.getSurface();
            CaptureRequest.Builder request = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
            request.addTarget(screen);
            request.addTarget(picture);
            request.set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE);
            camera.createCaptureSession(new SessionConfiguration(SessionConfiguration.SESSION_REGULAR,
                Arrays.asList(new OutputConfiguration(screen), new OutputConfiguration(picture)), handler::post,
                new CameraCaptureSession.StateCallback() {
                    @Override public void onConfigured(CameraCaptureSession session) {
                        try { session.setRepeatingRequest(request.build(), null, handler); }
                        catch (Exception e) { fail(e.getMessage()); }
                    }
                    @Override public void onConfigureFailed(CameraCaptureSession session) { fail(L.t("the camera could not be set up")); }
                }));
        } catch (Exception e) { fail(e.getMessage()); }
    }

    /** Look for a code in the brightness plane of one frame. */
    private void look(ImageReader source) {
        try (Image image = source.acquireLatestImage()) {
            if (image == null || found) return;
            Image.Plane plane = image.getPlanes()[0];
            ByteBuffer buffer = plane.getBuffer();
            int stride = plane.getRowStride();
            byte[] light = new byte[stride * image.getHeight()];
            buffer.get(light, 0, Math.min(buffer.remaining(), light.length));
            String text = reader.decode(new BinaryBitmap(new HybridBinarizer(new PlanarYUVLuminanceSource(
                light, stride, image.getHeight(), 0, 0, image.getWidth(), image.getHeight(), false)))).getText();
            if (!text.startsWith("longarm://pair?")) return;
            found = true;
            runOnUiThread(() -> {
                setResult(RESULT_OK, new Intent().setData(android.net.Uri.parse(text)));
                finish();
            });
        } catch (Exception ignored) {      // no code in this frame
            reader.reset();
        }
    }

    private void fail(String why) {
        runOnUiThread(() -> {
            Toast.makeText(this, L.t("The camera is unavailable: {}", why), Toast.LENGTH_LONG).show();
            finish();
        });
    }
}
