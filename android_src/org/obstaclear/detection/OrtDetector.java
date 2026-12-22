package org.obstaclear.detection;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.Collections;
import java.util.Map;

public class OrtDetector {

    private static OrtEnvironment environment;
    private static OrtSession session;
    private static String inputName;
    private static String error = "";

    public static synchronized boolean initialize(String modelPath) {

        try {
            if (session != null) {
                return true;
            }

            environment = OrtEnvironment.getEnvironment();

            OrtSession.SessionOptions options =
                    new OrtSession.SessionOptions();

            try {
                session = environment.createSession(
                        modelPath,
                        options
                );
            } finally {
                options.close();
            }

            inputName = session.getInputNames()
                    .iterator()
                    .next();

            error = "";
            return true;

        } catch (Exception e) {
            error = e.toString();
            session = null;
            return false;
        }
    }

    public static synchronized float[] run(byte[] inputBytes) {

        if (session == null || inputBytes == null) {
            error = "ONNX session is not initialized.";
            return null;
        }

        try {
            ByteBuffer byteBuffer =
                    ByteBuffer.allocateDirect(inputBytes.length)
                            .order(ByteOrder.nativeOrder());

            byteBuffer.put(inputBytes);
            byteBuffer.rewind();

            FloatBuffer floatBuffer =
                    byteBuffer.asFloatBuffer();

            long[] inputShape = {
                    1, 3, 320, 320
            };

            try (OnnxTensor input = OnnxTensor.createTensor(
                    environment,
                    floatBuffer,
                    inputShape
            )) {

                Map<String, OnnxTensor> inputs =
                        Collections.singletonMap(
                                inputName,
                                input
                        );

                try (OrtSession.Result results =
                             session.run(inputs)) {

                    OnnxTensor output =
                            (OnnxTensor) results.get(0);

                    FloatBuffer outputBuffer =
                            output.getFloatBuffer();

                    float[] outputData =
                            new float[outputBuffer.remaining()];

                    outputBuffer.get(outputData);

                    error = "";
                    return outputData;
                }
            }

        } catch (Exception e) {
            error = e.toString();
            return null;
        }
    }

    public static String getError() {
        return error;
    }

    public static synchronized void close() {

        try {
            if (session != null) {
                session.close();
                session = null;
            }

            if (environment != null) {
                environment.close();
                environment = null;
            }

        } catch (Exception e) {
            error = e.toString();
        }
    }
}
