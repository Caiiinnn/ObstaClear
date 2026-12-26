package org.obstaclear.network;

import android.app.Activity;
import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.net.wifi.WifiNetworkSpecifier;
import android.os.Build;

public class Esp32WifiBridge {

    private static ConnectivityManager connectivityManager;
    private static ConnectivityManager.NetworkCallback networkCallback;

    private static volatile Network connectedNetwork;
    private static volatile String status = "DISCONNECTED";
    private static volatile String error = "";

    private Esp32WifiBridge() {
    }

    public static synchronized boolean start(
            Activity activity,
            String ssid,
            String password
    ) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
            error = "This Wi-Fi connection method requires Android 10 or newer.";
            status = "UNSUPPORTED";
            return false;
        }

        if (ssid == null || ssid.trim().isEmpty()) {
            error = "Wi-Fi network name is missing.";
            status = "ERROR";
            return false;
        }

        stop();

        try {
            connectivityManager = (ConnectivityManager)
                    activity.getApplicationContext()
                            .getSystemService(Context.CONNECTIVITY_SERVICE);

            if (connectivityManager == null) {
                error = "Android connectivity service is unavailable.";
                status = "ERROR";
                return false;
            }

            WifiNetworkSpecifier.Builder specifierBuilder =
                    new WifiNetworkSpecifier.Builder()
                            .setSsid(ssid);

            if (password != null && !password.isEmpty()) {
                specifierBuilder.setWpa2Passphrase(password);
            }

            WifiNetworkSpecifier specifier =
                    specifierBuilder.build();

            NetworkRequest request = new NetworkRequest.Builder()
                    .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                    .removeCapability(
                            NetworkCapabilities.NET_CAPABILITY_INTERNET
                    )
                    .setNetworkSpecifier(specifier)
                    .build();

            status = "REQUESTING";
            error = "";

            networkCallback =
                    new ConnectivityManager.NetworkCallback() {

                @Override
                public void onAvailable(Network network) {
                    connectedNetwork = network;
                    status = "CONNECTED";
                    error = "";
                }

                @Override
                public void onUnavailable() {
                    connectedNetwork = null;
                    status = "UNAVAILABLE";
                    error = "Android could not connect to the requested Wi-Fi network.";
                }

                @Override
                public void onLost(Network network) {
                    if (connectedNetwork != null
                            && connectedNetwork.equals(network)) {
                        connectedNetwork = null;
                        status = "DISCONNECTED";
                        error = "The Wi-Fi connection was lost.";
                    }
                }
            };

            connectivityManager.requestNetwork(
                    request,
                    networkCallback,
                    30000
            );

            return true;

        } catch (Exception e) {
            connectedNetwork = null;
            status = "ERROR";
            error = e.toString();
            return false;
        }
    }

    public static Network getNetwork() {
        return connectedNetwork;
    }

    public static boolean isConnected() {
        return connectedNetwork != null
                && "CONNECTED".equals(status);
    }

    public static String getStatus() {
        return status;
    }

    public static String getError() {
        return error;
    }

    public static synchronized void stop() {
        if (connectivityManager != null && networkCallback != null) {
            try {
                connectivityManager.unregisterNetworkCallback(
                        networkCallback
                );
            } catch (Exception ignored) {
            }
        }

        networkCallback = null;
        connectedNetwork = null;
        connectivityManager = null;
        status = "DISCONNECTED";
        error = "";
    }
}
