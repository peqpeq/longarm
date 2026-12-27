package ee.nikita.remote.net;

import ee.nikita.remote.Main;
import ee.nikita.remote.ui.L;

import android.media.*;
import android.os.SystemClock;
import android.view.Surface;
import android.view.TextureView;
import java.io.*;
import java.net.HttpURLConnection;
import java.nio.ByteBuffer;
import org.json.JSONObject;

/** Reads the H.264 and AAC stream of one computer and feeds the decoders until it stops being wanted. */
public final class VideoStream {
    public interface Viewer {
        public boolean wanted();
        public boolean sound();
        public void firstFrame();
    }

    private final Main app;
    private final TextureView target;
    private final Viewer viewer;
    private MediaCodec video, audio;
    private AudioTrack speaker;

    public VideoStream(Main app, TextureView target, Viewer viewer) {
        this.app = app;
        this.target = target;
        this.viewer = viewer;
    }

    /** Blocks the calling thread while the stream plays. */
    public void play(int h, String query) throws Exception {
        HttpURLConnection u = Api.open(app, h, "/video?" + query, 15000);
        Surface surface = null;
        Thread renderer = null;
        final boolean[] running = {true};
        try {
            if (u.getResponseCode() != 200) Api.read(u);
            DataInputStream in = new DataInputStream(new BufferedInputStream(u.getInputStream(), 1 << 16));
            if (in.readInt() != 0x48323634) throw new IOException(L.t("stream:") + " " + L.t("unexpected answer"));
            int width = in.readUnsignedShort(), height = in.readUnsignedShort();
            if (viewer.sound()) Api.json(app, h, "/video-ctl", new JSONObject().put("sound", 1), 5000);
            while (!target.isAvailable() && viewer.wanted()) SystemClock.sleep(30);
            if (!viewer.wanted()) return;
            surface = new Surface(target.getSurfaceTexture());
            video = videoDecoder(width, height, surface);
            renderer = renderer(video, running);
            renderer.start();
            feed(in);
        } finally {
            running[0] = false;
            if (audio != null) audio.release();
            if (speaker != null) speaker.release();
            if (renderer != null) renderer.join();
            if (video != null) video.release();
            if (surface != null) surface.release();
            u.disconnect();
        }
    }

    /** Frames are length prefixed; the high bit of the length marks sound. */
    private void feed(DataInputStream in) throws IOException {
        byte[] frame = new byte[1 << 16];
        boolean shown = false;
        while (viewer.wanted()) {
            int length = in.readInt();
            boolean isAudio = length < 0;
            length &= 0x7FFFFFFF;
            if (length <= 0 || length > 2 << 20) throw new IOException(L.t("stream:") + " " + L.t("broken data"));
            if (frame.length < length) frame = new byte[length];
            in.readFully(frame, 0, length);
            if (isAudio) {
                if (viewer.sound()) hear(frame, length);
                continue;
            }
            int i;
            while ((i = video.dequeueInputBuffer(100_000)) < 0 && viewer.wanted()) { }
            if (i < 0) break;
            video.getInputBuffer(i).put(frame, 0, length);
            video.queueInputBuffer(i, 0, length, System.nanoTime() / 1000, 0);
            if (!shown) {
                shown = true;
                viewer.firstFrame();
            }
        }
    }

    private static MediaCodec videoDecoder(int width, int height, Surface surface) throws IOException {
        MediaFormat format = MediaFormat.createVideoFormat("video/avc", width, height);
        format.setInteger(MediaFormat.KEY_LOW_LATENCY, 1);
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 2 << 20);
        MediaCodec codec = MediaCodec.createDecoderByType("video/avc");
        codec.configure(format, surface, null, 0);
        codec.start();
        return codec;
    }

    private static Thread renderer(MediaCodec decoder, boolean[] running) {
        return new Thread(() -> {
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            try {
                while (running[0]) {
                    int i = decoder.dequeueOutputBuffer(info, 10_000);
                    if (i >= 0) decoder.releaseOutputBuffer(i, true);
                }
            } catch (IllegalStateException ignored) { }
        });
    }

    private void openSound() throws IOException {
        MediaFormat format = MediaFormat.createAudioFormat("audio/mp4a-latm", 48000, 2);
        format.setInteger(MediaFormat.KEY_IS_ADTS, 1);
        format.setByteBuffer("csd-0", ByteBuffer.wrap(new byte[]{0x11, (byte) 0x90}));
        audio = MediaCodec.createDecoderByType("audio/mp4a-latm");
        audio.configure(format, null, null, 0);
        audio.start();
        speaker = new AudioTrack.Builder()
            .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build())
            .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(48000)
                .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build())
            .setBufferSizeInBytes(48000)
            .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY)
            .build();
        speaker.play();
    }

    /** Decode one AAC frame and play what is ready; a full speaker buffer drops data to avoid lag. */
    private void hear(byte[] data, int length) throws IOException {
        if (audio == null) openSound();
        int i = audio.dequeueInputBuffer(20_000);
        if (i >= 0) {
            audio.getInputBuffer(i).put(data, 0, length);
            audio.queueInputBuffer(i, 0, length, System.nanoTime() / 1000, 0);
        }
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        for (int o; (o = audio.dequeueOutputBuffer(info, 0)) != MediaCodec.INFO_TRY_AGAIN_LATER; ) {
            if (o < 0) continue;
            speaker.write(audio.getOutputBuffer(o), info.size, AudioTrack.WRITE_NON_BLOCKING);
            audio.releaseOutputBuffer(o, false);
        }
    }
}
