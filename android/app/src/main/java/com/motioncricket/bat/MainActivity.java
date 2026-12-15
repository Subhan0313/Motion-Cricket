package com.motioncricket.bat;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.DhcpInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import com.google.mlkit.vision.barcode.common.Barcode;
import com.google.mlkit.vision.codescanner.GmsBarcodeScanner;
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions;
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning;

import org.json.JSONArray;
import org.json.JSONObject;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.util.HashSet;
import java.util.Set;

/**
 * A thin shell around the phone bat page. The page itself (assets/bat.html) is the same code the server serves,
 * but it is opened from the app's own storage, which Android treats as a secure page, so the motion sensors work
 * over plain Wi-Fi with no HTTPS or tunnel. connect.html is the first screen: find / scan / type the PC address.
 */
public class MainActivity extends Activity {
    private static final int DISCOVERY_PORT = 48201;
    private static final String CONNECT_URL = "file:///android_asset/connect.html";

    private WebView web;

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        web = new WebView(this);
        setContentView(web);
        hideSystemBars();

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        web.setWebViewClient(new WebViewClient());
        web.setWebChromeClient(new WebChromeClient());
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.addJavascriptInterface(new Bridge(), "Android");
        web.loadUrl(CONNECT_URL);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    @SuppressWarnings("deprecation")
    private void hideSystemBars() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        String url = web.getUrl();
        if (url != null && !url.startsWith(CONNECT_URL)) {
            web.loadUrl(CONNECT_URL);   // back from the bat returns to the connect screen
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        web.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
    }

    private void js(final String code) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                web.evaluateJavascript(code, null);
            }
        });
    }

    private SharedPreferences prefs() {
        return getSharedPreferences("bat", MODE_PRIVATE);
    }

    private class Bridge {
        @JavascriptInterface
        public String getSaved() {
            return prefs().getString("addr", "");
        }

        @JavascriptInterface
        public void save(String addr) {
            prefs().edit().putString("addr", addr == null ? "" : addr).apply();
        }

        /** Broadcast on the Wi-Fi network and report every PC that answers. Result arrives in onFound(list). */
        @JavascriptInterface
        public void discover() {
            new Thread(new Runnable() {
                @Override
                public void run() {
                    JSONArray found = new JSONArray();
                    Set<String> seen = new HashSet<>();
                    DatagramSocket sock = null;
                    try {
                        sock = new DatagramSocket();
                        sock.setBroadcast(true);
                        sock.setSoTimeout(300);
                        byte[] msg = "CRICKET?".getBytes("UTF-8");
                        Set<InetAddress> targets = new HashSet<>();
                        targets.add(InetAddress.getByName("255.255.255.255"));
                        InetAddress sub = subnetBroadcast();
                        if (sub != null) targets.add(sub);
                        long end = System.currentTimeMillis() + 2500;
                        long lastSend = 0;
                        byte[] buf = new byte[512];
                        while (System.currentTimeMillis() < end) {
                            if (System.currentTimeMillis() - lastSend > 700) {
                                for (InetAddress t : targets) {
                                    try {
                                        sock.send(new DatagramPacket(msg, msg.length, t, DISCOVERY_PORT));
                                    } catch (Exception ignored) { }
                                }
                                lastSend = System.currentTimeMillis();
                            }
                            try {
                                DatagramPacket p = new DatagramPacket(buf, buf.length);
                                sock.receive(p);
                                JSONObject o = new JSONObject(new String(p.getData(), 0, p.getLength(), "UTF-8"));
                                String ip = p.getAddress().getHostAddress();
                                int port = o.optInt("port", 8000);
                                if (seen.add(ip + ":" + port)) {
                                    JSONObject r = new JSONObject();
                                    r.put("ip", ip);
                                    r.put("port", port);
                                    r.put("name", o.optString("name", ""));
                                    found.put(r);
                                }
                            } catch (SocketTimeoutException ignored) {
                            } catch (Exception ignored) { }
                        }
                    } catch (Exception ignored) {
                    } finally {
                        if (sock != null) sock.close();
                    }
                    js("onFound(" + found.toString() + ")");
                }
            }).start();
        }

        /** Open Google's QR scanner. The result arrives in onScan(text) or onScanError(message). */
        @JavascriptInterface
        public void scan() {
            runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        GmsBarcodeScannerOptions options = new GmsBarcodeScannerOptions.Builder()
                                .setBarcodeFormats(Barcode.FORMAT_QR_CODE).build();
                        GmsBarcodeScanner scanner = GmsBarcodeScanning.getClient(MainActivity.this, options);
                        scanner.startScan()
                                .addOnSuccessListener(b -> {
                                    String v = b.getRawValue();
                                    js("onScan(" + JSONObject.quote(v == null ? "" : v) + ")");
                                })
                                .addOnCanceledListener(() -> js("onScanError('Scan cancelled')"))
                                .addOnFailureListener(e -> js("onScanError(" + JSONObject.quote(
                                        "QR scanner not available on this phone. Type the address instead.") + ")"));
                    } catch (Throwable t) {
                        js("onScanError('QR scanner not available on this phone. Type the address instead.')");
                    }
                }
            });
        }
    }

    private InetAddress subnetBroadcast() {
        try {
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            if (wm == null) return null;
            DhcpInfo d = wm.getDhcpInfo();
            if (d == null || d.ipAddress == 0 || d.netmask == 0) return null;
            int b = (d.ipAddress & d.netmask) | ~d.netmask;
            byte[] q = new byte[]{(byte) (b & 0xff), (byte) ((b >> 8) & 0xff), (byte) ((b >> 16) & 0xff), (byte) ((b >> 24) & 0xff)};
            return InetAddress.getByAddress(q);
        } catch (Exception e) {
            return null;
        }
    }
}
