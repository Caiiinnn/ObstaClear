package org.obstaclear.camera;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.util.Size;

import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageAnalysis;
import androidx.camera.core.ImageProxy;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.core.content.ContextCompat;
import androidx.lifecycle.Lifecycle;
import androidx.lifecycle.LifecycleOwner;
import androidx.lifecycle.LifecycleRegistry;

import com.google.common.util.concurrent.ListenableFuture;

import java.nio.ByteBuffer;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class CameraBridge implements LifecycleOwner {

    private static CameraBridge instance;
    private volatile boolean stopped = false;
    private volatile boolean ready = false;

    private final LifecycleRegistry lifecycleRegistry;
    private final ExecutorService cameraExecutor;

    private ProcessCameraProvider cameraProvider;
    private ImageAnalysis imageAnalysis;

    private volatile byte[] latestFrame;
    private volatile int frameWidth;
    private volatile int frameHeight;
    private volatile int rowStride;
    private volatile String error = "";
    private volatile int rotationDegrees;

    private CameraBridge() {
        lifecycleRegistry = new LifecycleRegistry(this);
        cameraExecutor = Executors.newSingleThreadExecutor();
    }

    @Override
    public Lifecycle getLifecycle() {
        return lifecycleRegistry;
    }

    public static synchronized void start(Activity activity) {

        if (instance != null) {
            return;
        }

        if (ContextCompat.checkSelfPermission(
                activity,
                Manifest.permission.CAMERA
        ) != PackageManager.PERMISSION_GRANTED) {
            return;
        }

        instance = new CameraBridge();
        instance.startCamera(activity);
    }

    private void startCamera(Activity activity) {

        lifecycleRegistry.handleLifecycleEvent(
                Lifecycle.Event.ON_CREATE
        );

        lifecycleRegistry.handleLifecycleEvent(
                Lifecycle.Event.ON_START
        );

        ListenableFuture<ProcessCameraProvider> future =
                ProcessCameraProvider.getInstance(activity);

        future.addListener(() -> {

            synchronized (CameraBridge.class){
                if (stopped || instance != this){
                    return;
                }
                try{
                    cameraProvider = future.get();
                    
                    imageAnalysis = new ImageAnalysis.Builder()
                            .setTargetResolution(new Size(320, 240))
                            .setBackpressureStrategy(
                                    ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST
                            )
                            .setOutputImageFormat(
                                    ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888
                            )
                            .build();

                    imageAnalysis.setAnalyzer(
                            cameraExecutor,
                            this::processFrame
                    );

                    cameraProvider.unbindAll();

                    cameraProvider.bindToLifecycle(
                            this,
                            CameraSelector.DEFAULT_BACK_CAMERA,
                            imageAnalysis
                    );

                } catch (Exception e) {
                    error = e.toString();
                }
            }
        }, ContextCompat.getMainExecutor(activity));
    }

    private void processFrame(ImageProxy image) {

        try {
            ImageProxy.PlaneProxy plane =
                    image.getPlanes()[0];

            ByteBuffer buffer = plane.getBuffer();
            byte[] data = new byte[buffer.remaining()];

            buffer.get(data);

            latestFrame = data;
            frameWidth = image.getWidth();
            frameHeight = image.getHeight();
            rowStride = plane.getRowStride();
            rotationDegrees = image.getImageInfo().getRotationDegress();
            ready = true;

        } catch (Exception e) {
            error = e.toString();

        } finally {
            image.close();
        }
    }

    public static byte[] getLatestFrame() {
        if (instance == null || instance.latestFrame == null) {
            return null;
        }

        return instance.latestFrame.clone();
    }

    public static int getWidth() {
        return instance == null ? 0 : instance.frameWidth;
    }

    public static int getHeight() {
        return instance == null ? 0 : instance.frameHeight;
    }

    public static int getRowStride() {
        return instance == null ? 0 : instance.rowStride;
    }

    public static int getRotationDegrees(){
        return instance == null ? 0 : instance.rotationDegrees;
    }

    public static String getError() {
        return instance == null ? "" : instance.error;
    }

    public static boolean isReady(){
        return instance != null && instance.ready;
    }

    public static synchronized void stop() {

        if (instance == null) {
            return;
        }

        CameraBridge oldInstance = instance;
        oldInstance.stopped = true;
        oldInstance.ready = false;
        instance = null;

        if (oldInstance.cameraProvider != null) {
            oldInstance.cameraProvider.unbindAll();
        }

        if (oldInstance.imageAnalysis != null) {
            oldInstance.imageAnalysis.clearAnalyzer();
        }

        oldInstance.lifecycleRegistry.handleLifecycleEvent(
                Lifecycle.Event.ON_STOP
        );

        oldInstance.lifecycleRegistry.handleLifecycleEvent(
                Lifecycle.Event.ON_DESTROY
        );

        oldInstance.cameraExecutor.shutdown();

        oldInstance.latestFrame = null;
    }
}
