
package org.obstaclear.network;

import android.net.Network;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

public class Esp32StreamBridge {

    private static volatile boolean running = false;
    private static volatile boolean ready = false;

    private static volatile byte[] latestFrame;
    private static volatile String error = "";

    private static volatile HttpURLConnection connection;
    private static volatile InputStream inputStream;
    private static Thread streamThread;

    private static final int MAX_FRAME_BYTES = 1024 * 1024;
    private static final int CONNECT_TIMEOUT = 5000;
    private static final int READ_TIMEOUT = 10000;

    private Esp32StreamBridge() {
    }

    public static synchronized boolean start(
            Network network,
            String streamUrl
    ) {
        if (network == null) {
            error = "ESP32 Wi-Fi network is unavailable.";
            return false;
        }

        if (streamUrl == null
                || !(streamUrl.startsWith("http://")
                || streamUrl.startsWith("https://"))) {
            error = "Invalid video stream URL.";
            return false;
        }

        stop();

        running = true;
        ready = false;
        latestFrame = null;
        error = "";

        streamThread = new Thread(() -> {
            streamLoop(network, streamUrl);
        }, "Esp32-MJPEG-Stream");

        streamThread.setDaemon(true);
        streamThread.start();

        return true;
    }

    private static void streamLoop(
            Network network,
            String streamUrl
    ) {

        while (running) {

            try {
                URL url = new URL(streamUrl);

                connection = (HttpURLConnection)
                        network.openConnection(url);

                connection.setRequestMethod("GET");
                connection.setConnectTimeout(CONNECT_TIMEOUT);
                connection.setReadTimeout(READ_TIMEOUT);
                connection.setUseCaches(false);

                connection.setRequestProperty(
                        "Accept",
                        "multipart/x-mixed-replace,image/jpeg"
                );

                connection.connect();

                int responseCode = connection.getResponseCode();

                if (responseCode < 200 || responseCode >= 300) {
                    throw new Exception(
                            "Stream server returned HTTP "
                                    + responseCode
                    );
                }

                inputStream = connection.getInputStream();

                readJpegFrames(inputStream);

                if (running) {
                    error = "Video stream ended. Reconnecting.";
                }

            } catch (Exception e) {

                if (running) {
                    error = e.toString();
                }

            } finally {
                closeConnection();
            }

            if (running) {
                try {
                    Thread.sleep(1500);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }
    }

    private static void readJpegFrames(InputStream stream)
            throws Exception {

        ByteArrayOutputStream frame =
                new ByteArrayOutputStream();

        boolean inFrame = false;
        int previous = -1;

        while (running) {

            int value = stream.read();

            if (value == -1) {
                throw new Exception("Video stream closed.");
            }

            if (!inFrame) {

                if (previous == 0xFF && value == 0xD8) {
                    frame.reset();
                    frame.write(0xFF);
                    frame.write(0xD8);
                    inFrame = true;
                }

            } else {

                frame.write(value);

                if (frame.size() > MAX_FRAME_BYTES) {
                    frame.reset();
                    inFrame = false;
                    error = "Video frame exceeded maximum size.";
                } else if (previous == 0xFF && value == 0xD9) {

                    byte[] completedFrame = frame.toByteArray();

                    latestFrame = completedFrame;
                    ready = true;
                    error = "";

                    frame.reset();
                    inFrame = false;
                }
            }

            previous = value;
        }
    }

    public static byte[] getLatestFrame() {
        if (latestFrame == null) {
            return null;
        }

        return latestFrame.clone();
    }

    public static boolean isReady() {
        return ready && latestFrame != null;
    }

    public static boolean isRunning() {
        return running;
    }

    public static String getError() {
        return error;
    }

    private static void closeConnection() {

        try {
            if (inputStream != null) {
                inputStream.close();
            }
        } catch (Exception ignored) {
        }

        inputStream = null;

        if (connection != null) {
            connection.disconnect();
        }

        connection = null;
    }

    public static synchronized void stop() {

        running = false;
        ready = false;
        latestFrame = null;

        if (streamThread != null) {
            streamThread.interrupt();
            streamThread = null;
        }

        closeConnection();

        error = "";
    }
}
